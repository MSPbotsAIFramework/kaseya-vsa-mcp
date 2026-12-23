"""Prepared write, delete and restricted-read tools: what the description says, what is withheld, how a list is paged."""
import json

import httpx
import pytest
from mcp.server.fastmcp import FastMCP

from kaseya_vsa_mcp.api_client import VsaClient, VsaCredentials
from kaseya_vsa_mcp.tools import generated as G
from kaseya_vsa_mcp.tools import generated_shape
from kaseya_vsa_mcp.tools.generated_ops import OPS

ALL = ("read", "restricted_read", "write", "high_risk")
SERVED_OPS = [o for o in OPS if o["name"] not in G.NEVER_SERVED]

CHANGING = [o for o in OPS if o["cls"] in ("write", "high_risk")]


def _app(handler, served=ALL, names=None):
    def transport(request):
        if request.url.path.endswith("/auth"):
            return httpx.Response(200, json={"Result": {"Token": "t", "SessionExpiration": "2999-01-01T00:00:00Z"}, "ResponseCode": 0})
        return handler(request)

    http = httpx.AsyncClient(transport=httpx.MockTransport(transport))
    client = VsaClient(VsaCredentials("https://vsa.example.test/api/v1.0", "u", "p"), http_client=http)
    app = FastMCP("t")
    G.register(app, lambda: client, check_grant=lambda n: True, served=served, shape=generated_shape.shape, guard=generated_shape.guard,
               existing=[o["name"] for o in OPS if names is not None and o["name"] not in names])
    return app


async def _call(app, name, args):
    res = await app.call_tool(name, args)
    content = res[0] if isinstance(res, tuple) else res
    return "".join(c.text for c in content)


def test_counts():
    by = {}
    for o in OPS:
        by[o["cls"]] = by.get(o["cls"], 0) + 1
    assert len(CHANGING) == 101 and by["read"] + by["restricted_read"] == 128


def test_every_changing_tool_says_what_it_changes():
    for o in CHANGING:
        assert G.EFFECTS.get(o["name"]), o["name"]
    assert not set(G.EFFECTS) - {o["name"] for o in CHANGING}


@pytest.mark.asyncio
async def test_descriptions_and_no_confirm():
    app = _app(lambda r: httpx.Response(200, json={}))
    tools = {t.name: t for t in await app.list_tools()}
    assert len(tools) == len(SERVED_OPS) and not set(tools) & G.NEVER_SERVED
    for o in CHANGING:
        t = tools[o["name"]]
        assert "confirm" not in t.inputSchema["properties"]
        assert ("changes data" in t.description or "high risk" in t.description) and G.EFFECTS[o["name"]] in t.description
        assert "[not yet tested with a live account]" in t.description
        assert t.meta["requiresExplicitGrant"] is True
    for t in tools.values():
        assert "[not yet tested with a live account]" in t.description


def test_all_classes_are_served_and_secret_returning_tools_are_not():
    assert G.SERVED == ALL
    assert not G.NEVER_SERVED


@pytest.mark.asyncio
async def test_the_change_is_sent_once_with_its_body():
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json={"Result": {"OrgId": 9}, "ResponseCode": 0, "Status": "OK", "Error": "None"})

    app = _app(handler, served=("write",), names={"kaseya_vsa_gen_add_organization"})
    out = json.loads(await _call(app, "kaseya_vsa_gen_add_organization", {"body": {"OrgName": "X"}}))
    assert out["Result"] == {"OrgId": 9}
    assert len(seen) == 1 and seen[0].method == "POST" and json.loads(seen[0].content) == {"OrgName": "X"}


@pytest.mark.asyncio
async def test_secrets_are_not_returned_by_a_change_answer():
    def handler(request):
        return httpx.Response(200, json={"Result": {"UserId": 3, "AdminName": "a", "AdminPassword": "pw", "ApiToken": "t"}, "ResponseCode": 0})

    app = _app(handler, served=("high_risk",), names={"kaseya_vsa_gen_add_user"})
    out = await _call(app, "kaseya_vsa_gen_add_user", {"body": {"AdminName": "a", "AdminPassword": "pw"}})
    assert "AdminPassword" not in out and "ApiToken" not in out and "AdminName" in out


