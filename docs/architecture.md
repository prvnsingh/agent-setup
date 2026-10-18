# Architecture

How the pieces fit together, where everything lives, and what protects what.
For *why* each piece was chosen, see [decisions.md](decisions.md).

## Overview

```
 Windows 11 ─ NVIDIA driver (shared into WSL via /usr/lib/wsl/lib)
 └─ WSL2 Ubuntu 24.04  (reference: 24 GB RAM, 8 CPUs, NAT networking — wsl/.wslconfig)
    │
    │  you ──► pi (terminal agent, ~/.pi/agent → repo pi/)
    │          ├─ guard.ts     blocks file tools on secret/private/agent-config paths, confirms risky bash
    │          ├─ sandbox/     runs every bash + ! command inside bubblewrap (fs + network allowlist)
    │          └─ langfuse.ts  sends one OTLP trace per agent run ──────────────┐
    │               │                                                            │
    │               ▼ OpenAI-compatible HTTP + API key                           ▼
    │          llama-server router  127.0.0.1:8080              Langfuse v4  127.0.0.1:3000
    │          (bin/llm-serve, config/models.ini)               (bin/langfuse, Docker Compose)
    │               │ loads on demand, unloads after 30 min idle      web · worker · postgres
    │               ▼                                                 clickhouse · redis · minio
    │          Qwen3.6-35B-A3B UD-IQ4_XS
    │          attention + shared layers on GPU (~10 GB), MoE experts of 22 layers in RAM
    │
    │  bin/morning ──► daily (Python) ──► same llama-server ──► briefs written to hub folders
    │                   ▲ syncs GitHub, Jira, Notion, Outlook, tasks, RSS feeds
    │
    └─ Docker Engine (+ NVIDIA runtime): Langfuse today, GPU R&D containers later
```

## Components

### 1. Inference: llama.cpp router
- **What:** `llama-server` built from source with CUDA for the local GPU's architecture (detected by `scripts/03`). It runs in **router mode**: one process on `:8080` serves every model listed in `config/models.ini` and loads a model on its first request (`--models-max 1` keeps one model at a time).
- **Start/stop:** `bin/llm-serve` (foreground; run it with `nohup … &`). `bin/morning` starts it automatically when needed.
- **Config:** `config/models.ini`. The `[*]` section holds shared flags (flash attention, q8 KV cache, 6 threads), and there is one section per model. Keys are `llama-server` flags without the dashes. `bin/llm-serve` fills in `${MODELS_DIR}` and passes the rendered copy (`~/.cache/agent-setup/models.ini`) to the server.
- **Tuning (reference preset, 12 GB VRAM):** `n-cpu-moe = 22` keeps the expert weights of 22 layers in system RAM. Context is 64K with a q8 KV cache. For this hybrid (Gated DeltaNet) model, prompt-cache reuse depends on context checkpoints (`ctx-checkpoints`, `cache-ram`), not on `--cache-reuse`.
- **Performance:** ~20–30 tok/s generation, ~1000 tok/s prompt processing. A cold model load adds ~20 s to the first request.
- **API:** OpenAI-compatible (`/v1/chat/completions`) and Anthropic-compatible. A key from `~/.config/llm/api-key` is required, and CORS is limited to localhost.

