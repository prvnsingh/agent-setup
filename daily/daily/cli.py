"""daily morning [--only work,personal,radar] [--dry-run] [--force]  |  daily login outlook"""

import argparse
import sys

from .brief import JOBS, sync, write
from .hub import Hub
from .llm import local_llm


def morning(args) -> int:
    jobs = args.only.split(",") if args.only else list(JOBS)
    pending = []
    for key in jobs:
        job = JOBS[key]
        hub = Hub.load(job.hub)
        if not hub.root.exists():
            print(f"[{key}] hub folder {hub.root} missing - skipped")
            continue
        out = hub.output_path(job.output)
        if out.exists() and not (args.force or args.dry_run):
            print(f"[{key}] already done today: {out}")
            continue
        report = sync(hub, job.sources)
        print(f"[{key}] synced:", *report.lines(), sep="\n  ")
        if report.ok:
            pending.append((hub, job, report))
        hub.prune()

    if args.dry_run or not pending:
        return 0
    with local_llm() as client:
        for hub, job, report in pending:
            print(f"[{job.name}] writing... ", end="", flush=True)
            print(write(client, hub, job, report))
    return 0


def main() -> int:
    p = argparse.ArgumentParser(prog="daily")
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("morning", help="sync sources and write today's briefs")
    m.add_argument("--only", help=f"comma-separated subset of: {','.join(JOBS)}")
    m.add_argument("--dry-run", action="store_true", help="sync and report, don't call the LLM")
    m.add_argument("--force", action="store_true", help="rewrite briefs that already exist today")
    lg = sub.add_parser("login", help="one-time interactive login for a source")
    lg.add_argument("source", choices=["outlook"])
    lg.add_argument("--hub", default="work")
    args = p.parse_args()

    if args.cmd == "login":
        from .sources import outlook
        outlook.login(Hub.load(args.hub))
        return 0
    return morning(args)


if __name__ == "__main__":
    sys.exit(main())
