/**
 * Cloudflare Worker for Gemma 4 Developer Agent Showcase (gemma4.lumislist.com).
 * Serves static UI from ./app/static and provides a stateless, allowlisted
 * BYOK (Bring Your Own Key) proxy at POST /api/proxy so users can run live
 * Gemini/Gemma, DeepSeek, or OpenAI tool loops directly in the browser.
 * No API keys are stored, logged, or bundled.
 */

const UPSTREAMS = {
  gemini: "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
  deepseek: "https://api.deepseek.com/v1/chat/completions",
  openai: "https://api.openai.com/v1/chat/completions",
};

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (url.pathname === "/api/proxy") {
      if (request.method === "OPTIONS") {
        return new Response(null, { status: 204 });
      }
      if (request.method !== "POST") {
        return Response.json({ error: "Method not allowed" }, { status: 405 });
      }
      const auth = request.headers.get("Authorization") || "";
      if (!auth.startsWith("Bearer ") || auth.length < 12) {
        return Response.json({ error: "Missing user API key in Authorization header." }, { status: 401 });
      }
      let body;
      try {
        body = await request.json();
      } catch {
        return Response.json({ error: "Invalid JSON body" }, { status: 400 });
      }
      const upstream = UPSTREAMS[body.provider];
      if (!upstream) {
        return Response.json({ error: `Unsupported provider: ${body.provider}` }, { status: 400 });
      }
      const payload = {
        model: body.model,
        messages: body.messages,
        tools: body.tools,
        tool_choice: body.tool_choice || "auto",
        temperature: typeof body.temperature === "number" ? body.temperature : 0.2,
        max_tokens: Math.min(Number(body.max_tokens) || 4096, 8192),
      };
      const resp = await fetch(upstream, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: auth,
        },
        body: JSON.stringify(payload),
      });
      const text = await resp.text();
      return new Response(text, {
        status: resp.status,
        headers: {
          "Content-Type": "application/json",
          "Cache-Control": "no-store",
        },
      });
    }

    return env.ASSETS.fetch(request);
  },
};
