"""A change is sent once, never followed through a redirect, and an unclear outcome is reported as unknown."""
import json

import httpx
import pytest

from kaseya_vsa_mcp import api_client
from kaseya_vsa_mcp.api_client import VsaClient, VsaCredentials, VsaError
from kaseya_vsa_mcp.tools import generated as G

BASE = "https://vsa.example.test/api/v1.0"
CREDS = VsaCredentials(BASE, "u", "p")
AUTH = {"Result": {"Token": "tok", "SessionExpiration": "2999-01-01T00:00:00Z"}, "ResponseCode": 0}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    async def instant(_s):
        return None

    monkeypatch.setattr(api_client.asyncio, "sleep", instant)
    api_client._session_cache.clear()
    yield
    api_client._session_cache.clear()


def _client(handler):
    """handler(request) -> Response or raises; /auth is answered here. Returns (client, log of non-auth requests)."""
    log = []

    def transport(request):
        if request.url.path.endswith("/auth"):
            return httpx.Response(200, json=AUTH)
        log.append(request)
        return handler(request)

    http = httpx.AsyncClient(transport=httpx.MockTransport(transport), follow_redirects=True)
    return VsaClient(CREDS, http_client=http), log


async def _put(client, **kw):
    return await client.request("PUT", "/system/users/5/disable", strict_write=True, **kw)


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [500, 502, 503, 504, 408])
async def test_no_clear_answer_is_unknown_and_sent_once(status):
    client, log = _client(lambda r: httpx.Response(status, text="oops"))
    with pytest.raises(VsaError) as e:
        await _put(client)
    assert len(log) == 1
    assert "may already have been carried out" in e.value.message and e.value.refused is False
    assert json.loads(e.value.to_envelope())["error"]["retryable"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize("exc", [httpx.ReadTimeout, httpx.ReadError, httpx.RemoteProtocolError, httpx.WriteTimeout])
async def test_timeout_or_drop_is_unknown(exc):
    def boom(request):
        raise exc("x", request=request)

    client, log = _client(boom)
    with pytest.raises(VsaError) as e:
        await _put(client)
    assert len(log) == 1 and e.value.refused is False and "may already have been carried out" in e.value.message


@pytest.mark.asyncio
@pytest.mark.parametrize("exc", [httpx.ConnectError, httpx.ConnectTimeout])
async def test_connection_never_made_is_refused(exc):
    def boom(request):
        raise exc("x", request=request)

    client, log = _client(boom)
    with pytest.raises(VsaError) as e:
        await _put(client)
    assert len(log) == 1 and e.value.refused is True and "was not sent" in e.value.message


@pytest.mark.asyncio
async def test_redirect_is_not_followed_and_not_a_confirmation():
    def handler(request):
        if request.url.path.endswith("/moved"):
            return httpx.Response(200, json={"ResponseCode": 0, "Result": 1})
        return httpx.Response(302, headers={"Location": f"{BASE}/moved"})

    client, log = _client(handler)
    with pytest.raises(VsaError) as e:
        await _put(client)
    assert len(log) == 1 and "may already have been carried out" in e.value.message


@pytest.mark.asyncio
async def test_a_read_still_follows_a_redirect():
    def handler(request):
        if request.url.path.endswith("/moved"):
            return httpx.Response(200, json={"ResponseCode": 0, "Result": [1]})
        return httpx.Response(302, headers={"Location": f"{BASE}/moved"})

    client, log = _client(handler)
    assert (await client.get("system/orgs"))["Result"] == [1]


@pytest.mark.asyncio
async def test_429_is_not_carried_out_and_may_be_sent_again():
    client, log = _client(lambda r: httpx.Response(429, headers={"Retry-After": "1"}))
    with pytest.raises(VsaError) as e:
        await _put(client)
    assert e.value.refused is True and "Not carried out" in e.value.message
    assert json.loads(e.value.to_envelope())["error"]["retryable"] is True


@pytest.mark.asyncio
async def test_4xx_gives_the_vendor_reason():
    client, log = _client(lambda r: httpx.Response(400, json={"Error": "Name already in use", "ResponseCode": 400}))
    with pytest.raises(VsaError) as e:
        await _put(client)
    assert len(log) == 1 and "Name already in use" in e.value.message and e.value.refused is True
    assert json.loads(e.value.to_envelope())["error"]["retryable"] is False


@pytest.mark.asyncio
async def test_204_is_a_confirmation_and_an_empty_200_is_not():
    client, _ = _client(lambda r: httpx.Response(204))
    assert await _put(client) == {"no_content": True}
    client, _ = _client(lambda r: httpx.Response(200, content=b""))
    assert await _put(client) is None  # the tool turns this into "result unknown"


@pytest.mark.asyncio
async def test_non_json_answer_is_unknown():
    client, _ = _client(lambda r: httpx.Response(200, text="<html>hi</html>"))
    with pytest.raises(VsaError) as e:
        await _put(client)
    assert "may already have been carried out" in e.value.message


@pytest.mark.asyncio
async def test_vendor_failure_code_inside_a_200_is_a_refusal():
    client, _ = _client(lambda r: httpx.Response(200, json={"ResponseCode": 12, "Status": "Failed", "Error": "", "Result": None}))
    with pytest.raises(VsaError) as e:
        await _put(client)
    assert e.value.refused is True and "ResponseCode 12" in e.value.message


@pytest.mark.asyncio
async def test_sign_in_failure_means_the_change_was_not_sent():
    def transport(request):
        return httpx.Response(503)

    http = httpx.AsyncClient(transport=httpx.MockTransport(transport))
    client = VsaClient(CREDS, http_client=http)
    with pytest.raises(VsaError) as e:
        await _put(client)
    assert e.value.refused is True


# ---- through a generated tool ----------------------------------------------------------------

from mcp.server.fastmcp import FastMCP  # noqa: E402

NAME = "kaseya_vsa_gen_disable_user"


def _app(handler):
    client, log = _client(handler)
    app = FastMCP("t")
    keep = {NAME}
    G.register(app, lambda: client, check_grant=lambda n: True, served=("write", "high_risk"),
               existing=[o["name"] for o in G.OPS if o["name"] not in keep])
    return app, log


async def _run(app):
    res = await app.call_tool(NAME, {"user_id": "5"})
    content = res[0] if isinstance(res, tuple) else res
    return json.loads("".join(c.text for c in content))


@pytest.mark.asyncio
async def test_tool_reports_unknown_outcome_without_retry():
    app, log = _app(lambda r: httpx.Response(503, text="x"))
    err = (await _run(app))["error"]
    assert len(log) == 1 and err["retryable"] is False and "Check in" in err["message"]


@pytest.mark.asyncio
async def test_tool_empty_200_is_unknown_and_204_is_done():
    app, log = _app(lambda r: httpx.Response(200, content=b""))
    err = (await _run(app))["error"]
    assert err["retryable"] is False and "may already have been carried out" in err["message"]
    app, log = _app(lambda r: httpx.Response(204))
    assert (await _run(app)) == {"no_content": True}


@pytest.mark.asyncio
async def test_tool_429_and_4xx_wording():
    app, _ = _app(lambda r: httpx.Response(429))
    err = (await _run(app))["error"]
    assert err["retryable"] is True and err["message"].startswith("Not carried out")
    app, _ = _app(lambda r: httpx.Response(409, json={"Error": "User is the last admin"}))
    err = (await _run(app))["error"]
    assert err["retryable"] is False and "last admin" in err["message"] and err["code"] in ("conflict", "invalid_argument")
    app, _ = _app(lambda r: httpx.Response(302, headers={"Location": BASE + "/x"}))
    err = (await _run(app))["error"]
    assert err["retryable"] is False and "may already have been carried out" in err["message"]
