"""GitHub pull requests through the ``gh`` CLI: yours, review requests, and recent merges.

Config (``[github]`` in the hub's ``config.toml``)::

    user = "your-github-username"   # gh account to use (gh auth login supports several)
    owners = ["your-org"]           # optional: limit PR searches to these owners
    repos = ["your-org/your-repo"]  # optional: report recently merged PRs here
    merged_days = 2
"""

from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
from typing import TYPE_CHECKING, Any

from daily.sources import NotConfigured, SyncResult

if TYPE_CHECKING:
    from daily.hub import Hub

FIELDS = "number,title,url,repository,updatedAt,isDraft"


def gh_json(token: str, *args: str) -> list[dict[str, Any]]:
    """Run ``gh <args>`` with ``GH_TOKEN`` set and parse its JSON output."""
    out = subprocess.run(
        ["gh", *args], capture_output=True, text=True, check=True, env={**os.environ, "GH_TOKEN": token}
    ).stdout
    result: list[dict[str, Any]] = json.loads(out or "[]")
    return result


def pr_lines(prs: list[dict[str, Any]]) -> list[str]:
    """Format PRs as Markdown bullets: ``owner/repo#123 [draft] title (updated YYYY-MM-DD) url``."""
    return [
        f"- {p['repository']['nameWithOwner']}#{p['number']} {'[draft] ' if p.get('isDraft') else ''}"
        f"{p['title']} (updated {p['updatedAt'][:10]}) {p['url']}"
        for p in prs
    ]


def sync(hub: Hub) -> SyncResult:
    """Return open PRs you authored, PRs awaiting your review, and PRs merged recently in ``repos``.

    Raises:
        NotConfigured: If ``[github] user`` is missing or gh isn't logged in as that user.
    """
    cfg = hub.section("github")
    if not cfg.get("user"):
        raise NotConfigured("set [github] user in config.toml")
    token = subprocess.run(
        ["gh", "auth", "token", "--user", cfg["user"]], capture_output=True, text=True, check=False
    ).stdout.strip()
    if not token:
        raise NotConfigured(f"gh is not logged in as {cfg['user']} (gh auth login)")

    scope = [f"--owner={o}" for o in cfg.get("owners", [])]
    mine = gh_json(token, "search", "prs", "--author=@me", "--state=open", *scope, "--json", FIELDS)
    review = gh_json(token, "search", "prs", "--review-requested=@me", "--state=open", *scope, "--json", FIELDS)

    since = (dt.date.today() - dt.timedelta(days=cfg.get("merged_days", 2))).isoformat()
    merged: list[dict[str, Any]] = []
    for repo in cfg.get("repos", []):
        merged += gh_json(token, "search", "prs", f"--repo={repo}", f"--merged-at=>={since}", "--json", FIELDS)

    md = [
        "## My open PRs",
        *(pr_lines(mine) or ["- none"]),
        "",
        "## Waiting on my review",
        *(pr_lines(review) or ["- none"]),
        "",
        f"## Merged in my repos since {since}",
        *(pr_lines(merged) or ["- none"]),
    ]
    return len(mine) + len(review) + len(merged), "\n".join(md)
