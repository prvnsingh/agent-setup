"""Today's calendar and unread or flagged mail from Microsoft Graph.

Login is interactive once (``daily login outlook``, device-code flow). Morning runs only use the
cached token in ``<hub>/.cache/msal.json`` (mode 600).

Secrets (hub ``.env``): ``GRAPH_CLIENT_ID``, ``GRAPH_TENANT_ID`` from an app registration with
delegated ``Calendars.Read`` + ``Mail.Read`` and public client flows enabled.
Config (``[outlook]``): ``mail_days``, ``timezone`` (a Windows time zone name, default ``UTC``).
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import TYPE_CHECKING, Any

import httpx
import msal

from daily.sources import NotConfigured, SyncResult, require

if TYPE_CHECKING:
    from daily.hub import Hub

SCOPES = ["Calendars.Read", "Mail.Read"]
GRAPH = "https://graph.microsoft.com/v1.0"


def _app(hub: Hub) -> tuple[Any, Any, Path]:
    """Build the MSAL public client with its file-backed token cache."""
    client_id, tenant = require(hub, "GRAPH_CLIENT_ID", "GRAPH_TENANT_ID")
    cache_file = hub.root / ".cache" / "msal.json"
    cache = msal.SerializableTokenCache()
    if cache_file.exists():
        cache.deserialize(cache_file.read_text())
    app = msal.PublicClientApplication(
        client_id, authority=f"https://login.microsoftonline.com/{tenant}", token_cache=cache
    )
    return app, cache, cache_file


def _save(cache: Any, cache_file: Path) -> None:
    """Persist the token cache (mode 600) if MSAL changed it."""
    if cache.has_state_changed:
        cache_file.parent.mkdir(exist_ok=True)
        cache_file.write_text(cache.serialize())
        cache_file.chmod(0o600)


def login(hub: Hub) -> None:
    """Run the device-code login and cache the token.

    Raises:
        RuntimeError: If the device flow can't start or the login fails.
    """
    app, cache, cache_file = _app(hub)
    flow = app.initiate_device_flow(scopes=SCOPES)
    if "user_code" not in flow:
        raise RuntimeError(f"device flow failed: {flow.get('error_description', flow)}")
    print(flow["message"])
    result = app.acquire_token_by_device_flow(flow)
    if "access_token" not in result:
        raise RuntimeError(result.get("error_description", result))
    _save(cache, cache_file)
    print("Outlook login cached.")


def sync(hub: Hub) -> SyncResult:
    """Return today's meetings and recent unread or flagged mail.

    Raises:
        NotConfigured: If the app isn't configured or there is no cached login.
    """
    app, cache, cache_file = _app(hub)
    accounts = app.get_accounts()
    result = app.acquire_token_silent(SCOPES, account=accounts[0]) if accounts else None
    if not result or "access_token" not in result:
        raise NotConfigured("no cached Outlook login - run: daily login outlook")
    _save(cache, cache_file)
    cfg = hub.section("outlook")
    headers = {
        "Authorization": f"Bearer {result['access_token']}",
        "Prefer": f'outlook.timezone="{cfg.get("timezone", "UTC")}"',
    }

    today = dt.date.today()
    events = (
        httpx.get(
            f"{GRAPH}/me/calendarView",
            headers=headers,
            timeout=30,
            params={
                "startDateTime": f"{today}T00:00:00",
                "endDateTime": f"{today}T23:59:59",
                "$select": "subject,start,end,location,isOnlineMeeting,organizer",
                "$orderby": "start/dateTime",
                "$top": 50,
            },
        )
        .raise_for_status()
        .json()
        .get("value", [])
    )

    since = (dt.datetime.now(dt.UTC) - dt.timedelta(days=cfg.get("mail_days", 2))).strftime("%Y-%m-%dT%H:%M:%SZ")
    mail = (
        httpx.get(
            f"{GRAPH}/me/mailFolders/inbox/messages",
            headers=headers,
            timeout=30,
            params={
                "$filter": f"receivedDateTime ge {since} and (isRead eq false or flag/flagStatus eq 'flagged')",
                "$select": "subject,from,receivedDateTime,importance,flag,bodyPreview",
                "$top": 30,
            },
        )
        .raise_for_status()
        .json()
        .get("value", [])
    )

    md = ["## Today's meetings"]
    md += [
        f"- {e['start']['dateTime'][11:16]}-{e['end']['dateTime'][11:16]} {e['subject']}"
        f" ({(e.get('organizer') or {}).get('emailAddress', {}).get('name', '')})"
        for e in events
    ] or ["- none"]
    md += ["", "## Unread or flagged mail"]
    md += [
        f"- {m['receivedDateTime'][:16]} from {m['from']['emailAddress']['name']}: {m['subject']}"
        f"{' [flagged]' if m['flag']['flagStatus'] == 'flagged' else ''}"
        f"{' [high]' if m['importance'] == 'high' else ''} - {m['bodyPreview'][:160]!r}"
        for m in mail
    ] or ["- none"]
    return len(events) + len(mail), "\n".join(md)
