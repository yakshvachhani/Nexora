/**
 * Unified API helper that uses Member 1's context.apiFetch when mounted,
 * and falls back cleanly to standard fetch in standalone dev mode.
 * Always tracks AbortControllers so unmount() cancels in-flight requests.
 */

export function createApiClient(context) {
  const controllers = new Set();
  const marketBase = (
    context?.apiBase?.market ||
    `${window.location.origin}/api/v1/market`
  ).replace(/\/+$/, "");

  async function request(path, options = {}) {
    const url = path.startsWith("http") ? path : `${marketBase}${path.startsWith("/") ? "" : "/"}${path}`;
    const controller = new AbortController();
    controllers.add(controller);
    const merged = { ...options, signal: controller.signal };

    try {
      if (typeof context?.apiFetch === "function") {
        const envelope = await context.apiFetch(url, merged);
        // Handle both envelope {success, data, meta} and unwrapped data defensively
        if (envelope && typeof envelope === "object" && "data" in envelope && "success" in envelope) {
          return envelope;
        }
        return { success: true, data: envelope, meta: {} };
      }

      const headers = new Headers(merged.headers || {});
      if (merged.body && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
      }
      const resp = await fetch(url, { ...merged, headers });
      const json = await resp.json().catch(() => null);
      if (!resp.ok || (json && json.success === false)) {
        const err = new Error(json?.error?.message || `HTTP ${resp.status}`);
        err.status = resp.status;
        err.code = json?.error?.code || "API_ERROR";
        throw err;
      }
      return json;
    } finally {
      controllers.delete(controller);
    }
  }

  function abortAll() {
    for (const c of controllers) {
      try { c.abort(); } catch (_e) { /* noop */ }
    }
    controllers.clear();
  }

  return { marketBase, request, abortAll };
}
