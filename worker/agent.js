// Cloudflare Worker: lets the Sunny concierge talk to Claude without exposing your API key.
// Deploy: `npx wrangler deploy worker/agent.js --name sunny-agent`, then `npx wrangler secret put ANTHROPIC_API_KEY`.
// Paste the worker URL into AGENT_URL at the top of concierge/index.html.
const ORIGINS = ["https://zerex77.github.io"];
const MODEL = "claude-haiku-5-5"; // fast + cheap; use claude-sonnet-5-5 for smarter planning
export default {
  async fetch(req, env) {
    const origin = req.headers.get("origin") || "";
    const cors = { "access-control-allow-origin": ORIGINS.includes(origin) ? origin : ORIGINS[0], "access-control-allow-headers": "content-type", "access-control-allow-methods": "POST, OPTIONS" };
    if (req.method === "OPTIONS") return new Response(null, { headers: cors });
    if (req.method !== "POST" || !ORIGINS.includes(origin)) return new Response("no", { status: 403, headers: cors });
    const { system, messages, tools } = await req.json();
    if (!Array.isArray(messages) || messages.length > 40) return new Response("bad request", { status: 400, headers: cors });
    const r = await fetch("https://api.anthropic.com/v1/messages", {
      method: "POST",
      headers: { "content-type": "application/json", "x-api-key": env.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01" },
      body: JSON.stringify({ model: MODEL, max_tokens: 600, system: String(system).slice(0, 4000), messages, tools }),
    });
    return new Response(await r.text(), { status: r.status, headers: { ...cors, "content-type": "application/json" } });
  },
};
