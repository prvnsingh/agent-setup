# Setup

Installs the whole stack on a Windows 11 laptop with an NVIDIA GPU. Each step is one idempotent script (safe to re-run) or a short manual action. When you're done, the [verification checklist](#verification-checklist) proves everything works.

**Requirements:** Windows 11 with an NVIDIA GPU (8 GB+ VRAM, 12 GB recommended), 32 GB RAM, ~40 GB free disk, admin rights for the WSL install and `sudo` inside Ubuntu.

## 0. Windows side (manual, once)

1. **NVIDIA driver:** install the current Windows driver. WSL uses it directly, so **never install a Linux GPU driver inside WSL**. → [CUDA on WSL guide](https://docs.nvidia.com/cuda/wsl-user-guide/index.html)
2. **WSL + Ubuntu 24.04:** run `wsl --install -d Ubuntu-24.04` in PowerShell. → [Install WSL](https://learn.microsoft.com/en-us/windows/wsl/install)
3. **WSL resources:** copy [`wsl/.wslconfig`](../wsl/.wslconfig) to `C:\Users\<you>\.wslconfig` and adjust `memory`/`processors` to your machine (leave ~8 GB for Windows). It uses NAT networking, which works everywhere. Mirrored mode is often blocked on managed laptops. → [WSL config reference](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)
4. **Distro settings:** inside Ubuntu, copy [`wsl/wsl.conf`](../wsl/wsl.conf) to `/etc/wsl.conf` and replace `YOUR_LINUX_USER` with your username. It enables systemd and keeps the Windows PATH out. Then run `wsl --shutdown` from PowerShell and reopen the terminal.
5. **Docker Desktop:** if it's installed, turn **off** its WSL integration for Ubuntu (Settings → Resources → WSL integration). Docker Engine runs inside WSL instead.

Check: `/usr/lib/wsl/lib/nvidia-smi` inside WSL shows your GPU.

## 1. Base tools (manual, once)

```bash
# mise: per-user runtimes (node, python, …). https://mise.jdx.dev
curl https://mise.run | sh
echo 'eval "$(~/.local/bin/mise activate zsh)"' >> ~/.zshrc && exec zsh   # use ~/.bashrc / bash if you prefer
mise use -g node@lts python@3.12

# uv: Python packaging for the daily tool. https://docs.astral.sh/uv/
curl -LsSf https://astral.sh/uv/install.sh | sh

# gh: GitHub CLI (optional, used by the morning brief's GitHub source). https://cli.github.com
sudo apt-get install -y gh && gh auth login

# this repo
git clone https://github.com/prvnsingh/agent-setup.git && cd agent-setup
```

## 2. Install the stack (scripts)

Run from the repo root:

| Step | Command | sudo | Time | What it does |
|---|---|---|---|---|
| 1 | `scripts/01-system-packages.sh` | yes | ~10 min | Build tools, ccache, git-lfs, CUDA toolkit from NVIDIA's **WSL-Ubuntu** repo (no driver), adds `nvcc` to PATH |
| 2 | `scripts/02-download-model.sh` | no | ~20 min | Downloads the GGUF (~17.7 GB) to `$MODELS_DIR` (default `~/models`) with the `hf` CLI. Resumable. Pick another model with `REPO=… FILE=…` |
| 3 | `scripts/03-build-llama-cpp.sh` | no | ~10 min | Clones/updates llama.cpp in `~/src/llama.cpp` and builds `llama-server`, `llama-cli` and `llama-bench` with CUDA for **your GPU's architecture** (auto-detected; override with `CUDA_ARCH=86`). Links them into `~/.local/bin` |
| 4 | `scripts/04-docker.sh` | yes | ~5 min | Docker Engine + Compose, NVIDIA Container Toolkit, bubblewrap + socat (for the sandbox). Verifies GPU access inside a container |
| 5 | `scripts/05-pi.sh` | no | ~1 min | Installs pi (`curl -fsSL https://pi.dev/install.sh \| sh`), symlinks `pi/` config into `~/.pi/agent` (backing up existing files), installs the sandbox extension's dependency |

After step 4, open a new terminal so the `docker` group membership applies.

Upstream references: [llama.cpp build docs](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md) · [Docker on Ubuntu](https://docs.docker.com/engine/install/ubuntu/) · [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) · [pi docs](https://pi.dev/docs) · [sandbox-runtime](https://www.npmjs.com/package/@anthropic-ai/sandbox-runtime)

## 3. Secrets (manual, once)

None of these files are in the repo. Keep them `chmod 600`.

```bash
# LLM API key, read by llama-server, pi and daily
mkdir -p ~/.config/llm && chmod 700 ~/.config/llm
( umask 077; echo "sk-local-$(openssl rand -hex 24)" > ~/.config/llm/api-key )

# Langfuse server secrets + pi's project keys (generated, never overwritten)
bin/langfuse init
grep INIT_USER_PASSWORD ~/.config/langfuse/server.env   # UI login: admin@local.dev / this password
```

## 4. Configure

### Local overrides (optional)
Personal, non-secret values live outside the repo in `~/.config/agent-setup/`:

```bash
mkdir -p ~/.config/agent-setup
cp config/env.example ~/.config/agent-setup/env                         # model folder, hub folders, port
cp config/protected-paths.example ~/.config/agent-setup/protected-paths # extra folders the agent must never touch
```
- **`env`** is sourced by `bin/llm-serve`, `bin/morning` and `bin/daily-init`. Set `MODELS_DIR`, `DAILY_WORK_HUB`, `DAILY_PERSONAL_HUB` and the like.
- **`protected-paths`** is read by both the guard and the sandbox. Add anything private, such as an employer's code folder or other tools' credential directories. Built-in defaults already cover `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.docker`, `~/.kube`, `~/.config/gh` and the stack's own secrets.

### Model presets (`config/models.ini`)
The shipped preset is tuned for **12 GB VRAM + 24 GB RAM**:

| Key | Meaning | Change it when |
|---|---|---|
| `model` | GGUF path. `${MODELS_DIR}` is filled in by `bin/llm-serve` | You use another model or file |
| `n-cpu-moe` | MoE layers whose experts stay in system RAM | Lower it with more VRAM (faster), raise it with less. Watch `nvidia-smi`: Windows silently spills into shared memory instead of failing |
| `ctx-size` | Context window (64K) | Lower it to save VRAM |
| `threads` | CPU threads for offloaded experts | Set to your performance-core count |

Benchmark changes with `llama-bench` ([getting-started § 5](getting-started.md#5-model-server-internals)).

### Morning briefs (optional)
```bash
bin/daily-init        # creates the work + personal hubs (default ~/daily/work, ~/daily/personal)
```
Then in each hub:
- **`profile.md`:** who you are and what you care about. Every brief uses it.
- **`config.toml`:** GitHub user/orgs/repos, Jira JQL, feed list, Outlook time zone.
- **`.env`:** Jira, Notion and Microsoft Graph tokens (`.env.example` links to where to create each).
- **Outlook only:** run `uv run --project daily daily login outlook` (one-time device login).

## 5. Start

```bash
nohup bin/llm-serve >> ~/src/llm-serve.log 2>&1 &
bin/langfuse up
```

## Verification checklist

Each line should give the stated result:

```bash
/usr/lib/wsl/lib/nvidia-smi -L                             # GPU listed
llama-server --version                                     # version line
curl -s localhost:8080/health                              # {"status":"ok"}
curl -s -H "Authorization: Bearer $(cat ~/.config/llm/api-key)" localhost:8080/v1/models | head -c 200   # lists qwen3.6-35b-a3b
curl -s localhost:3000/api/public/health                   # {"status":"OK",...}
ls -l ~/.pi/agent/extensions                               # guard.ts, langfuse.ts, sandbox, sandbox.json → symlinks into the repo
cd "$(mktemp -d)" && pi -p "Run 'echo sandbox-ok' with bash and reply with its output." </dev/null   # sandbox-ok (first run: +20 s model load)
docker run --rm --gpus all ubuntu nvidia-smi -L            # GPU visible inside containers
bin/morning --dry-run                                      # each source: N items / skipped (not configured)
```

Then open http://localhost:3000 → project **pi** → Tracing. The `pi -p` run appears as a `pi-run` trace with an `llm` generation and a `tool:bash` span. To prove the sandbox holds, run the [escape test](troubleshooting.md#testing-the-sandbox).

## Updating components

| Component | How | Then |
|---|---|---|
| llama.cpp | `scripts/03-build-llama-cpp.sh` (pulls + rebuilds) | `pkill -x llama-server`, restart `llm-serve`, check speed with `llama-bench` |
| Model | New `[section]` in `config/models.ini` + download (`REPO=… FILE=… scripts/02-download-model.sh`) | Add it to `pi/models.json`. Compare before switching the default |
| pi | `pi update self` | Re-run the verification checklist. Check that the extension APIs still match |
| Sandbox runtime | Bump the version in `pi/extensions/sandbox/package.json`, run `scripts/05-pi.sh` | Re-run the [sandbox escape test](troubleshooting.md#testing-the-sandbox) |
| Langfuse | `bin/langfuse update` (refreshes the upstream compose file + pulls), then `bin/langfuse up` | Read the release notes for ingestion changes (v4 removed the legacy API) |
| CUDA | `sudo apt-get install --only-upgrade cuda-toolkit` | Rebuild llama.cpp. **Avoid CUDA 13.2** (garbage output with IQ quants) |

Record behaviour-changing updates in [CHANGELOG.md](../CHANGELOG.md). If an update changes a choice, also record it in [decisions.md](decisions.md).
