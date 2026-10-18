from __future__ import annotations

import datetime as dt
import stat
from pathlib import Path

import pytest

from daily.hub import Hub, hub_root, init_hub


def test_hub_root_defaults_and_env_override(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("DAILY_WORK_HUB", raising=False)
    assert hub_root("work") == Path("~/daily/work").expanduser()
    monkeypatch.setenv("DAILY_WORK_HUB", str(tmp_path))
    assert hub_root("work") == tmp_path


def test_load_drops_empty_env_values(make_hub) -> None:
    hub = make_hub(config="[jira]\nmax_results = 5\n", env="JIRA_TOKEN=abc\nNOTION_TOKEN=\n")
    assert hub.env == {"JIRA_TOKEN": "abc"}
    assert hub.section("jira") == {"max_results": 5}
    assert hub.section("missing") == {}


def test_load_missing_files_gives_empty_mappings(tmp_path: Path) -> None:
    hub = Hub.load("x", tmp_path / "nothing-here")
    assert hub.config == {}
    assert hub.env == {}


def test_prune_removes_only_old_dated_snapshots(make_hub) -> None:
    old = (dt.date.today() - dt.timedelta(days=30)).isoformat()
    new = dt.date.today().isoformat()
    hub = make_hub(files={f"raw/jira/{old}.md": "x", f"raw/jira/{new}.md": "x", "raw/jira/notes.md": "x"})
    assert hub.prune(days=14) == 1
    assert sorted(p.name for p in (hub.root / "raw/jira").iterdir()) == [f"{new}.md", "notes.md"]


@pytest.mark.parametrize("template", ["work", "personal"])
def test_init_hub_creates_files_once_and_never_overwrites(tmp_path: Path, template: str) -> None:
    root = tmp_path / template
    created = init_hub(template, root)
    assert (root / "config.toml") in created
    assert (root / "profile.md").exists()
    assert stat.S_IMODE((root / ".env").stat().st_mode) == 0o600
    assert stat.S_IMODE((root / ".cache").stat().st_mode) == 0o700

    (root / "config.toml").write_text("# mine\n")
    assert init_hub(template, root) == []
    assert (root / "config.toml").read_text() == "# mine\n"


def test_init_hub_rejects_unknown_template(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="unknown hub template"):
        init_hub("nope", tmp_path)
