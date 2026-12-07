<script>
  import * as Plot from "@observablehq/plot";
  import { route, href, setQuery } from "../lib/router.svelte.js";
  import { getRace, getSeason } from "../lib/data.js";
  import { fmtPts, fmtDate, fmtGap, STATUS_LABEL, ordinal } from "../lib/format.js";
  import { cssVar, hoverFocus } from "../lib/charts.js";
  import Chart from "../lib/Chart.svelte";
  import Info from "../lib/Info.svelte";

  let { index } = $props();

  const year = $derived(Number(route.parts[1]) || index.last_race.season);
  const round = $derived(Number(route.parts[2]) || (year === index.last_race.season ? index.last_race.round : 1));

  let race = $state(null);
  let season = $state(null);
  let error = $state(null);
  $effect(() => {
    const y = year, r = round;
    error = null;
    getRace(y, r).then((d) => { if (y === year && r === round) race = d; }).catch(() => (error = `No race ${y} round ${r}.`));
    getSeason(y).then((d) => { if (y === year) season = d; }).catch(() => {});
  });

  const session = $derived(route.query.s === "sprint" && race?.results.sprint.length ? "sprint" : "race");
  const results = $derived(race?.results[session] ?? []);
  const started = $derived(results.filter((x) => !["DNQ", "DNP"].includes(x.status_class)));
  const nonStarters = $derived(results.filter((x) => ["DNQ", "DNP"].includes(x.status_class)));
  const retired = $derived(results.filter((x) => ["DNF", "DSQ", "DNS", "NC"].includes(x.status_class)));
  const hasQuali = $derived(results.some((x) => x.qualifying != null));

  const driver = (id) => race.drivers[id] ?? { name: id };
  const team = (id) => race.teams[id] ?? { label: id, color: "#888" };

  const lapLine = $derived(
    race?.laps
      ? `${race.laps} laps` +
          (race.circuit.length_km ? ` of ${race.circuit.length_km} km` : "") +
          (race.circuit.turns ? `, ${race.circuit.turns} turns` : "")
      : "",
  );

  // Track outlines are drawn in a 1000-unit box (see pipeline/track_maps.py). Every map gets the
  // same fixed slot so nothing moves between races. Each track is scaled to cover about the same
  // area (capped by the slot), so a long thin layout doesn't dwarf a compact one, and sits against
  // the slot's right edge, in line with the page.
  const SLOT_W = 260, SLOT_H = 140, INSET = 8, MAX_AREA = 24000, TICK = 32;
  function mapView([w, h]) {
    const s = Math.min((SLOT_W - 2 * INSET) / w, (SLOT_H - 2 * INSET) / h, Math.sqrt(MAX_AREA / (w * h)));
    const vw = SLOT_W / s, vh = SLOT_H / s;
    return `${w + INSET / s - vw} ${h / 2 - vh / 2} ${vw} ${vh}`;
  }

  const gained = (a, b) => (a == null || b == null ? null : a - b);
  function delta(n) {
    if (n == null) return "";
    return n > 0 ? `▲${n}` : n < 0 ? `▼${-n}` : "–";
  }

  function goto(y, r) {
    location.hash = href(["race", y, r], session === "sprint" ? { s: "sprint" } : {});
  }

  // Dumbbell per driver: start (grid) -> finish, rows in finishing order. P1 sits on the right,
  // so a driver who gained places moves left to right. A hollow ring marks qualifying when a
  // penalty or pit-lane start moved them back. Non-finishers sit at the bottom with only a start.
  function positionsChart(width) {
    const text = cssVar("--text"), text3 = cssVar("--text-3"), line = cssVar("--line"), surface = cssVar("--surface");
    const rows = started.map((x, i) => ({
      ...x, id: x.driver_id, order: i, color: team(x.team_id).color,
      label: driver(x.driver_id).code || driver(x.driver_id).last || driver(x.driver_id).name,
    }));
    const maxGrid = Math.max(0, ...rows.map((r) => r.grid ?? 0));
    let pl = 0;
    for (const r of rows) {
      r.start = r.grid ?? (r.pit_lane_start ? maxGrid + ++pl : r.qualifying);
      r.out = r.finish == null;
      r.gain = r.start != null && !r.out ? r.start - r.finish : null;
    }
    const maxPos = Math.max(1, ...rows.flatMap((r) => [r.start ?? 0, r.finish ?? 0, r.qualifying ?? 0]));
    const cls = new Map(rows.map((r, i) => [r.id, `f-${i}`]));
    const color = new Map(rows.map((r) => [r.id, r.color]));
    const step = width < 560 ? 5 : maxPos > 26 ? 2 : 1;
    const ticks = Array.from({ length: maxPos }, (_, i) => i + 1).filter((p) => p === 1 || p % step === 0);

    const marks = [Plot.gridX(ticks, { stroke: line, strokeOpacity: 1 })];
    for (const r of rows) {
      const className = `focusable ${cls.get(r.id)}`;
      const q = hasQuali && r.qualifying != null && r.qualifying !== r.start ? r.qualifying : null;
      if (q != null) marks.push(
        Plot.link([r], { x1: () => q, x2: "start", y1: "order", y2: "order", stroke: text3, strokeWidth: 1.5, strokeDasharray: "2,3", className }),
        Plot.dot([r], { x: () => q, y: "order", r: 4, stroke: text3, strokeWidth: 1.5, fill: surface, className }),
      );
      if (!r.out && r.start != null)
        marks.push(Plot.link([r], { x1: "start", x2: "finish", y1: "order", y2: "order", stroke: r.color, strokeWidth: 2.5, strokeLinecap: "round", className }));
      if (r.start != null)
        marks.push(Plot.dot([r], { x: "start", y: "order", r: 4.5, fill: surface, stroke: r.out ? text3 : r.color, strokeWidth: 2, symbol: r.pit_lane_start ? "square" : "circle", className }));
      if (!r.out)
        marks.push(Plot.dot([r], { x: "finish", y: "order", r: 6, fill: r.color, stroke: surface, strokeWidth: 1.5, className }));
      // Right-hand column: places gained, or why they didn't finish.
      marks.push(Plot.text([r], {
        x: 1, y: "order", dx: 22, textAnchor: "start", className, fontWeight: 600,
        fill: r.out ? text3 : text,
        text: (d) => d.out ? (d.status_class === "DNF" ? "Ret" : d.status_class) : d.gain > 0 ? `▲${d.gain}` : d.gain < 0 ? `▼${-d.gain}` : "–",
      }));
    }
    const pts = rows.flatMap((r) => [
      r.start != null ? { ...r, x: r.start, tag: r.pit_lane_start ? "Started from the pit lane" : `Started P${r.grid}` } : null,
      !r.out ? { ...r, x: r.finish, tag: `Finished P${r.finish}` } : null,
      hasQuali && r.qualifying != null && r.qualifying !== r.start ? { ...r, x: r.qualifying, tag: `Qualified P${r.qualifying}` } : null,
    ].filter(Boolean));
    marks.push(Plot.tip(pts, Plot.pointer({
      x: "x", y: "order",
      title: (d) => `${driver(d.driver_id).name}\n${d.tag}${d.out ? `\n${d.reason_retired ?? STATUS_LABEL[d.status_class] ?? d.status_class}` : `\nGrid P${d.start} → P${d.finish}`}`,
    })));

    const svg = Plot.plot({
      width, height: 24 * rows.length + 40, marginLeft: 64, marginRight: 52, marginTop: 30, marginBottom: 8,
      style: { color: cssVar("--text-2"), fontSize: "12px", fontFamily: "var(--font-body)", fontVariantNumeric: "tabular-nums" },
      x: { domain: [maxPos, 1], axis: "top", label: null, ticks, tickFormat: (d) => `P${d}`, tickSize: 0, inset: 8 },
      y: { type: "band", domain: rows.map((r) => r.order), axis: "left", label: null, tickSize: 0, tickPadding: 10,
           tickFormat: (i) => `${rows[i].out ? "" : rows[i].finish} ${rows[i].label}` },
      marks,
    });
    hoverFocus(svg, cls, color);
    return svg;
  }
