export const fmtPts = (p) => (p == null ? "–" : Number.isInteger(p) ? String(p) : p.toFixed(2).replace(/0+$/, ""));

export function fmtDate(d, opts = { day: "numeric", month: "short", year: "numeric" }) {
  if (!d) return "";
  return new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", { ...opts, timeZone: "UTC" });
}

export function fmtRaceTime(ms) {
  if (ms == null) return "";
  const h = Math.floor(ms / 3600000);
  const m = Math.floor((ms % 3600000) / 60000);
  const s = ((ms % 60000) / 1000).toFixed(3).padStart(6, "0");
  return h ? `${h}:${String(m).padStart(2, "0")}:${s}` : `${m}:${s}`;
}

export function fmtGap(row) {
  if (row.finish === 1) return fmtRaceTime(row.time_millis);
  if (row.gap_laps) return `+${row.gap_laps} lap${row.gap_laps > 1 ? "s" : ""}`;
  if (row.gap_millis != null) return `+${(row.gap_millis / 1000).toFixed(3)}s`;
  return "";
}

export const STATUS_LABEL = {
  Finished: "Finished",
  DNF: "Did not finish",
  DSQ: "Disqualified",
  DNS: "Did not start",
  NC: "Not classified",
  DNQ: "Did not qualify",
  DNP: "Did not pre-qualify",
};

export const ordinal = (n) => {
  const s = ["th", "st", "nd", "rd"], v = n % 100;
  return n + (s[(v - 20) % 10] || s[v] || s[0]);
};
