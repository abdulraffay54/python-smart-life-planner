export async function api(path, options = {}) {
  const config = { ...options };
  if (config.body !== undefined && typeof config.body !== "string") {
    config.body = JSON.stringify(config.body);
    config.headers = { "Content-Type": "application/json", ...(config.headers || {}) };
  }
  const response = await fetch(path, config);
  if (!response.ok) {
    let payload = null;
    try { payload = await response.json(); } catch (_) { /* non-JSON error */ }
    const detail = payload && payload.error ? payload.error.message : response.statusText;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  if (response.status === 204) return null;
  return response.json();
}

export function formatPkr(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value ?? "");
  return `PKR ${number.toLocaleString("en-PK", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}

export function setStatus(element, message, type = "success") {
  element.textContent = message;
  element.className = `status ${type}`;
}

export function moneyTable(pairs) {
  return `<div class="table-wrap"><table><tbody>${pairs.map(([label, value]) => `<tr><th>${escapeHtml(label)}</th><td class="num">${formatPkr(value)}</td></tr>`).join("")}</tbody></table></div>`;
}
