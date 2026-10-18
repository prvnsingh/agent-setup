"""Recently edited Notion pages shared with an internal integration.

Secrets (hub ``.env``): ``NOTION_TOKEN``.
Config (``[notion]``): ``days`` (look-back window), ``api_version``.
"""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Any

import httpx

from daily.sources import NotConfigured, SyncResult, require

if TYPE_CHECKING:
    from daily.hub import Hub

API = "https://api.notion.com/v1"
DEFAULT_API_VERSION = "2022-06-28"


def page_title(page: dict[str, Any]) -> str:
    """Return the page's title property as plain text, or ``(untitled)``."""
    for prop in page.get("properties", {}).values():
        if prop.get("type") == "title":
            return "".join(t.get("plain_text", "") for t in prop["title"]) or "(untitled)"
    return "(untitled)"


def page_props(page: dict[str, Any]) -> str:
    """Summarise status, select and date properties: the ones that make a page actionable."""
    out = []
    for name, prop in page.get("properties", {}).items():
        kind = prop.get("type")
        if kind in ("status", "select") and prop.get(kind):
            out.append(f"{name}: {prop[kind]['name']}")
        elif kind == "date" and prop.get("date"):
            out.append(f"{name}: {prop['date']['start']}")
    return "; ".join(out)


def sync(hub: Hub) -> SyncResult:
    """Return pages edited within the last ``days`` days, newest first.

    Raises:
        NotConfigured: If the token is missing or rejected.
    """
    (token,) = require(hub, "NOTION_TOKEN")
    cfg = hub.section("notion")
    days = cfg.get("days", 3)
    since = dt.datetime.now(dt.UTC) - dt.timedelta(days=days)
    resp = httpx.post(
        f"{API}/search",
        headers={"Authorization": f"Bearer {token}", "Notion-Version": cfg.get("api_version", DEFAULT_API_VERSION)},
        json={"sort": {"direction": "descending", "timestamp": "last_edited_time"}, "page_size": 50},
        timeout=30,
    )
    if resp.status_code == 401:
        raise NotConfigured("Notion rejected NOTION_TOKEN")
    resp.raise_for_status()

    md = [f"## Notion pages edited in the last {days} days"]
    count = 0
    for page in resp.json().get("results", []):
        edited = dt.datetime.fromisoformat(page["last_edited_time"].replace("Z", "+00:00"))
        if edited < since:
            break  # results are sorted newest first
        count += 1
        props = page_props(page)
        md.append(
            f"- {page_title(page)} (edited {page['last_edited_time'][:10]}"
            f"{'; ' + props if props else ''}) {page.get('url', '')}"
        )
    return count, "\n".join(md if count else [*md, "- none"])
