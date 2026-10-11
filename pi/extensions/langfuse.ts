/**
 * Langfuse tracing for pi (self-hosted Langfuse v4, OTLP/HTTP JSON, no npm dependencies).
 *
 *   Langfuse session  = pi session
 *   trace             = one agent run (one prompt from you), rooted in an "agent" span
 *   generation        = one model response, with token usage incl. prompt-cache reads
 *   tool              = one tool execution
 *
 * Langfuse v4 (events_only) rejects the legacy /api/public/ingestion trace events, so spans go to
 * /api/public/otel/v1/traces using the langfuse.* attribute conventions.
 *
 * Config: ~/.config/langfuse/pi.env (chmod 600) with LANGFUSE_HOST, LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY.
 * Without it the extension does nothing. Sending is best-effort and never blocks or breaks pi.
 */
import { randomBytes } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { basename, join } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const CONFIG = join(homedir(), ".config/langfuse/pi.env");
const MAX_FIELD = 4000; // chars kept per input/output, so traces stay readable and small

function loadConfig(): Record<string, string> | undefined {
  if (!existsSync(CONFIG)) return undefined;
  const env: Record<string, string> = {};
  for (const line of readFileSync(CONFIG, "utf8").split("\n")) {
    const m = line.match(/^\s*([A-Z_]+)\s*=\s*"?([^"\n]*)"?\s*$/);
    if (m) env[m[1]] = m[2];
  }
  return env.LANGFUSE_HOST && env.LANGFUSE_PUBLIC_KEY && env.LANGFUSE_SECRET_KEY ? env : undefined;
}

const clip = (v: unknown): string => {
  const s = typeof v === "string" ? v : JSON.stringify(v) ?? "";
  return s.length > MAX_FIELD ? `${s.slice(0, MAX_FIELD)}… [${s.length - MAX_FIELD} chars truncated]` : s;
};

function textOf(message: any): string {
  return (message?.content ?? [])
    .filter((c: any) => c.type === "text")
    .map((c: any) => c.text)
    .join("\n");
}

// OTLP JSON helpers
const hex = (bytes: number) => randomBytes(bytes).toString("hex");
const nanos = (ms = Date.now()) => `${BigInt(ms) * 1_000_000n}`;
type Attrs = Record<string, string | number | string[] | undefined>;
const attributes = (a: Attrs) =>
  Object.entries(a)
    .filter(([, v]) => v !== undefined && v !== "")
    .map(([key, v]) => ({
      key,
      value: Array.isArray(v)
        ? { arrayValue: { values: v.map((s) => ({ stringValue: s })) } }
        : typeof v === "number" ? { intValue: String(v) } : { stringValue: String(v) },
    }));

