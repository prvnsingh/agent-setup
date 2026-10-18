from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import httpx
import pytest

from daily.sources import NotConfigured, feeds, github, jira, notion, require, tasks


def test_require_returns_values_or_raises(make_hub) -> None:
    hub = make_hub(env="A=1\nB=2\n")
    assert require(hub, "B", "A") == ["2", "1"]
    with pytest.raises(NotConfigured, match="missing C"):
        require(hub, "A", "C")


def test_tasks_counts_unchecked_items(make_hub) -> None:
    hub = make_hub(files={"tasks/a.md": "- [ ] one\n- [x] done\n", "tasks/b.md": "- [ ] two\n"})
    count, md = tasks.sync(hub)
    assert count == 2
    assert "## a.md" in md and "## b.md" in md


def test_tasks_without_files_is_not_configured(make_hub) -> None:
    with pytest.raises(NotConfigured):
        tasks.sync(make_hub())


def _atom(entries: list[tuple[str, dt.datetime, str]]) -> str:
    items = "".join(
        f"<entry><title>{t}</title><link href='https://x/{i}'/><updated>{d:%Y-%m-%dT%H:%M:%SZ}</updated>"
        f"<summary>{s}</summary></entry>"
        for i, (t, d, s) in enumerate(entries)
    )
    return f"<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'><title>f</title>{items}</feed>"


def test_feeds_filters_by_age_and_keywords(make_hub, tmp_path: Path) -> None:
    now = dt.datetime.now(dt.UTC)
    feed = tmp_path / "feed.xml"
    feed.write_text(
        _atom(
            [
                ("New LLM release", now, "<p>fast   inference</p>"),
                ("Cooking tips", now, "pasta"),
                ("Old LLM news", now - dt.timedelta(days=30), "stale"),
            ]
        )
    )
    hub = make_hub(
        config=f'[radar]\ndays = 3\nkeywords = ["llm"]\n[[radar.feeds]]\nname = "F"\nurl = "{feed}"\nfilter = true\n'
    )
    count, md = feeds.sync(hub)
    assert count == 1
    assert "New LLM release" in md and "fast inference" in md
    assert "Cooking" not in md and "Old LLM" not in md


def test_feeds_without_config_is_not_configured(make_hub) -> None:
    with pytest.raises(NotConfigured):
        feeds.sync(make_hub())


def test_clean_summary_strips_html_and_truncates() -> None:
    assert feeds.clean_summary("<b>a</b>\n\n b") == "a b"
    assert len(feeds.clean_summary("x" * 1000)) == feeds.SUMMARY_CHARS


def test_github_pr_lines_format() -> None:
    pr = {
        "repository": {"nameWithOwner": "o/r"},
        "number": 7,
        "isDraft": True,
        "title": "Fix",
        "updatedAt": "2026-01-02T10:00:00Z",
        "url": "https://github.com/o/r/pull/7",
    }
    assert github.pr_lines([pr]) == ["- o/r#7 [draft] Fix (updated 2026-01-02) https://github.com/o/r/pull/7"]


def test_github_requires_user(make_hub) -> None:
    with pytest.raises(NotConfigured, match="user"):
        github.sync(make_hub())


def test_jira_formats_issues(make_hub, monkeypatch: pytest.MonkeyPatch) -> None:
    issue = {
        "key": "PROJ-1",
        "fields": {
            "status": {"name": "To Do"},
            "summary": "Do it",
            "priority": None,
            "duedate": None,
            "updated": "2026-01-02T00:00:00.000+0000",
        },
    }

    def fake_get(url: str, **_: Any) -> httpx.Response:
        return httpx.Response(200, json={"issues": [issue]}, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx, "get", fake_get)
    hub = make_hub(env="JIRA_URL=https://acme.atlassian.net/\nJIRA_EMAIL=a@b.c\nJIRA_TOKEN=t\n")
    count, md = jira.sync(hub)
    assert count == 1
    expected = "- PROJ-1 [To Do] Do it (priority -, due -, updated 2026-01-02) https://acme.atlassian.net/browse/PROJ-1"
    assert expected in md


def test_jira_401_is_not_configured(make_hub, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(httpx, "get", lambda url, **_: httpx.Response(401, request=httpx.Request("GET", url)))
    hub = make_hub(env="JIRA_URL=https://x\nJIRA_EMAIL=a\nJIRA_TOKEN=t\n")
    with pytest.raises(NotConfigured, match="rejected"):
        jira.sync(hub)


def test_notion_title_and_props() -> None:
    page = {
        "properties": {
            "Name": {"type": "title", "title": [{"plain_text": "Plan"}]},
            "Status": {"type": "status", "status": {"name": "Doing"}},
            "Due": {"type": "date", "date": {"start": "2026-01-03"}},
            "Empty": {"type": "select", "select": None},
        }
    }
    assert notion.page_title(page) == "Plan"
    assert notion.page_props(page) == "Status: Doing; Due: 2026-01-03"
    assert notion.page_title({"properties": {}}) == "(untitled)"
