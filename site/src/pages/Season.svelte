<script>
  import { route, setQuery, href } from "../lib/router.svelte.js";
  import { getSeason } from "../lib/data.js";
  import { fmtPts, fmtDate } from "../lib/format.js";
  import { competitorsAsOf, completedRounds, leaders } from "../lib/season.js";
  import { pointsChart, bumpChart, styleHighlights } from "../lib/charts.js";
  import Chart from "../lib/Chart.svelte";
  import Info from "../lib/Info.svelte";
  import FlagAxis from "../lib/FlagAxis.svelte";

  let { index } = $props();

  // ---- URL state ----
  const year = $derived(Number(route.parts[1]) || index.current_season);
  let data = $state(null);
  let loadError = $state(null);
  $effect(() => {
    const y = year;
    loadError = null;
    getSeason(y)
      .then((d) => { if (y === year) data = d; })
      .catch(() => (loadError = `No data for ${y}.`));
  });

  const seasonInfo = $derived(index.seasons.find((s) => s.season === year));
  let era = $state("");
  $effect(() => { era = seasonInfo?.era ?? ""; });
  const seasonsInEra = $derived(index.seasons.filter((s) => !era || s.era === era));

  const champ = $derived(route.query.c === "constructor" && data?.has_constructors ? "constructor" : "driver");
  const rounds = $derived(data?.standings[champ]?.rounds ?? []);
  const asOf = $derived.by(() => {
    const r = Number(route.query.r);
    return rounds.includes(r) ? r : rounds.at(-1);
  });
  const rows = $derived(data && asOf ? competitorsAsOf(data, champ, asOf) : []);

  // Highlights: chosen ids, else the selected team's entries, else the top 4.
  const teamFilter = $derived(route.query.team ?? "");
  const teamsInSeason = $derived(
    data ? [...new Map(Object.values(data.teams).map((t) => [t.constructor_id, t.name])).entries()].sort((a, b) => a[1].localeCompare(b[1])) : [],
  );
  const MAX_HL = 8;
  const highlight = $derived.by(() => {
    const ids = (route.query.hl ?? "").split(",").filter((id) => rows.some((r) => r.id === id));
    if (ids.length) return ids.slice(0, MAX_HL);
    if (teamFilter) return rows.filter((r) => r.teams.some((t) => data.teams[t]?.constructor_id === teamFilter)).map((r) => r.id).slice(0, MAX_HL);
    return rows.filter((r) => r.pos != null).slice(0, 4).map((r) => r.id);
  });
  const hiStyle = $derived(styleHighlights(rows, highlight));

  function toggleHighlight(id) {
    let next = highlight.includes(id) ? highlight.filter((x) => x !== id) : [...highlight, id];
    if (next.length > MAX_HL) next = next.slice(-MAX_HL);
    setQuery({ hl: next.join(",") || undefined });
  }

  function setYear(y) {
    location.hash = href(["season", y], { c: route.query.c });
  }
  function setEra(e) {
    era = e;
    const list = index.seasons.filter((s) => !e || s.era === e);
    if (!list.some((s) => s.season === year)) setYear(list.at(-1).season);
  }

  // ---- derived display ----
  const showGross = $derived(Boolean(data?.has_drops) && champ === "driver");
  const races = $derived(data?.races ?? []);
  const asOfRace = $derived(races.find((r) => r.round === asOf));
  const isFinal = $derived(data && asOf === completedRounds(data).at(-1) && data.completed === data.rounds_total);

  const tiles = $derived.by(() => {
    if (!data || !asOf) return [];
    const drv = champ === "driver" ? rows : competitorsAsOf(data, "driver", asOf);
    const con = data.has_constructors ? (champ === "constructor" ? rows : competitorsAsOf(data, "constructor", asOf)) : null;
    return ["wins", "poles", "podiums"].map((k) => ({ key: k, driver: leaders(drv, k), team: con ? leaders(con, k) : null }));
  });

  // Stats table sorting
  let sortKey = $state("pos");
  let sortDir = $state(1);
  const columns = [
    ["pos", "Pos"], ["points", "Points"], ["wins", "Wins"], ["poles", "Poles"], ["podiums", "Podiums"],
    ["fastest_laps", "Fastest laps"], ["dnfs", "DNFs"], ["starts", "Starts"],
  ];
  function sortBy(k) {
    if (sortKey === k) sortDir = -sortDir;
    else { sortKey = k; sortDir = k === "pos" ? 1 : -1; }
  }
  const tableRows = $derived.by(() => {
    const val = (r) => r[sortKey] ?? (sortDir > 0 ? Infinity : -Infinity);
    const filtered = teamFilter ? rows.filter((r) => r.teams.some((t) => data.teams[t]?.constructor_id === teamFilter)) : rows;
    return [...filtered].sort((a, b) => (val(a) - val(b)) * sortDir || (a.pos ?? 999) - (b.pos ?? 999));
  });

  // Results matrix (drivers): rows in championship order as of the selected round.
  const matrixRows = $derived.by(() => {
    if (!data || !asOf) return [];
    const drv = champ === "driver" ? rows : competitorsAsOf(data, "driver", asOf);
    const scoped = teamFilter ? drv.filter((r) => r.teams.some((t) => data.teams[t]?.constructor_id === teamFilter)) : drv;
    // Only drivers who raced by the "standings after" round; later rounds are blank in the grid.
    const upTo = races.filter((r) => r.completed && r.round <= asOf).length;
    return scoped.filter((r) => r.results?.slice(0, upTo).some((x) => x && x.s && x.s !== "DNQ" && x.s !== "DNP") || teamFilter);
  });
  const doneRaces = $derived(races.filter((r) => r.completed));
  // Per-driver results are indexed by completed race; map each round to that index.
  const resultIdx = $derived(new Map(doneRaces.map((r, i) => [r.round, i])));

  function cellClass(x) {
    if (!x || !x.f) return "empty";
    const p = Number(x.f);
    if (p === 1) return "win";
    if (p <= 3) return "podium";
    if (x.p > 0) return "points";
    if (x.s === "Finished") return "finish";
    return "out";
  }
  const cellText = (x) => (!x || !x.f ? "" : x.s === "Finished" ? x.f : x.s === "DNF" ? "Ret" : x.s);

  let matrixLimit = $state(true);

  // Podium per completed race, from the drivers' per-race results (index = completed race index).
  const podiums = $derived.by(() => {
    const m = new Map();
    if (!data) return m;
    const drv = data.standings.driver.competitors;
    doneRaces.forEach((race, i) => {
      const top = [null, null, null];
      for (const d of drv) {
        const x = d.results?.[i];
        const f = Number(x?.f);
        if (f >= 1 && f <= 3 && !top[f - 1])
          top[f - 1] = { name: data.drivers[d.id]?.name ?? d.id, color: data.teams[x.t]?.color ?? "#888" };
      }
      m.set(race.round, top);
    });
    return m;
  });

