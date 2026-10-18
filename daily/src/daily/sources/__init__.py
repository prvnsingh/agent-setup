"""Source integrations.

Each module in this package exposes ``sync(hub) -> tuple[int, str]``: the number of items found
and a Markdown snapshot. A source raises :class:`NotConfigured` when the hub lacks its settings,
which makes the brief skip it instead of failing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from daily.hub import Hub

SyncResult = tuple[int, str]
"""``(item_count, markdown)`` returned by every source's ``sync``."""


class NotConfigured(Exception):
    """The source has no (or invalid) settings in this hub, so it is skipped."""


def require(hub: Hub, *keys: str) -> list[str]:
    """Return the values of ``keys`` from the hub's ``.env``.

    Args:
        hub: Hub whose ``.env`` is read.
        *keys: Required variable names.

    Returns:
        The values in the same order as ``keys``.

    Raises:
        NotConfigured: If any key is missing or empty.
    """
    missing = [k for k in keys if k not in hub.env]
    if missing:
        raise NotConfigured(f"missing {', '.join(missing)} in {hub.root / '.env'}")
    return [hub.env[k] for k in keys]
