# Getting started

Copy-paste commands for using the stack day to day: the model server, the agent, tracing and morning briefs. Run them from the repo root (`cd agent-setup`) unless noted. Setup is in [setup.md](setup.md), and fixes are in [troubleshooting.md](troubleshooting.md).

## 1. Start, stop, status

Nothing starts by itself, and a WSL restart stops everything. Start what you need:

| Action | Command |
|---|---|
| Start model server | `nohup bin/llm-serve >> ~/src/llm-serve.log 2>&1 &` |
| Is it up? | `curl -s localhost:8080/health` → `{"status":"ok"}` |
| Is the model loaded? | `curl -s -H "Authorization: Bearer $(cat ~/.config/llm/api-key)" localhost:8080/v1/models \| grep -o '"value":"[a-z]*"'` |
| Stop model server | `pkill -x llama-server` |
| Start Langfuse | `bin/langfuse up` (UI ready in ~15 s) |
| Langfuse status | `bin/langfuse status` |
| Stop Langfuse (keeps data) | `bin/langfuse down` |
| GPU memory | `/usr/lib/wsl/lib/nvidia-smi --query-gpu=memory.used,memory.total --format=csv` |

The model loads on the first request (~20 s) and unloads after 30 min idle, which frees the GPU. Change the timeout with `SLEEP_IDLE=600 bin/llm-serve`.

## 2. Working with the agent (pi)

### Everyday use
```bash
cd ~/projects/my-project
pi                                   # interactive session in this project
pi "explain the structure of this repo"   # start with a first message
pi -c                                # continue the last session here
pi -r                                # pick an older session to resume
pi --thinking high                   # harder problems (levels: off, minimal, low [default], medium, high, xhigh, max)
pi --no-session                      # throwaway session, nothing saved
```

Inside a session:
- `/sandbox`: show the active sandbox policy
- `!<command>`: run a shell command yourself (also sandboxed)
- `/`: list every command (model picker, sessions, settings…)

### Headless (scripts, cron, evals)
```bash
pi -p "summarise the TODOs in this repo" </dev/null            # always redirect stdin, or it waits
pi -p --mode json "list the test files" </dev/null > out.jsonl  # machine-readable event stream
pi --tools read,grep,find,ls -p "review src/ for bugs" </dev/null  # read-only review: no bash, no writes
pi --export ~/.pi/agent/sessions/<project>/<session>.jsonl         # export a saved session to HTML
```
In headless mode, risky commands the guard would ask about are **blocked** (there's nobody to ask).

### Plan → execute workflow
Global `pi/AGENTS.md` tells pi: *if `PLAN.md` exists, do one unchecked step, tick it, and stop.*
1. `pi --thinking high "write PLAN.md with small checkbox steps for: <goal>"`
2. Review and edit `PLAN.md` yourself.
3. Repeat `pi "next step"` in **fresh** sessions (short context = fast and accurate) until every box is ticked.

### Sandbox: what the agent can and can't do
| | Allowed | Blocked |
|---|---|---|
| Network (bash) | GitHub, npm, PyPI | Everything else, including localhost (LLM, Langfuse, Docker) |
| Writes (bash) | The project folder, `/tmp`, `~/.npm`, `~/.cache` | Everything else. `.env*`, keys, `.git/hooks` and `.pi/` even inside the project |
| Reads | Most of the system | `~/.ssh`, `~/.aws`, `~/.gnupg`, `~/.docker`, `~/.config/{gh,llm,langfuse}`, `~/.claude`, pi `auth.json`, plus your `~/.config/agent-setup/protected-paths` (they show up empty) |
| Agent config | Read | Write/edit of `~/.pi/agent/**`, the repo's `pi/` and `.pi/` folders |

If a project needs more, the **user** creates `<project>/.pi/sandbox.json`, which is merged over the global policy. For example:
```json
{ "network": { "allowedDomains": ["github.com", "*.github.com", "registry.npmjs.org", "pypi.org", "files.pythonhosted.org", "huggingface.co", "*.hf.co"] } }
```
Lists replace the global list, so include everything you need. To bypass the sandbox for one session, on purpose: `pi --no-sandbox`.

## 3. Observability (Langfuse)

### The UI
Open **http://localhost:3000** and log in as `admin@local.dev`. The password is in `grep INIT_USER_PASSWORD ~/.config/langfuse/server.env`.

| Where | What you see |
|---|---|
| Tracing → Traces | One `pi-run` per prompt: input, final answer, duration, total tokens |
| A trace's timeline | `llm` generations (model output, tool calls, token usage) and `tool:*` spans (args, output, errors) |
| Tracing → Sessions | All runs of one pi session together |
| Generation → usage | `input` (uncached), `cache_read_input_tokens` (prompt cache hits), `output`, `reasoning` |

A healthy multi-turn session shows `cache_read_input_tokens` ≫ `input` on later generations, which means the prompt cache is working.

### Logs
```bash
bin/langfuse logs                    # follow all containers (Ctrl+C to stop)
bin/langfuse logs langfuse-web       # UI/API: ingestion warnings and auth errors show up here
bin/langfuse logs langfuse-worker    # background processing
docker logs --since 10m langfuse-langfuse-web-1 2>&1 | grep -iE 'warn|error'   # recent problems only
```

### API (scripting)
```bash
set -a; . ~/.config/langfuse/pi.env; set +a
curl -s -u "$LANGFUSE_PUBLIC_KEY:$LANGFUSE_SECRET_KEY" \
  "$LANGFUSE_HOST/api/public/v2/observations?limit=20&fields=core,usage" | python3 -m json.tool | less
```
In v4, use the `/api/public/v2/*` endpoints. The v1 `/traces` and `/sessions` endpoints return "not available in events_only mode".

## 4. Morning briefs

```bash
bin/morning                          # all jobs: work brief, personal brief, radar
bin/morning --only radar             # just one (work, personal, radar)
bin/morning --dry-run                # sync sources, show counts, no LLM
bin/morning --force                  # rewrite today's briefs
```
Output: `<work hub>/briefs/<date>.md`, `<personal hub>/briefs/<date>.md` and `<personal hub>/radar/<date>.md` (hubs default to `~/daily/work` and `~/daily/personal`). Logs: `~/.local/state/daily/morning-<date>.log`.

Sources that aren't configured are skipped. Fill in the hub `.env` and `config.toml` to enable them (see [setup.md § Configure](setup.md#4-configure)).

## 5. Model server internals

```bash
tail -f ~/src/llm-serve.log                      # requests, load/unload, prompt-cache reuse (look for f_keep)
grep -E 'eval time|prompt eval' ~/src/llm-serve.log | tail -4   # tok/s for recent requests
llama-bench -m "${MODELS_DIR:-$HOME/models}"/qwen3.6-35b-a3b/*.gguf -ngl 99 --n-cpu-moe 22 -fa on   # raw speed benchmark (stop llm-serve first)
```
Presets live in `config/models.ini`. Restart `llm-serve` after editing it.

## 6. Daily routine (suggested)

```bash
cd agent-setup
nohup bin/llm-serve >> ~/src/llm-serve.log 2>&1 &
bin/morning                  # read briefs while you get coffee
bin/langfuse up              # only when you want to inspect agent runs
```
