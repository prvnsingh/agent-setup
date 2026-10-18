"""Command-line interface.

Usage::

    daily morning [--only work,personal,radar] [--dry-run] [--force]
    daily init [work|personal ...]
    daily login outlook [--hub work]
"""

from __future__ import annotations

import argparse
import sys

from daily import __version__
from daily.brief import JOBS, SyncReport, sync, write
from daily.hub import Hub, hub_root, init_hub
from daily.llm import local_llm

HUBS = ("work", "personal")


def cmd_morning(args: argparse.Namespace) -> int:
    """Sync every selected job's sources, then write the briefs that aren't done yet today."""
    keys = args.only.split(",") if args.only else list(JOBS)
    unknown = [k for k in keys if k not in JOBS]
    if unknown:
        print(f"unknown job(s): {', '.join(unknown)} (choose from {', '.join(JOBS)})", file=sys.stderr)
        return 2

    pending: list[tuple[Hub, str, SyncReport]] = []
    for key in keys:
        job = JOBS[key]
        hub = Hub.load(job.hub)
        if not hub.root.exists():
            print(f"[{key}] hub folder {hub.root} missing - run `daily init {job.hub}`; skipped")
            continue
        out = hub.output_path(job.output)
        if out.exists() and not (args.force or args.dry_run):
            print(f"[{key}] already done today: {out}")
            continue
        report = sync(hub, job.sources)
        print(f"[{key}] synced:", *report.lines(), sep="\n  ")
        if report.ok:
            pending.append((hub, key, report))
        hub.prune()

    if args.dry_run or not pending:
        return 0
    with local_llm() as client:
        for hub, key, report in pending:
            print(f"[{key}] writing... ", end="", flush=True)
            print(write(client, hub, JOBS[key], report))
    return 0


def cmd_init(args: argparse.Namespace) -> int:
    """Create hub folders from the bundled templates. Existing files are never overwritten."""
    hubs = args.hubs or list(HUBS)
    if unknown := [h for h in hubs if h not in HUBS]:
        print(f"unknown hub(s): {', '.join(unknown)} (choose from {', '.join(HUBS)})", file=sys.stderr)
        return 2
    for name in hubs:
        root = hub_root(name)
        created = init_hub(name, root)
        print(f"{root}: {len(created)} file(s) created" + (" (already set up)" if not created else ""))
    return 0


def cmd_login(args: argparse.Namespace) -> int:
    """Run a one-time interactive login for a source (currently Outlook)."""
    from daily.sources import outlook  # imported lazily: msal is only needed here

    outlook.login(Hub.load(args.hub))
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser."""
    p = argparse.ArgumentParser(prog="daily", description=__doc__.splitlines()[0])
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    m = sub.add_parser("morning", help="sync sources and write today's briefs")
    m.add_argument("--only", help=f"comma-separated subset of: {','.join(JOBS)}")
    m.add_argument("--dry-run", action="store_true", help="sync and report, don't call the LLM")
    m.add_argument("--force", action="store_true", help="rewrite briefs that already exist today")
    m.set_defaults(func=cmd_morning)

    i = sub.add_parser("init", help="create hub folders from templates")
    i.add_argument("hubs", nargs="*", metavar="HUB", help="work and/or personal (default: both)")
    i.set_defaults(func=cmd_init)

    lg = sub.add_parser("login", help="one-time interactive login for a source")
    lg.add_argument("source", choices=["outlook"])
    lg.add_argument("--hub", default="work")
    lg.set_defaults(func=cmd_login)
    return p


def main(argv: list[str] | None = None) -> int:
    """Entry point for the ``daily`` command.

    Args:
        argv: Arguments without the program name (defaults to ``sys.argv[1:]``).

    Returns:
        Process exit code.
    """
    args = build_parser().parse_args(argv)
    code: int = args.func(args)
    return code


if __name__ == "__main__":
    sys.exit(main())
