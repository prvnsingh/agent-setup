# agent-setup

**A free, local, self-hosted AI workstation for a Windows + WSL2 laptop with a mid-range NVIDIA GPU.**

It runs a coding agent ([pi](https://pi.dev/docs)) against a local LLM served by [llama.cpp](https://github.com/ggml-org/llama.cpp). The agent's shell runs inside an OS sandbox, and every agent run is traced to a self-hosted [Langfuse](https://langfuse.com). A small Python tool writes morning briefs and a tech radar from your own sources with the same model.

No paid APIs and no cloud services. Every port binds to `127.0.0.1`, and secrets never enter the repo.

> **Reference machine:** Windows 11 + WSL2 Ubuntu 24.04, NVIDIA RTX 3500 Ada (12 GB VRAM), 32 GB RAM (24 GB for WSL), i7-13850HX. Result: Qwen3.6-35B-A3B at ~20–30 tok/s with a 64K context. Other NVIDIA GPUs work. Tune `config/models.ini` for your VRAM ([setup § Configure](docs/setup.md#4-configure)).

## Stack at a glance

| Layer | Component | Version tested | Role | Upstream docs |
|---|---|---|---|---|
| Host | Windows 11 + WSL2 Ubuntu 24.04 | NVIDIA driver 597.16 | Linux userland. The GPU is shared through the Windows driver | [WSL config](https://learn.microsoft.com/en-us/windows/wsl/wsl-config) |
| GPU toolkit | CUDA toolkit (WSL-Ubuntu repo) | 13.3 | Compiler + libraries for llama.cpp | [CUDA on WSL](https://docs.nvidia.com/cuda/wsl-user-guide/index.html) |
| Inference | llama.cpp `llama-server`, router mode | commit 23b0202 (2026-10-10) | OpenAI/Anthropic-compatible API on `:8080`. Loads models on demand | [server README](https://github.com/ggml-org/llama.cpp/blob/master/tools/server/README.md) |
| Model | Qwen3.6-35B-A3B, Unsloth UD-IQ4_XS GGUF | 17.7 GB | MoE (3B active): ~10 GB on GPU, experts in RAM | [model card](https://huggingface.co/unsloth/Qwen3.6-35B-A3B-GGUF) |
| Agent harness | pi coding agent | 1.1.0 | Terminal agent with read/write/edit/bash tools and TypeScript extensions | [pi docs](https://pi.dev/docs) |
| Agent safety | `guard.ts` + `sandbox/` extensions | sandbox-runtime 0.0.79, bubblewrap 0.9.0 | Path blocklist for file tools, plus an OS sandbox for bash | [sandbox-runtime](https://www.npmjs.com/package/@anthropic-ai/sandbox-runtime), [bubblewrap](https://github.com/containers/bubblewrap) |
| Observability | Langfuse v4 (Docker Compose) + `langfuse.ts` | 4.56.0 | Traces every agent run over OTLP: generations, tokens, cache hits, tool calls | [self-hosting](https://langfuse.com/self-hosting/deployment/docker-compose), [OTel](https://langfuse.com/integrations/native/opentelemetry) |
| Containers | Docker Engine in WSL + NVIDIA Container Toolkit | 29.9 / Compose 5.6 | Runs Langfuse now, GPU R&D containers later | [Docker on Ubuntu](https://docs.docker.com/engine/install/ubuntu/), [NVIDIA toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) |
| Briefs | `daily` (Python 3.12, uv) | 0.1.0 | Morning briefs + tech radar written by the local model | [daily/README.md](daily/README.md) |
| Toolchain | mise (node, python…), uv | mise 2026.10, uv 0.12 | Per-user runtimes, no sudo | [mise](https://mise.jdx.dev), [uv](https://docs.astral.sh/uv/) |

How it fits together (data flow, ports, paths, security model): [docs/architecture.md](docs/architecture.md).

## Quick start

On a fresh machine, follow **[docs/setup.md](docs/setup.md)**: a few Windows steps, then five idempotent scripts. Expect about an hour, mostly downloads and the llama.cpp build.

Once it's installed:

```bash
cd agent-setup
nohup bin/llm-serve >> ~/src/llm-serve.log 2>&1 &   # model server (model loads on first request)
bin/langfuse up                                     # tracing UI at http://localhost:3000 (optional)
cd ~/some-project && pi                             # start the agent
```

Day-to-day commands: [docs/getting-started.md](docs/getting-started.md).

## Documentation

| Doc | Read it when |
|---|---|
| [docs/setup.md](docs/setup.md) | You are installing this on a machine |
| [docs/getting-started.md](docs/getting-started.md) | You want to use it: start/stop, run pi, check Langfuse, morning briefs |
| [docs/architecture.md](docs/architecture.md) | You need to know how the pieces fit: components, ports, paths, security model |
| [docs/troubleshooting.md](docs/troubleshooting.md) | Something is broken or behaving oddly |
| [docs/decisions.md](docs/decisions.md) | You want to know *why* the stack looks like this, or you're about to change it |
| [ROADMAP.md](ROADMAP.md) | You want to know what's done and what's next |
| [CHANGELOG.md](CHANGELOG.md) | You want to know *what* changed, and when |
| [CONTRIBUTING.md](CONTRIBUTING.md) / [AGENTS.md](AGENTS.md) | You (or an AI agent) are about to change this repo |

## Repository layout

```
agent-setup/
├── scripts/               numbered, idempotent install steps (01 system → 05 pi)
├── bin/                   everyday commands: llm-serve, langfuse, morning, daily-init
├── config/
│   ├── models.ini         llama-server model presets (one section per model)
│   ├── env.example        local overrides → ~/.config/agent-setup/env
│   └── protected-paths.example   extra no-go paths for the agent → ~/.config/agent-setup/
├── pi/                    pi config, symlinked into ~/.pi/agent by scripts/05-pi.sh
│   ├── settings.json, models.json, AGENTS.md
│   └── extensions/        guard.ts, langfuse.ts, sandbox/ (+ sandbox.json)
├── langfuse/              upstream compose file (unmodified) + localhost-only override
├── daily/                 morning-brief tool: Python package (src layout), tests, hub templates
├── wsl/                   reference .wslconfig (Windows side) and wsl.conf (distro side)
├── docs/                  setup, getting started, architecture, troubleshooting, decisions
└── ROADMAP.md · CHANGELOG.md · CONTRIBUTING.md · SECURITY.md · AGENTS.md · LICENSE
```

## Principles

1. **Free, local, open source.** No paid APIs or SaaS, and everything runs offline once downloaded.
2. **Your data and settings stay yours.** Secrets live in `~/.config/{llm,langfuse}/` and hub `.env` files (`chmod 600`). Personal values (paths, accounts, private folders) live in `~/.config/agent-setup/`. The repo holds only templates.
3. **Localhost only.** Every service binds to `127.0.0.1`, and the LLM API requires a key.
4. **On demand.** Nothing auto-starts. The model unloads after 30 minutes idle, freeing the GPU.
5. **Defense in depth for the agent.** An OS sandbox for shell commands, a guard for file tools, and the agent can't edit its own rules.
6. **Modular.** Each layer has one script, one config location and one doc section. Swapping a component touches one place.
7. **Decisions are recorded.** Every significant choice has an entry in [docs/decisions.md](docs/decisions.md).

## Evolving the stack

AI tooling moves fast, so this repo is built to change:

- **Try something new** (a model, harness or tool) next to the current one: a new `[section]` in `config/models.ini`, a new pi extension, a new `daily` source. Compare, then record the outcome as a decision.
- **Replace something** with a new decision entry that *supersedes* the old one. Never delete history.
- **Work with an AI agent on this repo:** start it in the repo root. [AGENTS.md](AGENTS.md) tells it to keep docs, decisions and the changelog in sync.

## License

[MIT](LICENSE). Third-party components keep their own licenses: llama.cpp, pi and Langfuse (core) are MIT, sandbox-runtime is Apache-2.0, and the model weights follow their model card.
