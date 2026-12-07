<script>
  import { route, setQuery, href } from "../lib/router.svelte.js";
  import { getConstructors, getConstructor } from "../lib/data.js";
  import { fmtPts, STATUS_LABEL } from "../lib/format.js";
  import { lineupChart, winsChart } from "../lib/constructor.js";
  import Chart from "../lib/Chart.svelte";
  import Info from "../lib/Info.svelte";
  import Picker from "../lib/Picker.svelte";

  let { index } = $props();

  let list = $state(null);
  getConstructors().then((d) => (list = d));

  const id = $derived(route.parts[1] || list?.default);
  let d = $state(null);
  let error = $state(null);
  $effect(() => {
    const want = id;
    if (!want) return;
    error = null;
    getConstructor(want)
      .then((x) => { if (want === id) d = x; })
      .catch(() => (error = `There's no constructor called "${want}".`));
  });

  function pick(id) {
    if (id && id !== d?.id) location.hash = href(["constructor", id]);
  }

  // ---- seasons, each with the engine it raced most ----
  const seasons = $derived.by(() => {
    if (!d) return [];
    return d.seasons.map((s) => {
      const count = new Map();
      for (const r of d.races) if (r.y === s.season) for (const c of r.c) count.set(c.t, (count.get(c.t) ?? 0) + 1);
      const main = [...count].sort((a, b) => b[1] - a[1])[0]?.[0];
      return { ...s, team: s.teams.find((t) => t.id === main) ?? s.teams[0] };
    });
  });
  const years = $derived(seasons.map((s) => s.season));

  // ---- season range: ?from=&to=; one season when they match ----
  const range = $derived.by(() => {
    if (!years.length) return [null, null];
    const lo = years[0], hi = years.at(-1);
    let a = Number(route.query.from) || lo, b = Number(route.query.to) || hi;
    a = Math.min(Math.max(a, lo), hi); b = Math.min(Math.max(b, lo), hi);
    return a <= b ? [a, b] : [b, a];
  });
  const inRange = $derived(seasons.filter((s) => s.season >= range[0] && s.season <= range[1]));
  const whole = $derived(years.length && range[0] === years[0] && range[1] === years.at(-1));
  const sel = $derived(inRange.length === 1 && years.length > 1 ? inRange[0].season : null);
  const selRow = $derived(inRange.length === 1 ? inRange[0] : null);
  function setRange(a, b) {
    const all = a === years[0] && b === years.at(-1);
    setQuery({ from: all ? undefined : a, to: all ? undefined : b });
  }
  function pickSeason(y) {
    if (y && y !== sel) setRange(y, y);
    else setRange(years[0], years.at(-1));
  }
  const rangeText = $derived(range[0] === range[1] ? String(range[0]) : `${range[0]}–${range[1]}`);

  // ---- tiles ----
  const sum = (k) => inRange.reduce((n, s) => n + s[k], 0);
  const pctOf = (n, of) => (of ? `${Math.round((n / of) * 100)}%` : "");
  const tiles = $derived.by(() => {
    if (!inRange.length) return [];
    const races = sum("races"), wins = sum("wins"), poles = sum("poles"), podiums = sum("podiums");
    const head = selRow
      ? [
          { label: "Championship", value: selRow.pos ? `P${selRow.pos}` : "–",
            sub: selRow.pos == null ? (selRow.season < 1958 ? "No constructors' title until 1958" : "Not classified")
              : selRow.champion ? "Champion" : selRow.complete ? "Final standing" : "So far" },
          { label: "Points", value: selRow.cpoints != null ? fmtPts(selRow.cpoints) : fmtPts(selRow.points),
            sub: selRow.cpoints != null ? (selRow.cpoints !== selRow.points ? `Drivers scored ${fmtPts(selRow.points)}` : "") : "Drivers' points" },
        ]
      : [
          { label: "Constructors' Titles", value: sum("champion"), sub: `${inRange.length} season${inRange.length === 1 ? "" : "s"}` },
          { label: "Drivers' Titles", value: inRange.filter((s) => s.driver_champion).length, sub: "Won in this team's cars" },
        ];
    return [
      ...head,
      { label: "Races", value: races, sub: selRow ? `of ${selRow.rounds}` : "" },
      { label: "Wins", value: wins, sub: pctOf(wins, races) && `${pctOf(wins, races)} of races` },
      { label: "Poles", value: poles, sub: pctOf(poles, races) && `${pctOf(poles, races)} of races` },
      { label: "Podiums", value: podiums, sub: sum("one_twos") ? `${sum("one_twos")} one-two finish${sum("one_twos") === 1 ? "" : "es"}` : "" },
    ];
  });

  // ---- points chart mode ----
  const mode = $derived(route.query.m === "share" ? "share" : "points");

  // ---- names over time ----
  const lineage = $derived.by(() => {
    if (!d?.lineage?.length) return null;
    const last = index.current_season;
    const spans = d.lineage.map((x) => ({ ...x, end: x.to ?? last }));
    const lo = spans[0].from, hi = Math.max(...spans.map((x) => x.end));
    const known = new Set((list?.constructors ?? []).map((x) => x.id));
    const out = spans.map((x) => ({ ...x, here: x.id === d.id, link: known.has(x.id), w: x.end - x.from + 1 }));
    const outside = years.filter((y) => y < lo || y > hi);
    return { spans: out, lo, hi, outside };
  });

  // ---- drivers in range ----
  const drivers = $derived.by(() => {
    const m = new Map();
    for (const s of inRange) {
      for (const x of s.drivers) {
        if (!m.has(x.id)) m.set(x.id, { id: x.id, years: [], races: 0, points: 0, wins: 0, podiums: 0, titles: 0, best: null });
        const h = m.get(x.id);
        h.years.push(s.season);
        h.races += x.races; h.points += x.points; h.wins += x.wins; h.podiums += x.podiums;
        if (x.best) h.best = Math.min(h.best ?? 99, x.best);
        if (s.driver_champion === x.id) h.titles++;
      }
    }
    return [...m.values()]
      .map((h) => ({ ...h, span: h.years.length > 1 ? `${h.years[0]}–${h.years.at(-1)}` : String(h.years[0]) }))
      .sort((a, b) => b.titles - a.titles || b.wins - a.wins || b.points - a.points || b.races - a.races);
  });
  let driversLimit = $state(true);
  $effect(() => { range; d; driversLimit = true; });

  // ---- tables ----
  const name = (did) => d.drivers[did]?.name ?? did;
  const short = (did) => d.drivers[did]?.code || d.drivers[did]?.last || name(did);
  const resultText = (c) => (c.f && c.s === "Finished" ? `P${c.f}` : c.s === "DNF" ? "Ret" : c.s);
  const resultTitle = (c) => [name(c.d), c.s === "Finished" ? "" : [STATUS_LABEL[c.s], c.why].filter(Boolean).join(": ")].filter(Boolean).join(", ");
  const seasonRaces = $derived(selRow ? d.races.filter((r) => r.y === selRow.season) : []);
  // Rows without a constructors' title keep an empty slot so the drivers' title tags line up.
  const anyTitle = $derived(inRange.some((s) => s.champion));
  const engines = (s) => [...new Set(s.teams.map((t) => t.engine))].join(", ");

  // ---- season-by-season sorting: newest first on load ----
  // [key, label, value, first-click direction]. Null values (blank or "–" cells) always sort last;
  // wins, poles and podiums show zero as a blank cell, so zero counts as empty there.
  const SEASON_COLS = [
    ["season", "Season", (s) => s.season, -1],
    ["engine", "Engine", (s) => engines(s), 1],
    ["drivers", "Drivers", (s) => s.drivers.map((x) => d.drivers[x.id]?.last ?? name(x.id)).join(", ") || null, 1],
    ["pos", "Pos", (s) => s.pos ?? null, 1],
    ["points", "Points", (s) => s.cpoints ?? null, -1],
    ["wins", "Wins", (s) => s.wins || null, -1],
    ["poles", "Poles", (s) => s.poles || null, -1],
    ["podiums", "Podiums", (s) => s.podiums || null, -1],
    ["races", "Races", (s) => s.races, -1],
  ];
  const NUMERIC = new Set(["season", "pos", "points", "wins", "poles", "podiums", "races"]);
  let seasonSort = $state({ key: "season", dir: -1 });
  function sortSeasons(k) {
    if (seasonSort.key === k) seasonSort = { key: k, dir: -seasonSort.dir };
    else seasonSort = { key: k, dir: SEASON_COLS.find((c) => c[0] === k)[3] };
  }
  const seasonRows = $derived.by(() => {
    const { key, dir } = seasonSort;
    const val = SEASON_COLS.find((c) => c[0] === key)[2];
    const cmp = (a, b) => (typeof a === "string" ? a.localeCompare(b) : a - b);
    return inRange
      .map((s) => ({ s, v: val(s) }))
      .sort((a, b) => {
        if (a.v == null || b.v == null) return (a.v == null) - (b.v == null) || b.s.season - a.s.season;
        return cmp(a.v, b.v) * dir || b.s.season - a.s.season;
      })
      .map((x) => x.s);
  });
