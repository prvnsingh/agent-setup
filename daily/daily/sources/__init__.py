"""Each source exposes sync(hub) -> (item_count, markdown), or raises NotConfigured when it has no settings."""


class NotConfigured(Exception):
    pass


def require(hub, *keys: str) -> list[str]:
    missing = [k for k in keys if k not in hub.env]
    if missing:
        raise NotConfigured(f"missing {', '.join(missing)} in {hub.root / '.env'}")
    return [hub.env[k] for k in keys]
