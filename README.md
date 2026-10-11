# agent-setup

A free, local, self-hosted AI workstation on a Windows 11 + WSL2 laptop with a 12 GB GPU.

It runs a coding agent ([pi](https://pi.dev/docs)) against a local LLM served by [llama.cpp](https://github.com/ggml-org/llama.cpp). Every agent run is traced to a self-hosted [Langfuse](https://langfuse.com). The agent's shell runs inside an OS sandbox. A small Python tool writes morning briefs from work and personal sources with the same model.

Nothing leaves the machine. There are no paid APIs and no cloud services, and every port binds to `127.0.0.1`.

## Stack at a glance

| Layer | Component | Version (2026-10-11) | Role | Upstream docs |
|---|---|---|---|---|
| Host | Windows 11 + WSL2 Ubuntu 24.04 | NVIDIA driver 597.16 | Linux userland. The GPU is shared through the Windows driver | [WSL config](https://learn.microsoft.com/en-us/windows/wsl/wsl-config) |
| GPU toolkit | CUDA toolkit (WSL-Ubuntu repo) | 13.3 | Compiler + libraries for llama.cpp | [CUDA on WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html) |
| Inference | llama.cpp `llama-server`, router mode | commit 23b0202, 2026-10-10 (source build, sm_89) | OpenAI/Anthropic-compatible API on `:8080`. Loads models on demand | [server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) |
| Model | Qwen3.6-35B-A3B, Unsloth UD-IQ4_XS GGUF | 17.7 GB | MoE (3B active): ~10 GB on GPU, experts in RAM | [model card](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF) |
| Agent harness | pi coding agent | 1.1.0 | Terminal agent with read/write/edit/bash tools and TypeScript extensions | [pi docs](https://pi.dev/docs) |
| Agent safety | `guard.ts` + `sandbox/` extensions | sandbox-runtime 0.0.79, bubblewrap 0.9.0 | Path blocklist for file tools, plus an OS sandbox for bash | [sandbox-runtime](https://www.npmjs.com/package/@anthropic-ai/sandbox-runtime), [bubblewrap](https://github.com/containers/bubblewrap) |
| Observability | Langfuse v4 (Docker Compose) + `langfuse.ts` | 4.56.0 | Traces every agent run over OTLP: generations, tokens, cache hits, tool calls | [self-hosting](https://langfuse.com/self-hosting/deployment/docker-compose), [OTel](https://langfuse.com/integrations/native/opentelemetry) |
| Containers | Docker Engine in WSL + NVIDIA Container Toolkit | 29.9 / Compose 5.6 | Runs Langfuse now, GPU R&D containers later | [Docker on Ubuntu](https://docs.docker.com/engine/install/ubuntu/), [NVIDIA toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) |
| Personal agent | `daily` (Python, uv) | 0.1.0 | Morning briefs + tech radar written by the local model | [uv](https://docs.astral.sh/uv/) |
| Toolchain | mise (node, python, go…), uv | mise 2026.10, uv 0.12 | Per-user runtimes, no sudo | [mise](https://mise.jdx.dev) |

The full picture, with data flow, ports, paths and the security model, is in [docs/architecture.md](docs/architecture.md).

## Quick start (machine already set up)

```bash
cd ~/code/personal/agent-setup
nohup bin/llm-serve >> ~/src/llm-serve.log 2>&1 &   # model server (model loads on first request)
bin/langfuse up                                     # tracing UI at http://localhost:3000 (optional)
cd ~/code/personal/some-project && pi               # start the agent
```

More commands for daily use are in [docs/getting-started.md](docs/getting-started.md).

## Fresh machine

Follow [docs/setup.md](docs/setup.md). It is a numbered list of idempotent scripts (`scripts/01…05`) plus a few manual steps for secrets and Windows settings. Expect about an hour, mostly downloads and the llama.cpp build.

## Documentation

| Doc | Read it when |
|---|---|
| [docs/getting-started.md](docs/getting-started.md) | You want to use the stack: start/stop, run pi, check Langfuse, morning briefs |
| [docs/setup.md](docs/setup.md) | You are rebuilding the machine or setting this up for someone else |
| [docs/architecture.md](docs/architecture.md) | You need to know how the pieces fit: components, ports, paths, security model |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Something is broken or behaving oddly |
| [docs/decisions.md](docs/decisions.md) | You want to know *why* the stack looks like this, or you are about to change it |
| [ROADMAP.md](ROADMAP.md) | You want to know the current status and the next steps |
| [CHANGELOG.md](CHANGELOG.md) | You want to know *what* changed, and when |
| [AGENTS.md](AGENTS.md) | You (or an AI agent) are about to change this repo |

## Repository layout

```
agent-setup/
├── README.md              you are here
├── ROADMAP.md             status + next steps (living)
├── CHANGELOG.md           what changed, newest first
├── AGENTS.md              rules for anyone (human or agent) changing this repo; CLAUDE.md imports it
├── docs/                  architecture, setup, getting started, troubleshooting, decisions
├── scripts/               numbered, idempotent install steps (01 system → 05 pi)
├── bin/                   everyday commands: llm-serve, langfuse, morning, daily-init
├── config/models.ini      llama-server model presets (one section per model)
├── pi/                    pi config, symlinked into ~/.pi/agent by scripts/05-pi.sh
│   ├── settings.json, models.json, AGENTS.md
│   └── extensions/        guard.ts, langfuse.ts, sandbox/ (+ sandbox.json)
├── langfuse/              upstream compose file (unmodified) + local hardening override
├── daily/                 morning-brief tool (Python package, prompts, hub templates)
└── wsl/                reference copies of .wslconfig (Windows side) and /etc/wsl.conf (distro side)
```

## Principles

1. **Free, local, open source.** No paid APIs or SaaS. Prefer tools that run fully offline.
2. **Secrets never enter the repo.** They live in `~/.config/{llm,langfuse}/` and hub `.env` files, `chmod 600`. The repo holds only templates.
3. **Localhost only.** Every service binds to `127.0.0.1`, and the LLM API requires a key.
4. **On demand.** Nothing auto-starts. The model unloads after 30 minutes idle so the GPU is free for other work.
5. **Modular and reproducible.** Each layer has one script, one config location and one doc section. Swapping a component (model, harness, tracer) touches one place.
6. **Decisions are recorded.** Every significant change gets an entry in [docs/decisions.md](docs/decisions.md) and [CHANGELOG.md](CHANGELOG.md).

## Evolving the stack

The AI tooling landscape moves fast, so this repo is built to change:

- **Trying something new** (a model, harness or tool): add it next to the current one, such as a new `[section]` in `config/models.ini` or a new pi extension. Compare it with the eval set (see ROADMAP), then record the outcome as a decision.
- **Replacing something:** write a new decision entry that *supersedes* the old one. Never delete history. Then update the affected doc and the changelog.
- **Working with an AI agent on this repo:** start it in this folder. `AGENTS.md` tells it to keep the docs, decisions and changelog in sync.