</script>

<div class="wrap">
  <div class="controls card bar" role="group" aria-label="Constructor filters">
    <div class="field grow"><span>Constructor</span>
      <Picker items={list?.constructors ?? []} value={d?.id} label="Constructor" onpick={pick} />
    </div>
    {#if years.length > 1}
      <label class="field"><span>From</span>
        <select value={range[0]} onchange={(e) => setRange(Number(e.currentTarget.value), Math.max(range[1], Number(e.currentTarget.value)))}>
          {#each years as y}<option value={y}>{y}</option>{/each}
        </select>
      </label>
      <label class="field"><span>To</span>
        <select value={range[1]} onchange={(e) => setRange(Math.min(range[0], Number(e.currentTarget.value)), Number(e.currentTarget.value))}>
          {#each years as y}<option value={y}>{y}</option>{/each}
        </select>
      </label>
    {/if}
  </div>

  {#if error}
    <p class="card section">{error}</p>
  {:else if !d}
    <p class="note">Loading…</p>
  {:else}
    <div class="head">
      <h1>{#if d.cc}<span class={`fi fi-${d.cc}`}></span>{/if}{d.name}</h1>
      <p class="sub">
        {#if d.full_name && d.full_name !== d.name}<span>{d.full_name}</span>{/if}
        {#if d.country}<span>{d.country}</span>{/if}
        <span>{years.length === 1 ? years[0] : `${years.length} seasons, ${years[0]}–${years.at(-1)}`}</span>
      </p>
      <p class="engines">Engines: {[...new Set(seasons.flatMap((s) => s.teams.map((t) => t.engine)))].join(", ")}</p>
    </div>

    <section class="card tiles" aria-label={`${rangeText} totals`}>
      {#each tiles as t}
        <div class="tile">
          <h3>{t.label}</h3>
          <div class="val num">{t.value}</div>
          {#if t.sub}<div class="tsub">{t.sub}</div>{/if}
        </div>
      {/each}
    </section>
    <p class="note scope">
      {#if whole}All seasons. Pick a range above or click a bar to narrow the page to one year.{:else}Showing {rangeText} only. <button class="link" onclick={() => setRange(years[0], years.at(-1))}>Show all seasons</button>.{/if}
      Wins, poles and podiums count Grands Prix only.
    </p>

    {#if lineage}
      <section class="section card">
        <div class="section-head">
          <h2>Names Over Time<Info>The same team under each name it raced as. Click a name to open it.</Info></h2>
        </div>
        <div class="lineage">
          {#each lineage.spans as x, i (i)}
            {@const label = x.from === x.end ? String(x.from) : `${x.from}–${x.to ?? ""}`}
            <svelte:element this={x.link && !x.here ? "a" : "div"} href={x.link && !x.here ? href(["constructor", x.id]) : undefined}
              class="span" class:here={x.here} style:flex-grow={x.w} title={`${x.name}, ${label}`}>
              <span class="strip" style:background={x.color}></span>
              <span class="lname">{x.name}</span>
              <span class="lyears num">{label}</span>
            </svelte:element>
          {/each}
        </div>
        {#if lineage.outside.length}
          <p class="note foot">{d.name} also raced in {lineage.outside.length > 1 ? `${lineage.outside[0]}–${lineage.outside.at(-1)}` : lineage.outside[0]}, as a separate team.</p>
        {/if}
      </section>
    {/if}

    {#if inRange.length > 1}
      <section class="section card">
        <div class="section-head">
          <h2>{mode === "share" ? "Share of Points by Driver" : "Points by Season"}<Info><p>Each block is one driver: the top scorer is darkest and at the bottom. Hover a block for the driver. Drivers' championship points scored in this team's cars, sprints included{mode === "points" ? "; the label is the constructors' championship position (from 1958)" : ""}.</p><p>Scoring changed many times, so points aren't comparable across eras. Click a bar to narrow the page to that season.</p></Info></h2>
          <div class="inline">
            <div class="seg" role="group" aria-label="Show">
              <button aria-pressed={mode === "points"} onclick={() => setQuery({ m: undefined })}>Points</button>
              <button aria-pressed={mode === "share"} onclick={() => setQuery({ m: "share" })}>Share</button>
            </div>
          </div>
        </div>
        <Chart label="Drivers' points per season, stacked by driver"
          make={(w) => lineupChart({ rows: inRange, names: d.drivers, mode, selected: sel, width: w, onpick: pickSeason })} />
      </section>

      {#if inRange.some((s) => s.wins)}
        <section class="section card">
          <div class="section-head">
            <h2>Wins by Season<Info>Grand Prix wins each season. Click a bar to narrow the page to that season.</Info></h2>
            <span class="note legend-key"><span class="sw" style:background="var(--text-2)"></span>One-two finishes <span class="sw" style:background="color-mix(in srgb, var(--text-2) 55%, var(--surface))"></span>Other wins</span>
          </div>
          <Chart label="Wins per season" make={(w) => winsChart({ rows: inRange, selected: sel, width: w, onpick: pickSeason })} />
        </section>
      {/if}
    {/if}

    <section class="section card">
      <div class="section-head">
        <h2>Drivers<Info label="About this table">Everyone who raced for {d.name}{whole ? "" : ` in ${rangeText}`}. Titles are drivers' championships won mainly in this team's cars.</Info></h2>
      </div>
      <div class="table-wrap">
        <table class="drivers">
          <thead>
            <tr><th>Driver</th><th>Years</th><th class="num">Races</th><th class="num">Wins</th><th class="num">Podiums</th><th class="num">Best</th><th class="num">Points</th></tr>
          </thead>
          <tbody>
            {#each driversLimit ? drivers.slice(0, 12) : drivers as h (h.id)}
              <tr>
                <td>{#if d.drivers[h.id]?.nat}<span class={`fi fi-${d.drivers[h.id].nat}`}></span>{/if}<a href={href(["driver", h.id])}>{name(h.id)}</a>
                  {#if h.titles}<span class="tag strong">{h.titles > 1 ? `${h.titles}× champion` : "Champion"}</span>{/if}</td>
                <td class="dim">{h.span}</td>
                <td class="num">{h.races}</td>
                <td class="num">{h.wins || ""}</td>
                <td class="num">{h.podiums || ""}</td>
                <td class="num dim">{h.best ? `P${h.best}` : ""}</td>
                <td class="num strong">{fmtPts(h.points)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      {#if drivers.length > 12}
        <button class="btn more" onclick={() => (driversLimit = !driversLimit)}>{driversLimit ? `Show all ${drivers.length} drivers` : "Show fewer"}</button>
      {/if}
    </section>

    {#if selRow}
      <section class="section card">
        <div class="section-head">
          <h2>{selRow.season} Race by Race<Info label="About this table">Every car the team entered. Click a race for the full result.</Info></h2>
        </div>
        <div class="table-wrap">
          <table class="races">
            <thead>
              <tr><th class="num">Rnd</th><th>Grand Prix</th><th>Results</th><th class="num">Pts</th></tr>
            </thead>
            <tbody>
              {#each seasonRaces as r (r.r)}
                <tr onclick={() => (location.hash = href(["race", r.y, r.r]))}>
                  <td class="num dim">{r.r}</td>
                  <td><a class="gp" href={href(["race", r.y, r.r])}><span class={`fi fi-${r.cc}`}></span>{r.name}</a></td>
                  <td class="cars">
                    {#each [...r.c].sort((a, b) => (a.f ?? 99) - (b.f ?? 99)) as c}
                      <span class="car" class:dim={!c.f} title={resultTitle(c)}>
                        <span class="who">{short(c.d)}</span>
                        <span class="res num" class:win={c.f === 1}>{resultText(c)}</span>{#if c.sp}<sup>S{c.sp}</sup>{/if}{#if c.pole}<span class="tag">Pole</span>{/if}{#if c.fl}<span class="tag">FL</span>{/if}
                      </span>
                    {/each}
                  </td>
                  <td class="num strong">{fmtPts(r.c.reduce((n, c) => n + c.p, 0)) || ""}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <p class="note foot">Points are drivers' championship points{selRow.cpoints != null && selRow.cpoints !== selRow.points ? `; the constructors' championship counted ${fmtPts(selRow.cpoints)} of them` : ""}.</p>
      </section>
    {:else}
      <section class="section card">
        <div class="section-head">
          <h2>Season by Season<Info label="About this table">Click a season to narrow the page to it. Position and points are the constructors' championship, from 1958. The drivers' champion's name is in bold.</Info></h2>
        </div>
        <div class="table-wrap">
          <table class="seasons">
            <thead>
              <tr>
                {#each SEASON_COLS as [k, label]}
                  {@const on = seasonSort.key === k}
                  <th class:num={NUMERIC.has(k) && k !== "season"} aria-sort={on ? (seasonSort.dir > 0 ? "ascending" : "descending") : "none"}>
                    <button class="sort" class:on onclick={() => sortSeasons(k)}>{label}<span class="arrow" aria-hidden="true">{on ? (seasonSort.dir > 0 ? "↑" : "↓") : ""}</span></button>
                  </th>
                {/each}
              </tr>
            </thead>
            <tbody>
              {#each seasonRows as s (s.season)}
                <tr onclick={() => pickSeason(s.season)}>
                  <td class="nowrap"><span class="swatch" style:background={s.team.color}></span><button class="link strong" onclick={(e) => { e.stopPropagation(); pickSeason(s.season); }}>{s.season}</button>
                    {#if s.champion}<span class="tag strong">Constructors' title</span>{:else if anyTitle}<span class="tag strong slot" aria-hidden="true">Constructors' title</span>{/if}{#if s.driver_champion}<span class="tag" title={`${name(s.driver_champion)}`}>Drivers' title</span>{/if}{#if s.excluded}<span class="tag">Excluded</span>{/if}</td>
                  <td class="dim">{engines(s)}</td>
                  <td class="lineup">
                    {#each s.drivers.slice(0, 3) as x, i}{i ? ", " : ""}<a href={href(["driver", x.id])} onclick={(e) => e.stopPropagation()} class:champ={s.driver_champion === x.id} title={s.driver_champion === x.id ? "Drivers' champion" : ""}>{d.drivers[x.id]?.last ?? name(x.id)}</a>{/each}{#if s.drivers.length > 3}<span class="dim">{" "}+{s.drivers.length - 3}</span>{/if}
                  </td>
                  <td class="num">{s.pos ?? "–"}</td>
                  <td class="num strong">{s.cpoints != null ? fmtPts(s.cpoints) : ""}</td>
                  <td class="num">{s.wins || ""}</td>
                  <td class="num">{s.poles || ""}</td>
                  <td class="num">{s.podiums || ""}</td>
                  <td class="num">{s.races}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </section>
    {/if}
  {/if}
</div>

<style>
  .bar { padding: 14px 16px; margin-top: 24px; }
  .grow { flex: 1 1 260px; max-width: 420px; }
  .head { padding: 24px 0 16px; }
  .head h1 .fi { font-size: 0.6em; vertical-align: 0.25em; margin-right: 12px; }
  .sub { color: var(--text-2); margin: 8px 0 0; display: flex; flex-wrap: wrap; gap: 4px 0; }
  .sub span + span::before { content: "·"; margin: 0 8px; color: var(--text-3); }
  .engines { margin: 6px 0 0; color: var(--text-3); font-size: 0.9rem; }

  .tiles { display: grid; grid-template-columns: repeat(6, 1fr); padding: 0; }
  .tile { padding: 14px 18px 16px; min-width: 0; }
  .tile + .tile { border-left: 1px solid var(--line); }
  .val { font-size: 1.9rem; font-weight: 700; line-height: 1.1; margin-top: 6px; letter-spacing: -0.01em; }
  .tsub { font-size: 0.8rem; color: var(--text-3); margin-top: 2px; }
  @media (max-width: 900px) {
    .tiles { grid-template-columns: repeat(3, 1fr); }
    .tile:nth-child(4) { border-left: 0; }
    .tile:nth-child(n + 4) { border-top: 1px solid var(--line); }
  }
  @media (max-width: 480px) {
    .tiles { grid-template-columns: repeat(2, 1fr); }
    .tile:nth-child(odd) { border-left: 0; }
    .tile:nth-child(4) { border-left: 1px solid var(--line); }
    .tile:nth-child(n + 3) { border-top: 1px solid var(--line); }
  }
  .scope { margin: 10px 0 0; }
  button.link { all: unset; cursor: pointer; text-decoration: underline; text-underline-offset: 0.18em; color: var(--text); }
  button.link:focus-visible { outline: 2px solid var(--accent); }
  .inline { display: flex; align-items: center; gap: 10px 32px; flex-wrap: wrap; }
  .foot { margin: 8px 0 0; }

  .lineage { display: flex; gap: 3px; overflow-x: auto; padding-bottom: 2px; }
  .span { flex: 1 1 0; min-width: 76px; display: flex; flex-direction: column; gap: 4px; text-decoration: none; color: var(--text-2); }
  .strip { display: block; height: 10px; border-radius: 2px; opacity: 0.35; }
  .span.here .strip { opacity: 1; }
  .span.here { color: var(--text); }
  .lname { font-weight: 500; font-size: 0.88rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .span.here .lname { font-weight: 700; }
  .lyears { font-size: 0.78rem; color: var(--text-3); }
  a.span:hover .lname { text-decoration: underline; }
  a.span:hover .strip { opacity: 0.6; }

  .strong { font-weight: 600; }
  .dim { color: var(--text-3); }
  .nowrap { white-space: nowrap; }
  .drivers a, .lineup a { text-decoration: none; font-weight: 500; }
  .drivers a:hover, .lineup a:hover { text-decoration: underline; }
  .drivers .fi { margin-right: 8px; }
  .drivers .tag { margin-left: 8px; }
  .lineup a.champ { font-weight: 700; }
  .more { margin-top: 10px; }

  .races tbody tr, .seasons tbody tr { cursor: pointer; }
  .races .gp { text-decoration: none; font-weight: 600; }
  .cars { display: flex; flex-wrap: wrap; gap: 4px 16px; }
  .car { white-space: nowrap; }
  .car .who { color: var(--text-2); margin-right: 4px; }
  .car .res { font-weight: 600; }
  .car.dim .res { font-weight: 400; color: var(--text-3); }
  .car .win { color: var(--text); }
  .car .tag { margin-left: 4px; }
  .car sup { font-size: 0.62rem; margin-left: 2px; color: var(--text-3); font-weight: 400; }
  .seasons .tag { margin-left: 8px; }
  .seasons .tag.slot { visibility: hidden; }
  .seasons button.link { font-variant-numeric: tabular-nums; }
  .seasons th button.sort.on { color: var(--text); }
  .seasons th button.sort .arrow { display: inline-block; width: 1ch; margin-left: 3px; }
  .seasons th button.sort:hover { color: var(--text); }
</style>
