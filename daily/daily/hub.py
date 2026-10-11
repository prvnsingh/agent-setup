"""A hub is a plain local folder (never a git repo) holding config, secrets, raw snapshots and briefs."""

import datetime as dt
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

HUBS = {
    "work": Path(os.environ.get("DAILY_WORK_HUB", "~/code/work/daily")).expanduser(),
    "personal": Path(os.environ.get("DAILY_PERSONAL_HUB", "~/code/personal/daily")).expanduser(),
}


@dataclass
class Hub:
    name: str
    root: Path
    config: dict
    env: dict
    today: str = field(default_factory=lambda: dt.date.today().isoformat())

    @classmethod
    def load(cls, name: str) -> "Hub":
        root = HUBS[name]
        cfg_path = root / "config.toml"
        config = tomllib.loads(cfg_path.read_text()) if cfg_path.exists() else {}
        env = {k: v for k, v in dotenv_values(root / ".env").items() if v}
        return cls(name, root, config, env)

    def section(self, key: str) -> dict:
        return self.config.get(key, {})

    def raw_path(self, source: str) -> Path:
        return self.root / "raw" / source / f"{self.today}.md"

    def output_path(self, kind: str) -> Path:
        return self.root / kind / f"{self.today}.md"

    def prune(self, days: int | None = None) -> int:
        days = days or self.config.get("retention_days", 14)
        cutoff = dt.date.today() - dt.timedelta(days=days)
        removed = 0
        for f in (self.root / "raw").glob("*/*.md"):
            try:
                if dt.date.fromisoformat(f.stem) < cutoff:
                    f.unlink()
                    removed += 1
            except ValueError:
                continue
        return removed
