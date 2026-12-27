/**
 * Indian localization & formatting helpers (INR, tabular numbers, IST timestamps).
 */

export function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function fmtINR(val, decimals = 2) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
  const num = Number(val);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(num);
}

export function fmtNum(val, decimals = 2) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
  return new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  }).format(Number(val));
}

export function fmtInt(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
  return new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 }).format(Number(val));
}

export function fmtCompactVolume(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
  const n = Number(val);
  if (n >= 1e7) return `${(n / 1e7).toFixed(2)} Cr`;
  if (n >= 1e5) return `${(n / 1e5).toFixed(2)} L`;
  if (n >= 1e3) return `${(n / 1e3).toFixed(1)} K`;
  return String(Math.round(n));
}

export function fmtPct(val, showSign = true) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
  const n = Number(val);
  const sign = showSign && n > 0 ? "+" : "";
  return `${sign}${n.toFixed(2)}%`;
}

export function fmtMoneyByCurrency(val, currency = "INR", decimals = 2) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "N/A";
  const c = (currency || "INR").toUpperCase();
  if (c === "INR") return fmtINR(val, decimals);
  if (c === "USD") {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    }).format(Number(val));
  }
  if (c === "JPY") return `¥${fmtNum(val, 0)}`;
  return `${c} ${fmtNum(val, decimals)}`;
}

export function fmtIST(isoStr) {
  if (!isoStr) return "N/A";
  const dt = new Date(isoStr);
  if (Number.isNaN(dt.getTime())) return String(isoStr);
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: "Asia/Kolkata",
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    hour12: true,
  }).format(dt) + " IST";
}

export function changeClass(val) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return "sm-market-muted";
  if (Number(val) > 0) return "sm-market-pos";
  if (Number(val) < 0) return "sm-market-neg";
  return "sm-market-muted";
}

export function fmtMetricOrNA(val, suffix = "", decimals = 2) {
  if (val === null || val === undefined || Number.isNaN(Number(val))) {
    return `<span class="sm-market-na" title="Unavailable — distinct from zero">N/A</span>`;
  }
  return `${fmtNum(val, decimals)}${suffix}`;
}

export function csvCell(v) {
  const s = v === null || v === undefined ? "" : String(v);
  if (s.includes(",") || s.includes('"') || s.includes("\n")) {
    return `"${s.replaceAll('"', '""')}"`;
  }
  return s;
}

export function downloadTextFile(filename, content, mime = "text/csv;charset=utf-8") {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
