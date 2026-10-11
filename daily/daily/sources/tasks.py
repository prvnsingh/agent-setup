"""My own markdown task files (tasks/*.md in the hub), passed through as-is."""

from . import NotConfigured

MAX_CHARS = 12_000


def sync(hub):
    files = sorted((hub.root / "tasks").glob("*.md"))
    if not files:
        raise NotConfigured(f"no task files in {hub.root / 'tasks'}")
    md, open_items = [], 0
    for f in files:
        text = f.read_text()[:MAX_CHARS]
        open_items += text.count("- [ ]")
        md += [f"## {f.name}", text.strip(), ""]
    return open_items, "\n".join(md)
