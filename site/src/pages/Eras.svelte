<script>
  import { route, setQuery, href } from "../lib/router.svelte.js";
  import { getEras } from "../lib/data.js";
  import { aggregate, byDominance, byWins, pct, topTeams, winsShareChart } from "../lib/eras.js";
  import Chart from "../lib/Chart.svelte";

  let { index } = $props();

  let data = $state(null);
  let error = $state(null);
  getEras().then((d) => (data = d)).catch((e) => (error = e.message));

  const eras = $derived(index.eras);
  const years = $derived(index.seasons.map((s) => s.season));
  const seasonInfo = $derived(new Map(index.seasons.map((s) => [s.season, s])));
  const complete = (s) => s.completed === s.rounds;

  // Default: the latest era whose seasons are all finished.
  const defaultEra = $derived(
    eras.findLast((e) => index.seasons.filter((s) => s.season >= e.from && s.season <= e.to).every(complete)) ?? eras.at(-1),
  );

  // ---- selection: #/eras/<era-id>, or ?from=&to= for a custom range ----
  const range = $derived.by(() => {
    const lo = years[0], hi = years.at(-1);
    if (route.query.from || route.query.to) {
      let a = Number(route.query.from) || lo, b = Number(route.query.to) || hi;
      a = Math.min(Math.max(a, lo), hi); b = Math.min(Math.max(b, lo), hi);
      return a <= b ? [a, b] : [b, a];
    }
    const e = eras.find((x) => x.id === route.parts[1]) ?? defaultEra;
    return [e.from, e.to];
  });
  const era = $derived(eras.find((e) => e.from === range[0] && e.to === range[1]) ?? null);
  const rangeText = $derived(range[0] === range[1] ? String(range[0]) : `${range[0]}–${range[1]}`);

  function pickEra(id) {
    if (id === "custom") return setQuery({ from: range[0], to: range[1] });
    history.replaceState(null, "", href(["eras", id], { ...route.query, from: undefined, to: undefined }));
    route.parts = ["eras", id];
    route.query = Object.fromEntries(Object.entries(route.query).filter(([k]) => k !== "from" && k !== "to"));
  }
  function setRange(a, b) {
    const e = eras.find((x) => x.from === a && x.to === b);
    if (e) pickEra(e.id);
    else setQuery({ from: a, to: b });
  }

  const kind = $derived(route.query.c === "constructor" ? "constructor" : "driver");
  const MIN_STARTS = [1, 5, 10, 25, 50, 100];
  const minStarts = $derived(MIN_STARTS.includes(Number(route.query.min)) ? Number(route.query.min) : 10);

  // ---- seasons in range ----
  const seasons = $derived(index.seasons.filter((s) => s.season >= range[0] && s.season <= range[1]));
  const races = $derived(seasons.reduce((n, s) => n + s.completed, 0));
  const inProgress = $derived(seasons.find((s) => !complete(s)));

  // ---- aggregates ----
  const drv = $derived(data ? aggregate(data.driver_seasons, range[0], range[1]) : []);
  const con = $derived(data ? aggregate(data.constructor_seasons, range[0], range[1]) : []);
  const dName = (id) => data?.drivers[id]?.name ?? id;
  const dLast = (id) => data?.drivers[id]?.last ?? dName(id);
  const cName = (id) => data?.constructors[id]?.name ?? id;

  const tiles = $derived.by(() => {
    if (!data || !seasons.length) return [];
    const top = (rows, f) => [...rows].sort(f)[0];
    const titleD = top(drv, (a, b) => b.ch - a.ch || b.w - a.w);
    const winD = top(drv, (a, b) => b.w - a.w || b.wr - a.wr);
    const winC = top(con, byWins);
    const winners = drv.filter((d) => d.w > 0).length;
    // Best single season by share of the season's races won.
    let best = null;
    for (const r of data.driver_seasons) {
      if (r.y < range[0] || r.y > range[1] || !r.w) continue;
      const n = seasonInfo.get(r.y).completed;
      const share = r.w / n;
      if (!best || share > best.share || (share === best.share && r.w > best.w)) best = { ...r, n, share };
    }
    return [
      { label: "Seasons", value: seasons.length, sub: `${races} Grands Prix${inProgress ? `, ${inProgress.season} in progress` : ""}` },
      { label: "Race Winners", value: winners, sub: `${con.filter((c) => c.w > 0).length} winning teams` },
      titleD?.ch
        ? { label: "Most Titles", value: titleD.ch, sub: dName(titleD.id), href: href(["driver", titleD.id]) }
        : { label: "Most Titles", value: "–", sub: "No finished season yet" },
      { label: "Most Wins", value: winD?.w ?? 0, sub: winD ? `${dName(winD.id)}, ${pct(winD.w / races)} of races` : "", href: winD && href(["driver", winD.id]) },
      { label: "Top Team", value: winC?.w ?? 0, sub: winC ? `wins for ${cName(winC.id)}` : "", href: winC && href(["constructor", winC.id]) },
      best
        ? { label: "Best Season", value: pct(best.share), sub: `${dLast(best.id)} ${best.y}, ${best.w} of ${best.n} won`, href: href(["season", best.y]) }
        : { label: "Best Season", value: "–", sub: "" },
    ];
  });

  // ---- champions strip ----
  const champions = $derived.by(() => {
    if (!data) return [];
    return seasons.map((s) => {
      const d = data.driver_seasons.find((r) => r.y === s.season && (complete(s) ? r.ch : r.pos === 1));
      const c = data.constructor_seasons.find((r) => r.y === s.season && (complete(s) ? r.ch : r.pos === 1));
      return { season: s.season, done: complete(s), driver: d, team: c, color: d?.c ?? "#999999" };
    });
  });

  // ---- leaders table ----
  const COLS = {
    driver: [
      ["st", "Starts"], ["w", "Wins"], ["wr", "Win %"], ["p", "Poles"], ["prr", "Pole %"],
      ["pd", "Podiums"], ["pdr", "Podium %"], ["ch", "Titles"],
    ],
    constructor: [
      ["st", "Races"], ["w", "Wins"], ["wr", "Win %"], ["p", "Poles"], ["prr", "Pole %"],
      ["prr2", "Podium %"], ["one", "1-2s"], ["ch", "Titles"],
    ],
  };
  const RATE = new Set(["wr", "prr", "pdr", "prr2"]);
  let sortKey = $state(null);
  let sortDir = $state(-1);
  $effect(() => { kind; sortKey = null; sortDir = -1; });
  function sortBy(k) {
    if (sortKey === k) sortDir = -sortDir;
    else { sortKey = k; sortDir = -1; }
  }
  const leaders = $derived.by(() => {
    const rows = (kind === "driver" ? drv : con).filter((r) => r.st >= minStarts);
    const rank = kind === "driver" ? byDominance : byWins;
    if (!sortKey) return rows.sort(rank);
    return rows.sort((a, b) => (a[sortKey] - b[sortKey]) * sortDir || rank(a, b));
  });
  let limit = $state(true);
  $effect(() => { range; kind; minStarts; limit = true; });
  const fmtCell = (r, k) => (RATE.has(k) ? (r[k] ? pct(r[k]) : "") : r[k] || (k === "st" ? 0 : ""));

  // ---- wins chart ----
  const top = $derived(data ? topTeams(data.constructor_seasons, range[0], range[1]) : []);

  // ---- every era at a glance ----
  const glance = $derived.by(() => {
    if (!data) return [];
    return eras.map((e) => {
      const ss = index.seasons.filter((s) => s.season >= e.from && s.season <= e.to);
      const n = ss.reduce((k, s) => k + s.completed, 0);
      const d = aggregate(data.driver_seasons, e.from, e.to).sort(byDominance)[0];
      const c = aggregate(data.constructor_seasons, e.from, e.to).sort(byWins)[0];
      return { ...e, seasons: ss.length, races: n, d, c, winners: aggregate(data.driver_seasons, e.from, e.to).filter((x) => x.w).length };
    });
  });
