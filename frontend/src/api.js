const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
export const BASE = `${API}/api/v1`;

export function wsUrl(slug) {
  return `${BASE.replace(/^http/, "ws")}/ws/${slug}`;
}

function messageFrom(data, status) {
  if (!data) return `Request failed (${status})`;
  if (typeof data.detail === "string") return data.detail;
  if (Array.isArray(data.detail)) {
    return data.detail.map((d) => `${(d.loc || []).slice(1).join(".")}: ${d.msg}`).join(". ");
  }
  return `Request failed (${status})`;
}

export async function api(path, { method = "GET", body, form, token, params } = {}) {
  const headers = {};
  let payload;
  if (token) headers.Authorization = `Bearer ${token}`;
  if (form) {
    payload = new URLSearchParams(form);
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const query = params ? `?${new URLSearchParams(params)}` : "";
  let res;
  try {
    res = await fetch(`${BASE}${path}${query}`, { method, headers, body: payload });
  } catch {
    throw new Error("Cannot reach the server. Is the API running?");
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const error = new Error(messageFrom(data, res.status));
    error.status = res.status;
    throw error;
  }
  return data;
}

export const money = (cents) =>
  (cents / 100).toLocaleString("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });

export const timeIn = (iso, tz) =>
  new Intl.DateTimeFormat("en-IN", { hour: "numeric", minute: "2-digit", timeZone: tz }).format(new Date(iso));

export const dateTimeIn = (iso, tz) =>
  new Intl.DateTimeFormat("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
    timeZone: tz,
  }).format(new Date(iso));
