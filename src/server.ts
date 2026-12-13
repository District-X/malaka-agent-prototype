import { Agent, routeAgentRequest } from "agents";

// Prototipe agent gratis Cloudflare dengan gerbang wajib skill cloudflare_agents:
// auth sebelum routing, strip header props klien, validator state + cap ukuran,
// satu instance tetap, tanpa CORS, tanpa secret di state.

interface Env {
  MalakaAgent: DurableObjectNamespace;
  AGENT_TOKEN: string; // secret binding: wrangler secret put AGENT_TOKEN
}

type AgentState = { count: number; notes: string[] };

const MAX_COUNT = 1_000_000;
const MAX_NOTES = 50;
const MAX_NOTE_CHARS = 280;
const INSTANCE = "malaka"; // satu agent untuk pemilik; nama URL tidak dipercaya

function timingSafeEqual(a: string, b: string): boolean {
  const enc = new TextEncoder();
  const ab = enc.encode(a);
  const bb = enc.encode(b);
  if (ab.length !== bb.length) return false;
  let diff = 0;
  for (let i = 0; i < ab.length; i++) diff |= ab[i] ^ bb[i];
  return diff === 0;
}

function authorize(request: Request, env: Env, route: { name: string }) {
  // Nama instance dikunci; nama lain ditolak walau token benar.
  if (route.name !== INSTANCE) return new Response("Not found", { status: 404 });
  const header = request.headers.get("authorization") ?? "";
  const token = header.startsWith("Bearer ") ? header.slice(7) : "";
  if (!env.AGENT_TOKEN || !timingSafeEqual(token, env.AGENT_TOKEN)) {
    return new Response("Unauthorized", { status: 401 });
  }
  // Header props internal tidak boleh berasal dari klien (temuan audit).
  const clean = new Request(request);
  clean.headers.delete("x-agents-lifecycle-props");
  return clean;
}

export class MalakaAgent extends Agent<Env, AgentState> {
  initialState: AgentState = { count: 0, notes: [] };

  validateStateChange(next: AgentState, source: unknown) {
    if (source !== "server") throw new Error("state hanya ditulis server");
    if (!Number.isInteger(next.count) || next.count < 0 || next.count > MAX_COUNT)
      throw new Error("count di luar batas");
    if (!Array.isArray(next.notes) || next.notes.length > MAX_NOTES)
      throw new Error("notes di luar batas");
    for (const n of next.notes)
      if (typeof n !== "string" || n.length > MAX_NOTE_CHARS)
        throw new Error("note tidak valid");
  }

  async onRequest(request: Request): Promise<Response> {
    const url = new URL(request.url);
    const json = (data: unknown, status = 200) =>
      new Response(JSON.stringify(data), {
        status,
        headers: { "content-type": "application/json" },
      });

    if (request.method === "GET" && url.pathname.endsWith("/state")) {
      return json(this.state);
    }
    if (request.method === "POST" && url.pathname.endsWith("/increment")) {
      const count = Math.min(this.state.count + 1, MAX_COUNT);
      this.setState({ ...this.state, count });
      return json({ count });
    }
    if (request.method === "POST" && url.pathname.endsWith("/note")) {
      const body = (await request.json().catch(() => null)) as { text?: unknown } | null;
      const text = typeof body?.text === "string" ? body.text.trim() : "";
      if (!text || text.length > MAX_NOTE_CHARS)
        return json({ error: "text 1-280 karakter" }, 400);
      if (this.state.notes.length >= MAX_NOTES)
        return json({ error: "notes penuh (maks 50)" }, 409);
      this.setState({ ...this.state, notes: [...this.state.notes, text] });
      return json({ notes: this.state.notes.length });
    }
    return json({ error: "not found" }, 404);
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === "/") {
      return new Response("malaka-agent-prototype: hidup. Endpoint agent butuh Bearer token.", {
        headers: { "content-type": "text/plain; charset=utf-8" },
      });
    }
    return (
      (await routeAgentRequest(request, env, {
        onBeforeConnect: (req, route) => authorize(req, env, route),
        onBeforeRequest: (req, route) => authorize(req, env, route),
      })) ?? new Response("Not found", { status: 404 })
    );
  },
};
