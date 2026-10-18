"""Jira Cloud issues from a JQL query (REST API v3, API token).

Secrets (hub ``.env``): ``JIRA_URL``, ``JIRA_EMAIL``, ``JIRA_TOKEN``.
Config (``[jira]``): ``jql``, ``max_results``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

import httpx

from daily.sources import NotConfigured, SyncResult, require

if TYPE_CHECKING:
    from daily.hub import Hub

DEFAULT_JQL = "assignee = currentUser() AND statusCategory != Done ORDER BY priority DESC, updated DESC"


def issue_line(issue: dict[str, Any], base_url: str) -> str:
    """Format one issue as a Markdown bullet with status, priority, due date and link."""
    f = issue["fields"]
    priority = (f.get("priority") or {}).get("name", "-")
    return (
        f"- {issue['key']} [{f['status']['name']}] {f['summary']} "
        f"(priority {priority}, due {f.get('duedate') or '-'}, updated {f['updated'][:10]}) "
        f"{base_url}/browse/{issue['key']}"
    )


def sync(hub: Hub) -> SyncResult:
    """Return the issues matching the configured JQL (default: your open issues).

    Raises:
        NotConfigured: If credentials are missing or rejected.
    """
    url, email, token = require(hub, "JIRA_URL", "JIRA_EMAIL", "JIRA_TOKEN")
    base_url = url.rstrip("/")
    cfg = hub.section("jira")
    resp = httpx.get(
        f"{base_url}/rest/api/3/search/jql",
        params={
            "jql": cfg.get("jql", DEFAULT_JQL),
            "maxResults": cfg.get("max_results", 40),
            "fields": "summary,status,priority,duedate,updated,issuetype",
        },
        auth=(email, token),
        timeout=30,
    )
    if resp.status_code == 401:
        raise NotConfigured("Jira rejected the credentials (check JIRA_EMAIL / JIRA_TOKEN)")
    resp.raise_for_status()
    issues = resp.json().get("issues", [])
    md = ["## My open Jira issues", *([issue_line(i, base_url) for i in issues] or ["- none"])]
    return len(issues), "\n".join(md)
