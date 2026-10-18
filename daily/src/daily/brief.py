"""Brief jobs: sync sources into raw snapshots, then have the local LLM write a brief from them."""

from __future__ import annotations

import datetime as dt
import importlib
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

from openai import OpenAI

from daily.hub import Hub
from daily.llm import complete
from daily.sources import NotConfigured

# ~20K tokens: leaves room in a 64K server context and keeps prompt processing around 20 s.
MAX_CONTEXT_CHARS = 80_000
PROFILE_FILE = "profile.md"


@dataclass(frozen=True)
class Job:
    """One kind of brief.

    Attributes:
        name: Prompt file name (``prompts/<name>.md``), also used in log lines.
        hub: Hub the job reads from and writes to.
        output: Output folder inside the hub.
        sources: Default source modules to sync. A hub can override this with ``[sources] enabled``.
    """

    name: str
    hub: str
    output: str
    sources: tuple[str, ...]


JOBS: dict[str, Job] = {
    "work": Job("work-brief", "work", "briefs", ("github", "jira", "notion", "outlook", "tasks")),
    "personal": Job("personal-brief", "personal", "briefs", ("tasks", "notion")),
    "radar": Job("radar", "personal", "radar", ("feeds",)),
}


@dataclass
class SyncReport:
    """Outcome of syncing a hub's sources.

    Attributes:
        ok: Source name → number of items synced.
        skipped: Source name → why it isn't configured.
        failed: Source name → error summary.
    """

    ok: dict[str, int] = field(default_factory=dict)
    skipped: dict[str, str] = field(default_factory=dict)
    failed: dict[str, str] = field(default_factory=dict)

    def lines(self) -> list[str]:
        """Return one Markdown bullet per source: synced first, then skipped, then failed."""
        return (
            [f"- {s}: {n} items" for s, n in self.ok.items()]
            + [f"- {s}: skipped ({why})" for s, why in self.skipped.items()]
            + [f"- {s}: FAILED ({why})" for s, why in self.failed.items()]
        )

    def problems(self) -> list[str]:
        """Return the bullets for skipped and failed sources only."""
        return self.lines()[len(self.ok) :]


def sync(hub: Hub, sources: tuple[str, ...]) -> SyncReport:
    """Sync each source into today's raw snapshot.

    A source that isn't configured is skipped. A source that raises is recorded as failed, so one
    broken integration never costs the whole brief.

    Args:
        hub: Hub to sync into.
        sources: Default source names, overridden by ``[sources] enabled`` in the hub config.

    Returns:
        What was synced, skipped and failed.
    """
    report = SyncReport()
    for name in hub.section("sources").get("enabled", sources):
        try:
            count, markdown = importlib.import_module(f"daily.sources.{name}").sync(hub)
        except NotConfigured as e:
            report.skipped[name] = str(e)
            continue
        except Exception as e:
            report.failed[name] = f"{type(e).__name__}: {e}"[:300]
            continue
        path = hub.raw_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# {name} snapshot {hub.today}\n\n{markdown}\n")
        report.ok[name] = count
    return report


def build_prompt(hub: Hub, report: SyncReport, today: dt.date | None = None) -> str:
    """Assemble the user message: date, profile and synced data.

    Each source gets an equal share of :data:`MAX_CONTEXT_CHARS` and is truncated beyond it.
    Synced data is wrapped in ``<data>`` tags, which the system prompts treat as untrusted.

    Args:
        hub: Hub whose snapshots and ``profile.md`` are used.
        report: Result of :func:`sync`.
        today: Date shown to the model (defaults to today).

    Returns:
        The prompt text.
    """
    today = today or dt.date.today()
    parts = [f"Today is {today:%A %d %B %Y}."]
    profile = hub.root / PROFILE_FILE
    if profile.exists():
        parts.append(f"<profile>\n{profile.read_text().strip()}\n</profile>")
    budget = MAX_CONTEXT_CHARS // max(len(report.ok), 1)
    for name in report.ok:
        text = hub.raw_path(name).read_text()
        if len(text) > budget:
            text = text[:budget] + "\n[truncated]"
        parts.append(f'<data source="{name}">\n{text.strip()}\n</data>')
    if problems := report.problems():
        parts.append("Unavailable sources (mention briefly at the end):\n" + "\n".join(problems))
    return "\n\n".join(parts)


def system_prompt(job: Job) -> str:
    """Return the bundled system prompt for ``job``."""
    return (resources.files("daily") / "prompts" / f"{job.name}.md").read_text()


def write(client: OpenAI, hub: Hub, job: Job, report: SyncReport) -> Path:
    """Generate the brief for ``job`` and write it to today's output file.

    Args:
        client: Client from :func:`daily.llm.local_llm`.
        hub: Hub to write into.
        job: The brief to generate.
        report: Result of :func:`sync`, used for the prompt and the sources footer.

    Returns:
        Path of the written brief.
    """
    body = complete(client, system_prompt(job), build_prompt(hub, report))
    out = hub.output_path(job.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    footer = f"<sub>Generated locally {dt.datetime.now():%Y-%m-%d %H:%M}. Sources:</sub>"
    out.write_text(f"{body}\n\n---\n{footer}\n\n" + "\n".join(report.lines()) + "\n")
    return out
