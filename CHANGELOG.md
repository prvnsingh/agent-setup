# Changelog

What changed in the stack, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), with dates instead of version numbers (this repo is a living setup, not a release).

- Sections: **Added**, **Changed**, **Fixed**, **Removed**, **Security**.
- One line per change. Link the ADR when the change came from a decision.
- New entries go under `## [Unreleased]`. When you commit a batch of work, rename that heading to the date.

## [Unreleased]

## 2026-10-11: initial public release

### Added
- **Inference:** CUDA toolkit + llama.cpp build scripts with GPU-architecture detection (`scripts/01`, `03`), model download (`scripts/02`), and the llama-server router with idle unload (`bin/llm-serve`, `config/models.ini` with `${MODELS_DIR}`) ([ADR-002](docs/decisions.md#adr-002-run-inference-natively-with-llamacpp)–[004](docs/decisions.md#adr-004-llama-server-router-mode-instead-of-llama-swap)).
- **Agent:** pi config versioned in `pi/` and symlinked into `~/.pi/agent` by `scripts/05-pi.sh` ([ADR-005](docs/decisions.md#adr-005-pi-as-the-local-agent-harness), [ADR-011](docs/decisions.md#adr-011-the-repo-is-the-source-of-truth-for-pi-config)).
- **Agent safety:** the `guard.ts` extension and pi's official bash sandbox (`@anthropic-ai/sandbox-runtime` 0.0.79), sharing an optional `~/.config/agent-setup/protected-paths` list ([ADR-010](docs/decisions.md#adr-010-agent-sandbox-official-bash-sandbox--guard)).
- **Observability:** self-hosted Langfuse 4.56 (`bin/langfuse`, localhost-only override) and the `langfuse.ts` OTLP exporter ([ADR-009](docs/decisions.md#adr-009-self-hosted-langfuse-v4-fed-by-a-custom-otlp-pi-extension)).
- **Containers:** Docker Engine + NVIDIA Container Toolkit + bubblewrap/socat (`scripts/04`) ([ADR-007](docs/decisions.md#adr-007-docker-engine-inside-wsl-not-docker-desktop)).
- **Briefs:** the `daily` package (work brief, personal brief, radar) with hub templates, `profile.md`-driven prompts, `bin/morning` and `bin/daily-init` ([ADR-008](docs/decisions.md#adr-008-morning-briefs-as-a-small-python-tool-with-plain-folder-hubs), [ADR-014](docs/decisions.md#adr-014-python-quality-bar-for-daily)).
- **Project:** docs (setup, getting started, architecture, troubleshooting, decisions), ROADMAP, AGENTS.md, CONTRIBUTING, SECURITY, MIT license, CI (ruff, mypy, pytest, shellcheck, hygiene checks) ([ADR-012](docs/decisions.md#adr-012-documentation-and-change-tracking-scheme), [ADR-013](docs/decisions.md#adr-013-open-source-with-personal-settings-kept-outside-the-repo)).

### Security
- Every service binds to `127.0.0.1`, the LLM API requires a key, and secrets live only in `~/.config/*` and hub `.env` files.
- The agent can't edit its own configuration (`~/.pi/agent/**`, the repo's `pi/`, any `.pi/`).
- Sandbox escape tests pass: denied paths show up empty, writes are limited to the project, `/tmp` and caches, and the network is limited to GitHub, npm and PyPI.
