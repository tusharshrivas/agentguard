const BASE = (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(/\/$/, "");
const KEY = "agentguard_pw";

export const getPw = () => (typeof window === "undefined" ? "" : localStorage.getItem(KEY) ?? "");
export const setPw = (v: string) => (v ? localStorage.setItem(KEY, v) : localStorage.removeItem(KEY));

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown } = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}/api${path}`, {
      method: opts.method ?? "GET",
      headers: { "content-type": "application/json", "x-admin-password": getPw() },
      body: opts.body === undefined ? undefined : JSON.stringify(opts.body),
    });
  } catch {
    throw new ApiError("Cannot reach the API. If it is hosted on a free plan, it may still be waking up. Try again in a minute.", 0);
  }
  if (!res.ok) {
    let msg = res.statusText;
    try {
      const j = await res.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail);
    } catch {}
    throw new ApiError(msg, res.status);
  }
  return res.json();
}

export const fmtArgs = (a: Record<string, unknown>) =>
  Object.entries(a ?? {}).filter(([, v]) => v !== "" && v != null).map(([k, v]) => `${k}=${v}`).join(", ");
export const when = (iso?: string) => (iso ? new Date(iso).toLocaleString() : "");
