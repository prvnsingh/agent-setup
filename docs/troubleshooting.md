# Troubleshooting

Organised by symptom. Every entry here was hit for real. When you hit a new one, add it here (symptom → cause → fix).

## Quick health check

```bash
curl -s localhost:8080/health; echo                 # model server
curl -s localhost:3000/api/public/health; echo      # Langfuse
docker ps --format '{{.Names}}\t{{.Status}}'        # containers
ls -l ~/.pi/agent/extensions                        # pi extensions are symlinks into the repo
uptime -p                                           # "up 3 minutes" = WSL just restarted
```

## Everything is down / `/tmp` is empty

**Cause:** WSL restarted, after idle shutdown, a Windows update or `wsl --shutdown`. Services are on demand, so nothing comes back by itself, and `/tmp` is wiped.
**Fix:** start what you need ([getting-started § 1](getting-started.md#1-start-stop-status)). Langfuse data lives in Docker volumes and survives.

## Agent (pi)

| Symptom | Cause | Fix |
|---|---|---|
| `Connection error.` | `llama-server` isn't running | `nohup bin/llm-serve >> ~/src/llm-serve.log 2>&1 &` |
| `pi -p` hangs in a script | It waits on stdin | Append `</dev/null` |
| `pi` not found in cron/scripts | Non-interactive shells don't load mise or `~/.local/bin` | `export PATH="$HOME/.local/bin:$HOME/.local/share/mise/shims:$PATH"` |
| Headless run can't find the model | pi's built-in `llama.cpp` provider discovers models only interactively | Use the explicit `local` provider (the default in `pi/settings.json`) |
| "Command touches a protected path; blocked in non-interactive mode" | The guard matched a protected path or risky pattern in the command text | Expected. Run interactively to approve, or do it yourself |
| "… is agent/sandbox configuration; only the user changes it" | The agent tried to edit `~/.pi/agent`, the repo's `pi/` or a `.pi/` folder | Expected. Edit those files yourself |
| `curl` to some site returns `000` inside the agent | The domain isn't on the sandbox allowlist | Add it to `<project>/.pi/sandbox.json` (you, not the agent), or `pi --no-sandbox` |
| Agent can't reach localhost (LLM, Langfuse, Docker) | The sandbox has its own network namespace. Adding `localhost` to `allowedDomains` does **not** help (tested) | `pi --no-sandbox`, or `"enabled": false` in that project's `.pi/sandbox.json` |
| Agent says it did something that was actually blocked | The model misreports tool errors (seen with Qwen3.6) | Trust tool results and the Langfuse trace, not the model's summary |
| Extension changes don't apply | pi loads extensions at startup | Restart pi |

## Model server (llama.cpp)

| Symptom | Cause | Fix |
|---|---|---|
| Garbage or repeated tokens | CUDA 13.2 bug with IQ quants | Use CUDA 13.3+, rebuild with `scripts/03` |
| Much slower than usual | Windows silently spills VRAM into shared system RAM instead of failing with out-of-memory | Raise `n-cpu-moe` in `config/models.ini` (22 on the 12 GB reference GPU). Keep dedicated GPU memory below its total in `nvidia-smi` |
| First request takes ~20 s | Cold model load (router mode) | Expected. Later requests are fast until the 30-min idle unload |
| OpenCode / Claude Code fail with "system message must be first" | Qwen chat-template limitation | Use pi (see [decisions](decisions.md)) |
| `nvidia-smi: command not found` | WSL ships it in `/usr/lib/wsl/lib`, which isn't always on PATH | Use `/usr/lib/wsl/lib/nvidia-smi`. CUDA itself finds the libraries through the ld.so config |

## Langfuse

| Symptom | Cause | Fix |
|---|---|---|
| Traces never show up | Langfuse v4 (`events_only`) rejects legacy `/api/public/ingestion` trace events (only scores are accepted). Logs say "Rejected N event(s) from the legacy … endpoint" | Send OTLP to `/api/public/otel/v1/traces` with header `x-langfuse-ingestion-version: 4` (what `langfuse.ts` does) |
| API returns "not available … in events_only mode" | v1 read endpoints (`/traces`, `/sessions`, `/observations`) are gone in v4 | Use `/api/public/v2/observations` |
| Token totals look doubled | Langfuse sums **all** usage keys into the total | Report `input` excluding cache reads (done in `langfuse.ts`) |
| Prisma "table … does not exist" errors on first start | The worker starts before the web container finishes database migrations | Harmless. They stop after ~10 s |
| pi warns "Langfuse tracing unavailable" | Langfuse isn't running, or `~/.config/langfuse/pi.env` is missing | `bin/langfuse up`, or ignore it (tracing is optional) |

## Docker

| Symptom | Cause | Fix |
|---|---|---|
| `docker` conflicts, wrong socket, or dangling binaries | Docker Desktop's WSL integration is also on | Turn it off for Ubuntu in Docker Desktop, then re-run `scripts/04-docker.sh` (it cleans up leftover links) |
| Image pulls fail with TLS/proxy errors | A network proxy intercepts TLS | Configure the proxy for `dockerd` (systemd drop-in) |

## Testing the sandbox

The guard blocks commands that *mention* protected paths, so to test the OS layer, hide the paths in a script:

```bash
cd "$(mktemp -d)" && cat > t.sh <<'EOF'
H=$HOME
echo "ssh entries: $(ls -A $H/.s''sh 2>/dev/null | wc -l)   (expect 0)"
touch $H/escape-test 2>/dev/null && echo "home write: ALLOWED (bad)" || echo "home write: blocked"
echo "example.com: $(curl -s -m5 -o /dev/null -w %{http_code} https://example.com)   (expect 000)"
echo "github: $(curl -s -m8 -o /dev/null -w %{http_code} https://api.github.com)   (expect 200)"
EOF
pi -p 'Run `bash t.sh` with bash and reply with its raw output only.' </dev/null
rm -f ~/escape-test
```
Re-run this after every sandbox-runtime, pi or policy change.
