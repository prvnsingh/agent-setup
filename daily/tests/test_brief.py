from __future__ import annotations

import datetime as dt
from types import SimpleNamespace
from typing import Any

import pytest

from daily import brief
from daily.brief import JOBS, SyncReport, build_prompt, sync, system_prompt


def test_sync_records_ok_skipped_and_failed(make_hub, monkeypatch: pytest.MonkeyPatch) -> None:
    hub = make_hub(files={"tasks/todo.md": "- [ ] one\n- [ ] two\n- [x] done\n"})

    def boom(_hub: Any) -> None:
        raise RuntimeError("api down")

    real_import = brief.importlib.import_module
    monkeypatch.setattr(
        brief.importlib,
        "import_module",
        lambda name: SimpleNamespace(sync=boom) if name.endswith("broken") else real_import(name),
    )

    report = sync(hub, ("tasks", "jira", "broken"))
    assert report.ok == {"tasks": 2}
    assert "JIRA_URL" in report.skipped["jira"]
    assert report.failed == {"broken": "RuntimeError: api down"}
    assert hub.raw_path("tasks").read_text().startswith(f"# tasks snapshot {hub.today}")


def test_sync_respects_enabled_override(make_hub) -> None:
    hub = make_hub(config='[sources]\nenabled = ["tasks"]\n', files={"tasks/a.md": "- [ ] x\n"})
    assert list(sync(hub, ("jira", "notion")).ok) == ["tasks"]


def test_build_prompt_includes_profile_data_and_problems(make_hub) -> None:
    hub = make_hub(files={"profile.md": "I like maps.\n"})
    hub.raw_path("tasks").parent.mkdir(parents=True)
    hub.raw_path("tasks").write_text("- [ ] x")
    report = SyncReport(ok={"tasks": 1}, skipped={"jira": "not configured"})

    prompt = build_prompt(hub, report, today=dt.date(2026, 1, 5))
    assert prompt.startswith("Today is Monday 05 January 2026.")
    assert "<profile>\nI like maps.\n</profile>" in prompt
    assert '<data source="tasks">\n- [ ] x\n</data>' in prompt
    assert "- jira: skipped (not configured)" in prompt


def test_build_prompt_truncates_each_source_to_its_budget(make_hub, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(brief, "MAX_CONTEXT_CHARS", 100)
    hub = make_hub()
    for name in ("a", "b"):
        hub.raw_path(name).parent.mkdir(parents=True)
        hub.raw_path(name).write_text("x" * 500)
    prompt = build_prompt(hub, SyncReport(ok={"a": 1, "b": 1}))
    assert prompt.count("[truncated]") == 2
    assert "x" * 51 not in prompt


def test_every_job_has_a_bundled_prompt_mentioning_untrusted_data() -> None:
    for job in JOBS.values():
        assert "untrusted" in system_prompt(job)


def test_report_lines_order() -> None:
    report = SyncReport(ok={"a": 3}, skipped={"b": "why"}, failed={"c": "err"})
    assert report.lines() == ["- a: 3 items", "- b: skipped (why)", "- c: FAILED (err)"]
    assert report.problems() == report.lines()[1:]
