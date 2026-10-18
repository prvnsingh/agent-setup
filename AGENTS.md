# Working on agent-setup

Rules for anyone changing this repo, human or AI agent. The repo rebuilds a free, local AI workstation and records why it looks the way it does. Keeping the docs true is part of every change.

## Before you start
1. Read [README.md](README.md) (stack + layout) and [ROADMAP.md](ROADMAP.md) (status + next step).
2. Before changing a component, read its ADR in [docs/decisions.md](docs/decisions.md). Don't re-litigate a decision without new information.
3. Work step by step: research and compare options (pros/cons, a recommendation) **before** building anything significant.

## Hard rules
- **Free, local, self-hosted only** (ADR-001). No paid APIs or SaaS. Check new dependencies for supply-chain risk.
- **No secrets in the repo.** Secrets live in `~/.config/{llm,langfuse}/` and hub `.env` files. The repo holds only templates (`.env.example`). Never print secret values in output or docs.
- **No personal values in tracked files.** No absolute home paths, usernames, employer or customer names, accounts or private hosts. They belong in `~/.config/agent-setup/` or the hubs (ADR-013). CI rejects home paths.
- **Localhost only.** New services bind to `127.0.0.1`. Docker ports go through an override file, never by editing upstream compose files.
- **Don't weaken the agent's safety layers** (`pi/extensions/guard.ts`, `sandbox/`, `sandbox.json`) without an ADR and explicit maintainer approval. pi itself is blocked from editing `pi/`, and other agents must ask before touching it.
- **Never commit, push or delete history** unless a human asks. Humans commit.
- **Verify before you claim.** Run the checks in [CONTRIBUTING.md](CONTRIBUTING.md#checks), plus the verification checklist in `docs/setup.md` or the sandbox test in `docs/troubleshooting.md` when the running stack is affected. Report what you ran and its result. Don't document commands you haven't checked.

## Conventions
- `scripts/NN-name.sh`: one install layer per script, numbered in run order. Idempotent, with `set -euo pipefail` and a header comment saying what it does and whether it needs sudo.
- `bin/`: everyday commands. Short bash, a usage line in the header, no hidden state.
- Config lives in one place per component: `config/models.ini` (models), `pi/` (agent), `langfuse/` (tracing), `daily/src/daily/templates/` (hubs), `~/.config/agent-setup/` (personal, never in the repo).
- Machine-specific values (paths, GPU arch, tuning) must be called out in `docs/setup.md`.
- Docs are plain, human-readable Markdown: short sentences, tables for reference data, copy-pasteable commands.

## Keep the docs in sync

Every change updates **CHANGELOG.md** (under `## [Unreleased]`). Also update:

| You changed… | Also update |
|---|---|
| A component choice (added, replaced, removed) | New ADR in `docs/decisions.md` (supersede the old one, never rewrite it), `README.md` stack table, `docs/architecture.md` |
| A version (llama.cpp, model, pi, Langfuse, sandbox-runtime) | `README.md` stack table; `docs/setup.md` if steps changed |
| Install steps or a script | `docs/setup.md` (steps + verification checklist) |
| An everyday command or workflow | `docs/getting-started.md` |
| Code in `daily/` | Tests in `daily/tests/`, docstrings, `daily/README.md` (usage, config) |
| A port, path or security boundary | `docs/architecture.md` (ports, paths, security model) |
| You hit a problem and fixed it | `docs/troubleshooting.md` (symptom → cause → fix) |
| A roadmap item finished or changed | `ROADMAP.md` status table + next steps |

Facts live in exactly one doc. Link to them instead of copying.

## Where things are
- Live pi config = `pi/` in this repo (symlinked into `~/.pi/agent` by `scripts/05-pi.sh`). Restart pi after editing.
- Services: `bin/llm-serve` (:8080), `bin/langfuse` (:3000). Both start on demand.
- Logs: `~/src/llm-serve.log`, `bin/langfuse logs`, `~/.local/state/daily/`.