@pytest.mark.asyncio
async def test_restricted_answer_drops_secret_keys():
    rows = [{"Name": "a", "Password": "s", "ProductKey": "K", "LicenseCode": "L", "Domain": "d"}]
    app = _app(lambda r: httpx.Response(200, json={"Result": rows, "ResponseCode": 0}),
               served=("restricted_read",), names={"kaseya_vsa_gen_get_software_licences", "kaseya_vsa_gen_get_current_user"})
    for name, args in (("kaseya_vsa_gen_get_software_licences", {"agent_id": "1"}), ("kaseya_vsa_gen_get_current_user", {})):
        out = await _call(app, name, args)
        assert "Password" not in out and "ProductKey" not in out and "LicenseCode" not in out and '"Domain":"d"' in out


def test_custom_field_reads_are_restricted():
    by = {o["name"]: o for o in OPS}
    assert by["kaseya_vsa_gen_get_agent_custom_fields"]["cls"] == "restricted_read"


@pytest.mark.asyncio
@pytest.mark.parametrize("expr", ["Password eq 'x'", "AdminPassword", "tolower(ApiToken) eq 'a'", "contains(ProductKey,'A')"])
async def test_filter_and_sort_cannot_name_a_withheld_field(expr):
    seen = []
    app = _app(lambda r: seen.append(r) or httpx.Response(200, json={"Result": [], "ResponseCode": 0}),
               names={"kaseya_vsa_gen_get_agents"})
    for arg in ("filter", "orderby"):
        err = json.loads(await _call(app, "kaseya_vsa_gen_get_agents", {arg: expr}))["error"]
        assert err["code"] == "invalid_argument" and "withheld" in err["message"]
    assert not seen
    ok = await _call(app, "kaseya_vsa_gen_get_agents", {"filter": "AgentName eq 'x'"})
    assert "error" not in ok and len(seen) == 1


@pytest.mark.asyncio
async def test_paging_says_how_to_get_the_next_page():
    rows = [{"AgentId": i} for i in range(20)]
    app = _app(lambda r: httpx.Response(200, json={"Result": rows, "TotalRecords": 95, "ResponseCode": 0}),
               names={"kaseya_vsa_gen_get_agents"})
    out = json.loads(await _call(app, "kaseya_vsa_gen_get_agents", {"top": 20, "skip": 40}))
    assert "skip=60" in out["paging"] and len(out["Result"]) == 20
    last = _app(lambda r: httpx.Response(200, json={"Result": rows, "TotalRecords": 20, "ResponseCode": 0}),
                names={"kaseya_vsa_gen_get_agents"})
    assert "paging" not in json.loads(await _call(last, "kaseya_vsa_gen_get_agents", {}))


@pytest.mark.asyncio
async def test_a_cut_page_says_to_use_a_smaller_top():
    rows = [{"AgentId": i} for i in range(80)]
    app = _app(lambda r: httpx.Response(200, json={"Result": rows, "TotalRecords": 300, "ResponseCode": 0}),
               names={"kaseya_vsa_gen_get_agents"})
    out = json.loads(await _call(app, "kaseya_vsa_gen_get_agents", {"top": 80, "skip": 10}))
    assert "smaller top" in out["paging"] and "skip=10" in out["paging"] and "skip=90" in out["paging"]


SECRET = ("kaseya_vsa_gen_get_credentials", "kaseya_vsa_gen_create_agent_install_link_for_machine_group")


@pytest.mark.asyncio
async def test_secret_tools_say_so_and_return_plain_text_only_there():
    body = {"Result": [{"UserName": "u", "Password": "hunter2", "Token": "tok"}], "ResponseCode": 0}
    app = _app(lambda r: httpx.Response(200, json=body), names=set(SECRET) | {"kaseya_vsa_gen_get_current_user"})
    tools = {t.name: t for t in await app.list_tools()}
    for name in SECRET:
        assert tools[name].description.startswith("Returns a password / secret in plain text")
        assert tools[name].meta["requiresExplicitGrant"] is True
    assert "hunter2" in await _call(app, "kaseya_vsa_gen_get_credentials", {"agent_id": "1"})
    assert "hunter2" in await _call(app, "kaseya_vsa_gen_create_agent_install_link_for_machine_group", {"body": {"PartitionId": 1, "MachineGroupName": "g"}})
    assert "hunter2" not in await _call(app, "kaseya_vsa_gen_get_current_user", {})


