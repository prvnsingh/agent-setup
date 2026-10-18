"""Shared fixtures: an isolated hub folder per test."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from daily.hub import Hub


@pytest.fixture
def make_hub(tmp_path: Path) -> Callable[..., Hub]:
    """Return a factory that writes config/.env/files into a temp hub and loads it."""

    def factory(config: str = "", env: str = "", files: dict[str, str] | None = None, name: str = "test") -> Hub:
        root = tmp_path / name
        root.mkdir(exist_ok=True)
        (root / "config.toml").write_text(config)
        (root / ".env").write_text(env)
        for rel, text in (files or {}).items():
            path = root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        return Hub.load(name, root)

    return factory
