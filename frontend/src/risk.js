export const LEVELS = ["Low", "Moderate", "High", "Severe", "No Travel"];
export const COLORS = ["#2e9e5b", "#e2c400", "#f08a00", "#d62828", "#6a040f"];
export const ROUTE_COLORS = ["#2563eb", "#7c3aed", "#0891b2"];

export function fmtDuration(seconds) {
  const m = Math.round(seconds / 60);
  return `${Math.floor(m / 60)}h ${String(m % 60).padStart(2, "0")}m`;
}

export function fmtTime(iso, extra = {}) {
  return new Date(iso).toLocaleString([], {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    ...extra,
  });
}
