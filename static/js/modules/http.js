/**
 * Requêtes vers le serveur : jeton CSRF (lu dans la balise meta, le cookie
 * CSRF étant HttpOnly) et en-tête X-Requested-With pour les réponses partielles.
 */

export function csrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.content : "";
}

export function isSameOrigin(url) {
  try {
    return new URL(url, window.location.href).origin === window.location.origin;
  } catch {
    return false;
  }
}

export async function request(url, { method = "GET", body = null, accept = "text/html", headers = {} } = {}) {
  if (!isSameOrigin(url)) {
    throw new Error("Requête refusée : adresse externe.");
  }
  const finalHeaders = {
    "X-Requested-With": "XMLHttpRequest",
    Accept: accept,
    ...headers,
  };
  if (method !== "GET" && method !== "HEAD") {
    finalHeaders["X-CSRFToken"] = csrfToken();
  }
  return fetch(url, {
    method,
    body,
    headers: finalHeaders,
    credentials: "same-origin",
    redirect: "follow",
  });
}

export async function fetchJSON(url, options = {}) {
  const response = await request(url, { ...options, accept: "application/json" });
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  return { ok: response.ok, status: response.status, data };
}
