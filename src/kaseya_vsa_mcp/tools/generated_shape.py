"""Paging text for generated Kaseya VSA list tools: how to fetch the next page, and what to do when a page is cut."""
import json
import re
from typing import Any

from . import generated as G


SECRET_TOOLS = frozenset({"kaseya_vsa_gen_get_credentials", "kaseya_vsa_gen_create_agent_install_link_for_machine_group"})


def _no_values(o: Any) -> Any:
    if isinstance(o, dict):
        return {k: _no_values(v) for k, v in o.items() if "value" not in str(k).lower()}
    if isinstance(o, list):
        return [_no_values(v) for v in o]
    return o


def shape(op: dict, kw: dict, data: Any) -> str | None:
    if "custom_field" in op["name"]:  # custom field values can hold secrets; only the field names come back
        data = _no_values(data)
    if op["name"] in SECRET_TOOLS:  # the one place a secret is returned as the vendor sent it
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        if len(text) > G.MAX_CHARS:
            return json.dumps({"truncated": True, "partial": text[:G.MAX_CHARS], "note": "Cut at the size limit; ask for fewer rows with top and skip."}, ensure_ascii=False)
        return text
    if op["method"] != "GET" or not isinstance(data, dict):
        return None
    pages = any(p["py"] == "top" for p in op["params"])
    rows = data.get("Result")
    out = json.loads(G.render(data, frozenset(p["py"] for p in op["params"])))
    cut = (out.get("truncated") is True and "partial" in out) or (isinstance(rows, list) and len(rows) > G.MAX_ITEMS)
    notes = []
    if cut and pages:
        notes.append("This page was cut to fit. Repeat the same call with a smaller top (for example 25)"
                     + (f", keeping skip={kw['skip']}," if kw.get("skip") else "") + " to see every row.")
    elif cut:
        notes.append("This answer was cut to fit. Narrow it with the filters.")
    total = data.get("TotalRecords")
    if pages and isinstance(rows, list) and isinstance(total, int) and not isinstance(total, bool):
        skip = kw.get("skip") or 0
        nxt = skip + len(rows)
        if rows and nxt < total:
            notes.append(f"{total} rows exist in all. For the next page repeat the same call with skip={nxt}"
                         + (" (after a cut page, use the smaller top you chose and skip=" + str(skip) + " first)." if cut else "."))
    if notes:
        out["paging"] = " ".join(notes)
    return json.dumps(out, ensure_ascii=False, separators=(",", ":"))


async def guard(op: dict, kw: dict, client: Any) -> str | None:
    """A filter or sort expression must not name a field this server withholds."""
    for p in op["params"]:
        v = kw.get(p["py"])
        if isinstance(v, str) and p["wire"].startswith("$"):
            for word in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", v):
                if word.lower() in G.DROP_FIELDS or G.DROP_PATTERN.search(word) or ('custom_field' in op['name'] and 'value' in word.lower()):
                    return G.error_envelope("invalid_argument", f"This expression names '{word}', which is withheld by this server. Remove it.")
    return None
