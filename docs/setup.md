# Setup from scratch

Rebuilds the whole stack on a fresh Windows 11 laptop with an NVIDIA GPU. Each step is one idempotent script (safe to re-run) or a short manual action. When you are done, the [verification checklist](#verification-checklist) proves everything works.

> Machine-specific values: the GPU architecture (`sm_89` in `scripts/03`), the model path in `config/models.ini`, `n-cpu-moe` (tuned for 12 GB VRAM) and the GitHub user in the work hub config. Change these if your hardware or account differs.

## 0. Windows side (manual, once)

1. **NVIDIA driver:** install the current Windows driver. WSL uses it directly, so **never install a Linux GPU driver inside WSL**. → [CUDA on WSL guide](https://docs.nvidia.com/cuda/wsl-user-guide/index.html)
2. **WSL + Ubuntu 24.04:** run `wsl --install -d Ubuntu-24.04` in PowerShell. → [Install WSL](https://learn.microsoft.com/en-us/windows/wsl/install)
3. **WSL resources:** copy [`wsl/.wslconfig`](../wsl/.wslconfig) to `C:\Users\<you>\.wslconfig` (24 GB RAM, 8 CPUs, NAT, DNS tunnelling, auto proxy). Mirrored networking is blocked by corporate policy here, so leave NAT. → [WSL config reference](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
4. **Distro settings:** inside Ubuntu, copy [`wsl/wsl.conf`](../wsl/wsl.conf) to `/etc/wsl.conf` (enables systemd and keeps the Windows PATH out). Then run `wsl --shutdown` from PowerShell and reopen the terminal.
5. **Docker Desktop:** if it's installed, turn **off** its WSL integration for Ubuntu (Settings → Resources → WSL integration). Docker Engine runs inside WSL instead.

Check: `nvidia-smi` inside WSL shows the GPU (it lives in `/usr/lib/wsl/lib/`).

## 1. Base tools (manual, once)

```bash
# mise: per-user runtimes (node, python, go, …). https://mise.jdx.dev
curl https://mise.run | sh
echo 'eval "$(~/.local/bin/mise activate zsh)"' >> ~/.zshrc && exec zsh
mise use -g node@lts python@3.12

# uv: Python packaging for the daily tool. https://docs.astral.sh/uv/
curl -LsSf https://astral.sh/uv/install.sh | sh

# gh: GitHub CLI, used by the morning brief. https://cli.github.com
sudo apt-get install -y gh && gh auth login
```

Clone this repo to `~/code/personal/agent-setup` and run everything below from there.

## 2. Install the stack (scripts)

| Step | Command | sudo | Time | What it does |
|---|---|---|---|---|
| 1 | `scripts/01-system-packages.sh` | yes | ~10 min | Build tools, ccache, git-lfs, CUDA toolkit from NVIDIA's **WSL-Ubuntu** repo (no driver), adds `nvcc` to PATH |
| 2 | `scripts/02-download-model.sh` | no | ~20 min | Downloads the GGUF (~17.7 GB) to `~/models/qwen3.6-35b-a3b/` with the `hf` CLI. Resumable |
| 3 | `scripts/03-build-llama-cpp.sh` | no | ~10 min | Clones/updates llama.cpp in `~/src/llama.cpp`, builds `llama-server`, `llama-cli` and `llama-bench` with CUDA for `sm_89`, links them into `~/.local/bin` |
| 4 | `scripts/04-docker.sh` | yes | ~5 min | Docker Engine + Compose, NVIDIA Container Toolkit, bubblewrap + socat (for the sandbox). Verifies GPU access inside a container |
| 5 | `scripts/05-pi.sh` | no | ~1 min | Installs pi (`curl -fsSL https://pi.dev/install.sh \| sh`), symlinks `pi/` config into `~/.pi/agent`, installs the sandbox extension's dependency |

After step 4, open a new terminal so the `docker` group membership applies.

Upstream references: [llama.cpp build docs](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md) · [Docker on Ubuntu](https://docs.docker.com/engine/install/ubuntu/) · [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) · [pi docs](https://pi.dev/docs) · [sandbox-runtime](https://www.npmjs.com/package/@anthropic-ai/sandbox-runtime)

## 3. Secrets (manual, once)

None of these files are in the repo. Each must be `chmod 600`.

```bash
# LLM API key, read by llama-server, pi and daily
mkdir -p ~/.config/llm && chmod 700 ~/.config/llm
( umask 077; echo "sk-local-$(openssl rand -hex 24)" > ~/.config/llm/api-key )

# Langfuse server secrets + pi's project keys (generated, never overwritten)
bin/langfuse init
grep INIT_USER_PASSWORD ~/.config/langfuse/server.env   # UI login: admin@local.dev / this password
```

## 4. Configure

1. **Model path:** check the `model =` line in [`config/models.ini`](../config/models.ini). It must be an absolute path to your GGUF.
2. **Morning hubs:** `bin/daily-init` creates `~/code/work/daily` and `~/code/personal/daily` from the templates, with `.env` files at `chmod 600`. Then fill in:
   - `config.toml` in each hub: GitHub user/orgs/repos, Jira JQL, feed list.
   - `.env` in each hub: Jira, Notion and Microsoft Graph tokens (links to create each are in `.env.example`).
   - Outlook only: `uv run --project daily daily login outlook` (one-time device login).
3. **Optional:** theme (Catppuccin Mocha for Windows Terminal, starship, fzf, bat). It's cosmetic and not scripted.

## 5. Start

```bash
nohup bin/llm-serve >> ~/src/llm-serve.log 2>&1 &
bin/langfuse up
```

## Verification checklist

Run these in order. Each line should give the stated result.

```bash
nvidia-smi -L                                              # GPU listed
llama-server --version                                     # version line
curl -s localhost:8080/health                              # {"status":"ok"}
curl -s -H "Authorization: Bearer $(cat ~/.config/llm/api-key)" localhost:8080/v1/models | head -c 200   # lists qwen3.6-35b-a3b
curl -s localhost:3000/api/public/health                   # {"status":"OK",...}
ls -l ~/.pi/agent/extensions                               # guard.ts, langfuse.ts, sandbox, sandbox.json → symlinks into the repo
cd "$(mktemp -d)" && pi -p "Run 'echo sandbox-ok' with bash and reply with its output." </dev/null   # sandbox-ok (first run: +20 s model load)
docker run --rm --gpus all ubuntu nvidia-smi -L            # GPU visible inside containers
bin/morning --dry-run                                      # each source: N items / skipped (not configured)
```

Then open http://localhost:3000 → project **pi** → Tracing. The `pi -p` run above appears as a `pi-run` trace with an `llm` generation and a `tool:bash` span.

## Updating components

| Component | How | Then |
|---|---|---|
| llama.cpp | `scripts/03-build-llama-cpp.sh` (pulls + rebuilds) | Restart `llm-serve`, check speed with `llama-bench` |
| Model | New `[section]` in `config/models.ini` + download | Add it to `pi/models.json`. Compare on the eval set before switching the default |
| pi | `pi update self` | Re-run the verification checklist. Check that the extension APIs still match |
| Sandbox runtime | Bump the version in `pi/extensions/sandbox/package.json`, run `scripts/05-pi.sh` | Re-run the sandbox escape tests ([troubleshooting](troubleshooting.md#testing-the-sandbox)) |
| Langfuse | `bin/langfuse update` (refreshes the upstream compose file + pulls) then `bin/langfuse up` | Check the release notes for breaking ingestion changes (v4 removed the legacy API) |
| CUDA | `sudo apt-get install --only-upgrade cuda-toolkit` | Rebuild llama.cpp. **Avoid CUDA 13.2** (garbage output with IQ quants) |

Record every update that changes behaviour in [CHANGELOG.md](../CHANGELOG.md). If it changes a choice, also record it in [decisions.md](decisions.md).
