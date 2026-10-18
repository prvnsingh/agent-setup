from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from daily import cli, llm


def test_init_command_creates_hubs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys) -> None:
    monkeypatch.setenv("DAILY_WORK_HUB", str(tmp_path / "w"))
    monkeypatch.setenv("DAILY_PERSONAL_HUB", str(tmp_path / "p"))
    assert cli.main(["init"]) == 0
    assert (tmp_path / "w/config.toml").exists() and (tmp_path / "p/profile.md").exists()
    assert cli.main(["init", "work"]) == 0
    assert "already set up" in capsys.readouterr().out


def test_morning_rejects_unknown_job(capsys) -> None:
    assert cli.main(["morning", "--only", "nope"]) == 2
    assert "unknown job" in capsys.readouterr().err


def test_morning_dry_run_never_calls_llm(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("DAILY_PERSONAL_HUB", str(tmp_path / "p"))
    cli.main(["init", "personal"])
    monkeypatch.setattr(cli, "local_llm", lambda: pytest.fail("LLM must not be called on --dry-run"))
    assert cli.main(["morning", "--only", "personal", "--dry-run"]) == 0


def test_complete_disables_thinking_and_strips() -> None:
    calls: dict[str, Any] = {}

    def create(**kwargs: Any) -> Any:
        calls.update(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="  hi \n"))])

    client: Any = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    assert llm.complete(client, "sys", "user") == "hi"
    assert calls["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}
    assert calls["messages"][0] == {"role": "system", "content": "sys"}


def test_serve_command_prefers_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_SERVE_CMD", "my-server --flag")
    assert llm.serve_command() == ["my-server", "--flag"]


def test_serve_command_finds_repo_script(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("LLM_SERVE_CMD", raising=False)
    assert llm.serve_command()[0].endswith("bin/llm-serve")
