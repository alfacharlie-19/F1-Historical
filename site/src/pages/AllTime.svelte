<script>
  import { route, setQuery, href } from "../lib/router.svelte.js";
  import { getEras, getAllTime, getConstructors } from "../lib/data.js";
  import { STATS, aggregate, pct, leaderChart, careerChart } from "../lib/alltime.js";
  import Chart from "../lib/Chart.svelte";
  import Info from "../lib/Info.svelte";
  import Picker from "../lib/Picker.svelte";

  let { index } = $props();

  let data = $state(null);
  let teamRows = $state(null);
  let teamList = $state(null);
  let error = $state(null);
  getEras().then((d) => (data = d)).catch((e) => (error = e.message));
  getConstructors().then((d) => (teamList = d.constructors)).catch(() => {});

  const eras = $derived(index.eras);
  const years = $derived(index.seasons.map((s) => s.season));

  // ---- selection, all in the query string ----
  const kind = $derived(route.query.c === "constructor" ? "constructor" : "driver");
  const stats = $derived(STATS[kind]);
  const stat = $derived(stats.find((s) => s.key === route.query.stat) ?? stats[0]);
  const rate = $derived(stat.rate && route.query.per === "1");
  const team = $derived(kind === "driver" ? route.query.team || null : null);

  const range = $derived.by(() => {
    const lo = years[0], hi = years.at(-1);
    const e = eras.find((x) => x.id === route.query.era);
    if (e) return [e.from, e.to];
    let a = Number(route.query.from) || lo, b = Number(route.query.to) || hi;
    a = Math.min(Math.max(a, lo), hi); b = Math.min(Math.max(b, lo), hi);
    return a <= b ? [a, b] : [b, a];
  });
  const allYears = $derived(range[0] === years[0] && range[1] === years.at(-1));
  const era = $derived(eras.find((e) => e.from === range[0] && e.to === range[1]) ?? null);
  const rangeText = $derived(range[0] === range[1] ? String(range[0]) : `${range[0]}–${range[1]}`);
  const yearsValue = $derived(allYears ? "all" : era ? era.id : "custom");

  function pickYears(v) {
    if (v === "all") setQuery({ era: undefined, from: undefined, to: undefined });
    else if (v === "custom") setQuery({ era: undefined, from: range[0], to: range[1] });
    else setQuery({ era: v, from: undefined, to: undefined });
  }
  function setRange(a, b) {
    const e = eras.find((x) => x.from === a && x.to === b);
    if (a === years[0] && b === years.at(-1)) pickYears("all");
    else if (e) pickYears(e.id);
    else setQuery({ era: undefined, from: a, to: b });
  }

  const MIN_STARTS = [1, 10, 25, 50, 100, 200];
  const minDefault = $derived(rate ? 50 : 1);
  const minStarts = $derived(MIN_STARTS.includes(Number(route.query.min)) ? Number(route.query.min) : minDefault);
  const unit = $derived(kind === "driver" ? "start" : "race");

  function pickStat(key, per = route.query.per) {
    const s = stats.find((x) => x.key === key);
    setQuery({ stat: key === stats[0].key ? undefined : key, per: s?.rate && per === "1" ? "1" : undefined });
  }
  function setRate(on) {
    // The minimum resets with the mode, since the useful default differs.
    setQuery({ per: on ? "1" : undefined, min: undefined });
  }
  function setKind(k) {
    setQuery({ c: k === "constructor" ? "constructor" : undefined, stat: undefined, per: undefined, team: undefined, min: undefined });
  }

  // Per-team driver rows load only when a team is chosen.
  $effect(() => {
    if (team && !teamRows) getAllTime().then((d) => (teamRows = d.driver_team_seasons)).catch((e) => (error = e.message));
  });

  // ---- aggregates ----
  const all = $derived.by(() => {
    if (!data) return [];
    if (kind === "constructor") return aggregate(data.constructor_seasons, { from: range[0], to: range[1] });
    if (team) return teamRows ? aggregate(teamRows, { from: range[0], to: range[1], team, teamKey: "t" }) : [];
    return aggregate(data.driver_seasons, { from: range[0], to: range[1] });
  });
  const valueOf = $derived((d) => (rate ? d[`${stat.rateKey ?? stat.key}_r`] : d[stat.key]));
  const ranked = $derived(
    all.filter((r) => r.st >= minStarts && (valueOf(r) > 0))
      .sort((a, b) => valueOf(b) - valueOf(a) || b.st - a.st || a.first - b.first),
  );

  const name = (id) => (kind === "driver" ? data?.drivers[id]?.name : data?.constructors[id]?.name) ?? id;
  const shortName = (id) => (kind === "driver" ? data?.drivers[id]?.last ?? name(id) : name(id));
  const teamName = (id) => data?.constructors[id]?.name ?? teamList?.find((t) => t.id === id)?.name ?? id;
  const seasons = $derived(index.seasons.filter((s) => s.season >= range[0] && s.season <= range[1]));
  const races = $derived(seasons.reduce((n, s) => n + s.completed, 0));

  // ---- record tiles: the leader in every stat under the current filters ----
  const tiles = $derived.by(() => {
    if (!all.length) return [];
    return stats.map((s) => {
      const v = (d) => (rate && s.rate ? d[`${s.rateKey ?? s.key}_r`] : d[s.key]);
      const pool = all.filter((d) => d.st >= (rate && s.rate ? minStarts : 1));
      const best = [...pool].sort((a, b) => v(b) - v(a) || b.st - a.st)[0];
      const val = best ? v(best) : 0;
      const tied = best ? pool.filter((d) => v(d) === val).sort((a, b) => b.st - a.st) : [];
      const who = !best || !val ? "Nobody yet"
        : tied.length === 1 ? name(best.id)
        : tied.length <= 3 ? tied.map((d) => shortName(d.id)).join(tied.length === 2 ? " and " : ", ")
        : `${tied.length} tied`;
      return { s, value: !best || !val ? "–" : rate && s.rate ? pct(val) : val, who };
    });
  });

  // ---- leaderboard chart ----
  const TOP = 20;
  const top = $derived(ranked.slice(0, TOP));
  const describe = (d) => {
    const yrs = d.first === d.last ? d.first : `${d.first}–${d.last}`;
    const main = kind === "driver" && !team && d.team ? `, mostly ${teamName(d.team)}` : "";
    const count = d[stat.rateKey ?? stat.key];
    const detail = rate
      ? `${count} ${stat.rateKey === "pr" ? "races with a podium" : stat.noun} in ${d.st} ${unit}s`
      : stat.key === "st" ? `${d.nSeasons} season${d.nSeasons === 1 ? "" : "s"}` : `${d.st} ${unit}s, ${pct(d[`${stat.key}_r`])} of them`;
    return `${name(d.id)}\n${yrs}${main}\n${detail}`;
  };
  const chartTitle = $derived(rate ? stat.rateLabel : `Most ${titleCase(stat.label)}`);
  const open = (id) => (location.hash = href([kind, id]));

  // ---- career chart: running totals for the top 8 ----
  const arcs = $derived(ranked.slice(0, 8));

  // ---- table ----
  const COLS = $derived(kind === "driver"
    ? [["st", "Starts"], ["w", "Wins"], ["w", "Win %", true], ["p", "Poles"], ["p", "Pole %", true],
       ["pd", "Podiums"], ["pd", "Podium %", true], ["fl", "Fastest laps"], ["ch", "Titles"]]
    : [["st", "Races"], ["w", "Wins"], ["w", "Win %", true], ["p", "Poles"], ["p", "Pole %", true],
       ["pd", "Podiums"], ["pd", "Podium %", true], ["one", "1-2s"], ["ch", "Titles"]]);
  const cell = (r, k, isRate) => {
    if (!isRate) return r[k] || (k === "st" ? 0 : "");
    const rk = kind === "constructor" && k === "pd" ? "pr" : k;
    return r[`${rk}_r`] ? pct(r[`${rk}_r`]) : "";
  };
  const isSorted = (k, isRate) => k === stat.key && !!isRate === rate;
  let limit = $state(true);
  $effect(() => { kind; stat; rate; range; team; minStarts; limit = true; });
  const teamItems = $derived(teamList ?? []);
  const titleCase = (s) => s.replace(/(^|\s)(\w)/g, (_, a, c) => a + c.toUpperCase());
