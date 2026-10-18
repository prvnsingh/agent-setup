# Decision log

Why the stack looks the way it does. This is an append-only log of [architecture decision records](https://adr.github.io) (ADRs).

**Rules**
- **Never edit the substance of an accepted decision.** When something changes, add a new ADR and set the old one's status to `Superseded by ADR-NNN`. The history of *why* is the point.
- One decision per entry, and keep it short: context, decision, alternatives, consequences.
- Add an entry when you choose or replace a component, change a security boundary, or reverse an earlier choice. Version bumps and fixes belong in [CHANGELOG.md](../CHANGELOG.md) only.
- Status values: `Proposed` (under evaluation), `Accepted`, `Superseded by ADR-NNN`, `Deprecated` (dropped, no replacement).

**Template** (copy to the end of the file, use the next number):
```markdown
## ADR-NNN: <decision in a few words>
- **Date:** YYYY-MM-DD · **Status:** Accepted
- **Context:** what problem or change forced a decision; constraints.
- **Decision:** what we chose.
- **Alternatives:** what else was considered and why not.
- **Consequences:** what this makes easier/harder; follow-ups; when to revisit.
```

## Index

| ADR | Decision | Status |
|---|---|---|
| [001](#adr-001-free-local-self-hosted-only) | Free, local, self-hosted only | Accepted |
| [002](#adr-002-run-inference-natively-with-llamacpp) | Run inference natively with llama.cpp | Accepted |
| [003](#adr-003-qwen36-35b-a3b-ud-iq4_xs-with-moe-expert-offload) | Qwen3.6-35B-A3B UD-IQ4_XS with MoE expert offload | Accepted |
| [004](#adr-004-llama-server-router-mode-instead-of-llama-swap) | llama-server router mode instead of llama-swap | Accepted |
| [005](#adr-005-pi-as-the-local-agent-harness) | pi as the local agent harness | Accepted |
| [006](#adr-006-no-llm-gateway-no-openclaw) | No LLM gateway (LiteLLM), no OpenClaw | Accepted |
| [007](#adr-007-docker-engine-inside-wsl-not-docker-desktop) | Docker Engine inside WSL, not Docker Desktop | Accepted |
| [008](#adr-008-morning-briefs-as-a-small-python-tool-with-plain-folder-hubs) | Morning briefs as a small Python tool with plain-folder hubs | Accepted |
| [009](#adr-009-self-hosted-langfuse-v4-fed-by-a-custom-otlp-pi-extension) | Self-hosted Langfuse v4 fed by a custom OTLP pi extension | Accepted |
| [010](#adr-010-agent-sandbox-official-bash-sandbox--guard) | Agent sandbox: official bash sandbox + guard | Accepted |
| [011](#adr-011-the-repo-is-the-source-of-truth-for-pi-config) | The repo is the source of truth for pi config | Accepted |
| [012](#adr-012-documentation-and-change-tracking-scheme) | Documentation and change-tracking scheme | Accepted |
| [013](#adr-013-open-source-with-personal-settings-kept-outside-the-repo) | Open source, with personal settings kept outside the repo | Accepted |
| [014](#adr-014-python-quality-bar-for-daily) | Python quality bar for `daily` | Accepted |

---

## ADR-001: Free, local, self-hosted only
- **Date:** 2026-10-10 · **Status:** Accepted
- **Context:** Agentic coding and R&D on a laptop that also holds private data. Goals: avoid spending paid AI quota on routine work, keep data on the machine, learn the stack, and share the setup with others.
- **Decision:** Every component must be free, open source or self-hostable, and run on this laptop. No paid APIs, no SaaS. The "planner" is the same local model in high-thinking mode.
- **Alternatives:** Paid frontier APIs for planning plus local execution. Rejected: cost, and data leaves the machine.
- **Consequences:** Capability is capped by what fits in 12 GB VRAM + 24 GB RAM. Revisit when local models stop being good enough for a task class, and record it here if a paid fallback is ever added.

## ADR-002: Run inference natively with llama.cpp
- **Date:** 2026-10-10 · **Status:** Accepted
- **Context:** A 35B MoE model only fits on 12 GB if expert weights are split precisely between GPU and RAM.
- **Decision:** Build `llama-server` from source with CUDA for the local GPU architecture and run it natively in WSL.
- **Alternatives:** Ollama: less control over MoE offload, and it lags upstream fixes. llama.cpp in Docker: same speed, but extra layers for no benefit. Docker is used for the services *around* inference.
- **Consequences:** We own the build (`scripts/03`, about 10 minutes to rebuild) and get same-day upstream fixes. Must avoid known-bad CUDA versions (13.2).

## ADR-003: Qwen3.6-35B-A3B UD-IQ4_XS with MoE expert offload
- **Date:** 2026-10-10 · **Status:** Accepted
- **Context:** Needed the strongest open-weight coding/agent model that runs at interactive speed on an RTX 3500 Ada (12 GB) + 32 GB RAM.
- **Decision:** Qwen3.6-35B-A3B (MoE, ~3B active parameters) as the Unsloth UD-IQ4_XS GGUF (17.7 GB). Attention and shared layers on GPU, experts of 22 layers in RAM (`n-cpu-moe = 22`), 64K context, q8 KV cache.
- **Alternatives:** Dense 30B-class models don't fit 12 GB of VRAM at interactive speed. Smaller dense models fit, but are weaker at multi-step agent work. The MoE design (few active parameters, experts in RAM) is what makes ~20–30 tok/s possible. Other models are compared through the eval set.
- **Consequences:** ~20–30 tok/s generation, ~1000 tok/s prefill, and prompt-cache reuse works with context checkpoints (hybrid Gated DeltaNet architecture). `n-cpu-moe < 22` risks a silent VRAM spill on Windows. Re-evaluate when a new model generation lands, using the eval set (roadmap).

## ADR-004: llama-server router mode instead of llama-swap
- **Date:** 2026-10-10 · **Status:** Accepted
- **Context:** Want several models available on one endpoint, and the GPU freed when the model is idle (for R&D containers).
- **Decision:** Use llama-server's built-in router mode (`--models-preset config/models.ini`, `--models-max 1`, `--sleep-idle-seconds 1800`).
- **Alternatives:** llama-swap: an extra process and config format for the same result.
- **Consequences:** One binary, one config file, and pi supports it. A new model is a new `[section]` in `config/models.ini`.

## ADR-005: pi as the local agent harness
- **Date:** 2026-10-10 · **Status:** Accepted
- **Context:** A local model at ~25 tok/s needs a harness with a small system prompt and a stable, append-only context so the prompt cache stays warm.
- **Decision:** pi (~2K-token system prompt, append-only sessions, TypeScript extensions for guard, sandbox and tracing).
- **Alternatives:** OpenCode and Claude Code (pointed at the local server) both fail on Qwen's "system message must be first" chat-template rule, and have much larger prompts. little-coder is still to be compared in the eval set.
- **Consequences:** Missing features are added as small extensions (`pi/extensions/`). Revisit after the eval set (see roadmap).

## ADR-006: No LLM gateway, no OpenClaw
- **Date:** 2026-10-10 · **Status:** Accepted
- **Context:** Supply-chain and security risk on a laptop that holds credentials and private code.
- **Decision:** Clients talk to `llama-server` directly. No LiteLLM proxy (2026 supply-chain incidents). OpenClaw isn't used (security track record).
- **Alternatives:** A LiteLLM gateway for routing and logging. Router mode + Langfuse cover those needs.
- **Consequences:** Fewer moving parts. If multi-provider routing is ever needed, re-evaluate with a fresh security review.

## ADR-007: Docker Engine inside WSL, not Docker Desktop
- **Date:** 2026-10-11 · **Status:** Accepted
- **Context:** Need containers with GPU access for Langfuse and future R&D.
- **Decision:** Docker Engine from Docker's apt repo plus the NVIDIA Container Toolkit, inside WSL with systemd. Docker Desktop's WSL integration stays off for this distro.
- **Alternatives:** Docker Desktop integration: fights Docker Engine over the CLI and socket, and keeps containers in a separate VM.
- **Consequences:** `scripts/04-docker.sh` refuses to run while Desktop integration is active and cleans up its leftover links.

## ADR-008: Morning briefs as a small Python tool with plain-folder hubs
- **Date:** 2026-10-10 · **Status:** Accepted
- **Context:** Want a daily work and personal brief plus a tech radar, written locally from GitHub, Jira, Notion, Outlook, tasks and RSS.
- **Decision:** `daily/`, a small uv-managed Python package that syncs sources into dated snapshots and calls `llama-server` directly. Data lives in two **plain folders** (work and personal hubs, default `~/daily/{work,personal}`), not git repos, with tokens in `.env`.
- **Alternatives:** Running it through pi: unnecessary for a fixed pipeline, and slower. Git-tracked hubs: rejected because snapshots and briefs contain private data (mail subjects, ticket titles) that must never be pushed by accident.
- **Consequences:** Not sandboxed (it doesn't run model-generated commands). Each source needs its own token, and unconfigured sources are skipped. Scheduling is left to the OS (Task Scheduler or cron).

## ADR-009: Self-hosted Langfuse v4 fed by a custom OTLP pi extension
- **Date:** 2026-10-11 · **Status:** Accepted
- **Context:** Want to see every agent run (prompts, tool calls, tokens, cache hits) to debug the agent and to support evals. Langfuse v4 runs `events_only`: the legacy `/api/public/ingestion` endpoint accepts only scores, and the v1 read APIs are gone.
- **Decision:** Self-host Langfuse with the unmodified upstream compose file plus a localhost-only override, on demand (`bin/langfuse`). A dependency-free pi extension (`langfuse.ts`) sends OTLP/HTTP JSON to `/api/public/otel/v1/traces`, with a root `agent` span per run and `generation`/`tool` children.
- **Alternatives:** Setting `LANGFUSE_MIGRATION_V4_WRITE_MODE=dual` to keep the legacy endpoint: upstream calls it a temporary migration bridge, so not durable. Other tracers (Phoenix, OpenLIT…): not evaluated yet. They're candidates if Langfuse's footprint becomes a problem.
- **Consequences:** Usage reports `input` excluding cache reads, because Langfuse sums all usage keys. Blocked tool calls never execute, so they don't appear as spans. Langfuse adds six containers (~2.9 GB RAM measured on 2026-10-11), hence on demand.

## ADR-010: Agent sandbox: official bash sandbox + guard
- **Date:** 2026-10-11 · **Status:** Accepted
- **Context:** The agent runs shell commands on a laptop with secrets and private repos. Needed OS-level isolation without losing the host toolchain or blowing the RAM budget.
- **Decision:** pi's official `sandbox` example extension with `@anthropic-ai/sandbox-runtime` (bubblewrap on Linux) for every bash and `!` command. Read-deny on secrets and private data. Writes only to the project, `/tmp` and package caches. Network only to GitHub, npm and PyPI. `guard.ts` covers the file tools (read/write/edit), which run outside the sandbox. Uses sandbox-runtime 0.0.79 rather than the example's pinned 0.0.26 (same API, newer fixes).
- **Alternatives (compared 2026-10-11):**
  - *Gondolin micro-VM* (official pi example): isolates all tools, but needs QEMU, `kvm` group access and VM RAM next to the model. Nested virtualisation can conflict with endpoint-security software on managed laptops.
  - *Whole pi in Docker*: the toolchain (mise) and repos would need per-project images, and auth and sessions end up inside the container.
  - *OpenShell*: needs a separate gateway service, overkill for one user.
  - *`srt pi`* (whole process sandboxed): pi needs `~/.pi/agent` writes and localhost access, which would expose `auth.json` and weaken the network rule.
- **Consequences:** Bash can't reach host localhost (not even with `localhost` allowlisted), so tasks that need the LLM, Langfuse or Docker from bash require `--no-sandbox`. File tools rely on the guard, which is pattern-based. Escape tests are in [troubleshooting.md](troubleshooting.md#testing-the-sandbox). Revisit Gondolin before running the agent on untrusted repos.

## ADR-011: The repo is the source of truth for pi config
- **Date:** 2026-10-11 · **Status:** Accepted
- **Context:** pi keeps its config and extensions in `~/.pi/agent`, outside any repo. Left there, they would be unversioned and lost with the machine.
- **Decision:** Keep pi config in `pi/` in this repo and symlink each file into `~/.pi/agent` (`scripts/05-pi.sh`, which backs up existing files outside `extensions/`). Secrets and state (`auth.json`, sessions) stay out. The guard resolves symlinks and blocks agent edits to both `~/.pi/agent/**` and the repo's `pi/`, so the agent can't edit its own rules even when working on this repo.
- **Alternatives:** chezmoi or another dotfile manager: more tooling for a handful of files. It may still make sense for shell and theme dotfiles later. Copy-on-install: config drifts from the repo.
- **Consequences:** Editing `pi/…` in the repo changes the live agent (restart pi). `git diff` shows every behaviour change.

## ADR-012: Documentation and change-tracking scheme
- **Date:** 2026-10-11 · **Status:** Accepted
- **Context:** The stack will keep evolving as AI tooling changes, and is worked on by humans and AI agents. A single plan file would mix status, decisions and gotchas, and pi's global rules treat any `PLAN.md` as a task list.
- **Decision:** Split by purpose, with one source of truth per kind of fact:
  - `README.md`: entry point.
  - `docs/architecture.md`: how it works now.
  - `docs/setup.md`: how to rebuild.
  - `docs/getting-started.md`: how to use it.
  - `docs/troubleshooting.md`: symptom → fix.
  - `docs/decisions.md`: why (append-only ADRs).
  - `CHANGELOG.md`: what changed, when (Keep a Changelog style, dated).
  - `ROADMAP.md`: status + next steps (deliberately not `PLAN.md`, which pi treats as a task list).
  - `AGENTS.md`: rules that make any agent keep all of this in sync (`CLAUDE.md` imports it).
- **Alternatives:** One ADR file per decision in `docs/adr/`: better for large teams, more friction for one person. Revisit if this file passes ~30 entries.
- **Consequences:** Every change touches the changelog. Choices also touch this file. Docs stay small because nothing is duplicated.

## ADR-013: Open source, with personal settings kept outside the repo
- **Date:** 2026-10-11 · **Status:** Accepted
- **Context:** The setup is meant to be reused by anyone with a similar laptop, so it's an open-source repo. Setups like this easily pick up one person's details: absolute home paths, employer repos, accounts, a fixed GPU architecture, private folders hard-coded in security rules.
- **Decision:** The repo holds only generic defaults and templates. Everything personal lives in `~/.config/agent-setup/`:
  - `env`: model folder, hub folders, port. Sourced by `bin/` scripts.
  - `protected-paths`: extra no-go folders, read by both the guard and the sandbox.
  
  Hub contents (`profile.md`, `config.toml`, `.env`) live in the hubs. The model path in `config/models.ini` uses `${MODELS_DIR}`, which `bin/llm-serve` fills in. `scripts/03` detects the GPU architecture. MIT license.
- **Alternatives:** A private fork per person: duplicates effort and drifts. Committing a personal `config.local` excluded by `.gitignore`: easy to leak by accident. A folder under `~/.config` is outside every repo.
- **Consequences:** A new machine needs these two optional files (templates in `config/`). Your own values never show up in `git diff`. CI fails if an absolute home path slips into tracked files.

## ADR-014: Python quality bar for `daily`
- **Date:** 2026-10-11 · **Status:** Accepted
- **Context:** `daily` is meant to be extended by others (new sources, new jobs), so it needs a stable, checkable structure.
- **Decision:** A src layout with prompts and hub templates bundled as package data (`importlib.resources`), uv for environments, Google-style docstrings on every public function (enforced by ruff `D` rules), `mypy --strict`, pytest with no network access (sources are tested with fakes), and a CI workflow that runs lint, types, tests and shellcheck.
- **Alternatives:** Poetry/pip-tools: uv is faster and already used by the stack. A flat layout: tests could pass against the source tree while the installed package is broken.
- **Consequences:** Adding a source means a module, a test and a docstring describing its config. CI keeps contributions honest.
