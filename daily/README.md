# daily

Morning briefs and a tech radar, written by a local LLM from your own sources.

`daily` syncs GitHub, Jira, Notion, Outlook, your Markdown task lists and RSS feeds into dated snapshots in a **hub** folder. It then asks a local OpenAI-compatible server (llama.cpp `llama-server`) to write a short brief. Only the source APIs are contacted, so your data never goes to an LLM provider.

## Jobs

| Job | Hub | Sources (default) | Output |
|---|---|---|---|
| `work` | work | github, jira, notion, outlook, tasks | `<work hub>/briefs/YYYY-MM-DD.md` |
| `personal` | personal | tasks, notion | `<personal hub>/briefs/YYYY-MM-DD.md` |
| `radar` | personal | feeds | `<personal hub>/radar/YYYY-MM-DD.md` |

Every job reads `profile.md` from its hub so the model knows who you are. Sources that aren't configured are skipped, and a failing source never blocks the rest.

## Usage

```bash
uv run --project daily daily init                 # create ~/daily/work and ~/daily/personal from templates
uv run --project daily daily morning --dry-run    # sync only: shows what each source found
uv run --project daily daily morning              # sync + write briefs (starts llm-serve if needed)
uv run --project daily daily morning --only radar --force
uv run --project daily daily login outlook        # one-time device login for Microsoft Graph
```

`bin/morning` in the repo root wraps this and logs to `~/.local/state/daily/`.

## Configuration

| What | Where |
|---|---|
| Hub locations | `DAILY_WORK_HUB`, `DAILY_PERSONAL_HUB` (default `~/daily/work`, `~/daily/personal`) |
| Per-source settings | `<hub>/config.toml`, documented in each module docstring under `src/daily/sources/` |
| Tokens | `<hub>/.env` (mode 600; see `.env.example`) |
| LLM server | `LLM_BASE_URL`, `LLM_MODEL`, `LLM_KEY_FILE`, `LLM_SERVE_CMD` (see `src/daily/llm.py`) |

## Adding a source

Create `src/daily/sources/<name>.py` with `sync(hub) -> tuple[int, str]`, returning the item count and a Markdown snapshot. Raise `NotConfigured` when the hub lacks settings. Add the name to a job in `brief.py` (or enable it per hub with `[sources] enabled`), then add a test in `tests/test_sources.py`.

## Development

```bash
cd daily
uv sync                      # installs dev tools (pytest, ruff, mypy)
uv run pytest                # tests
uv run ruff check . && uv run ruff format --check .
uv run mypy src
```