</script>

<div class="wrap">
  <div class="controls card bar" role="group" aria-label="All-time filters">
    <div class="field"><span>Show</span>
      <div class="seg" role="group" aria-label="Show">
        <button aria-pressed={kind === "driver"} onclick={() => setKind("driver")}>Drivers</button>
        <button aria-pressed={kind === "constructor"} onclick={() => setKind("constructor")}>Constructors</button>
      </div>
    </div>
    <label class="field"><span>Years</span>
      <select value={yearsValue} onchange={(e) => pickYears(e.currentTarget.value)}>
        <option value="all">All years ({years[0]}–{years.at(-1)})</option>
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
    {#if kind === "driver"}
      <div class="field team"><span>Team</span>
        <div class="team-row">
          <Picker items={teamItems} value={team} label="Team" placeholder="Any team" onpick={(id) => setQuery({ team: id })} />
          {#if team}<button class="btn" onclick={() => setQuery({ team: undefined })}>Any team</button>{/if}
        </div>
      </div>
    {/if}
    <label class="field"><span>Min {unit}s</span>
      <select value={minStarts} onchange={(e) => setQuery({ min: Number(e.currentTarget.value) === minDefault ? undefined : e.currentTarget.value })}>
        {#each MIN_STARTS as m}<option value={m}>{m === 1 ? "Any" : m}</option>{/each}
      </select>
    </label>
  </div>

  <div class="head">
    <h1>All-time</h1>
    <p class="sub">
      <span class="num">{allYears ? `Every season, ${rangeText}` : era ? `${era.name}, ${rangeText}` : rangeText}</span>
      <span class="num">{races.toLocaleString()} Grands Prix</span>
      {#if team}<span>Driving for {teamName(team)}</span>{/if}
    </p>
  </div>

  {#if error}
    <p class="card section">Couldn't load the data: {error}</p>
  {:else if !data || (team && !teamRows)}
    <p class="note">Loading…</p>
  {:else}
    <section class="card tiles" aria-label="Record holders">
      {#each tiles as t}
        <button class="tile" aria-pressed={t.s.key === stat.key} onclick={() => pickStat(t.s.key, rate ? "1" : undefined)}>
          <h3>{rate && t.s.rate ? t.s.rateLabel : `Most ${titleCase(t.s.label)}`}</h3>
          <span class="val num">{t.value}</span>
          <span class="tsub">{t.who}</span>
        </button>
      {/each}
    </section>
    <p class="note scope">
      Counts are Grands Prix only, sprints not included. Points aren't ranked because scoring changed so often.
      {#if rate}Rates are per {unit}, for {kind === "driver" ? "drivers" : "constructors"} with at least {minStarts} {unit}s.{/if}
      {#if team}Titles count for the team the champion raced most that season.{/if}
    </p>

    <section class="section card">
      <div class="section-head">
        <h2>{chartTitle}<Info>
          <p>Top {top.length} {kind === "driver" ? "drivers" : "constructors"}{team ? ` at ${teamName(team)}` : ""}, {rangeText}{minStarts > 1 ? `, at least ${minStarts} ${unit}s` : ""}.
          Bars are in the colour of the team each {kind === "driver" ? "driver raced for most" : "constructor used most"}. Click a bar to open the profile.</p>
          {#if kind === "constructor" || (stat.key === "ch" && range[0] < 1958 && kind === "constructor") || (rate && stat.rateKey === "pr")}<p>
          {#if kind === "constructor"}Constructors are counted across all their engine suppliers.{/if}
          {#if stat.key === "ch" && range[0] < 1958 && kind === "constructor"}The constructors' championship started in 1958.{/if}
          {#if rate && stat.rateKey === "pr"}Podium rate is the share of races with at least one car on the podium.{/if}
          </p>{/if}
        </Info></h2>
        <div class="inline">
          <select class="stat-select" aria-label="Stat" value={stat.key} onchange={(e) => pickStat(e.currentTarget.value)}>
            {#each stats as s}<option value={s.key}>{s.label}</option>{/each}
          </select>
          <div class="seg stats" role="group" aria-label="Stat">
            {#each stats as s}
              <button aria-pressed={s.key === stat.key} onclick={() => pickStat(s.key)}>{s.label}</button>
            {/each}
          </div>
          <div class="seg" role="group" aria-label="Measure">
            <button aria-pressed={!rate} onclick={() => setRate(false)}>Total</button>
            <button aria-pressed={rate} disabled={!stat.rate} title={stat.rate ? undefined : `${stat.label} aren't shown per ${unit}`} onclick={() => setRate(true)}>Per {unit}</button>
          </div>
        </div>
      </div>
      {#if top.length}
        <Chart label={`${chartTitle}, top ${top.length}`}
          make={(w) => leaderChart({ rows: top, value: valueOf, rate, names: name, width: w, onpick: open, describe })} />
      {:else}
        <p class="note">Nobody has any {stat.noun} with these filters.</p>
      {/if}
    </section>

    {#if arcs.length > 1 && stat.key !== "st"}
      <section class="section card">
        <div class="section-head">
          <h2>How the Top {arcs.length} Got There<Info>Running total of {stat.noun} by season raced{allYears ? "" : `, counting from ${range[0]}`}: 1 is each one's first season, so careers from different decades line up. Hover a line for the year.{#if rate} Totals, for the top {arcs.length} by {stat.rateLabel.toLowerCase()}.{/if}</Info></h2>
        </div>
        <Chart label={`Running total of ${stat.noun} by season raced`}
          make={(w) => careerChart({ rows: arcs, key: stat.key, unit: stat.noun, names: name, shortNames: shortName, width: w })} />
      </section>
    {/if}

    <section class="section card">
      <div class="section-head">
        <h2>Full Leaderboard<Info label="About this table">{ranked.length} {kind === "driver" ? "drivers" : "constructors"}, each with at least one of the ranked stat. Click a column to rank by it.{#if range[0] <= 1960} The Indy 500 counts as a race from 1950 to 1960, as in the official records.{/if}</Info></h2>
      </div>
      <div class="table-wrap">
        <table class="leaders">
          <thead>
            <tr>
              <th class="num">#</th>
              <th>{kind === "driver" ? "Driver" : "Constructor"}</th>
              <th>Years</th>
              {#each COLS as [k, label, isRate]}
                <th class="num" class:rate={isRate} aria-sort={isSorted(k, isRate) ? "descending" : undefined}>
                  <button class="sort" onclick={() => pickStat(k, isRate ? "1" : undefined)}>{label}{isSorted(k, isRate) ? " ↓" : ""}</button>
                </th>
              {/each}
            </tr>
          </thead>
          <tbody>
            {#each limit ? ranked.slice(0, 50) : ranked as r, i (r.id)}
              <tr>
                <td class="num dim">{i + 1}</td>
                <td class="nowrap">
                  <span class="swatch" style:background={r.color}></span>
                  {#if kind === "driver"}
                    {#if data.drivers[r.id]?.nat}<span class={`fi fi-${data.drivers[r.id].nat}`}></span>{/if}<a href={href(["driver", r.id])}>{name(r.id)}</a>
                  {:else}
                    {#if data.constructors[r.id]?.cc}<span class={`fi fi-${data.constructors[r.id].cc}`}></span>{/if}<a href={href(["constructor", r.id])}>{name(r.id)}</a>
                  {/if}
                </td>
                <td class="dim num">{r.first === r.last ? r.first : `${r.first}–${r.last}`}</td>
                {#each COLS as [k, , isRate]}
                  <td class="num" class:rate={isRate} class:strong={isSorted(k, isRate)}>{cell(r, k, isRate)}</td>
                {/each}
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      {#if ranked.length > 50}
        <button class="btn more" onclick={() => (limit = !limit)}>{limit ? `Show all ${ranked.length}` : "Show fewer"}</button>
      {/if}
    </section>
  {/if}
</div>

<style>
  .bar { padding: 14px 16px; margin-top: 24px; }
  .team { min-width: 220px; flex: 0 1 280px; }
  .team-row { display: flex; gap: 8px; }
  .team-row .btn { white-space: nowrap; }
  .head { padding: 24px 0 16px; }
  .sub { color: var(--text-2); margin: 8px 0 0; display: flex; flex-wrap: wrap; gap: 4px 0; }
  .sub span + span::before { content: "·"; margin: 0 8px; color: var(--text-3); }

  .tiles { display: grid; grid-template-columns: repeat(6, 1fr); padding: 0; }
  .tile {
    all: unset; box-sizing: border-box; cursor: pointer; display: flex; flex-direction: column;
    padding: 14px 18px 16px; min-width: 0; position: relative;
  }
  .tile:hover { background: var(--surface-2); }
  .tile:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; }
  .tile[aria-pressed="true"] { box-shadow: inset 0 -3px 0 var(--accent); }
  .tile + .tile { border-left: 1px solid var(--line); }
  .val { font-size: 1.9rem; font-weight: 700; line-height: 1.1; margin-top: 6px; letter-spacing: -0.01em; }
  .tsub { font-size: 0.8rem; color: var(--text-3); margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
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
  .stat-select { display: none; }
  @media (max-width: 640px) {
    .seg.stats { display: none; }
    .stat-select { display: block; }
  }
  .seg.stats button { padding: 0 11px; white-space: nowrap; }

  .strong { font-weight: 600; }
  .dim { color: var(--text-3); }
  .nowrap { white-space: nowrap; }
  .leaders a { text-decoration: none; font-weight: 500; }
  .leaders a:hover { text-decoration: underline; }
  td.rate { color: var(--text-2); }
  td.rate.strong { color: var(--text); }
  .more { margin-top: 10px; }
</style>
