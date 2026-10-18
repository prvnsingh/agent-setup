"""RSS/Atom feeds for the radar, pre-filtered by recency and keywords to keep the prompt small.

Config (``[radar]`` in the hub's ``config.toml``)::

    days = 3                      # look-back window
    keywords = ["llm", "agent"]   # used by feeds with filter = true

    [[radar.feeds]]
    name = "llama.cpp releases"
    url = "https://github.com/ggml-org/llama.cpp/releases.atom"
    filter = false                # keep every recent entry
"""

from __future__ import annotations

import calendar
import datetime as dt
import re
from typing import TYPE_CHECKING, Any

import feedparser

from daily.sources import NotConfigured, SyncResult

if TYPE_CHECKING:
    from daily.hub import Hub

MAX_ITEMS_PER_FEED = 15
SUMMARY_CHARS = 400


def published(entry: Any) -> dt.datetime | None:
    """Return the entry's publish (or update) time in UTC, if the feed provides one."""
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    return dt.datetime.fromtimestamp(calendar.timegm(t), dt.UTC) if t else None


def clean_summary(html: str) -> str:
    """Strip tags and collapse whitespace, truncated to :data:`SUMMARY_CHARS`."""
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text).strip()[:SUMMARY_CHARS]


def sync(hub: Hub) -> SyncResult:
    """Return recent entries from each configured feed.

    Entries older than ``days`` are dropped. Feeds with ``filter = true`` keep only entries whose
    title or summary contains one of the ``keywords``.

    Raises:
        NotConfigured: If no ``[[radar.feeds]]`` are configured.
    """
    cfg = hub.section("radar")
    feeds = cfg.get("feeds", [])
    if not feeds:
        raise NotConfigured("add [[radar.feeds]] entries to config.toml")
    keywords = [k.lower() for k in cfg.get("keywords", [])]
    since = dt.datetime.now(dt.UTC) - dt.timedelta(days=cfg.get("days", 3))

    md: list[str] = []
    count = 0
    for feed in feeds:
        kept = []
        for e in feedparser.parse(feed["url"]).entries:
            when = published(e)
            if when and when < since:
                continue
            title = e.get("title", "(no title)")
            summary = clean_summary(e.get("summary", ""))
            if feed.get("filter") and not any(k in f"{title} {summary}".lower() for k in keywords):
                continue
            date = f" ({when:%Y-%m-%d})" if when else ""
            kept.append(f"- {title}{date} {e.get('link', '')}\n  {summary}")
            if len(kept) >= MAX_ITEMS_PER_FEED:
                break
        if kept:
            md += [f"## {feed['name']}", *kept, ""]
            count += len(kept)
    return count, "\n".join(md) if md else "- nothing new"
