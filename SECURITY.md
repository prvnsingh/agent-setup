# Security policy

This project runs an AI agent that can execute commands on your machine, so security issues matter.

## Reporting a vulnerability
Please **don't open a public issue**. Use GitHub's private vulnerability reporting instead (repository → *Security* → *Report a vulnerability*). Include steps to reproduce and the affected component. You'll get an answer within a week.

## In scope
- Sandbox escapes: a bash command run by the agent reading a denied path, writing outside the allowed paths, or reaching a non-allowlisted host.
- Guard bypasses: a file tool reading a protected path or editing agent configuration.
- Services reachable from outside `127.0.0.1`, or secrets written into the repo, logs or traces.

## Out of scope
- Vulnerabilities in upstream projects (llama.cpp, pi, sandbox-runtime, Langfuse, bubblewrap). Report those upstream. Issues in how this repo *configures* them are in scope.
- Attacks that need the user to run `pi --no-sandbox` or to disable the guard.

## Known limitations
These are documented, accepted trade-offs ([ADR-010](docs/decisions.md#adr-010-agent-sandbox-official-bash-sandbox--guard)):
- pi's file tools run outside the OS sandbox and are covered by a pattern-based guard.
- The sandbox can't reach host localhost.
- The model can misreport blocked actions as successful.
