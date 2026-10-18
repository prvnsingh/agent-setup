"""Hubs: plain local folders holding a hub's config, secrets, raw snapshots and generated briefs.

A hub is deliberately *not* a git repository. Snapshots and briefs can contain private data
(mail subjects, ticket titles), so they never belong in version control.

Layout::

    <hub>/
    ├── config.toml      non-secret settings per source
    ├── .env             tokens (chmod 600)
    ├── profile.md       who you are and what you care about (used by every brief)
    ├── tasks/*.md       your own Markdown task lists
    ├── raw/<source>/YYYY-MM-DD.md   synced snapshots (pruned after ``retention_days``)
    └── briefs/ | radar/             generated output
"""

from __future__ import annotations

import datetime as dt
import os
import shutil
import tomllib
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path
from typing import Any

from dotenv import dotenv_values

DEFAULT_RETENTION_DAYS = 14


def hub_root(name: str) -> Path:
    """Return the folder of the hub called ``name``.

    The location comes from ``DAILY_<NAME>_HUB`` (for example ``DAILY_WORK_HUB``) and defaults
    to ``~/daily/<name>``.

    Args:
        name: Hub name, such as ``"work"`` or ``"personal"``.

    Returns:
        The absolute hub path. It may not exist yet.
    """
    env_var = f"DAILY_{name.upper()}_HUB"
    return Path(os.environ.get(env_var, f"~/daily/{name}")).expanduser()


@dataclass
class Hub:
    """A loaded hub: its folder, parsed ``config.toml`` and non-empty ``.env`` values.

    Attributes:
        name: Hub name, such as ``"work"``.
        root: Hub folder.
        config: Parsed ``config.toml`` (empty if the file is missing).
        env: Values from ``.env``. Empty values are dropped so ``KEY=`` counts as unset.
        today: ISO date used for snapshot and output file names.
    """

    name: str
    root: Path
    config: dict[str, Any]
    env: dict[str, str]
    today: str = field(default_factory=lambda: dt.date.today().isoformat())

    @classmethod
    def load(cls, name: str, root: Path | None = None) -> Hub:
        """Load a hub from disk.

        Args:
            name: Hub name.
            root: Folder override. Defaults to :func:`hub_root`.

        Returns:
            The loaded hub. Missing ``config.toml`` or ``.env`` files yield empty mappings.
        """
        root = root or hub_root(name)
        cfg_path = root / "config.toml"
        config = tomllib.loads(cfg_path.read_text()) if cfg_path.exists() else {}
        env = {k: v for k, v in dotenv_values(root / ".env").items() if v}
        return cls(name, root, config, env)

    def section(self, key: str) -> dict[str, Any]:
        """Return the ``[key]`` table from ``config.toml``, or an empty dict."""
        section: dict[str, Any] = self.config.get(key, {})
        return section

    def raw_path(self, source: str) -> Path:
        """Return today's snapshot path for ``source``."""
        return self.root / "raw" / source / f"{self.today}.md"

    def output_path(self, kind: str) -> Path:
        """Return today's output path in the ``kind`` folder (``briefs`` or ``radar``)."""
        return self.root / kind / f"{self.today}.md"

    def prune(self, days: int | None = None) -> int:
        """Delete raw snapshots older than the retention window.

        Args:
            days: Retention in days. Defaults to ``retention_days`` from the config, or 14.

        Returns:
            Number of files removed. Files whose name is not an ISO date are left alone.
        """
        days = days or self.config.get("retention_days", DEFAULT_RETENTION_DAYS)
        cutoff = dt.date.today() - dt.timedelta(days=days)
        removed = 0
        for f in (self.root / "raw").glob("*/*.md"):
            try:
                stale = dt.date.fromisoformat(f.stem) < cutoff
            except ValueError:
                continue
            if stale:
                f.unlink()
                removed += 1
        return removed


def init_hub(template: str, root: Path) -> list[Path]:
    """Create a hub folder from a bundled template without overwriting anything.

    Copies the template files that don't exist yet, creates ``.env`` from ``.env.example``
    (mode 600) and creates the ``raw/`` and ``.cache/`` folders (``.cache`` is mode 700).

    Args:
        template: Template name bundled with the package (``"work"`` or ``"personal"``).
        root: Destination hub folder.

    Returns:
        The files that were created.

    Raises:
        ValueError: If no template with that name is bundled.
    """
    source = resources.files("daily") / "templates" / template
    if not source.is_dir():
        raise ValueError(f"unknown hub template: {template!r}")
    created: list[Path] = []
    with resources.as_file(source) as src:
        for path in sorted(src.rglob("*")):
            if path.is_dir():
                continue
            dest = root / path.relative_to(src)
            if not dest.exists():
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, dest)
                created.append(dest)
    env = root / ".env"
    if not env.exists() and (root / ".env.example").exists():
        shutil.copyfile(root / ".env.example", env)
        created.append(env)
    if env.exists():
        env.chmod(0o600)
    (root / "raw").mkdir(exist_ok=True)
    (root / ".cache").mkdir(mode=0o700, exist_ok=True)
    return created
