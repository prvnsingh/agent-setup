"""Recently edited Notion pages shared with an internal integration."""

import datetime as dt

import httpx

from . import NotConfigured, require

API = "https://api.notion.com/v1"


def _title(page: dict) -> str:
    for prop in page.get("properties", {}).values():
        if prop.get("type") == "title":
            return "".join(t.get("plain_text", "") for t in prop["title"]) or "(untitled)"
    return "(untitled)"


def _props(page: dict) -> str:
    """Status / date / select properties are what make a page actionable in a brief."""
    out = []
    for name, prop in page.get("properties", {}).items():
        t = prop.get("type")
        if t in ("status", "select") and prop.get(t):
            out.append(f"{name}: {prop[t]['name']}")
        elif t == "date" and prop.get("date"):
            out.append(f"{name}: {prop['date']['start']}")
    return "; ".join(out)


def sync(hub):
    (token,) = require(hub, "NOTION_TOKEN")
    cfg = hub.section("notion")
    since = dt.datetime.now(dt.UTC) - dt.timedelta(days=cfg.get("days", 3))
    resp = httpx.post(
        f"{API}/search",
        headers={"Authorization": f"Bearer {token}", "Notion-Version": cfg.get("api_version", "2022-06-28")},
        json={"sort": {"direction": "descending", "timestamp": "last_edited_time"}, "page_size": 50},
        timeout=30,
    )
    if resp.status_code == 401:
        raise NotConfigured("Notion rejected NOTION_TOKEN")
    resp.raise_for_status()

    md = [f"## Notion pages edited in the last {cfg.get('days', 3)} days"]
    count = 0
    for page in resp.json().get("results", []):
        edited = dt.datetime.fromisoformat(page["last_edited_time"].replace("Z", "+00:00"))
        if edited < since:
            break
        count += 1
        props = _props(page)
        md.append(f"- {_title(page)} (edited {page['last_edited_time'][:10]}"
                  f"{'; ' + props if props else ''}) {page.get('url', '')}")
    return count, "\n".join(md if count else md + ["- none"])
