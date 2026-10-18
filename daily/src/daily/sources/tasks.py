"""Your own Markdown task files (``tasks/*.md`` in the hub), passed through as written."""

from __future__ import annotations

from typing import TYPE_CHECKING

from daily.sources import NotConfigured, SyncResult

if TYPE_CHECKING:
    from daily.hub import Hub

MAX_CHARS = 12_000  # per file


def sync(hub: Hub) -> SyncResult:
    """Return every task file, counting unchecked ``- [ ]`` items.

    Raises:
        NotConfigured: If the hub has no ``tasks/*.md`` files.
    """
    files = sorted((hub.root / "tasks").glob("*.md"))
    if not files:
        raise NotConfigured(f"no task files in {hub.root / 'tasks'}")
    md: list[str] = []
    open_items = 0
    for f in files:
        text = f.read_text()[:MAX_CHARS]
        open_items += text.count("- [ ]")
        md += [f"## {f.name}", text.strip(), ""]
    return open_items, "\n".join(md)
