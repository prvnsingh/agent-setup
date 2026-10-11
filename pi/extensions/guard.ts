/**
 * Guard: keep the personal agent away from secrets and work data.
 *
 * - read/write/edit/grep/find/ls on protected paths are blocked outright.
 * - bash commands that look destructive, publish something, or touch protected paths need confirmation
 *   (blocked when there is no UI, e.g. print/JSON mode).
 * This is a tripwire, not a sandbox: bash can still reach anything the user can. OS isolation comes from
 * the sandbox extension.
 */
import { existsSync, realpathSync } from "node:fs";
import { homedir } from "node:os";
import { basename, dirname, resolve } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const HOME = homedir();
const PROTECTED_DIRS = [
  ".ssh", ".aws", ".gnupg", ".config/gh", ".config/llm", ".config/langfuse", ".pi/agent/auth.json",
  ".claude", ".claude-personal", ".docker", "code/work",
].map((p) => resolve(HOME, p));
const SECRET_FILE = /^\.env(\..+)?$|\.pem$|\.key$|^id_(rsa|ed25519)/;
const SAFE_ENV = /\.(example|sample|template)$/;

const RISKY_BASH = [
  /\brm\s+-[a-z]*r/i, /\bsudo\b/, /\bchmod\b.*\b777\b/, /\bgit\s+push\b/, /\bgit\s+reset\s+--hard\b/,
  /\bgh\s+(pr|issue|release|repo)\s+(create|merge|close|delete|comment)/, /\bnpm\s+publish\b/,
  /\b(curl|wget)\b[^|]*\|\s*(ba|z)?sh\b/, /\bdocker\s+(rm|rmi|system\s+prune)\b/, />\s*\/dev\/sd/,
];

function isProtected(path: string, cwd: string): boolean {
  const full = resolve(cwd, path.replace(/^~(?=\/|$)/, HOME));
  const name = basename(full);
  if (SECRET_FILE.test(name) && !SAFE_ENV.test(name)) return true;
  return PROTECTED_DIRS.some((d) => full === d || full.startsWith(`${d}/`));
}

// The agent may read its own config but never change it: write/edit run outside the OS sandbox, so editing
// sandbox.json, guard.ts or a project's .pi/sandbox.json would let it switch off its own protection.
// ~/.pi/agent files are symlinks into the agent-setup repo, so protect the real folder too.
const AGENT_DIR = resolve(HOME, ".pi/agent");
const SELF_ROOTS = [AGENT_DIR, ...(existsSync(`${AGENT_DIR}/AGENTS.md`) ? [dirname(realpathSync(`${AGENT_DIR}/AGENTS.md`))] : [])];
const real = (p: string) => { try { return realpathSync(p); } catch { return p; } };

function isSelfConfig(path: string, cwd: string): boolean {
  const full = resolve(cwd, path.replace(/^~(?=\/|$)/, HOME));
  return [full, real(full)].some((p) => SELF_ROOTS.some((r) => p === r || p.startsWith(`${r}/`)) || /(^|\/)\.pi(\/|$)/.test(p));
}

function mentionsProtected(command: string): boolean {
  return PROTECTED_DIRS.some((d) => command.includes(d) || command.includes(d.replace(HOME, "~")))
    || /(^|[\s/'"])\.env(\.[a-z]+)?(\s|$|['"])/.test(command);
}

export default function (pi: ExtensionAPI) {
  pi.on("tool_call", async (event, ctx) => {
    const input = event.input as Record<string, unknown>;

    if (["read", "write", "edit", "grep", "find", "ls"].includes(event.toolName)) {
      const path = (input.path ?? input.file_path ?? ".") as string;
      if (isProtected(path, ctx.cwd)) {
        return { block: true, reason: `"${path}" is protected (secrets or work data) and off-limits to this agent` };
      }
      if (["write", "edit"].includes(event.toolName) && isSelfConfig(path, ctx.cwd)) {
        return { block: true, reason: `"${path}" is agent/sandbox configuration; only the user changes it` };
      }
      return undefined;
    }

    if (event.toolName === "bash") {
      const command = String(input.command ?? "");
      const why = mentionsProtected(command) ? "touches a protected path"
        : RISKY_BASH.some((p) => p.test(command)) ? "is destructive or publishes something" : null;
      if (!why) return undefined;
      if (!ctx.hasUI) return { block: true, reason: `Command ${why}; blocked in non-interactive mode` };
      const choice = await ctx.ui.select(`⚠️  This command ${why}:\n\n  ${command}\n\nAllow?`, ["No", "Yes"]);
      return choice === "Yes" ? undefined : { block: true, reason: "Blocked by user" };
    }
    return undefined;
  });
}
