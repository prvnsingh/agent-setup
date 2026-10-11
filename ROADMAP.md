# Roadmap

Current status and what's next. Update the status table when something lands, and move finished work into [CHANGELOG.md](CHANGELOG.md).
Last updated: 2026-10-11.

## Goals
1. **Free, local agentic coding** for personal work and Fugro contributions, without spending Claude Enterprise quota.
2. **Personal agent** that sets up the work and personal day each morning (briefs + tech radar).
3. **Geospatial R&D** with Hugging Face models on the GPU.
4. **Shareable, evolving setup**: this repo rebuilds everything and records why it changed. Secrets and data stay outside it.

## Status

| Area | State | Notes |
|---|---|---|
| WSL + CUDA 13.3 + llama.cpp | ✅ | `scripts/01`, `03`. `wsl/` holds the WSL configs |
| Model + router | ✅ | Qwen3.6-35B-A3B UD-IQ4_XS, ~20–30 tok/s, prompt cache verified |
| pi harness | ✅ | 1.1.0, config versioned in `pi/` (symlinked) |
| Guard + sandbox | ✅ | Escape tests passed 2026-10-11 |
| Langfuse tracing | ✅ | v4.56, OTLP, verified with sandboxed runs |
| Docker + NVIDIA runtime | ✅ | `scripts/04` |
| Morning briefs | 🟡 partial | GitHub, tasks and radar work. Jira, Notion and Outlook need tokens. Not scheduled yet |
| Docs + change tracking | ✅ | README, docs/, ADRs, changelog, AGENTS.md |
| Git history | ⏳ | Owner makes the first commit |
| pi workflow (skills, plan→execute) | ⏳ next | |
| Eval set | ⏳ | |
| Geo R&D environment | ⏳ | |

## Next steps (in order)

1. **First commit.** The owner commits the repo locally. Check `git status` shows no secrets or `node_modules`.
2. **pi workflow.** Write 3–6 personal skills (for example: repo onboarding, test-fix loop, PR description, geo data inspection). Make the plan→execute flow smooth (a `PLAN.md` written in high-thinking mode, then one step per fresh session). Context7 docs lookup is optional, as long as it stays free and local-friendly.
3. **Eval set.** 10 real tasks from git history, run headless 3× each, scored for pass/fail, time and tokens (traces in Langfuse). Compare pi with little-coder, and an MTP/speculative-decoding GGUF for speed. Results feed future model and harness ADRs.
4. **Morning automation.** Add Jira, Notion and Outlook tokens to the hub `.env` files, then a Windows Task Scheduler job (weekdays 08:00) that runs `wsl -d Ubuntu-24.04 -- ~/code/personal/agent-setup/bin/morning`.
5. **Geo R&D environment.** GPU containers with PyTorch + GDAL and a first Hugging Face geospatial model (segmentation or EO foundation model). The router's idle unload frees the GPU for it.
6. **Dotfiles.** Version shell, starship, fzf, bat and Windows Terminal theme config (chezmoi or a `dotfiles/` folder + script).

## Ideas / backlog
- `bin/up` / `bin/down`: start or stop the model server + Langfuse in one command, plus a status summary.
- Trace blocked tool calls (guard/sandbox denials) to Langfuse as `event` observations.
- Gondolin micro-VM profile for untrusted repos (needs QEMU + `kvm` group). See ADR-010.
- Score traces in Langfuse from eval results (the scores API still works in v4).
- Track new open-weight model releases via the radar, and re-run the eval set when one looks promising.
