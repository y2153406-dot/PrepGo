/**
 * PrepGo CSRF helper for DRF session-authenticated fetch() requests.
 */
window.PrepGo = window.PrepGo || {};

window.PrepGo.getCookie = function (name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) {
    return decodeURIComponent(parts.pop().split(";").shift());
  }
  return "";
};

window.PrepGo.getCSRFToken = function () {
  return (
    window.PrepGo.getCookie("csrftoken") ||
    document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") ||
    ""
  );
};

window.PrepGo.fetchJSON = async function (url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  if (!["GET", "HEAD", "OPTIONS", "TRACE"].includes(method)) {
    const token = window.PrepGo.getCSRFToken();
    if (token) {
      headers.set("X-CSRFToken", token);
    }
  }
  if (!(options.body instanceof FormData) && options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(url, {
    credentials: "same-origin",
    ...options,
    method,
    headers,
  });
  let data = {};
  try {
    data = await response.json();
  } catch (_) {
    data = {};
  }
  if (!response.ok) {
    const message = data.error || data.detail || `Request failed (${response.status})`;
    const err = new Error(message);
    err.status = response.status;
    err.data = data;
    throw err;
  }
  return data;
};