</script>

<div class="wrap">
  <div class="controls card bar" role="group" aria-label="Era filters">
    <label class="field"><span>Era</span>
      <select value={era?.id ?? "custom"} onchange={(e) => pickEra(e.currentTarget.value)}>
        {#each eras as e}<option value={e.id}>{e.name} ({e.from === e.to ? e.from : `${e.from}–${e.to}`})</option>{/each}
        <option value="custom">Custom range</option>
      </select>
    </label>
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
  </div>

  <div class="head">
    <h1>{era ? era.name : rangeText}</h1>
    <p class="sub">
      {#if era}<span class="num">{rangeText}</span>{/if}
      {#if era?.reason}<span>{era.reason}</span>{:else if !era}<span>Custom range</span>{/if}
    </p>
  </div>

  {#if error}
    <p class="card section">Couldn't load the era data: {error}</p>
  {:else if !data}
    <p class="note">Loading…</p>
  {:else}
    <section class="card tiles" aria-label={`${rangeText} summary`}>
      {#each tiles as t}
        <div class="tile">
          <h3>{t.label}</h3>
          <div class="val num">{t.value}</div>
          {#if t.sub}<div class="tsub">{#if t.href}<a href={t.href}>{t.sub}</a>{:else}{t.sub}{/if}</div>{/if}
        </div>
      {/each}
    </section>
    <p class="note scope">Counts are Grands Prix only, sprints not included. Points aren't compared because scoring changed so often; rates per start are.</p>

    <section class="section card">
      <div class="section-head">
        <h2>Champions of the Era</h2>
        <span class="note">Each season in the drivers' champion's team colour, with the constructors' champion below. Click a season to open it.</span>
      </div>
      <div class="strip" style:--n={champions.length}>
        {#each champions as c (c.season)}
          <a class="champ" class:live={!c.done} href={href(["season", c.season])}
            title={`${c.season}: ${c.driver ? dName(c.driver.id) : "no champion"}${c.team ? `, ${cName(c.team.id)}` : ""}${c.done ? "" : " (leading so far)"}`}>
            <span class="bar-c" style:background={c.color}></span>
            <span class="yr num">{c.season}</span>
            <span class="who">{c.driver ? dLast(c.driver.id) : "–"}</span>
            <span class="team">{c.team ? cName(c.team.id) : c.season < 1958 ? "No title" : "–"}</span>
            {#if !c.done}<span class="tag">Leading</span>{/if}
          </a>
        {/each}
      </div>
      {#if range[0] < 1958}<p class="note foot">The constructors' championship started in 1958.</p>{/if}
    </section>

    <section class="section card">
      <div class="section-head">
        <h2>{kind === "driver" ? "Driver" : "Constructor"} Leaders</h2>
        <div class="inline">
          <label class="field row"><span>Min starts</span>
            <select value={minStarts} onchange={(e) => setQuery({ min: Number(e.currentTarget.value) === 10 ? undefined : e.currentTarget.value })}>
              {#each MIN_STARTS as m}<option value={m}>{m === 1 ? "Any" : m}</option>{/each}
            </select>
          </label>
          <div class="seg" role="group" aria-label="Show">
            <button aria-pressed={kind === "driver"} onclick={() => setQuery({ c: undefined })}>Drivers</button>
            <button aria-pressed={kind === "constructor"} onclick={() => setQuery({ c: "constructor" })}>Constructors</button>
          </div>
        </div>
      </div>
      <div class="table-wrap">
        <table class="leaders">
          <thead>
            <tr>
              <th class="num">#</th>
              <th>{kind === "driver" ? "Driver" : "Constructor"}</th>
              <th>Years</th>
              {#each COLS[kind] as [k, label]}
                <th class="num" class:rate={RATE.has(k)} aria-sort={sortKey === k ? (sortDir > 0 ? "ascending" : "descending") : undefined}>
                  <button class="sort" onclick={() => sortBy(k)}>{label}{sortKey === k ? (sortDir > 0 ? " ↑" : " ↓") : ""}</button>
                </th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each limit ? leaders.slice(0, 20) : leaders as r, i (r.id)}
              <tr>
                <td class="num dim">{i + 1}</td>
                <td class="nowrap">
                  <span class="swatch" style:background={r.color}></span>
                  {#if kind === "driver"}
                    {#if data.drivers[r.id]?.nat}<span class={`fi fi-${data.drivers[r.id].nat}`}></span>{/if}<a href={href(["driver", r.id])}>{dName(r.id)}</a>
                  {:else}
                    {#if data.constructors[r.id]?.cc}<span class={`fi fi-${data.constructors[r.id].cc}`}></span>{/if}<a href={href(["constructor", r.id])}>{cName(r.id)}</a>
                  {/if}
                </td>
                <td class="dim num">{r.first === r.last ? r.first : `${r.first}–${r.last}`}</td>
                {#each COLS[kind] as [k]}
                  <td class="num" class:rate={RATE.has(k)} class:strong={k === (sortKey ?? (kind === "driver" ? "ch" : "w"))}>{fmtCell(r, k)}</td>
                {/each}
              </tr>
            {:else}
              <tr><td colspan="11" class="dim">Nobody has {minStarts} starts in these years.</td></tr>
            {/each}
          </tbody>
        </table>
      </div>
      {#if leaders.length > 20}
        <button class="btn more" onclick={() => (limit = !limit)}>{limit ? `Show all ${leaders.length}` : "Show fewer"}</button>
      {/if}
      <p class="note foot">
        {kind === "driver" ? "Drivers" : "Constructors"} with at least {minStarts} start{minStarts === 1 ? "" : "s"} from {rangeText}, ranked by {kind === "driver" ? "titles, then wins" : "wins, then titles"}. Click a column to sort by it.
        {#if kind === "constructor"}Podium % is the share of races with at least one car on the podium.{/if}
        {#if range[0] <= 1960}The Indy 500 counts as a race from 1950 to 1960, as in the official records.{/if}
      </p>
    </section>

    {#if seasons.length > 1 || races > 0}
      <section class="section card">
        <div class="section-head">
          <h2>Share of Wins by Constructor</h2>
          <span class="note">Each bar is one season's races. Click a bar to open that season.</span>
        </div>
        <ul class="legend">
          {#each top as x}<li><span class="key" style:background={x.color}></span>{cName(x.id)} <span class="dim num">{x.w}</span></li>{/each}
          <li><span class="key other"></span>Other teams</li>
        </ul>
        <Chart label="Share of each season's races won, by constructor"
          make={(w) => winsShareChart({ conRows: data.constructor_seasons, seasons, names: data.constructors, top, width: w,
            onpick: (y) => (location.hash = href(["season", y])) })} />
        {#if top.some((x) => x.tint)}<p class="note foot">Teams with similar colours are shown lighter.</p>{/if}
      </section>
    {/if}

    <section class="section card">
      <div class="section-head">
        <h2>Every Era at a Glance</h2>
        <span class="note">The most successful driver (titles, then wins) and constructor (wins) in each era. Click an era to open it.</span>
      </div>
      <div class="table-wrap">
        <table class="glance">
          <thead>
            <tr><th>Era</th><th>Years</th><th class="num">Races</th><th>Top driver</th><th>Top constructor</th><th class="num">Race winners</th></tr>
          </thead>
          <tbody>
            {#each glance as g (g.id)}
              <tr class:here={era?.id === g.id} onclick={() => pickEra(g.id)}>
                <td class="nowrap"><button class="link strong" onclick={(e) => { e.stopPropagation(); pickEra(g.id); }}>{g.name}</button></td>
                <td class="dim num">{g.from === g.to ? g.from : `${g.from}–${g.to}`}</td>
                <td class="num">{g.races}</td>
                <td class="nowrap">
                  {#if g.d}<span class="swatch" style:background={g.d.color}></span>{dName(g.d.id)}
                    <span class="dim">{g.d.ch ? `${g.d.ch} title${g.d.ch === 1 ? "" : "s"}, ` : ""}{g.d.w} wins</span>{/if}
                </td>
                <td class="nowrap">
                  {#if g.c}<span class="swatch" style:background={g.c.color}></span>{cName(g.c.id)}
                    <span class="dim">{g.c.w} wins, {pct(g.c.w / g.races)}</span>{/if}
                </td>
                <td class="num">{g.winners}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      <p class="note foot">Era boundaries are a working draft, set in <code>config/eras.csv</code>.</p>
    </section>
  {/if}
</div>

<style>
  .bar { padding: 14px 16px; margin-top: 24px; }
  .head { padding: 24px 0 16px; }
  .sub { color: var(--text-2); margin: 8px 0 0; display: flex; flex-wrap: wrap; gap: 4px 0; }
  .sub span + span::before { content: "·"; margin: 0 8px; color: var(--text-3); }

  .tiles { display: grid; grid-template-columns: repeat(6, 1fr); padding: 0; }
  .tile { padding: 14px 18px 16px; min-width: 0; }
  .tile + .tile { border-left: 1px solid var(--line); }
  .val { font-size: 1.9rem; font-weight: 700; line-height: 1.1; margin-top: 6px; letter-spacing: -0.01em; }
  .tsub { font-size: 0.8rem; color: var(--text-3); margin-top: 2px; }
  .tsub a { color: inherit; }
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
  .foot { margin: 10px 0 0; }
  .inline { display: flex; align-items: center; gap: 10px 32px; flex-wrap: wrap; }
  .field.row { flex-direction: row; align-items: center; gap: 8px; }
  button.link { all: unset; cursor: pointer; text-decoration: underline; text-underline-offset: 0.18em; color: var(--text); }
  button.link:focus-visible { outline: 2px solid var(--accent); }

  .strip { display: grid; grid-template-columns: repeat(auto-fill, minmax(96px, 1fr)); gap: 6px; }
  .champ {
    display: flex; flex-direction: column; gap: 2px; text-decoration: none; min-width: 0;
    padding: 0 0 6px; border-radius: 2px;
  }
  .champ:hover .who { text-decoration: underline; }
  .bar-c { display: block; height: 8px; border-radius: 2px; margin-bottom: 4px; }
  .champ.live .bar-c { opacity: 0.45; }
  .yr { font-size: 0.78rem; color: var(--text-3); }
  .who { font-weight: 700; font-size: 0.92rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .team { font-size: 0.8rem; color: var(--text-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .champ .tag { align-self: flex-start; margin-top: 2px; }

  .strong { font-weight: 600; }
  .dim { color: var(--text-3); }
  .nowrap { white-space: nowrap; }
  .leaders a { text-decoration: none; font-weight: 500; }
  .leaders a:hover { text-decoration: underline; }
  td.rate { color: var(--text-2); }
  td.rate.strong { color: var(--text); }
  .more { margin-top: 10px; }

  .legend { list-style: none; display: flex; flex-wrap: wrap; gap: 6px 16px; padding: 0; margin: 0 0 12px; font-size: 0.85rem; }
  .legend li { display: flex; align-items: center; gap: 6px; }
  .key { width: 12px; height: 12px; border-radius: 2px; display: inline-block; }
  .key.other { background: var(--muted-series); }

  .glance tbody tr { cursor: pointer; }
  .glance tr.here td { background: var(--surface-2); }
  .glance tr.here td:first-child { box-shadow: inset 3px 0 0 var(--accent); }
  .glance .dim { margin-left: 4px; }
  code { font-size: 0.85em; }
</style>
