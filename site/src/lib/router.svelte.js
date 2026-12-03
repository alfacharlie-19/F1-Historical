// Hash router: #/season/2026?c=constructor&r=10 -> { parts: ["season", "2026"], query: {...} }
// Hash routes keep GitHub Pages happy (no server rewrites needed).

function parse() {
  const raw = location.hash.replace(/^#\/?/, "");
  const [path, qs = ""] = raw.split("?");
  return {
    parts: path.split("/").filter(Boolean),
    query: Object.fromEntries(new URLSearchParams(qs)),
  };
}

export const route = $state(parse());

window.addEventListener("hashchange", () => {
  const next = parse();
  const pageChanged = next.parts.join("/") !== route.parts.join("/");
  route.parts = next.parts;
  route.query = next.query;
  if (pageChanged) window.scrollTo(0, 0);
});

export function href(parts, query = {}) {
  const q = new URLSearchParams(
    Object.entries(query).filter(([, v]) => v !== undefined && v !== null && v !== ""),
  ).toString();
  return "#/" + parts.join("/") + (q ? "?" + q : "");
}

/** Update the query string in place (no new history entry). */
export function setQuery(patch) {
  const query = { ...route.query, ...patch };
  history.replaceState(null, "", href(route.parts, query));
  route.query = Object.fromEntries(
    Object.entries(query).filter(([, v]) => v !== undefined && v !== null && v !== ""),
  );
}
