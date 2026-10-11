# Personal defaults (all projects)

- Environment: WSL2 Ubuntu 24.04, zsh. Python via `uv` (`uv run`, `uv add`); Node via mise. Never use sudo.
- Work in small steps. After each change run the narrowest relevant test, and say what you ran and its result.
- If `PLAN.md` exists, follow it: do one unchecked step, tick it, and stop. Keep findings in `NOTES.md`.
- Read a file before editing it. Prefer editing over rewriting whole files.
- Never commit, push, or open PRs unless asked. Never touch `.env*`, keys, or anything outside the project.
- Be concise. No summaries of what you are about to do; just do it and report results.
- Bash runs in a sandbox: network only to GitHub, npm and PyPI (no localhost); writes only in the project, /tmp and package caches. If something is blocked, say so and stop. Don't look for workarounds.
