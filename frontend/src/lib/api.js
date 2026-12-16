const STORAGE_SERVER_KEY = "tg_api_url";

export function normalizeApiBase(rawUrl) {
  const cleaned = String(rawUrl || "").trim().replace(/\/+$/, "");
  if (!cleaned) return "";
  return cleaned.endsWith("/api") ? cleaned : `${cleaned}/api`;
}

export function getDefaultApiBase() {
  if (import.meta.env.VITE_API_URL) {
    return normalizeApiBase(import.meta.env.VITE_API_URL);
  }
  if (typeof window !== "undefined") {
    const { protocol, port, origin } = window.location;
    // When served directly by the Python FastAPI backend or deployed on a web domain
    if (
      (protocol === "http:" || protocol === "https:") &&
      port !== "5173" &&
      port !== "4173"
    ) {
      return `${origin}/api`;
    }
  }
  return "http://localhost:8000/api";
}

export function getApiBase() {
  const saved =
    typeof localStorage !== "undefined"
      ? localStorage.getItem(STORAGE_SERVER_KEY)
      : "";
  return saved ? normalizeApiBase(saved) : getDefaultApiBase();
}

export function getServerUrlDisplay() {
  const base = getApiBase();
  return base.replace(/\/api$/, "");
}

export function setServerUrl(url) {
  const normalized = normalizeApiBase(url);
  if (normalized) {
    localStorage.setItem(STORAGE_SERVER_KEY, normalized);
  } else {
    localStorage.removeItem(STORAGE_SERVER_KEY);
  }
}

export function resetServerUrl() {
  localStorage.removeItem(STORAGE_SERVER_KEY);
}

export function detectPlatform() {
  if (typeof window === "undefined") return "Web";
  if (window.desktopBridge?.isDesktop) {
    return window.desktopBridge.platform === "darwin"
      ? "macOS Desktop"
      : window.desktopBridge.platform === "win32"
        ? "Windows Desktop"
        : "Desktop App";
  }
  if (window.Capacitor?.isNativePlatform?.()) {
    const p = window.Capacitor.getPlatform?.();
    return p === "ios" ? "iPhone / iPad" : p === "android" ? "Android App" : "Mobile App";
  }
  const ua = navigator.userAgent || "";
  const isStandalone =
    window.matchMedia?.("(display-mode: standalone)").matches ||
    window.navigator.standalone === true;
  if (/iPhone|iPad|iPod/i.test(ua)) return isStandalone ? "iOS PWA" : "iPhone Safari";
  if (/Android/i.test(ua)) return isStandalone ? "Android PWA" : "Android Web";
  if (/Mac/i.test(ua)) return isStandalone ? "macOS PWA" : "macOS Web";
  if (/Win/i.test(ua)) return isStandalone ? "Windows PWA" : "Windows Web";
  return "Web App";
}

export function token() {
  return localStorage.getItem("tg_token");
}

export async function api(path, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  if (token()) headers.Authorization = `Bearer ${token()}`;
  const r = await fetch(`${getApiBase()}${path}`, { ...options, headers });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    throw new Error(data.message || data.detail?.message || "Request failed");
  }
  return data;
}

export async function checkServerHealth(customBaseUrl) {
  const base = customBaseUrl ? normalizeApiBase(customBaseUrl) : getApiBase();
  const r = await fetch(`${base}/health`);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    throw new Error(data.message || "Health check failed");
  }
  return data;
}

export async function apiDownload(path, filename) {
  const headers = {};
  if (token()) headers.Authorization = `Bearer ${token()}`;
  const r = await fetch(`${getApiBase()}${path}`, { headers });
  if (!r.ok) {
    const data = await r.json().catch(() => ({}));
    throw new Error(data.message || "Download failed");
  }
  const blob = await r.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export const saveAuth = (authToken, user) => {
  localStorage.setItem("tg_token", authToken);
  localStorage.setItem("tg_user", JSON.stringify(user));
};

export const currentUser = () => {
  try {
    return JSON.parse(localStorage.getItem("tg_user") || "null");
  } catch {
    return null;
  }
};

export const logout = () => {
  localStorage.removeItem("tg_token");
  localStorage.removeItem("tg_user");
};
