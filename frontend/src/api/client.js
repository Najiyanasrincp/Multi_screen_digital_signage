const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

function getToken() {
  return localStorage.getItem("access_token");
}

export async function api(path, { method = "GET", body, formData, token } = {}) {
  const headers = {};
  const auth = token ?? getToken();
  if (auth) headers.Authorization = `Bearer ${auth}`;

  let payload = body;
  if (formData) {
    payload = formData;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  const res = await fetch(`${API_URL}${path}`, {
    method,
    headers,
    body: payload,
  });

  let data = null;
  const text = await res.text();
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = { error: { code: "PARSE_ERROR", message: text } };
    }
  }

  if (!res.ok) {
    const err = new Error(data?.error?.message || `Request failed (${res.status})`);
    err.code = data?.error?.code || "REQUEST_FAILED";
    err.status = res.status;
    err.data = data;
    throw err;
  }

  return data;
}

export function mediaUrl(path) {
  if (!path) return "";
  if (path.startsWith("http://") || path.startsWith("https://") || path.startsWith("blob:")) {
    return path;
  }
  const base = (import.meta.env.VITE_API_URL || "http://localhost:8000/api").replace(/\/api\/?$/, "");
  return `${base}${path.startsWith("/") ? path : `/${path}`}`;
}

export function wsUrl(screenCode) {
  const base = import.meta.env.VITE_WS_URL || "ws://localhost:8000";
  return `${base.replace(/\/$/, "")}/ws/screens/${screenCode}/`;
}

export { API_URL };