export default function (pi: ExtensionAPI) {
  const cfg = loadConfig();
  if (!cfg) return;

  const auth = `Basic ${Buffer.from(`${cfg.LANGFUSE_PUBLIC_KEY}:${cfg.LANGFUSE_SECRET_KEY}`).toString("base64")}`;
  const url = `${cfg.LANGFUSE_HOST.replace(/\/$/, "")}/api/public/otel/v1/traces`;
  let spans: object[] = [];
  let warned = false;

  let run: { traceId: string; spanId: string; start: string; attrs: Attrs } | undefined;
  let generationStart: string | undefined;
  const toolStarts = new Map<string, { start: string; args: unknown }>();

  const span = (name: string, start: string, attrs: Attrs, error?: string, spanId = hex(8), parent = run?.spanId) => {
    if (!run) return;
    spans.push({
      traceId: run.traceId,
      spanId,
      ...(parent && parent !== spanId ? { parentSpanId: parent } : {}),
      name,
      kind: 1,
      startTimeUnixNano: start,
      endTimeUnixNano: nanos(),
      attributes: attributes(attrs),
      status: error !== undefined ? { code: 2, message: error } : { code: 1 },
    });
  };

  async function flush(ctx?: { ui?: { notify(msg: string, level: string): void } }) {
    if (spans.length === 0) return;
    const batch = spans;
    spans = [];
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: { Authorization: auth, "Content-Type": "application/json", "x-langfuse-ingestion-version": "4" },
        body: JSON.stringify({
          resourceSpans: [{
            resource: { attributes: attributes({ "service.name": "pi" }) },
            scopeSpans: [{ scope: { name: "pi-langfuse-extension" }, spans: batch }],
          }],
        }),
        signal: AbortSignal.timeout(5000),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
    } catch (err) {
      if (!warned) {
        warned = true;
        ctx?.ui?.notify(`Langfuse tracing unavailable (${(err as Error).message}); continuing without it`, "warning");
      }
    }
  }

  // Ends the root span (trace attributes live on it) and sends everything for this run.
  async function endRun(output: string | undefined, ctx?: any) {
    if (!run) return;
    span("pi-run", run.start, { ...run.attrs, "langfuse.observation.output": output, "langfuse.trace.output": output },
      undefined, run.spanId, undefined);
    run = undefined;
    await flush(ctx);
  }

  pi.on("before_agent_start", async (event, ctx) => {
    const input = clip(event.prompt);
    run = {
      traceId: hex(16),
      spanId: hex(8),
      start: nanos(),
      attrs: {
        "langfuse.observation.type": "agent",
        "langfuse.trace.name": "pi-run",
        "langfuse.session.id": ctx.sessionManager.getSessionId(),
        "langfuse.trace.tags": ["pi", basename(ctx.cwd)],
        "langfuse.trace.input": input,
        "langfuse.observation.input": input,
        "langfuse.trace.metadata.cwd": ctx.cwd,
        "langfuse.trace.metadata.model": ctx.model?.id,
        "langfuse.trace.metadata.provider": ctx.model?.provider,
      },
    };
    return undefined;
  });

  pi.on("message_start", async (event) => {
    if ((event.message as any).role === "assistant") generationStart = nanos();
  });

  pi.on("message_end", async (event) => {
    const m = event.message as any;
    if (m.role !== "assistant" || !run) return undefined;
    const u = m.usage ?? {};
    const toolCalls = (m.content ?? []).filter((c: any) => c.type === "toolCall")
      .map((c: any) => ({ name: c.name, arguments: c.arguments }));
    // Langfuse sums all usage keys into the total, so "input" is the uncached part only.
    const usage = {
      input: u.input ?? 0,
      output: u.output ?? 0,
      cache_read_input_tokens: u.cacheRead ?? 0,
      ...(u.reasoning !== undefined ? { reasoning: u.reasoning } : {}),
    };
    span("llm", generationStart ?? nanos(), {
      "langfuse.observation.type": "generation",
      "langfuse.observation.model.name": m.model,
      "langfuse.observation.output": clip({ text: textOf(m), toolCalls }),
      "langfuse.observation.usage_details": JSON.stringify(usage),
      "langfuse.observation.metadata.stopReason": m.stopReason,
      "langfuse.observation.metadata.thinkingLevel": m.thinkingLevel,
      "langfuse.observation.metadata.provider": m.provider,
    }, m.stopReason === "error" ? m.errorMessage ?? "error" : undefined);
    generationStart = undefined;
    return undefined;
  });

  pi.on("tool_execution_start", async (event) => {
    toolStarts.set(event.toolCallId, { start: nanos(), args: event.args });
  });

  pi.on("tool_execution_end", async (event) => {
    const started = toolStarts.get(event.toolCallId);
    toolStarts.delete(event.toolCallId);
    const result = event.result as any;
    const output = clip(Array.isArray(result?.content) ? textOf(result) : result);
    span(`tool:${event.toolName}`, started?.start ?? nanos(), {
      "langfuse.observation.type": "tool",
      "langfuse.observation.input": clip(started?.args),
      "langfuse.observation.output": output,
      "langfuse.observation.metadata.durationMs": event.durationMs,
      "langfuse.observation.metadata.parentToolCallId": event.parentToolCallId,
    }, event.isError ? output.slice(0, 200) : undefined);
  });

  pi.on("agent_end", async (event, ctx) => {
    const last = [...event.messages].reverse().find((m: any) => m.role === "assistant");
    await endRun(clip(textOf(last)), ctx);
  });

  pi.on("session_shutdown", async (_event, ctx) => {
    await endRun(undefined, ctx); // closes a run that was aborted before agent_end
    await flush(ctx);
  });
}
