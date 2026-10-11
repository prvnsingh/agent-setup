"""RSS/Atom feeds for the radar digest, pre-filtered by recency and interest keywords to keep the prompt small."""

import calendar
import datetime as dt
import re

import feedparser

from . import NotConfigured

MAX_ITEMS_PER_FEED = 15


def _published(entry) -> dt.datetime | None:
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    return dt.datetime.fromtimestamp(calendar.timegm(t), dt.UTC) if t else None


def sync(hub):
    cfg = hub.section("radar")
    feeds = cfg.get("feeds", [])
    if not feeds:
        raise NotConfigured("add [[radar.feeds]] entries to config.toml")
    keywords = [k.lower() for k in cfg.get("keywords", [])]
    since = dt.datetime.now(dt.UTC) - dt.timedelta(days=cfg.get("days", 3))

    md, count = [], 0
    for feed in feeds:
        parsed = feedparser.parse(feed["url"])
        kept = []
        for e in parsed.entries:
            when = _published(e)
            if when and when < since:
                continue
            summary = re.sub(r"<[^>]+>", " ", e.get("summary", ""))
            summary = re.sub(r"\s+", " ", summary).strip()[:400]
            if feed.get("filter") and not any(k in f"{e.get('title', '')} {summary}".lower() for k in keywords):
                continue
            kept.append(f"- {e.get('title', '(no title)')} ({when:%Y-%m-%d}) {e.get('link', '')}\n  {summary}"
                        if when else f"- {e.get('title', '(no title)')} {e.get('link', '')}\n  {summary}")
            if len(kept) >= MAX_ITEMS_PER_FEED:
                break
        if kept:
            md += [f"## {feed['name']}", *kept, ""]
            count += len(kept)
    return count, "\n".join(md) if md else "- nothing new"
