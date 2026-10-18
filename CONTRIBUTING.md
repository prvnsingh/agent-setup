# Contributing

Thanks for helping! This repo is a working setup that people rebuild on their own machines, so changes must stay **reproducible, local-first and documented**.

## Ground rules
- **Free and local only.** No paid APIs, SaaS dependencies or telemetry. New dependencies need a short supply-chain note in the PR.
- **No personal values.** No absolute home paths, usernames, employer names, tokens or private hosts in tracked files. Personal settings belong in `~/.config/agent-setup/` (see `config/*.example`). CI checks for home paths and common secret formats.
- **Localhost only.** New services bind to `127.0.0.1`.
- **Security layers are sensitive.** Changes to `pi/extensions/guard.ts`, `sandbox/` or `sandbox.json` need a decision record and a passing [sandbox escape test](docs/troubleshooting.md#testing-the-sandbox).

## Workflow
1. Open an issue first for anything bigger than a fix: a new component, model or harness. Explain the alternatives you considered.
2. Make the change. Keep scripts idempotent (`set -euo pipefail`, safe to re-run) and keep docs in sync using the table in [AGENTS.md](AGENTS.md#keep-the-docs-in-sync).
3. Add a line under `## [Unreleased]` in [CHANGELOG.md](CHANGELOG.md). If you chose or replaced a component, add an ADR in [docs/decisions.md](docs/decisions.md).
4. Run the checks below, then open a PR describing what you ran and what you saw.

## Checks
```bash
shellcheck -x scripts/*.sh bin/*                    # shell
cd daily && uv sync && uv run ruff check . && uv run ruff format --check . && uv run mypy src && uv run pytest
```
For changes that touch the running stack, also run the [verification checklist](docs/setup.md#verification-checklist).

## Python (`daily/`)
- Python 3.12, src layout, managed with uv.
- Google-style docstrings on every public module, class and function (ruff `D` rules).
- Type hints everywhere (`mypy --strict`).
- Tests never touch the network: fake `httpx`/`gh` calls as in `tests/test_sources.py`.
- New source: see [daily/README.md § Adding a source](daily/README.md#adding-a-source).

## Commits
Small, focused commits with an imperative subject ("Add Ollama comparison to eval set"). Explain the *why* in the body when it isn't obvious.