</script>

<div class="wrap">
  {#if error}
    <p class="card head-gap">{error}</p>
  {:else if !race}
    <p class="note head-gap">Loading…</p>
  {:else}
    <div class="nav">
      <button class="btn" disabled={!race.prev} onclick={() => goto(year, race.prev)}>← R{race.prev ?? ""}</button>
      <select aria-label="Season" value={year} onchange={(e) => goto(e.currentTarget.value, 1)}>
        {#each [...index.seasons].reverse() as s}<option value={s.season}>{s.season}</option>{/each}
      </select>
      <select aria-label="Race" value={round} onchange={(e) => goto(year, e.currentTarget.value)}>
        {#each season?.races ?? [] as r}<option value={r.round}>R{r.round} {r.name}</option>{/each}
      </select>
      <button class="btn" disabled={!race.next} onclick={() => goto(year, race.next)}>R{race.next ?? ""} →</button>
    </div>
    <div class="head">
      <div class="title">
        <h1><span class={`fi fi-${race.circuit.cc}`}></span>{race.name}</h1>
        <p class="when">
          {fmtDate(race.date, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}.
          <a href={href(["season", year])}>{year} season</a>, round {race.round} of {race.rounds_total}.
        </p>
        <p class="sub">{race.official_name}</p>
      </div>
      <figure class="circuit">
        {#if race.map}
          {@const m = race.map}
          <svg viewBox={mapView(m.view)} role="img"
               aria-label={`Track map of ${race.circuit.full_name} as raced in ${year}${m.start ? ", start/finish line marked" : ""}`}>
            <path d={m.d} />
            {#if m.start}
              {#each ["start-halo", "start"] as cls}
                <line class={cls} x1={m.start[0] - m.dir[1] * TICK} y1={m.start[1] + m.dir[0] * TICK}
                      x2={m.start[0] + m.dir[1] * TICK} y2={m.start[1] - m.dir[0] * TICK} />
              {/each}
            {/if}
          </svg>
        {/if}
        <figcaption>
          <strong>{race.circuit.full_name}</strong>
          <span>{race.circuit.place}, {race.circuit.country}</span>
          {#if race.laps}<span class="facts">{lapLine}</span>{/if}
          <!-- Markers get a row of their own that is always there, empty on most circuits, so a
               street circuit's tag doesn't wrap the lap line or make the header taller. -->
          <span class="tags">
            {#if race.circuit.type === "STREET"}<span class="tag">Street circuit</span>{/if}
            {#if race.indy}<span class="tag">Indianapolis 500</span>{/if}
          </span>
        </figcaption>
      </figure>
    </div>

    <!-- The session switch always takes its row, empty when there was no sprint, so the page
         below starts at the same height on every race. -->
    <div class="tabs">
      {#if race.results.sprint.length}
        <div class="seg" role="tablist">
          <button role="tab" aria-pressed={session === "race"} aria-selected={session === "race"} onclick={() => setQuery({ s: undefined })}>Grand Prix</button>
          <button role="tab" aria-pressed={session === "sprint"} aria-selected={session === "sprint"} onclick={() => setQuery({ s: "sprint" })}>Sprint</button>
        </div>
      {/if}
    </div>

    {#if !race.completed}
      <div class="card">
        <h2>Not Run Yet</h2>
        <p>This race is scheduled for {fmtDate(race.date, { weekday: "long", day: "numeric", month: "long", year: "numeric" })}{race.time ? ` at ${race.time} UTC` : ""}.{race.sprint ? " It's a sprint weekend." : ""} Results appear after the next data update.</p>
      </div>
    {:else}
      <div class="layout">
        <section class="card results">
          <div class="section-head">
            <h2>{session === "sprint" ? "Sprint" : "Race"} Classification</h2>
            <span class="note">▲▼ places gained or lost</span>
          </div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th class="num">Pos</th><th>Driver</th><th>Team</th>
                  {#if hasQuali}<th class="num">{session === "sprint" ? "SQ" : "Quali"}</th>{/if}
                  <th class="num">Grid</th><th class="num" title="Places gained from the grid">vs grid</th>
                  {#if hasQuali}<th class="num" title="Places gained from qualifying">vs quali</th>{/if}
                  <th class="num">Time / status</th><th class="num">Laps</th><th class="num">Pts</th>
                </tr>
              </thead>
              <tbody>
                {#each started as x (x.driver_id + x.display_order)}
                  {@const d = driver(x.driver_id)}
                  {@const t = team(x.team_id)}
                  {@const g = gained(x.grid, x.finish)}
                  {@const q = gained(x.qualifying, x.finish)}
                  <tr>
                    <td class="num strong">{x.finish ?? (x.status_class === "DNF" ? "Ret" : x.status_class)}</td>
                    <td>
                      {#if d.nat}<span class={`fi fi-${d.nat}`}></span>{/if}{d.name}
                      {#if x.pole}<span class="tag" title="Pole position">Pole</span>{/if}
                      {#if x.fastest_lap}<span class="tag" title="Fastest lap">FL</span>{/if}
                      {#if x.shared_car}<span class="tag" title="Shared drive">Shared</span>{/if}
                    </td>
                    <td><span class="swatch" style:background={t.color}></span>{t.label}</td>
                    {#if hasQuali}<td class="num">{x.qualifying ?? ""}</td>{/if}
                    <td class="num">{x.pit_lane_start ? "PL" : x.grid ?? ""}</td>
                    <td class="num delta" class:up={g > 0} class:down={g < 0}>{x.finish != null ? delta(g) : ""}</td>
                    {#if hasQuali}<td class="num delta" class:up={q > 0} class:down={q < 0}>{x.finish != null ? delta(q) : ""}</td>{/if}
                    <td class="num dim">{x.status_class === "Finished" ? fmtGap(x) : x.reason_retired ?? STATUS_LABEL[x.status_class]}</td>
                    <td class="num">{x.laps ?? ""}</td>
                    <td class="num strong">{x.points ? fmtPts(x.points) : ""}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
          {#if nonStarters.length}
            <p class="note">Did not qualify: {nonStarters.map((x) => driver(x.driver_id).name).join(", ")}.</p>
          {/if}
        </section>

        <aside class="side">
          {#if race.impact.length}
            <section class="card">
              <h3>Drivers' Championship After This Round</h3>
              <table class="impact">
                <thead><tr><th class="num">Pos</th><th>Driver</th><th class="num">Pts</th><th class="num">+</th></tr></thead>
                <tbody>
                  {#each race.impact as m}
                    {@const mv = m.pos_before ? m.pos_before - m.pos : null}
                    <tr>
                      <td class="num">{m.pos} <span class="delta" class:up={mv > 0} class:down={mv < 0}>{mv ? delta(mv) : ""}</span></td>
                      <td>{driver(m.id).name}</td>
                      <td class="num strong">{fmtPts(m.points)}</td>
                      <td class="num dim">{m.points - m.points_before ? `+${fmtPts(m.points - m.points_before)}` : ""}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
              <p class="note"><a href={href(["season", year], { r: race.round })}>Full standings after round {race.round}</a></p>
            </section>
          {/if}
          {#if race.impact_teams?.length}
            <section class="card">
              <h3>Constructors' Championship After This Round</h3>
              <table class="impact">
                <thead><tr><th class="num">Pos</th><th>Team</th><th class="num">Pts</th><th class="num">+</th></tr></thead>
                <tbody>
                  {#each race.impact_teams as m}
                    {@const mv = m.pos_before ? m.pos_before - m.pos : null}
                    <tr>
                      <td class="num">{m.pos} <span class="delta" class:up={mv > 0} class:down={mv < 0}>{mv ? delta(mv) : ""}</span></td>
                      <td><span class="swatch" style:background={team(m.id).color}></span>{team(m.id).label}</td>
                      <td class="num strong">{fmtPts(m.points)}</td>
                      <td class="num dim">{m.points - m.points_before ? `+${fmtPts(m.points - m.points_before)}` : ""}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
              <p class="note"><a href={href(["season", year], { c: "constructor", r: race.round })}>Full standings after round {race.round}</a></p>
            </section>
          {/if}
          {#if retired.length}
            <section class="card">
              <h3>Retirements and Other Non-Finishers</h3>
              <ul class="ret">
                {#each retired as x}
                  <li>
                    <span><span class="swatch" style:background={team(x.team_id).color}></span>{driver(x.driver_id).name}</span>
                    <span class="why">{STATUS_LABEL[x.status_class]}{x.reason_retired ? `: ${x.reason_retired}` : ""}{x.laps != null && x.status_class !== "DNS" ? `, lap ${x.laps}` : ""}</span>
                  </li>
                {/each}
              </ul>
            </section>
          {/if}
        </aside>
      </div>

      {#if started.length}
        <section class="section card">
          <div class="section-head">
            <h2>Start to Finish<Info>Each row is one driver, ordered by result. The line runs from the grid slot to the finishing position, so a line pointing right means places gained. A square start is a pit-lane start. The column on the right is places gained, or why the car didn't finish.</Info></h2>
            <span class="note key">
              <span class="ki"><span class="k start"></span> start</span> <span class="ki"><span class="k fin"></span> finish</span>
              {#if hasQuali}<span class="ki"><span class="k pen"></span> qualifying, where it differs from the grid</span>{/if}
            </span>
          </div>
          <Chart label="Qualifying, grid and finishing positions" make={positionsChart} />
        </section>
      {/if}
    {/if}
  {/if}
</div>

<style>
  .head-gap { margin-top: 32px; }
  .nav { display: flex; gap: 8px 22px; flex-wrap: wrap; align-items: end; padding-top: 24px; }
  @media (max-width: 640px) {
    .nav { display: grid; grid-template-columns: auto auto minmax(0, 1fr) auto; }
    .nav select { min-width: 0; width: 100%; }
  }
  /* The race name gets the left column; the circuit (map plus its details) is one block on the
     right. The map keeps a fixed slot so it doesn't move between races. */
  .head {
    display: grid; grid-template-columns: minmax(0, 1fr) auto; align-items: end; gap: 16px 32px;
    padding: 20px 0 20px;
  }
  .title { min-width: 0; align-self: center; }
  h1 { text-wrap: balance; }
  h1 .fi { font-size: 0.8em; margin-right: 12px; }
  .when { margin: 10px 0 0; color: var(--text-2); font-weight: 500; }
  .sub { color: var(--text-3); font-size: 0.88rem; margin: 4px 0 0; }
  .circuit { margin: 0; width: 260px; display: flex; flex-direction: column; align-items: end; text-align: right; }
  .circuit svg { width: 260px; height: 140px; display: block; }
  .circuit path { fill: none; stroke: var(--text); stroke-width: 3; stroke-linejoin: round; vector-effect: non-scaling-stroke; }
  /* A paper-coloured underlay breaks the track either side of the start/finish tick so the tick
     stays visible where it crosses the line. */
  .circuit .start-halo { stroke: var(--bg); stroke-width: 9; stroke-linecap: round; vector-effect: non-scaling-stroke; }
  .circuit .start { stroke: var(--text); stroke-width: 2.5; stroke-linecap: round; vector-effect: non-scaling-stroke; }
  figcaption { display: flex; flex-direction: column; gap: 1px; margin-top: 6px; font-size: 0.82rem; color: var(--text-3); line-height: 1.35; }
  figcaption strong { color: var(--text); font-weight: 600; font-size: 0.88rem; }
  .facts { font-variant-numeric: tabular-nums; }
  .tags { display: flex; gap: 6px; justify-content: end; min-height: 20px; margin-top: 3px; }
  @media (max-width: 720px) { .tags { justify-content: start; } }
  @media (max-width: 720px) {
    .head { grid-template-columns: minmax(0, 1fr); }
    .circuit { width: 100%; flex-direction: row; align-items: center; text-align: left; gap: 16px; }
    .circuit svg { width: 160px; height: 96px; flex: none; order: 1; }
  }
  /* Same height as .seg, so the row holds its space when there's no sprint switch. */
  .tabs { display: flex; min-height: 38px; margin-bottom: 14px; }
  /* The classification needs the full width; the side cards sit in a row beneath it. */
  .layout { display: grid; grid-template-columns: minmax(0, 1fr); gap: 16px; }
  .side { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); gap: 16px; align-items: start; }
  .side h3 { margin-bottom: 10px; }
  .strong { font-weight: 600; }
  .dim { color: var(--text-3); }
  .delta { font-size: 0.8rem; color: var(--text-3); }
  .delta.up { color: var(--good); }
  .delta.down { color: var(--bad); }
  .ret { list-style: none; padding: 0; margin: 0; font-size: 0.88rem; }
  .ret li { display: flex; flex-direction: column; padding: 6px 0; border-bottom: 1px solid var(--line); }
  .ret .why { color: var(--text-3); font-size: 0.82rem; padding-left: 12px; }
  .impact { font-size: 0.85rem; }
  .impact td, .impact th { padding: 5px 6px; }
  .key { display: flex; flex-wrap: wrap; gap: 4px 14px; align-items: center; }
  .ki { display: inline-flex; align-items: center; gap: 6px; }
  .k { display: inline-block; width: 10px; height: 10px; border-radius: 50%; }
  .k.start { border: 2px solid var(--text-2); }
  .k.fin { background: var(--text-2); width: 12px; height: 12px; }
  .k.pen { width: 16px; height: 0; border-top: 1.5px dashed var(--text-3); border-radius: 0; }
</style>
