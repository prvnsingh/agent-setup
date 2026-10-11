"""Jira Cloud issues from a JQL query (REST v3, API token)."""

import httpx

from . import NotConfigured, require

DEFAULT_JQL = "assignee = currentUser() AND statusCategory != Done ORDER BY priority DESC, updated DESC"


def sync(hub):
    url, email, token = require(hub, "JIRA_URL", "JIRA_EMAIL", "JIRA_TOKEN")
    cfg = hub.section("jira")
    resp = httpx.get(
        f"{url.rstrip('/')}/rest/api/3/search/jql",
        params={"jql": cfg.get("jql", DEFAULT_JQL), "maxResults": cfg.get("max_results", 40),
                "fields": "summary,status,priority,duedate,updated,issuetype"},
        auth=(email, token), timeout=30,
    )
    if resp.status_code == 401:
        raise NotConfigured("Jira rejected the credentials (check JIRA_EMAIL / JIRA_TOKEN)")
    resp.raise_for_status()
    issues = resp.json().get("issues", [])
    md = ["## My open Jira issues"]
    for i in issues:
        f = i["fields"]
        md.append(f"- {i['key']} [{f['status']['name']}] {f['summary']} "
                  f"(priority {(f.get('priority') or {}).get('name', '-')}, due {f.get('duedate') or '-'}, "
                  f"updated {f['updated'][:10]}) {url.rstrip('/')}/browse/{i['key']}")
    return len(issues), "\n".join(md if issues else md + ["- none"])
