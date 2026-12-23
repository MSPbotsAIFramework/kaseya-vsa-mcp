"""Paging text for generated Kaseya VSA list tools: how to fetch the next page, and what to do when a page is cut."""
import json
from typing import Any

from . import generated as G


def shape(op: dict, kw: dict, data: Any) -> str | None:
    if op["method"] != "GET" or not isinstance(data, dict):
        return None
    pages = any(p["py"] == "top" for p in op["params"])
    rows = data.get("Result")
    out = json.loads(G.render(data))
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
