"""daily: morning briefs and a tech radar, written by a local LLM.

The package syncs your own sources (GitHub, Jira, Notion, Outlook, Markdown tasks, RSS feeds) into
dated snapshots inside a *hub* folder, then asks a local OpenAI-compatible server to turn them into
a short brief. Nothing leaves the machine except the API calls to the sources themselves.
"""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("daily")
except PackageNotFoundError:  # running from a source checkout without installation
    __version__ = "0.0.0"
