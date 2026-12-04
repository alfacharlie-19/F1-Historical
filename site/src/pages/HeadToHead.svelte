<script>
  import { route, setQuery, href } from "../lib/router.svelte.js";
  import { getDrivers, getDriver } from "../lib/data.js";
  import { fmtPts } from "../lib/format.js";
  import { started } from "../lib/driver.js";
  import {
    raceRows, careerStats, STAT_ROWS, leader, sharedRaces, tally,
    ARC_STATS, ARC_AXES, arcChart, standingsChart,
  } from "../lib/h2h.js";
  import Chart from "../lib/Chart.svelte";
  import Picker from "../lib/Picker.svelte";

  let { index } = $props();

  let list = $state(null);
  getDrivers().then((x) => (list = x));

  // ---- the two drivers ----
  let da = $state(null);
  let db = $state(null);
  let error = $state(null);
  const idA = $derived(route.parts[1] || list?.default);
  $effect(() => {
    const want = idA;
    if (!want) return;
    error = null;
    getDriver(want)
      .then((x) => { if (want === idA) da = x; })
      .catch(() => (error = `There's no driver called "${want}".`));
  });

  // With no second driver in the address, compare with A's most recent teammate.
  const idB = $derived.by(() => {
    if (route.parts[2]) return route.parts[2];
    if (!da || da.id !== idA) return null;
    for (const r of [...da.races].reverse()) if (r.m.length) return r.m[0].id;
    return null;
  });
  $effect(() => {
    const want = idB;
    if (!want) { db = null; return; }
    getDriver(want)
      .then((x) => { if (want === idB) db = x; })
      .catch(() => (error = `There's no driver called "${want}".`));
  });

  const ready = $derived(da && db && da.id === idA && db.id === idB);
  const same = $derived(ready && da.id === db.id);

  function go(a, b) {
    location.hash = href(["head-to-head", a, ...(b ? [b] : [])], route.query);
  }
  const pickA = (id) => go(id, idB);
  const pickB = (id) => go(idA, id);
  const swap = () => idB && go(idB, idA);

  // ---- derived comparison ----
  const short = (d) => d.last ?? d.name;
  const A = $derived(ready ? { d: da, rows: raceRows(da), short: short(da), stats: careerStats(da) } : null);
  const B = $derived(ready ? { d: db, rows: raceRows(db), short: short(db), stats: careerStats(db) } : null);

  const statRows = $derived.by(() => {
    if (!A) return [];
    return STAT_ROWS.map((row) => {
      const a = A.stats[row.key], b = B.stats[row.key];
      const lead = leader(row, A.stats, B.stats);
      const max = Math.max(a ?? 0, b ?? 0);
      const w = (v) => (row.bar === false || !max || v == null ? 0 : (v / max) * 100);
      return { ...row, a, b, lead, wa: w(a), wb: w(b) };
    });
  });
  const score = $derived(statRows.reduce((s, r) => (r.lead < 0 ? [s[0] + 1, s[1]] : r.lead > 0 ? [s[0], s[1] + 1] : s), [0, 0]));
  const overlap = $derived(A && A.stats.first <= B.stats.last && B.stats.first <= A.stats.last);

  const shared = $derived(A ? sharedRaces(A.rows, B.rows) : []);
  const both = $derived(shared.filter((r) => r.both));
  const total = $derived(tally(shared));
  const mates = $derived(both.filter((r) => r.a.m.some((x) => x.id === db.id)));

  // Shared seasons, newest first.
  const sharedSeasons = $derived.by(() => {
    if (!A) return [];
    const ys = [...new Set(shared.map((r) => r.y))].sort((x, y) => y - x);
    return ys.map((y) => {
      const rows = shared.filter((r) => r.y === y);
      const sa = da.seasons.find((s) => s.season === y), sb = db.seasons.find((s) => s.season === y);
      return { y, rows, t: tally(rows), sa, sb, mates: rows.some((r) => r.both && r.a.m.some((x) => x.id === db.id)) };
    });
  });

  // ---- charts ----
  const arcStat = $derived(ARC_STATS.find((s) => s.key === route.query.arc) ?? ARC_STATS[0]);
  const arcAxis = $derived(ARC_AXES.find((s) => s.key === route.query.x) ?? ARC_AXES[0]);

  // ---- race list ----
  let openSeason = $state(null);
  $effect(() => { idA; idB; openSeason = null; });

  // ---- quick picks: A's most frequent teammates ----
  const teammates = $derived.by(() => {
    if (!da || da.id !== idA) return [];
    const n = new Map();
    for (const r of da.races) for (const x of r.m) if (started(r) && started(x)) n.set(x.id, (n.get(x.id) ?? 0) + 1);
    return [...n].sort((a, b) => b[1] - a[1]).slice(0, 6).map(([id, k]) => ({ id, n: k, name: da.drivers[id]?.name ?? id }));
  });

  const span = (s) => (s.first === s.last ? String(s.first) : `${s.first}–${s.last}`);
  const resText = (r) => (!started(r) ? r.s : r.f ? `P${r.f}` : r.s === "DNF" ? "Ret" : r.s);
  const teamName = (d, y) => d.seasons.find((s) => s.season === y)?.teams.map((t) => t.label).join(" / ") ?? "";
  const teamColor = (d, y, tid) => d.seasons.find((s) => s.season === y)?.teams.find((t) => t.id === tid)?.color;
  const posText = (s) => (s?.pos ? `P${s.pos}` : "–");
  const mainTeams = (d) => {
    const m = new Map();
    for (const s of d.seasons) for (const t of s.teams) if (!m.has(t.constructor_id)) m.set(t.constructor_id, t);
    return [...m.values()];
  };
