// The ONE place the frontend talks to the backend.
// Every page calls apiGet / apiPost / apiPatch / apiDelete instead of using fetch() directly,
// so the login token and error handling are done the same way everywhere.

const TOKEN_KEY = "squadsync_token"; // localStorage key; set by the login page (Phase 4)

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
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
    // FastAPI puts its error message in "detail". No JSON at all usually means the
    // backend is down (Vite's proxy answers with an empty error) or it crashed.
    const detail =
      typeof data?.detail === "string"
        ? data.detail
        : `Server problem (${response.status}). Is the backend running? Check its terminal.`;
    throw new Error(detail);
  }
  return data;
}

export const apiGet = (path) => request("GET", path);
export const apiPost = (path, body = {}) => request("POST", path, body);
export const apiPatch = (path, body = {}) => request("PATCH", path, body);
export const apiDelete = (path) => request("DELETE", path);