### 2. Agent harness: pi
- **What:** [pi](https://pi.dev/docs), a minimal terminal coding agent (~2K-token system prompt, append-only sessions that are friendly to the prompt cache) with TypeScript extensions.
- **Install:** pi's managed installer (`~/.pi/agent/install/`, launcher in `~/.local/bin/pi`).
- **Config:** lives in this repo under `pi/` and is **symlinked** into `~/.pi/agent/` by `scripts/05-pi.sh`:

  | File | Purpose |
  |---|---|
  | `pi/settings.json` | Default provider/model (`local` / `qwen3.6-35b-a3b`), thinking level `low`, install telemetry off, project trust `ask` |
  | `pi/models.json` | The `local` provider: base URL `http://127.0.0.1:8080/v1`, key read at runtime with `!cat $HOME/.config/llm/api-key`, sampling parameters |
  | `pi/AGENTS.md` | Global instructions loaded into every session (work style, sandbox rules) |
  | `pi/extensions/guard.ts` | Path blocklist + risky-bash confirmation (see security model) |
  | `pi/extensions/sandbox/` | pi's official sandbox example, using `@anthropic-ai/sandbox-runtime` |
  | `pi/extensions/sandbox.json` | Sandbox policy: allowed domains, read denies, write allows |
  | `pi/extensions/langfuse.ts` | Tracing to Langfuse over OTLP |

- **Not in the repo** (per-machine state): `~/.pi/agent/auth.json` (credentials), `sessions/`, `install/`, `bin/`.

### 3. Observability: Langfuse v4
- **What:** self-hosted Langfuse from the upstream Docker Compose file. Six containers (~2.9 GB RAM in total): `langfuse-web` (UI + API, `:3000`), `langfuse-worker`, Postgres, ClickHouse, Redis, MinIO.
- **Files:** `langfuse/docker-compose.upstream.yml` is upstream, unmodified, and refreshed by `bin/langfuse update`. `langfuse/compose.override.yml` binds every port to `127.0.0.1` and disables auto-restart.
- **Secrets:** `bin/langfuse init` generates `~/.config/langfuse/server.env` (server secrets, admin login) and `~/.config/langfuse/pi.env` (project API keys for pi).
- **Data:** named Docker volumes (`langfuse_langfuse_*`). It survives `down` and WSL restarts. Only `docker compose down -v` deletes it.
- **Trace model** (`pi/extensions/langfuse.ts`):

  | Langfuse | pi |
  |---|---|
  | Session | pi session |
  | Trace (root `agent` span `pi-run`) | one prompt you send, with input, final output, cwd and model |
  | `generation` span `llm` | one model response: model, output, tool calls, token usage (`input` = uncached, `cache_read_input_tokens`, `output`, `reasoning`) |
  | `tool` span `tool:<name>` | one tool execution: input, output, duration, error level |

  Spans are buffered and sent in one OTLP/HTTP JSON request at the end of each run, to `/api/public/otel/v1/traces` with header `x-langfuse-ingestion-version: 4`. Sending is best effort: if Langfuse is down, pi warns once and carries on.

### 4. Briefs: `daily`
- **What:** a typed Python 3.12 package (`daily/`, src layout, run with uv) that syncs sources into dated snapshots and asks the local model to write a brief. Details: [daily/README.md](../daily/README.md).
- **Jobs:** `work` (GitHub, Jira, Notion, Outlook, tasks), `personal` (tasks, Notion), `radar` (RSS feeds filtered by keywords). Every job reads the hub's `profile.md`.
- **Hubs:** plain folders (never git repos) created from the bundled templates by `bin/daily-init`. Each holds `config.toml`, `.env` (tokens), `profile.md`, `tasks/`, `raw/` and `briefs/` (`radar/` in the personal hub). Default locations are `~/daily/work` and `~/daily/personal`, overridable with `DAILY_WORK_HUB` / `DAILY_PERSONAL_HUB` in `~/.config/agent-setup/env`.
- **Run:** `bin/morning [--only work,personal,radar] [--dry-run] [--force]`. Logs go to `~/.local/state/daily/`. Raw snapshots are pruned after 14 days.
- **LLM access:** calls `llama-server` directly with the OpenAI client (not through pi), so the agent sandbox doesn't apply.

### 5. Containers: Docker Engine in WSL
- Docker Engine from Docker's apt repo (not Docker Desktop's WSL integration), plus the NVIDIA Container Toolkit, so `docker run --gpus all` works.
- `systemd` is enabled in WSL, and `docker.service` starts with the distro (the Langfuse containers don't).

## Ports

All ports bind to `127.0.0.1`, so they are unreachable from the LAN.

| Port | Service | Started by |
|---|---|---|
| 8080 | llama-server router (API key required) | `bin/llm-serve` |
| 3000 | Langfuse web UI + API | `bin/langfuse up` |
| 3030 | Langfuse worker | `bin/langfuse up` |
| 5432 | Postgres (Langfuse) | `bin/langfuse up` |
| 8123, 9000 | ClickHouse (Langfuse) | `bin/langfuse up` |
| 6379 | Redis (Langfuse) | `bin/langfuse up` |
| 9090, 9091 | MinIO S3 + console (Langfuse) | `bin/langfuse up` |

## Paths

| What | Where | In repo? |
|---|---|---|
| This repo | wherever you cloned it | — |
| Local overrides | `~/.config/agent-setup/env` (model + hub folders), `~/.config/agent-setup/protected-paths` (extra no-go paths) | templates in `config/` |
| pi config | `~/.pi/agent/{settings.json,models.json,AGENTS.md,extensions/}` → symlinks to `pi/` | yes |
| pi state | `~/.pi/agent/{auth.json,sessions/,install/}` | no |
| Per-project sandbox override | `<project>/.pi/sandbox.json` | per project |
| Model files | `$MODELS_DIR/qwen3.6-35b-a3b/` (default `~/models`) | no (download with `scripts/02`) |
| llama.cpp source + build | `~/src/llama.cpp` (binaries linked into `~/.local/bin`) | no (`scripts/03`) |
| LLM API key | `~/.config/llm/api-key` | **never** |
| Langfuse secrets | `~/.config/langfuse/{server.env,pi.env}` | **never** |
| Hub tokens | `<hub>/.env` | **never** (templates only) |
| Logs | `~/src/llm-serve.log`, `~/.local/state/daily/`, `bin/langfuse logs` | no |
| WSL settings | `C:\Users\<you>\.wslconfig` (copy in `wsl/.wslconfig`) | reference copy |

## Security model

Defense in depth for an agent that can run commands on your laptop:

| Layer | Protects against | Mechanism | Limits |
|---|---|---|---|
| **Network binding** | Other machines reaching your services | Every port on `127.0.0.1`. LLM API key, CORS limited to localhost | — |
| **Secrets placement** | Secrets leaking through git or the agent | Secrets only in `~/.config/*` and `.env`, `chmod 600`, never in the repo | — |
| **Guard** (`guard.ts`) | File tools reading or writing secrets, private data or agent config | Blocks read/write/edit/grep/find/ls on `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.docker`, `~/.kube`, `~/.netrc`, `~/.git-credentials`, `~/.config/{gh,llm,langfuse}`, `~/.pi/agent/auth.json`, `~/.claude`, everything in `~/.config/agent-setup/protected-paths`, `.env*` and keys. Blocks write/edit on `~/.pi/agent/**`, the repo's `pi/` and any `.pi/` folder, so the agent can't loosen its own rules. Asks before risky bash (`rm -r`, `sudo`, `git push`, `curl \| sh`…) and blocks it in headless mode | A text-matching tripwire. It can't see paths hidden inside scripts |
| **Sandbox** (`sandbox/`) | Bash commands doing harm, however they are written | bubblewrap namespaces: denied paths (the same defaults + `protected-paths`) show up empty. Writes only to the project, `/tmp`, `~/.npm`, `~/.cache`. No writes to `.env*`, keys, `.git/hooks` or `.pi`. Network only through a proxy that allows GitHub, npm and PyPI. No host localhost and no Docker socket | Covers bash and `!` commands only. File tools run in the pi process, which is why the guard exists |
| **Instructions** (`pi/AGENTS.md`) | The model trying workarounds | Tells the model what is sandboxed and to stop when blocked | Advisory only |

Known gaps (accepted, see decisions): pi's file tools aren't OS-sandboxed, and the guard is pattern-based. For untrusted repos, consider a micro-VM (Gondolin), which is noted in the roadmap.