</script>

<div class="wrap">
  <div class="controls card bar" role="group" aria-label="Drivers to compare">
    <div class="field grow"><span>Driver A</span>
      <Picker items={list?.drivers ?? []} value={idA} label="Driver A" onpick={pickA} />
    </div>
    <button class="btn swap" onclick={swap} disabled={!idB} title="Swap the two drivers" aria-label="Swap the two drivers">⇄</button>
    <div class="field grow"><span>Driver B</span>
      <Picker items={list?.drivers ?? []} value={idB} label="Driver B" onpick={pickB} placeholder="Pick a driver" />
    </div>
  </div>
  {#if teammates.length}
    <p class="note quick">
      {da.last ?? da.name}'s teammates:
      {#each teammates as m}
        <button class="chip" aria-pressed={m.id === idB} onclick={() => pickB(m.id)} title={`${m.n} races together`}>{m.name}</button>
      {/each}
    </p>
  {/if}

  {#if error}
    <p class="card section">{error}</p>
  {:else if idA && !idB && da}
    <p class="card section">{da.name} never had a teammate. Pick a second driver above.</p>
  {:else if !ready}
    <p class="note">Loading…</p>
  {:else if same}
    <p class="card section">Pick two different drivers.</p>
  {:else}
    <div class="head">
      {#each [[A, "a"], [B, "b"]] as [X, who]}
        <div class={`who ${who}`}>
          <span class="key" aria-hidden="true"></span>
          <h1><a href={href(["driver", X.d.id])}>{#if X.d.nat}<span class={`fi fi-${X.d.nat}`}></span>{/if}{X.d.name}</a></h1>
          <p class="sub">{[span(X.stats), `${X.stats.starts} starts`, X.stats.titles ? `${X.stats.titles}× champion` : ""].filter(Boolean).join(" · ")}</p>
          <p class="teams">{#each mainTeams(X.d) as t}<span class="team"><span class="swatch" style:background={t.color}></span>{t.name}</span>{/each}</p>
        </div>
      {/each}
    </div>

    <section class="section card">
      <div class="section-head">
        <h2>Career Comparison</h2>
        <span class="note">
          {A.short} leads {score[0]} of these, {B.short} {score[1]}. Grands Prix only; rates are per start.
          {#if !overlap}Their careers don't overlap, so points and rates reflect different eras.{/if}
        </span>
      </div>
      <div class="cmp" role="table" aria-label="Career comparison">
        <div class="cmp-row cmp-headrow" role="row">
          <span role="columnheader" class="va">{A.short}</span>
          <span role="columnheader" class="lab"></span>
          <span role="columnheader" class="vb">{B.short}</span>
        </div>
        {#each statRows as s (s.key)}
          <div class="cmp-row" role="row">
            <span role="cell" class="va num" class:lead={s.lead < 0}>
              <span class="bar a"><span style:width={`${s.wa}%`}></span></span>{s.fmt(s.a)}
            </span>
            <span role="rowheader" class="lab">{s.label}</span>
            <span role="cell" class="vb num" class:lead={s.lead > 0}>
              {s.fmt(s.b)}<span class="bar b"><span style:width={`${s.wb}%`}></span></span>
            </span>
          </div>
        {/each}
      </div>
      <p class="note foot">Points are as scored in each season, and scoring changed many times. Lower is better for championship finish, average finish and retirement rate.</p>
    </section>

    <section class="section card">
      <div class="section-head">
        <h2>Career Arcs</h2>
        <div class="inline">
          <div class="seg" role="group" aria-label="Stat">
            {#each ARC_STATS as s}<button aria-pressed={arcStat === s} onclick={() => setQuery({ arc: s === ARC_STATS[0] ? undefined : s.key })}>{s.label}</button>{/each}
          </div>
          <div class="seg" role="group" aria-label="Along">
            {#each ARC_AXES as s}<button aria-pressed={arcAxis === s} onclick={() => setQuery({ x: s === ARC_AXES[0] ? undefined : s.key })}>{s.label}</button>{/each}
          </div>
        </div>
      </div>
      <div class="legend note">
        <span><span class="lk a"></span>{A.d.name}</span>
        <span><span class="lk b"></span>{B.d.name}</span>
      </div>
      <Chart label={`Running total of ${arcStat.label.toLowerCase()}`} make={(w) => arcChart({ a: A, b: B, stat: arcStat, axis: arcAxis.key, width: w })} />
      <p class="note foot">
        Running total over {arcAxis.key === "start" ? "each Grand Prix started" : "each season, at its end"}.
        {#if arcStat.key === "points"}Points include sprints and are counted before dropped scores.{/if}
      </p>
    </section>

    <section class="section card">
      <div class="section-head">
        <h2>Championship Position by Season</h2>
        <span class="note">Filled dots are titles. Positions below P30 sit on the bottom line.</span>
      </div>
      <Chart label="Championship position by season" make={(w) => standingsChart({ a: A, b: B, width: w })} />
    </section>

    <section class="section card">
      <div class="section-head">
        <h2>Shared Races</h2>
        <span class="note">
          {#if mates.length}Teammates in {mates.length} of them.{/if}
          Qualifying: who qualified ahead. Race: who finished ahead when both were classified.
        </span>
      </div>
      {#if !both.length}
        <p class="note">{A.d.name} and {B.d.name} never started the same Grand Prix.</p>
      {:else}
        <div class="score-grid">
          {#each [
            { label: "Races Together", a: null, b: null, v: total.races },
            { label: "Qualified Ahead", a: total.qa, b: total.qb },
            { label: "Finished Ahead", a: total.fa, b: total.fb },
            { label: "Wins", a: total.wa, b: total.wb },
            { label: "Points", a: total.pa, b: total.pb, pts: true },
          ] as s}
            <div class="sc">
              <h3>{s.label}</h3>
              {#if s.v != null}
                <div class="sv num">{s.v}</div>
              {:else}
                <div class="sv num"><span class:lead={s.a > s.b}>{s.pts ? fmtPts(s.a) : s.a}</span><span class="dash">–</span><span class:lead={s.b > s.a}>{s.pts ? fmtPts(s.b) : s.b}</span></div>
                {#if s.a + s.b > 0}<span class="split"><span class="a" style:width={`${(s.a / (s.a + s.b)) * 100}%`}></span><span class="b"></span></span>{/if}
              {/if}
            </div>
          {/each}
        </div>
        {#if total.oa + total.ob > total.fa + total.fb}
          <p class="note foot">Counting races where only one was classified, {A.short} finished ahead {total.oa} times and {B.short} {total.ob}.</p>
        {/if}

        <div class="table-wrap">
          <table class="seasons">
            <thead>
              <tr>
                <th>Season</th><th>{A.short}'s team</th><th>{B.short}'s team</th>
                <th class="num">Champ.</th><th class="num">Races</th><th class="num">Qualifying</th><th class="num">Race</th><th class="num">Points</th><th></th>
              </tr>
            </thead>
            <tbody>
              {#each sharedSeasons as s (s.y)}
                <tr onclick={() => (openSeason = openSeason === s.y ? null : s.y)} class:open={openSeason === s.y}>
                  <td><a class="strong" href={href(["season", s.y])} onclick={(e) => e.stopPropagation()}>{s.y}</a>{#if s.mates}<span class="tag">Teammates</span>{/if}</td>
                  <td class="dim">{teamName(da, s.y)}</td>
                  <td class="dim">{teamName(db, s.y)}</td>
                  <td class="num"><span class:lead={s.sa?.pos && (!s.sb?.pos || s.sa.pos < s.sb.pos)}>{posText(s.sa)}</span><span class="dim">–</span><span class:lead={s.sb?.pos && (!s.sa?.pos || s.sb.pos < s.sa.pos)}>{posText(s.sb)}</span></td>
                  <td class="num">{s.t.races}</td>
                  {#each [[s.t.qa, s.t.qb], [s.t.fa, s.t.fb], [s.t.pa, s.t.pb]] as [x, y], i}
                    <td class="num">{#if x + y}<span class:lead={x > y}>{i === 2 ? fmtPts(x) : x}</span><span class="dim">–</span><span class:lead={y > x}>{i === 2 ? fmtPts(y) : y}</span>{:else}<span class="dim">–</span>{/if}</td>
                  {/each}
                  <td class="num"><button class="link small" aria-expanded={openSeason === s.y} onclick={(e) => { e.stopPropagation(); openSeason = openSeason === s.y ? null : s.y; }}>{openSeason === s.y ? "Hide races" : "Races"}</button></td>
                </tr>
                {#if openSeason === s.y}
                  {#each s.rows as r (r.key)}
                    <tr class="race">
                      <td colspan="3"><a href={href(["race", r.y, r.r])}><span class={`fi fi-${r.cc}`}></span>R{r.r} {r.name}</a></td>
                      <td class="num" colspan="2">
                        <span class="swatch" style:background={teamColor(da, r.y, r.a.t)}></span><span class:lead={r.a.f && (!r.b.f || r.a.f < r.b.f)}>{resText(r.a)}</span>
                        <span class="dim">vs</span>
                        <span class:lead={r.b.f && (!r.a.f || r.b.f < r.a.f)}>{resText(r.b)}</span><span class="swatch after" style:background={teamColor(db, r.y, r.b.t)}></span>
                      </td>
                      <td class="num dim">{r.a.q ?? "–"}–{r.b.q ?? "–"}</td>
                      <td class="num dim">{#if r.a.g != null || r.b.g != null}grid {r.a.pl ? "PL" : r.a.g ?? "–"}–{r.b.pl ? "PL" : r.b.g ?? "–"}{/if}</td>
                      <td class="num dim">{fmtPts(r.a.p ?? 0)}–{fmtPts(r.b.p ?? 0)}</td>
                      <td></td>
                    </tr>
                  {/each}
                {/if}
              {/each}
            </tbody>
          </table>
        </div>
      {/if}
    </section>
  {/if}
</div>

<style>
  .bar { padding: 14px 16px; margin-top: 24px; align-items: flex-end; }
  .grow { flex: 1 1 240px; max-width: 420px; }
  .swap { font-size: 1.15rem; width: 32px; justify-content: center; text-decoration: none; color: var(--text-2); }
  .swap:hover:not(:disabled) { color: var(--text); }
  .quick { margin: 10px 0 0; display: flex; flex-wrap: wrap; align-items: center; gap: 4px 16px; }
  .chip {
    font: inherit; font-size: 0.85rem; font-weight: 600; cursor: pointer; color: var(--text-3);
    background: none; border: 0; padding: 3px 0 5px;
  }
  .chip:hover { color: var(--text); }
  .chip[aria-pressed="true"] { color: var(--text); font-weight: 700; box-shadow: inset 0 -2px 0 var(--accent); }

  .head { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; padding: 24px 0 16px; }
  .who { position: relative; padding-left: 16px; min-width: 0; }
  .who .key { position: absolute; left: 0; top: 6px; bottom: 6px; width: 4px; border-radius: 2px; background: var(--pair-a); }
  .who.b .key { background: repeating-linear-gradient(180deg, var(--pair-b) 0 8px, transparent 8px 12px); }
  .who h1 { margin: 0; font-size: clamp(1.5rem, 3.2vw, 2.1rem); line-height: 1.15; }
  .who h1 a { text-decoration: none; }
  .who h1 a:hover { text-decoration: underline; }
  .who h1 .fi { font-size: 0.6em; vertical-align: 0.25em; margin-right: 12px; }
  .sub { color: var(--text-2); margin: 6px 0 0; }
  .teams { margin: 6px 0 0; display: flex; flex-wrap: wrap; gap: 2px 14px; font-size: 0.9rem; font-weight: 500; }
  @media (max-width: 640px) { .head { grid-template-columns: 1fr; gap: 16px; } }

  .lead { font-weight: 700; color: var(--text); }
  .dim { color: var(--text-3); }
  .strong { font-weight: 600; }

  /* Butterfly comparison rows */
  .cmp { max-width: 820px; margin: 0 auto; }
  .cmp-row { display: grid; grid-template-columns: 1fr minmax(150px, 220px) 1fr; align-items: center; border-bottom: 1px solid var(--line); }
  .cmp-headrow { border-bottom: 1.5px solid var(--text); font-weight: 600; font-size: 0.85rem; }
  .cmp-row > span { padding: 7px 10px; }
  .lab { text-align: center; color: var(--text-2); font-size: 0.88rem; }
  .va, .vb { display: flex; align-items: center; gap: 10px; color: var(--text-2); }
  .va { justify-content: flex-end; }
  .cmp-headrow .va, .cmp-headrow .vb { color: var(--text); }
  .cmp-row .bar { flex: 1; display: flex; height: 8px; margin: 0; padding: 0; }
  .cmp-row .bar.a { justify-content: flex-end; }
  .cmp-row .bar span { display: block; height: 100%; border-radius: 2px; }
  .cmp-row .bar.a span { background: var(--pair-a); }
  .cmp-row .bar.b span { background: var(--pair-b); }
  .va.num, .vb.num { font-variant-numeric: tabular-nums; }
  @media (max-width: 560px) {
    .cmp-row { grid-template-columns: 1fr 1.2fr 1fr; }
    .cmp-row .bar { display: none; }
    .lab { font-size: 0.8rem; }
  }

  .inline { display: flex; align-items: center; gap: 10px 32px; flex-wrap: wrap; }
  .legend { display: flex; gap: 18px; margin: 0 0 6px; }
  .lk { display: inline-block; width: 22px; height: 0; border-top: 2.5px solid var(--pair-a); vertical-align: middle; margin-right: 6px; }
  .lk.b { border-top: 2.5px dashed var(--pair-b); }
  .foot { margin: 8px 0 0; }

  .score-grid { display: grid; grid-template-columns: repeat(5, 1fr); border: 1px solid var(--line); border-radius: var(--radius); margin-bottom: 12px; }
  .sc { padding: 12px 16px 14px; min-width: 0; }
  .sc + .sc { border-left: 1px solid var(--line); }
  .sv { font-size: 1.35rem; font-weight: 500; margin-top: 4px; color: var(--text-2); white-space: nowrap; }
  .sv .lead { font-weight: 700; }
  .dash { color: var(--text-3); margin: 0 4px; }
  .split { display: flex; height: 6px; margin-top: 8px; border-radius: 3px; overflow: hidden; background: var(--pair-b); }
  .split .a { background: var(--pair-a); }
  @media (max-width: 760px) {
    .score-grid { grid-template-columns: repeat(2, 1fr); }
    .sv { font-size: 1.1rem; }
    .sc:first-child { grid-column: 1 / -1; }
    .sc + .sc { border-left: 0; border-top: 1px solid var(--line); }
    .sc:nth-child(odd):not(:first-child) { border-left: 1px solid var(--line); }
  }

  .seasons tbody tr { cursor: pointer; }
  .seasons .tag { margin-left: 8px; }
  .seasons a { text-decoration: none; }
  .seasons a:hover { text-decoration: underline; }
  .seasons tr.race { background: var(--surface-2); cursor: default; font-size: 0.88rem; }
  .seasons tr.race td { padding-top: 4px; padding-bottom: 4px; }
  .swatch.after { margin: 0 0 0 8px; }
  button.link { all: unset; cursor: pointer; text-decoration: underline; text-underline-offset: 0.18em; color: var(--text-2); font-size: 0.85rem; }
  button.link:focus-visible { outline: 2px solid var(--accent); }
</style>
