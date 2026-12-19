// The ONE place the frontend talks to the backend.
// Every page calls apiGet / apiPost / apiPatch / apiDelete instead of using fetch() directly,
// so the login token and error handling are done the same way everywhere.

const TOKEN_KEY = "squadsync_token"; // localStorage key; set by the login page
export const LOGGED_OUT_EVENT = "squadsync:logged-out"; // AuthContext listens for this

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

/** The words to show for a failed request. Our backend sends one of three shapes in "detail". */
function errorMessage(detail, status) {
  if (typeof detail === "string") return detail; // a plain message
  if (detail?.message) return detail.message; // ours: { code: "already_in_cart", message: "...", ... }
  if (Array.isArray(detail)) return `Please check: ${detail.map((d) => d.msg).join("; ")}`; // FastAPI's own 422
  // No JSON at all usually means the backend is down (Vite's proxy answers with an empty error).
  return `Server problem (${status}). Is the backend running? Check its terminal.`;
}

async function request(method, path, body) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;

  let response;
  try {
    // Paths start with /api/... ; Vite forwards them to FastAPI (see vite.config.js).
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error("Can't reach the SquadSync server. Is the backend running?");
  }

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    // The hosted test site's passcode is missing or changed (backend app/site_gate.py):
    // open the passcode page, which brings us back here afterwards.
    if (detail?.code === "site_locked") {
      window.location.assign(`/site-login?next=${encodeURIComponent(window.location.pathname)}`);
    }
    // Our token is no longer valid (e.g. someone deleted squadsync.db): forget it, everywhere.
    if (response.status === 401 && token) {
      setToken(null);
      window.dispatchEvent(new Event(LOGGED_OUT_EVENT));
    }
    const error = new Error(errorMessage(detail, response.status));
    error.status = response.status;
    error.code = detail?.code; // e.g. "already_in_cart": pages check this to show the right dialog
    error.data = detail; // the full detail, e.g. error.data.current for the "Discard it?" dialog
    throw error;
  }
  return data;
}

export const apiGet = (path) => request("GET", path);
export const apiPost = (path, body = {}) => request("POST", path, body);
export const apiPatch = (path, body = {}) => request("PATCH", path, body);
export const apiDelete = (path) => request("DELETE", path);
