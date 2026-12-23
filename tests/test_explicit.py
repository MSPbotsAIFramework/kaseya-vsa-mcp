# Copyright 2026 MSPbots.ai
# SPDX-License-Identifier: Apache-2.0
"""Tools shipped switched off, over HTTP as a gateway or the Context Engine calls this server (all transport mocked)."""
import json

import httpx
import pytest
from starlette.testclient import TestClient

from kaseya_vsa_mcp.tools import explicit
from kaseya_vsa_mcp.tools import generated as G
from kaseya_vsa_mcp.tools.generated_ops import OPS
from kaseya_vsa_mcp.__main__ import build_http_app
from kaseya_vsa_mcp.server import create_mcp_server

READ = "kaseya_vsa_gen_get_assets"
OPEN = {explicit.HEADER: "1"}
CREDS = {"X-Kaseya-VSA-Tenant-Url": "https://vsa.example.test", "X-Kaseya-VSA-Username": "u", "X-Kaseya-VSA-Password": "p"}


@pytest.fixture
def rpc(monkeypatch):
    sent = []

    async def send(client, request, **kw):
        sent.append(request)
        if request.url.path.endswith("/auth"):
            return httpx.Response(200, json={"Result": {"Token": "tok"}, "ResponseCode": 0}, request=request)
        return httpx.Response(200, json={"Result": [], "TotalRecords": 0, "ResponseCode": 0}, request=request)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)

    def build(gated):
        return build_http_app(create_mcp_server(check_grant=explicit.opened if gated else None))

    clients = []

    def call(method, params=None, headers=None, gated=True):
        client = TestClient(build(gated))
        clients.append(client)
        client.__enter__()
        r = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params or {}},
            headers={"Accept": "application/json, text/event-stream", **CREDS, **(headers or {})},
        )
        assert r.status_code == 200, r.text
        body = r.text
        if "data:" in body and not body.lstrip().startswith("{"):
            body = "".join(line[5:] for line in body.splitlines() if line.startswith("data:"))
        return json.loads(body)["result"]

    call.sent = sent
    yield call
    for client in clients:
        client.__exit__(None, None, None)


def tools(result):
    return {t["name"]: t for t in result["tools"]}


def test_listed_only_with_the_header(rpc):
    original = tools(rpc("tools/list", gated=False))  # the server as it was before the switch: no check_grant at all
    before = tools(rpc("tools/list"))
    after = tools(rpc("tools/list", headers=OPEN))
    assert before == original  # without the header the list is exactly what it was
    new = set(after) - set(before)
    assert new == {op["name"] for op in OPS if op["name"] not in original and op["name"] not in G.NEVER_SERVED}
    assert READ in new
    assert all(after[n]["_meta"][explicit.MARK] is True for n in new)
    assert {n: after[n] for n in before} == before  # the tools in use are listed exactly as before
    assert set(tools(rpc("tools/list"))) == set(before)


def test_a_new_tool_is_refused_without_the_header(rpc):
    refused = rpc("tools/call", {"name": READ, "arguments": {}})
    assert refused["isError"] and "Unknown tool" in refused["content"][0]["text"]
    assert not rpc.sent  # nothing reached the vendor (not even a login)


def test_a_new_tool_runs_with_the_header(rpc):
    result = rpc("tools/call", {"name": READ, "arguments": {}}, OPEN)
    assert not result.get("isError"), result
    assert rpc.sent and all(r.method == "GET" for r in rpc.sent)


@pytest.mark.parametrize("cls", ["write", "high_risk", "restricted_read"])
def test_every_class_is_listed_only_with_the_header(rpc, cls):
    names = [op["name"] for op in OPS if op["cls"] == cls and op["name"] not in G.NEVER_SERVED]
    assert names
    assert not set(names) & set(tools(rpc("tools/list")))
    listed = tools(rpc("tools/list", headers=OPEN))
    assert set(names) <= set(listed)
    for name in names[:20]:
        assert rpc("tools/call", {"name": name, "arguments": {}})["isError"]
    assert not rpc.sent


def test_secret_returning_tools_are_never_listed_or_run(rpc):
    listed = tools(rpc("tools/list", headers=OPEN))
    for name in G.NEVER_SERVED:
        assert name not in listed
        assert rpc("tools/call", {"name": name, "arguments": {}}, OPEN)["isError"]
    assert not rpc.sent
