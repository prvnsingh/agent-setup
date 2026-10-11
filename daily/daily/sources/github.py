"""Open PRs I authored, PRs waiting on my review, and recently merged team PRs - via the gh CLI."""

import datetime as dt
import json
import os
import subprocess

from . import NotConfigured

FIELDS = "number,title,url,repository,updatedAt,isDraft"


def _gh(token: str, *args: str) -> list[dict]:
    out = subprocess.run(["gh", *args], capture_output=True, text=True, check=True,
                         env={**os.environ, "GH_TOKEN": token}).stdout
    return json.loads(out or "[]")


def _lines(prs: list[dict]) -> list[str]:
    return [f"- {p['repository']['nameWithOwner']}#{p['number']} {'[draft] ' if p.get('isDraft') else ''}"
            f"{p['title']} (updated {p['updatedAt'][:10]}) {p['url']}" for p in prs]


def sync(hub):
    cfg = hub.section("github")
    if not cfg.get("user"):
        raise NotConfigured("set [github] user in config.toml")
    token = subprocess.run(["gh", "auth", "token", "--user", cfg["user"]],
                           capture_output=True, text=True).stdout.strip()
    if not token:
        raise NotConfigured(f"gh is not logged in as {cfg['user']} (gh auth login)")

    scope = [f"--owner={o}" for o in cfg.get("owners", [])]
    mine = _gh(token, "search", "prs", "--author=@me", "--state=open", *scope, "--json", FIELDS)
    review = _gh(token, "search", "prs", "--review-requested=@me", "--state=open", *scope, "--json", FIELDS)

    since = (dt.date.today() - dt.timedelta(days=cfg.get("merged_days", 2))).isoformat()
    merged = []
    for repo in cfg.get("repos", []):
        merged += _gh(token, "search", "prs", f"--repo={repo}", f"--merged-at=>={since}", "--json", FIELDS)

    md = ["## My open PRs", *(_lines(mine) or ["- none"]),
          "", "## Waiting on my review", *(_lines(review) or ["- none"]),
          "", f"## Merged in my repos since {since}", *(_lines(merged) or ["- none"])]
    return len(mine) + len(review) + len(merged), "\n".join(md)