@pytest.mark.asyncio
async def test_custom_field_values_withheld_and_paging_text_uses_top_skip():
    rows = {"Result": [{"FieldName": "Secret1", "FieldValue": "hunter2"}], "ResponseCode": 0}
    app = _app(lambda r: httpx.Response(200, json=rows), names={"kaseya_vsa_gen_get_agent_custom_fields", "kaseya_vsa_gen_get_agents"})
    out = await _call(app, "kaseya_vsa_gen_get_agent_custom_fields", {"agent_id": "1"})
    assert "hunter2" not in out and "Secret1" in out
    big = {"Result": [{"AgentId": i} for i in range(200)], "TotalRecords": 200, "ResponseCode": 0}
    app = _app(lambda r: httpx.Response(200, json=big), names={"kaseya_vsa_gen_get_agents"})
    out = await _call(app, "kaseya_vsa_gen_get_agents", {"top": 200})
    assert "no paging parameter" not in out


@pytest.mark.asyncio
async def test_custom_field_value_cannot_be_filtered_on():
    app = _app(lambda r: httpx.Response(200, json={"Result": [], "ResponseCode": 0}), names={"kaseya_vsa_gen_get_service_desk_custom_fields"})
    out = json.loads(await _call(app, "kaseya_vsa_gen_get_service_desk_custom_fields", {"service_desk_id": "1", "filter": "FieldValue eq 'x'"}))
    assert out["error"]["code"] == "invalid_argument"


@pytest.mark.asyncio
async def test_write_with_html_200_is_unknown_not_retryable():
    app = _app(lambda r: httpx.Response(200, text="<html>login</html>", headers={"content-type": "text/html"}))
    out = json.loads(await _call(app, "kaseya_vsa_gen_add_organization", {"body": {"OrgName": "X"}}))
    assert out["error"]["code"] == "upstream_error" and out["error"]["retryable"] is False
    assert "Result unknown" in out["error"]["message"]


@pytest.mark.asyncio
async def test_read_with_html_200_unchanged():
    app = _app(lambda r: httpx.Response(200, text="<html>hi</html>", headers={"content-type": "text/html"}))
    out = await _call(app, "kaseya_vsa_gen_get_assets", {})
    assert "raw_response" in out and "Result unknown" not in out


def _html_client(seen=None):
    def transport(request):
        if request.url.path.endswith("/auth"):
            return httpx.Response(200, json={"Result": {"Token": "t", "SessionExpiration": "2999-01-01T00:00:00Z"}, "ResponseCode": 0})
        if seen is not None:
            seen.append(request)
        return httpx.Response(200, text="<html>login</html>", headers={"content-type": "text/html"})

    http = httpx.AsyncClient(transport=httpx.MockTransport(transport))
    return VsaClient(VsaCredentials("https://vsa.example.test/api/v1.0", "u", "p"), http_client=http)


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["POST", "DELETE"])
async def test_client_change_with_html_200_raises_unknown_by_default(method):
    from kaseya_vsa_mcp.api_client import VsaError

    seen = []
    client = _html_client(seen)  # strict_write is left at its default (False)
    with pytest.raises(VsaError) as ei:
        await client.request(method, "/things/1")
    assert ei.value.retryable is False
    assert "Result unknown" in str(ei.value)
    assert len(seen) == 1  # sent once, never again


@pytest.mark.asyncio
async def test_client_get_with_html_200_still_returns_raw_response():
    client = _html_client()
    data = await client.request("GET", "/things/1")
    assert data == {"raw_response": "<html>login</html>"}


@pytest.mark.asyncio
async def test_generated_write_with_only_raw_response_is_unknown():
    class Stub:
        async def request(self, method, path, **kwargs):
            return {"raw_response": "<html>"}

    app = FastMCP("t")
    name = "kaseya_vsa_gen_add_organization"
    G.register(app, lambda: Stub(), check_grant=lambda n: True, served=("write",), shape=generated_shape.shape, guard=generated_shape.guard,
               existing=[o["name"] for o in OPS if o["name"] != name])
    out = json.loads(await _call(app, name, {"body": {"OrgName": "X"}}))
    assert out["error"]["code"] == "upstream_error" and out["error"]["retryable"] is False
    assert "may already have been carried out" in out["error"]["message"]