</script>

<div class="wrap">
  <div class="controls card bar" role="group" aria-label="Season filters">
    <label class="field"><span>Era</span>
      <select value={era} onchange={(e) => setEra(e.currentTarget.value)}>
        <option value="">All eras</option>
        {#each index.eras as e}<option value={e.id}>{e.name} ({e.from}–{Math.min(e.to, index.current_season)})</option>{/each}
      </select>
    </label>
    <label class="field"><span>Season</span>
      <select value={year} onchange={(e) => setYear(e.currentTarget.value)}>
        {#each [...seasonsInEra].reverse() as s}<option value={s.season}>{s.season}</option>{/each}
      </select>
    </label>
    <div class="field"><span>Championship</span>
      <div class="seg">
        <button aria-pressed={champ === "driver"} onclick={() => setQuery({ c: undefined, hl: undefined })}>Drivers</button>
        <button aria-pressed={champ === "constructor"} disabled={data && !data.has_constructors}
          title={data && !data.has_constructors ? "No constructors' championship before 1958" : ""}
          onclick={() => setQuery({ c: "constructor", hl: undefined })}>Constructors</button>
      </div>
    </div>
    <label class="field"><span>Standings after</span>
      <select value={asOf} onchange={(e) => setQuery({ r: e.currentTarget.value })}>
        {#each rounds as r}<option value={r}>R{r} {races.find((x) => x.round === r)?.name}</option>{/each}
      </select>
    </label>
    <label class="field"><span>Team</span>
      <select value={teamFilter} onchange={(e) => setQuery({ team: e.currentTarget.value || undefined, hl: undefined })}>
        <option value="">All teams</option>
        {#each teamsInSeason as [id, name]}<option value={id}>{name}</option>{/each}
      </select>
    </label>
  </div>
  {#if data && !data.has_constructors}
    <p class="note">There was no constructors' championship before 1958.</p>
  {/if}

  <div class="head">
    <div>
      <h1>{year} season</h1>
      {#if data}
        <p class="sub">
          {#if data.era_name}<span class="era">{data.era_name}.</span>{/if}
          {data.completed} of {data.rounds_total} rounds run{#if !isFinal && asOfRace}, standings after round {asOf}, {asOfRace.name}{/if}.
          {#if data.has_drops}<span class="tag">Dropped scores</span>{/if}
        </p>
      {/if}
    </div>
  </div>

  {#if data && rounds.length}
    <!-- Leader tiles -->
    <section class="card tiles" aria-label="Season leaders">
      {#each tiles as t}
        <div class="tile">
          <h3>Most {t.key[0].toUpperCase() + t.key.slice(1)}</h3>
          {#each [["Driver", t.driver], ["Team", t.team]] as [label, l]}
            {#if l}
              <div class="leader">
                <span class="who">
                  <span class="lab">{label}</span>
                  {#if l.rows.length === 0}–{:else if l.rows.length > 2}{l.rows.length} tied{:else}
                    {#each l.rows as r, i}{i ? " & " : ""}<span class="swatch" style:background={r.color}></span>{#if label === "Driver"}<a href={href(["driver", r.id])}>{r.name}</a>{:else if r.constructor_id}<a href={href(["constructor", r.constructor_id])}>{r.name}</a>{:else}{r.name}{/if}{/each}
                  {/if}
                </span>
                <span class="val num">{l.value}</span>
              </div>
            {/if}
          {/each}
        </div>
      {/each}
    </section>
  {/if}

  {#if loadError}
    <p class="card">{loadError}</p>
  {:else if !data}
    <p class="note">Loading…</p>
  {:else if !rounds.length}
    <p class="card">No rounds have run yet this season.</p>
  {:else}

    <!-- Highlight chips -->
    <div class="chips" aria-label="Highlighted in charts">
      <span class="note">In the charts:</span>
      {#each highlight as id}
        {@const r = rows.find((x) => x.id === id)}
        {@const s = hiStyle.get(id)}
        <button class="chip" onclick={() => toggleHighlight(id)} aria-label={`Remove ${r?.name} from highlights`}>
          <svg width="18" height="8" aria-hidden="true"><line x1="0" y1="4" x2="18" y2="4" stroke={s?.color} stroke-width="2.5" stroke-dasharray={s?.dash} /></svg>
          {r?.name} <span aria-hidden="true">×</span>
        </button>
      {/each}
      {#if highlight.length < MAX_HL}
        <select class="add" value="" aria-label={`Add a ${champ === "driver" ? "driver" : "team"} to the charts`}
          onchange={(e) => { const v = e.currentTarget.value; e.currentTarget.value = ""; if (v) toggleHighlight(v); }}>
          <option value="">+ Add {champ === "driver" ? "driver" : "team"}</option>
          {#each rows.filter((r) => !highlight.includes(r.id)) as r (r.id)}
            <option value={r.id}>{r.pos ? `P${r.pos} ` : ""}{r.name}</option>
          {/each}
        </select>
      {/if}
      <span class="note">Up to {MAX_HL}. You can also click rows in the standings table.</span>
    </div>

    <section class="section card">
      <div class="section-head">
        <h2>Points by Round<Info>Points that count toward the championship, after each round. Hover a line for the race; click a flag to see the standings after that round.</Info></h2>
        {#if showGross}<span class="note">Solid lines: points that count. Faint lines: all points scored, including dropped results.</span>{/if}
      </div>
      <Chart label="Cumulative points by round" make={(w) => pointsChart({ rows, races, rounds, asOf, highlight, showGross, width: w })}>
        {#snippet children(el)}<FlagAxis plotEl={el} {races} {rounds} onpick={(r) => setQuery({ r })} />{/snippet}
      </Chart>
    </section>

    <section class="section card">
      <div class="section-head">
        <h2>Championship Position<Info>Hover a line to follow one {champ === "driver" ? "driver" : "team"}. Click a flag to see the standings after that round.</Info></h2>
      </div>
      <Chart label="Championship position by round" make={(w) => bumpChart({ rows, races, rounds, asOf, highlight, width: w })}>
        {#snippet children(el)}<FlagAxis plotEl={el} {races} {rounds} onpick={(r) => setQuery({ r })} />{/snippet}
      </Chart>
    </section>

    <section class="section card">
      <div class="section-head">
        <h2>{champ === "driver" ? "Drivers" : "Constructors"} After Round {asOf}<Info label="About this table">Wins, poles and podiums are Grands Prix only. Sprints add points.</Info></h2>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              {#each columns as [k, label], i}
                {#if i === 1}<th>{champ === "driver" ? "Driver" : "Constructor"}</th>{/if}
                <th class:num={true} aria-sort={sortKey === k ? (sortDir > 0 ? "ascending" : "descending") : undefined}>
                  <button class="sort" onclick={() => sortBy(k)}>{label}{sortKey === k ? (sortDir > 0 ? " ↑" : " ↓") : ""}</button>
                </th>
                {#if k === "points" && showGross}<th class="num">Gross</th>{/if}
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each tableRows as r (r.id)}
              <tr class="pick" class:hl={highlight.includes(r.id)} onclick={() => toggleHighlight(r.id)}>
                <td class="num">{r.pos ?? "–"}</td>
                <td>
                  {#if champ === "driver"}
                    {#each r.teams as t}<span class="swatch" style:background={data.teams[t]?.color} title={data.teams[t]?.label}></span>{/each}
                    {#if r.nat}<span class={`fi fi-${r.nat}`}></span>{/if}{r.name}
                    <span class="teamname">{r.teams.map((t) => data.teams[t]?.label).join(" / ")}</span>
                  {:else}
                    <span class="swatch" style:background={r.color}></span>{r.name}
                  {/if}
                  {#if r.excluded}<span class="tag">Excluded</span>{/if}
                </td>
                <td class="num strong">{fmtPts(r.points)}</td>
                {#if showGross}<td class="num dim">{fmtPts(r.gross)}</td>{/if}
                <td class="num">{r.wins || ""}</td>
                <td class="num">{r.poles || ""}</td>
                <td class="num">{r.podiums || ""}</td>
                <td class="num">{r.fastest_laps || ""}</td>
                <td class="num">{r.dnfs || ""}</td>
                <td class="num">{r.starts}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </section>

    <section class="section card">
      <div class="section-head">
        <h2>Calendar<Info label="About this table">Click a race for the full result.</Info></h2>
      </div>
      <div class="table-wrap">
        <table class="calendar">
          <thead>
            <tr><th class="num">Rnd</th><th>Grand Prix</th><th>Date</th><th>P1</th><th class="lo">P2</th><th class="lo">P3</th></tr>
          </thead>
          <tbody>
            {#each races as r (r.round)}
              {@const pod = podiums.get(r.round) ?? []}
              <tr class:upcoming={!r.completed} class:sel={r.round === asOf} onclick={() => (location.hash = href(["race", year, r.round]))}>
                <td class="num rnd">{r.round}</td>
                <td>
                  <a class="gp" href={href(["race", year, r.round])}><span class={`fi fi-${r.cc}`}></span>{r.name}</a>
                  {#if r.sprint}<span class="tag">Sprint</span>{/if}
                  {#if r.indy}<span class="tag">Indy 500</span>{/if}
                  <span class="circ">{r.circuit}</span>
                </td>
                <td class="date">{fmtDate(r.date)}</td>
                {#if r.completed}
                  {#each [0, 1, 2] as i}
                    <td class:lo={i > 0} class:p1={i === 0}>
                      {#if pod[i]}<span class="swatch" style:background={pod[i].color}></span>{pod[i].name}{:else}–{/if}
                    </td>
                  {/each}
                {:else}
                  <td colspan="3"><span class="tag">Upcoming</span></td>
                {/if}
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
    </section>

    <section class="section card">
      <div class="section-head">
        <h2>Driver Results</h2>
        <span class="legend note">
          <span class="cell win">1</span> win <span class="cell podium">2</span> podium
          <span class="cell points">6</span> points <span class="cell finish">14</span> finished
          <span class="cell out">Ret</span> retired <sup>S</sup> sprint position
        </span>
      </div>
      <div class="table-wrap">
        <table class="matrix">
          <thead>
            <tr>
              <th>Driver</th>
              {#each races as r}
                <th class="rc" class:sel={r.round === asOf} class:upcoming={!r.completed || r.round > asOf}>
                  <a href={href(["race", year, r.round])} title={`R${r.round} ${r.name}`}><span class={`fi fi-${r.cc}`}></span><br />{r.round}</a>
                </th>
              {/each}
              <th class="num">Pts</th>
            </tr>
          </thead>
          <tbody>
            {#each matrixLimit ? matrixRows.slice(0, 25) : matrixRows as d (d.id)}
              <tr>
                <!-- Rounds after the "standings after" round are left blank, as if not yet run. -->
                <td class="who"><span class="swatch" style:background={d.color}></span>{d.short}</td>
                {#each races as race}
                  {@const later = !race.completed || race.round > asOf}
                  {@const i = later ? null : resultIdx.get(race.round)}
                  {@const x = i == null ? null : d.results?.[i]}
                  <td class={`cell ${cellClass(x)}`} class:upcoming={later}
                    title={x ? `${race.name}: ${x.s === "Finished" ? `P${x.f}` : x.s}${x.sp ? `, sprint P${x.sp}` : ""}${x.p ? `, ${fmtPts(x.p)} pts` : ""}${x.q ? ", pole" : ""}${x.fl ? ", fastest lap" : ""}` : !race.completed ? `${race.name}: upcoming` : later ? `${race.name}: after round ${asOf}` : race.name}>
                    {cellText(x)}{#if x?.sp && Number(x.sp) <= 8}<sup>{x.sp}</sup>{/if}
                  </td>
                {/each}
                <td class="num strong">{fmtPts(d.points)}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      {#if matrixRows.length > 25}
        <button class="btn more" onclick={() => (matrixLimit = !matrixLimit)}>
          {matrixLimit ? `Show all ${matrixRows.length} drivers` : "Show top 25"}
        </button>
      {/if}
    </section>
  {/if}
</div>

<style>
  .head { padding: 24px 0 16px; }
  .sub { color: var(--text-2); margin: 8px 0 0; display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .bar { padding: 14px 16px; margin-top: 24px; }
  .era { color: var(--text); font-weight: 500; }
  .tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); padding: 0; }
  .tile { padding: 16px 22px 18px; }
  .tile + .tile { border-left: 1px solid var(--line); }
  @media (max-width: 760px) { .tile + .tile { border-left: 0; border-top: 1px solid var(--line); } }
  .leader { display: flex; justify-content: space-between; align-items: flex-end; align-items: last baseline; gap: 8px; margin-top: 10px; }
  .who { font-weight: 500; min-width: 0; }
  .who a { color: inherit; text-decoration: none; }
  .who a:hover { text-decoration: underline; }
  .lab { display: block; font-size: 0.8rem; color: var(--text-3); }
  .val { font-size: 2rem; font-weight: 700; line-height: 1; font-variant-numeric: tabular-nums; letter-spacing: -0.01em; }
  .chips .add { field-sizing: content; font-size: 0.9rem; font-weight: 650; font-stretch: 100%; height: 30px; }
  .chips { display: flex; flex-wrap: wrap; gap: 8px 18px; align-items: center; margin-top: 20px; }
  .chip {
    font: inherit; font-size: 0.9rem; font-weight: 600; display: inline-flex; align-items: center; gap: 7px;
    background: none; border: 0; padding: 4px 0; color: var(--text);
  }
  .chip > span { color: var(--text-3); }
  .chip:hover > span { color: var(--accent); }
  .strong { font-weight: 600; }
  .dim { color: var(--text-3); }
  .teamname { color: var(--text-3); font-size: 0.82rem; margin-left: 6px; }
  tr.pick { cursor: pointer; }
  tr.hl td { background: color-mix(in srgb, var(--accent) 4%, transparent); }
  tr.hl td:first-child { box-shadow: inset 3px 0 0 var(--accent); }

  .matrix { font-size: 0.78rem; }
  .matrix th.rc { text-align: center; padding: 6px 2px; font-variant-numeric: tabular-nums; }
  .matrix th.rc a { text-decoration: none; color: var(--text-2); }
  .matrix th.rc.sel { box-shadow: inset 0 -2px 0 var(--accent); }
  .matrix th.rc :global(.fi) { margin: 0 0 2px; }
  .matrix td { padding: 3px; }
  .matrix td.who { padding-right: 10px; font-weight: 500; position: sticky; left: 0; background: var(--surface); }
  .cell {
    text-align: center; font-variant-numeric: tabular-nums; min-width: 30px; border-bottom: 2px solid var(--surface); color: var(--text);
    border-right: 2px solid var(--surface); border-radius: 3px;
  }
  td.cell.upcoming { opacity: 1; background: color-mix(in srgb, var(--text) 3%, var(--surface)); }
  .matrix th.rc.upcoming { opacity: 0.5; }
  .cell sup { font-size: 0.62rem; margin-left: 1px; }
  /* One hue, ordinal: win darkest to finished lightest. Retirements are text-only. */
  .cell.win { background: var(--text); color: var(--surface); font-weight: 600; }
  .cell.podium { background: color-mix(in srgb, var(--text) 62%, var(--surface)); color: var(--surface); }
  .cell.points { background: color-mix(in srgb, var(--text) 28%, var(--surface)); }
  .cell.finish { background: color-mix(in srgb, var(--text) 9%, var(--surface)); }
  .cell.out { color: var(--text-3); }
  .legend { display: flex; flex-wrap: wrap; gap: 4px 6px; align-items: center; }
  .legend .cell { display: inline-block; min-width: 26px; padding: 0 3px; font-size: 0.75rem; }
  .more { margin-top: 10px; }

  .calendar tbody tr { cursor: pointer; }
  .calendar tbody tr:hover td { background: var(--surface-2); }
  .calendar tr.sel td { background: color-mix(in srgb, var(--accent) 4%, transparent); }
  .calendar tr.sel td:first-child { box-shadow: inset 3px 0 0 var(--accent); }
  .calendar .rnd { color: var(--text-3); width: 40px; }
  .calendar .gp { font-weight: 600; text-decoration: none; color: var(--text); }
  .calendar .circ { display: block; color: var(--text-3); font-size: 0.8rem; }
  .calendar .date { white-space: nowrap; color: var(--text-2); }
  .calendar td.p1 { font-weight: 600; }
  .calendar td { white-space: nowrap; }
  .calendar td:nth-child(2) { white-space: normal; }
  .calendar tr.upcoming td { color: var(--text-3); }
  .calendar tr.upcoming .gp { color: var(--text-2); }
  @media (max-width: 760px) { .calendar .lo { display: none; } }
</style>
