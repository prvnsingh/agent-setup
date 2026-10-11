# Changelog

What changed in the stack, newest first. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), with dates instead of version numbers (this repo is a living setup, not a release).

- Sections: **Added**, **Changed**, **Fixed**, **Removed**, **Security**.
- One line per change. Link the ADR when the change came from a decision.
- New entries go under `## [Unreleased]`. When you commit a batch of work, rename that heading to the date.

## [Unreleased]

## 2026-10-11

### Added
- Repo documentation set: `README.md`, `docs/{architecture,setup,getting-started,troubleshooting,decisions}.md`, `CHANGELOG.md`, `AGENTS.md` + `CLAUDE.md` ([ADR-012](docs/decisions.md#adr-012-documentation-and-change-tracking-scheme)).
- `pi/`: pi config and extensions are now versioned in the repo. `scripts/05-pi.sh` installs pi and symlinks them into `~/.pi/agent` ([ADR-011](docs/decisions.md#adr-011-the-repo-is-the-source-of-truth-for-pi-config)).
- `wsl/`: reference copies of `.wslconfig` and `/etc/wsl.conf`.
- Agent sandbox: pi's official `sandbox` extension with `@anthropic-ai/sandbox-runtime` 0.0.79 and a global policy in `pi/extensions/sandbox.json` ([ADR-010](docs/decisions.md#adr-010-agent-sandbox-official-bash-sandbox--guard)).
- Self-hosted Langfuse 4.56 (`bin/langfuse`, `langfuse/`), localhost-only, on demand ([ADR-009](docs/decisions.md#adr-009-self-hosted-langfuse-v4-fed-by-a-custom-otlp-pi-extension)).
- `scripts/04-docker.sh`: Docker Engine + NVIDIA Container Toolkit + bubblewrap/socat ([ADR-007](docs/decisions.md#adr-007-docker-engine-inside-wsl-not-docker-desktop)).
- Morning briefs: the `daily/` package, `bin/morning` and `bin/daily-init`, with hub templates for work and personal ([ADR-008](docs/decisions.md#adr-008-morning-briefs-as-a-small-python-tool-with-plain-folder-hubs)).
- `bin/llm-serve` + `config/models.ini`: llama-server router mode with idle unload ([ADR-004](docs/decisions.md#adr-004-llama-server-router-mode-instead-of-llama-swap)).
- pi 1.1.0 with the `local` provider, global `AGENTS.md` and the `guard.ts` extension ([ADR-005](docs/decisions.md#adr-005-pi-as-the-local-agent-harness)).

### Changed
- `PLAN.md` was split into `ROADMAP.md` (status + next steps) and the docs above. The rename also stops pi's "follow PLAN.md" rule from treating it as a task list.
- `langfuse.ts` rewritten from the legacy ingestion API to OTLP (`/api/public/otel/v1/traces`), because Langfuse v4 rejects legacy trace events.
- `pi/models.json` reads the API key with `$HOME` instead of a hard-coded home path.

### Fixed
- Langfuse token totals were double-counted: `input` now excludes cache reads.
- Langfuse traces for runs aborted before the end are now closed on session shutdown.

### Security
- Guard blocks the agent from writing or editing its own config: `~/.pi/agent/**`, the repo's `pi/` (symlinks resolved) and any `.pi/` folder.
- Guard protects `~/.config/langfuse`.
- Sandbox: secrets and work directories show up empty, writes are limited to the project, `/tmp` and caches, and the network is limited to GitHub, npm and PyPI. Escape tests passed.

## 2026-10-10

### Added
- `scripts/01-system-packages.sh`: build tools + CUDA 13.3 toolkit from NVIDIA's WSL-Ubuntu repo.
- `scripts/02-download-model.sh`: Qwen3.6-35B-A3B UD-IQ4_XS GGUF ([ADR-003](docs/decisions.md#adr-003-qwen36-35b-a3b-ud-iq4_xs-with-moe-expert-offload)).
- `scripts/03-build-llama-cpp.sh`: llama.cpp built with CUDA for `sm_89` ([ADR-002](docs/decisions.md#adr-002-run-inference-natively-with-llamacpp)).
- WSL resources set in `.wslconfig`: 24 GB RAM, 8 CPUs, NAT.
