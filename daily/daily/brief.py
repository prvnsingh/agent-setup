"""Sync sources into raw/ snapshots, then have the local LLM turn them into a brief."""

import datetime as dt
import importlib
from dataclasses import dataclass, field
from pathlib import Path

from .hub import Hub
from .llm import complete
from .sources import NotConfigured

PROMPTS = Path(__file__).resolve().parents[1] / "prompts"
MAX_CONTEXT_CHARS = 80_000  # ~20K tokens: leaves room in the 64K server context and keeps prefill ~20s


@dataclass
class Job:
    name: str          # used for the prompt file and log lines
    hub: str           # which hub folder
    output: str        # subfolder for the result
    sources: list[str]
    profile: str | None = None  # optional file in the hub describing me, for the radar


JOBS = {
    "work": Job("work-brief", "work", "briefs", ["github", "jira", "notion", "outlook", "tasks"]),
    "personal": Job("personal-brief", "personal", "briefs", ["tasks", "notion"]),
    "radar": Job("radar", "personal", "radar", ["feeds"], profile="interests.md"),
}


@dataclass
class SyncReport:
    ok: dict[str, int] = field(default_factory=dict)
    skipped: dict[str, str] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)

    def lines(self) -> list[str]:
        return ([f"- {s}: {n} items" for s, n in self.ok.items()]
                + [f"- {s}: skipped ({why})" for s, why in self.skipped.items()]
                + [f"- {s}: FAILED ({why})" for s, why in self.failed.items()])


def sync(hub: Hub, sources: list[str]) -> SyncReport:
    report = SyncReport()
    for name in hub.config.get("sources", {}).get("enabled", sources):
        try:
            count, md = importlib.import_module(f"daily.sources.{name}").sync(hub)
        except NotConfigured as e:
            report.skipped[name] = str(e)
            continue
        except Exception as e:  # one broken source must not cost the whole brief
            report.failed[name] = f"{type(e).__name__}: {e}"[:300]
            continue
        path = hub.raw_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {name} snapshot {hub.today}\n\n{md}\n")
        report.ok[name] = count
    return report


def build_prompt(hub: Hub, job: Job, report: SyncReport) -> str:
    today = dt.date.today()
    parts = [f"Today is {today:%A %d %B %Y}."]
    if job.profile and (hub.root / job.profile).exists():
        parts.append(f"<profile>\n{(hub.root / job.profile).read_text().strip()}\n</profile>")
    budget = MAX_CONTEXT_CHARS // max(len(report.ok), 1)
    for name in report.ok:
        text = hub.raw_path(name).read_text()
        if len(text) > budget:
            text = text[:budget] + "\n[truncated]"
        parts.append(f'<data source="{name}">\n{text.strip()}\n</data>')
    if report.skipped or report.failed:
        parts.append("Unavailable sources (mention briefly at the end):\n" + "\n".join(
            report.lines()[len(report.ok):]))
    return "\n\n".join(parts)


def write(client, hub: Hub, job: Job, report: SyncReport) -> Path:
    system = (PROMPTS / f"{job.name}.md").read_text()
    body = complete(client, system, build_prompt(hub, job, report))
    out = hub.output_path(job.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"{body}\n\n---\n<sub>Generated locally {dt.datetime.now():%Y-%m-%d %H:%M}. Sources:</sub>\n\n"
                   + "\n".join(report.lines()) + "\n")
    return out
