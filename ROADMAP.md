# Roadmap

Current status and what's next. Update the status table when something lands, and record finished work in [CHANGELOG.md](CHANGELOG.md).
Last updated: 2026-10-11.

## Goals
1. **Free, local agentic coding** for personal projects and open-source contributions, without spending paid AI quota.
2. **Personal agent** that sets up the work and personal day each morning (briefs + tech radar).
3. **Geospatial R&D** with Hugging Face models on the GPU.
4. **Open-source, evolving setup**: anyone with a similar laptop can rebuild it from this repo, and the repo records why it changed. Secrets, data and personal settings stay outside it.

## Status

| Area | State | Notes |
|---|---|---|
| WSL + CUDA 13.3 + llama.cpp | ✅ | `scripts/01`, `03`. `wsl/` holds the WSL configs |
| Model + router | ✅ | Qwen3.6-35B-A3B UD-IQ4_XS, ~20–30 tok/s, prompt cache verified |
| pi harness | ✅ | 1.1.0, config versioned in `pi/` (symlinked) |
| Guard + sandbox | ✅ | Escape tests passed 2026-10-11 |
| Langfuse tracing | ✅ | v4.56, OTLP, verified with sandboxed runs |
| Docker + NVIDIA runtime | ✅ | `scripts/04` |
| Morning briefs | 🟡 | GitHub, tasks and RSS radar verified with live data. Jira, Notion and Outlook are implemented and unit-tested, but not yet verified against live accounts. No scheduler yet |
| Docs, CI, decision log | ✅ | |
| pi workflow (skills, plan→execute) | ⏳ next | |
| Eval set | ⏳ | |
| Geo R&D environment | ⏳ | |

## Next steps (in order)

1. **pi workflow.** Write 3–6 personal skills (for example: repo onboarding, test-fix loop, PR description, data inspection). Make the plan→execute flow smooth (a `PLAN.md` written in high-thinking mode, then one step per fresh session). Context7 docs lookup is optional, as long as it stays free and local-friendly.
2. **Eval set.** 10 real tasks from git history, run headless 3× each, scored for pass/fail, time and tokens (traces in Langfuse). Compare pi with little-coder, and an MTP/speculative-decoding GGUF for speed. Results feed future model and harness ADRs.
3. **Morning automation.** Verify Jira, Notion and Outlook against live accounts, then document a Windows Task Scheduler job (weekdays 08:00) that runs `wsl -d Ubuntu-24.04 -- <repo>/bin/morning`.
4. **Geo R&D environment.** GPU containers with PyTorch + GDAL and a first Hugging Face geospatial model (segmentation or EO foundation model). The router's idle unload frees the GPU for it.
5. **Dotfiles.** Version shell, starship, fzf, bat and Windows Terminal theme config (chezmoi or a `dotfiles/` folder + script).

## Ideas / backlog
- `bin/up` / `bin/down`: start or stop the model server + Langfuse in one command, plus a status summary.
- Trace blocked tool calls (guard/sandbox denials) to Langfuse as `event` observations.
- Gondolin micro-VM profile for untrusted repos (needs QEMU + `kvm` group). See ADR-010.
- Score traces in Langfuse from eval results (the scores API still works in v4).
- Track new open-weight model releases via the radar, and re-run the eval set when one looks promising.
