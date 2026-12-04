<script>
  import { route, setQuery, href } from "../lib/router.svelte.js";
  import { getSeason } from "../lib/data.js";
  import { fmtPts } from "../lib/format.js";
  import {
    runScenario, roundsAfter, isSupported, maxForRace, actualPicks, seasonAverages, encodePicks, decodePicks, setPick, takenBy,
  } from "../lib/scenario.js";
  import { scenarioChart } from "../lib/charts.js";
  import Chart from "../lib/Chart.svelte";
  import Info from "../lib/Info.svelte";

  let { index } = $props();

  // ---- URL state: #/scenarios/2026?c=constructor&from=18&n=3&d=ids&p=picks&rest=zero ----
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
  const ready = $derived(data && data.season === year);
  // Before round 1 everyone is on 0, so the default drivers follow last season's final order.
  let prevOrder = $state(new Map());
  $effect(() => {
    const y = year;
    prevOrder = new Map();
    if (!index.seasons.some((s) => s.season === y - 1)) return;
    getSeason(y - 1)
      .then((d) => { if (y === year) prevOrder = new Map(d.standings.driver.competitors.map((c, i) => [c.id, i])); })
      .catch(() => {});
  });
  const seasons = $derived(index.seasons.filter((s) => s.scenario || s.season === year));

  const champ = $derived(route.query.c === "constructor" && data?.has_constructors ? "constructor" : "driver");
  const done = $derived(data ? data.races.filter((r) => r.completed).map((r) => r.round) : []);
  // Start points: before round 1, or after any completed round. Finished seasons default to
  // three rounds from the end, so there's something to plan.
  const fromRound = $derived.by(() => {
    const r = Number(route.query.from);
    if (route.query.from === "0" || done.includes(r)) return r;
    if (!data) return 0;
    const finished = done.length === data.rounds_total;
    return finished ? done.at(-4) ?? 0 : done.at(-1) ?? 0;
  });
  const ahead = $derived(data ? roundsAfter(data, fromRound) : []);
  const n = $derived.by(() => {
    if (route.query.n === "all") return ahead.length;
    const x = Number(route.query.n);
    return x >= 1 ? Math.min(x, ahead.length) : Math.min(3, ahead.length);
  });
  const planned = $derived(ahead.slice(0, n));
  const allPicks = $derived(decodePicks(route.query.p));
  // Only picks for the races on screen count.
  const picks = $derived(Object.fromEntries(planned.filter((r) => allPicks[r.round]).map((r) => [r.round, allPicks[r.round]])));

  const supported = $derived(ready && isSupported(data));
  // Drivers without a pick score their season average (default) or nothing (rest=zero).
  const rest = $derived(route.query.rest === "zero" ? "zero" : "average");
  const averages = $derived(ready ? seasonAverages(data, fromRound) : new Map());
  const avgOn = $derived(rest === "average" && averages.size > 0);
  const rules = $derived(data?.rules?.[champ]);
  const hasFl = $derived(Boolean(data?.rules?.driver?.fastest_lap));

  // ---- names, teams, colours ----
  const k = $derived(done.filter((r) => r <= fromRound).length - 1);
  function teamOf(d) {
    const res = d.results ?? [];
    for (let i = Math.min(Math.max(k, 0), res.length - 1); i >= 0; i--) if (res[i]?.t) return res[i].t;
    return res.find((x) => x?.t)?.t ?? null;
  }
  const driverTeam = $derived(ready ? new Map(data.standings.driver.competitors.map((d) => [d.id, teamOf(d)])) : new Map());
  function info(id, ch = champ) {
    if (ch === "driver") {
      const d = data.drivers[id];
      const t = data.teams[driverTeam.get(id)];
      return { name: d?.name ?? id, short: d?.code || d?.last || id, color: t?.color ?? "#888", team: t?.label ?? "" };
    }
    const t = data.teams[id];
    return { name: t?.label ?? id, short: t?.name ?? id, color: t?.color ?? "#888", team: "" };
  }

  // ---- drivers in the picks grid ----
  const startDrivers = $derived(ready ? runScenario(data, "driver", fromRound, {}).rows : []);
  const MAX_D = 8;
  const contenders = $derived.by(() => {
    if (!ready) return [];
    const valid = new Set(startDrivers.map((r) => r.id));
    let ids = (route.query.d ?? "").split(",").filter((id) => valid.has(id));
    if (!route.query.d) {
      let order = startDrivers.filter((r) => !r.excluded);
      if (fromRound === 0) {
        const at = (id) => prevOrder.get(id) ?? 999;
        order = [...order].sort((a, b) => at(a.id) - at(b.id));
      }
      ids = order.slice(0, 6).map((r) => r.id);
    }
    return ids;
  });
  // Picks for drivers not in the grid still count (e.g. after "Fill with what happened").
  const hiddenPicks = $derived.by(() => {
    const ids = new Set();
    for (const p of Object.values(picks)) for (const [id, pos] of [...Object.entries(p.race), ...Object.entries(p.sprint)]) if (pos > 0 && !contenders.includes(id)) ids.add(id);
    return ids.size;
  });
  function setContenders(ids) {
    setQuery({ d: ids.join(",") });
  }

  // Positions on offer: the size of the most recent field, at least 20.
  const fieldSize = $derived.by(() => {
    if (!ready) return 20;
    const last = Math.max(k, 0);
    return Math.max(20, data.standings.driver.competitors.filter((d) => d.results?.[last]).length);
  });
  const positions = $derived(Array.from({ length: fieldSize }, (_, i) => i + 1));

  function writePicks(next) {
    // Keep picks for races off screen too, so widening "plan ahead" brings them back.
    const merged = { ...allPicks, ...next };
    for (const r of planned) if (!next[r.round]) delete merged[r.round];
    setQuery({ p: encodePicks(merged) || undefined });
  }
  function pick(round, session, id, value) {
    writePicks(setPick(picks, round, session, id, value === "" ? null : Number(value)));
  }
  function toggleFl(round, id) {
    const next = structuredClone(picks);
    const p = (next[round] ??= { race: {}, sprint: {}, fl: null });
    p.fl = p.fl === id ? null : id;
    writePicks(next);
  }

  // " · VER" after a position another driver already holds; picking it moves it.
  function owner(taken, pos, self) {
    const d = taken.get(pos);
    return d && d !== self ? ` · ${info(d, "driver").short}` : "";
  }

  // ---- presets ----
  let presetDriver = $state("");
  $effect(() => { if (!contenders.includes(presetDriver)) presetDriver = contenders[0] ?? ""; });
  // pos 0: scores nothing.
  function preset(pos) {
    let next = structuredClone(picks);
    for (const r of planned) {
      next = setPick(next, r.round, "race", presetDriver, pos);
      if (r.sprint) next = setPick(next, r.round, "sprint", presetDriver, pos);
    }
    writePicks(next);
  }
  const canReplay = $derived(planned.length > 0 && planned.every((r) => r.completed));
  function replay() {
    const real = actualPicks(data, fromRound);
    const next = {};
    // Real results give everyone a pick, 0 for no finish. Keep only the 0s that stop a
    // season average from filling in, so the URL stays short.
    const keep = (session, kind) => Object.fromEntries(Object.entries(session).filter(([id, pos]) => pos > 0 || averages.get(id)?.[kind] > 0));
    for (const r of planned) if (real[r.round]) next[r.round] = { race: keep(real[r.round].race, "race"), sprint: keep(real[r.round].sprint, "sprint"), fl: real[r.round].fl };
    const ids = [...contenders];
    for (const p of Object.values(next)) for (const [id, pos] of Object.entries(p.race)) if (pos >= 1 && pos <= 3 && !ids.includes(id)) ids.push(id);
    setQuery({ p: encodePicks({ ...allPicks, ...next }) || undefined, d: ids.join(",") });
  }

  // ---- results ----
  const result = $derived(supported ? runScenario(data, champ, fromRound, picks, { through: planned.at(-1)?.round, rest }) : null);
  const leaderPts = $derived(result?.rows.find((r) => !r.excluded)?.points ?? 0);
  let showAll = $state(false);
  const pickedTeams = $derived(new Set(contenders.map((id) => driverTeam.get(id))));
  const tableRows = $derived.by(() => {
    if (!result) return [];
    if (showAll) return result.rows;
    return result.rows.filter((r) => r.pos <= 10 || (r.startPos && r.startPos <= 10) || (champ === "driver" ? contenders.includes(r.id) : pickedTeams.has(r.id)));
  });
  const contendersOut = $derived(result ? result.rows.filter((r) => r.chance === "out").length : 0);

  const raceName = (r) => data.races.find((x) => x.round === r)?.name ?? `Round ${r}`;
  const decidedText = $derived.by(() => {
    if (!result) return "";
    const d = result.decided;
    if (d && !d.planned) return `${info(d.leader).name} had already clinched the title after round ${d.round}, ${raceName(d.round)}.`;
    if (d && d.round === data.races.at(-1).round) return `In this scenario, ${info(d.leader).name} wins the title at the final race, ${raceName(d.round)}.`;
    if (d) return `In this scenario, ${info(d.leader).name} clinches the title at round ${d.round}, ${raceName(d.round)}.`;
    if (result.maxLeft === 0) return "The season is over in this scenario.";
    return `Still open: ${fmtPts(result.maxLeft)} points are available after round ${result.endRound}.`;
  });
  const weekendMax = $derived.by(() => {
    if (!supported) return {};
    const plain = data.races.find((r) => !r.sprint && !r.adjust) ?? data.races[0];
    const spr = data.races.find((r) => r.sprint);
    return { plain: maxForRace(data, champ, plain), sprint: spr ? maxForRace(data, champ, spr) : null };
  });
  const CHANCE = { leads: "Leads", "can win": "Yes", countback: "Only on countback", out: "No", excluded: "Excluded" };

  // ---- chart ----
  const chartLines = $derived.by(() => {
    if (!result) return [];
    const st = data.standings[champ];
    const grid = champ === "driver" ? contenders : contenders.map((id) => driverTeam.get(id)).filter(Boolean);
    const top = result.rows.filter((r) => !r.excluded && r.points > 0).slice(0, 4).map((r) => r.id);
    const ids = [...new Set([...top, ...grid])];
    return ids.slice(0, MAX_D).map((id) => {
      const c = st.competitors.find((x) => x.id === id);
      const r = result.rows.find((x) => x.id === id);
      if (!c || !r) return null;
      const real = st.rounds.map((rd, i) => ({ round: rd, points: c.by_round.points[i] })).filter((d) => d.round <= fromRound && d.points != null);
      return { id, ...info(id), real, plan: r.series.map((s) => ({ round: s.round, points: s.points })) };
    }).filter(Boolean);
  });
  const chartRounds = $derived.by(() => {
    if (!data) return [];
    const last = Math.max(result?.endRound ?? 0, fromRound, 1);
    const rounds = data.races.filter((r) => r.round <= last).map((r) => r.round);
    return fromRound === 0 ? [0, ...rounds] : rounds; // 0 = before round 1
  });

  const delta = (r) => (r.startPos && r.pos ? r.startPos - r.pos : 0);
</script>

<div class="wrap">
  <div class="head">
    <h1>Scenario planner</h1>
    <p class="sub">Start from the standings after any round, pick results for the races still to come, and see how the championship could end.</p>
  </div>

  <div class="controls card" role="group" aria-label="Scenario settings">
    <label class="field"><span>Season</span>
      <select value={year} onchange={(e) => (location.hash = href(["scenarios", e.currentTarget.value], { c: route.query.c }))}>
        {#each [...seasons].reverse() as s}<option value={s.season}>{s.season}</option>{/each}
      </select>
    </label>
    <div class="field"><span>Championship</span>
      <div class="seg">
        <button aria-pressed={champ === "driver"} onclick={() => setQuery({ c: undefined })}>Drivers</button>
        <button aria-pressed={champ === "constructor"} disabled={data && !data.has_constructors} onclick={() => setQuery({ c: "constructor" })}>Constructors</button>
      </div>
    </div>
    <label class="field"><span>Start after</span>
      <select value={fromRound} onchange={(e) => setQuery({ from: e.currentTarget.value, p: undefined, d: undefined })}>
        <option value={0}>Start of season</option>
        {#each done as r}<option value={r}>R{r} {data?.races.find((x) => x.round === r)?.name}</option>{/each}
      </select>
    </label>
    <div class="field"><span>Plan ahead</span>
      <div class="seg">
        {#each [1, 2, 3] as x}
          <button aria-pressed={route.query.n !== "all" && n === x} disabled={ahead.length < x} onclick={() => setQuery({ n: x })}>{x} {x === 1 ? "race" : "races"}</button>
        {/each}
        {#if ahead.length > 3}
          <button aria-pressed={route.query.n === "all"} onclick={() => setQuery({ n: "all" })}>All {ahead.length}</button>
        {/if}
      </div>
    </div>
  </div>

  {#if loadError}
    <p class="card section">{loadError}</p>
  {:else if !ready}
    <p class="note section">Loading…</p>
  {:else if !supported}
    <p class="card section">
      In {year} only each driver's best results counted towards the title, so the planner can't model it yet.
      Try a season from 1991 on, or see <a href={href(["season", year])}>how {year} played out</a>.
    </p>
  {:else if !planned.length}
    <p class="card section">There are no races left after round {fromRound}. Pick an earlier round to start from.</p>
  {:else}
    <section class="section card">
      <div class="section-head">
        <h2>Results to Try</h2>
        <span class="note">
          {#if avgOn}Drivers you don't set score their average so far: Grand Prix points per race, and sprint points per sprint.
          {:else if rest === "average"}No races have been run yet, so drivers you don't set score nothing.
          {:else}Drivers you don't set score nothing.{/if}
          {#if champ === "constructor"} Teams score from their drivers' results.{/if}
          {#if hasFl && rules.fastest_lap_rule === "top10"} The fastest-lap point needs a top-ten finish.{/if}
        </span>
      </div>

      <div class="presets">
        <label class="field"><span>Quick fill</span>
          <select bind:value={presetDriver}>
            {#each contenders as id}<option value={id}>{info(id, "driver").name}</option>{/each}
          </select>
        </label>
        <button class="btn" onclick={() => preset(1)}>Wins every race</button>
        <button class="btn" onclick={() => preset(2)}>P2 every race</button>
        <button class="btn" onclick={() => preset(3)}>P3 every race</button>
        <button class="btn" onclick={() => preset(0)}>Scores nothing</button>
        <div class="field"><span>Drivers you don't set</span>
          <div class="seg">
            <button aria-pressed={rest === "average"} onclick={() => setQuery({ rest: undefined })}>Season average</button>
            <button aria-pressed={rest === "zero"} onclick={() => setQuery({ rest: "zero" })}>Score nothing</button>
          </div>
        </div>
        <span class="spacer"></span>
        {#if canReplay}<button class="btn" onclick={replay}>Fill with what happened</button>{/if}
        <button class="btn" disabled={!Object.keys(picks).length} onclick={() => writePicks({})}>Clear all</button>
      </div>

      <div class="table-wrap">
        <table class="grid">
          <thead>
            <tr>
              <th>Driver</th>
              {#each planned as r}
                <th class="race">
                  <span class={`fi fi-${r.cc}`}></span>R{r.round} {r.name}
                  {#if r.sprint}<span class="tag">Sprint</span>{/if}
                  {#if r.adjust?.multiplier > 1}<span class="tag strong">Double points</span>{/if}
                </th>
              {/each}
              <th><span class="sr">Remove</span></th>
            </tr>
          </thead>
          <tbody>
            {#each contenders as id (id)}
              {@const d = info(id, "driver")}
              <tr>
                <td class="who"><span class="swatch" style:background={d.color}></span>{d.name}<span class="teamname">{d.team}</span></td>
                {#each planned as r}
                  {@const p = picks[r.round]}
                  {@const raceTaken = takenBy(p?.race)}
                  {@const sprintTaken = takenBy(p?.sprint)}
                  {@const avg = avgOn ? averages.get(id) : null}
                  <td>
                    <div class="cellpicks">
                      <select class="pos" class:set={p?.race?.[id] != null} aria-label={`${d.name}, ${r.name} Grand Prix finish`}
                        value={p?.race?.[id] ?? ""} onchange={(e) => pick(r.round, "race", id, e.currentTarget.value)}>
                        <option value="">{avg ? `Avg ${fmtPts(avg.race)} pts` : "–"}</option>
                        <option value={0}>No points</option>
                        {#each positions as x}<option value={x}>P{x}{owner(raceTaken, x, id)}</option>{/each}
                      </select>
                      {#if r.sprint}
                        <select class="pos small" class:set={p?.sprint?.[id] != null} aria-label={`${d.name}, ${r.name} sprint finish`}
                          value={p?.sprint?.[id] ?? ""} onchange={(e) => pick(r.round, "sprint", id, e.currentTarget.value)}>
                          <option value="">{avg ? `Sprint avg ${fmtPts(avg.sprint)} pts` : "Sprint –"}</option>
                          <option value={0}>Sprint no points</option>
                          {#each positions as x}<option value={x}>Sprint P{x}{owner(sprintTaken, x, id)}</option>{/each}
                        </select>
                      {/if}
                      {#if hasFl}
                        <label class="fl" title="Fastest lap"><input type="checkbox" checked={p?.fl === id} onchange={() => toggleFl(r.round, id)} />FL</label>
                      {/if}
                    </div>
                  </td>
                {/each}
                <td><button class="x" aria-label={`Remove ${d.name}`} onclick={() => setContenders(contenders.filter((x) => x !== id))}>×</button></td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      {#if hiddenPicks}
        <p class="note">Results for {hiddenPicks} more {hiddenPicks === 1 ? "driver" : "drivers"} not shown here also count.</p>
      {/if}
      {#if contenders.length < MAX_D}
        <select class="add" value="" aria-label="Add a driver"
          onchange={(e) => { const v = e.currentTarget.value; e.currentTarget.value = ""; if (v) setContenders([...contenders, v]); }}>
          <option value="">+ Add driver</option>
          {#each startDrivers.filter((r) => !contenders.includes(r.id)) as r (r.id)}
            <option value={r.id}>{r.startPos ? `P${r.startPos} ` : ""}{info(r.id, "driver").name}</option>
          {/each}
        </select>
      {/if}
    </section>

    <div class="two">
      <section class="section card">
        <div class="section-head">
          <h2>{champ === "driver" ? "Drivers" : "Constructors"} After Round {result.endRound}<Info label="About this table">Change is against the standings after {fromRound ? `round ${fromRound}` : "the start of the season"}.</Info></h2>
        </div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th class="num">Pos</th><th><span class="sr">Change</span></th>
                <th>{champ === "driver" ? "Driver" : "Constructor"}</th>
                <th class="num">Start</th><th class="num">Added</th><th class="num">Points</th><th class="num">Gap</th>
                <th>Can win</th>
              </tr>
            </thead>
            <tbody>
              {#each tableRows as r (r.id)}
                {@const x = info(r.id)}
                {@const dv = delta(r)}
                <tr>
                  <td class="num">{r.pos}</td>
                  <td class="chg" class:up={dv > 0} class:down={dv < 0}>{dv > 0 ? `▲${dv}` : dv < 0 ? `▼${-dv}` : ""}</td>
                  <td><span class="swatch" style:background={x.color}></span>{x.name}{#if r.excluded}<span class="tag">Excluded</span>{/if}</td>
                  <td class="num dim">{fmtPts(r.startPoints)}</td>
                  <td class="num">{r.points > r.startPoints ? `+${fmtPts(r.points - r.startPoints)}` : ""}</td>
                  <td class="num strong">{fmtPts(r.points)}</td>
                  <td class="num dim">{r.pos === 1 ? "" : `−${fmtPts(leaderPts - r.points)}`}</td>
                  <td class={`chance ${r.chance.replace(" ", "-")}`}>{CHANCE[r.chance]}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        {#if tableRows.length < result.rows.length || showAll}
          <button class="btn more" onclick={() => (showAll = !showAll)}>{showAll ? "Show fewer" : `Show all ${result.rows.length}`}</button>
        {/if}
      </section>

      <section class="section card title">
        <div class="section-head"><h2>Can Still Win?</h2></div>
        <p class="verdict">{decidedText}</p>
        <ul>
          {#each result.rows.filter((r) => r.chance !== "out" && r.chance !== "excluded").slice(0, 6) as r (r.id)}
            {@const x = info(r.id)}
            <li>
              <span><span class="swatch" style:background={x.color}></span>{x.name}</span>
              <span class="num">{r.chance === "leads" ? `${fmtPts(r.points)} pts` : `up to ${fmtPts(r.maxPossible)}`}</span>
            </li>
          {/each}
        </ul>
        {#if contendersOut}<p class="note">{contendersOut} {contendersOut === 1 ? "other is" : "others are"} out of contention.</p>{/if}
        <p class="note">
          A {champ === "driver" ? "driver" : "team"} can score up to {fmtPts(weekendMax.plain)} points at a race weekend{#if weekendMax.sprint}, {fmtPts(weekendMax.sprint)} with a sprint{/if}.
        </p>
      </section>
    </div>

    <section class="section card">
      <div class="section-head">
        <h2>Points by Round<Info>Cumulative points after each round. Solid lines are real results; dashed lines are this scenario.</Info></h2>
      </div>
      {#if chartLines.length && chartRounds.length > 1}
        <Chart label="Cumulative points, real and in this scenario" make={(w) => scenarioChart({ lines: chartLines, races: data.races, rounds: chartRounds, fromRound, width: w })} />
      {:else}
        <p class="note">Pick some results to see the chart.</p>
      {/if}
    </section>
  {/if}
</div>

<style>
  .head { margin-top: 32px; }
  .sub { color: var(--text-2); margin: 8px 0 20px; max-width: 70ch; }
  .presets { display: flex; flex-wrap: wrap; gap: 8px 22px; align-items: end; margin-bottom: 14px; }
  .spacer { flex: 1; }
  .grid th.race { font-weight: 600; color: var(--text-2); }
  .grid th.race .tag { margin-left: 6px; }
  .grid td { vertical-align: middle; }
  .who { font-weight: 500; }
  .teamname { display: block; color: var(--text-3); font-size: 0.78rem; font-weight: 400; margin-left: 12px; }
  .cellpicks { display: flex; gap: 6px; align-items: center; }
  /* Unset cells sit on a quiet rule; a picked result gets the Ink rule and full weight. */
  select.pos {
    height: 32px; font-size: 0.88rem; font-weight: 500; font-stretch: 100%; color: var(--text-3); min-width: 76px;
    background-image: var(--chev), linear-gradient(var(--line-strong), var(--line-strong));
  }
  select.pos.small { min-width: 112px; }
  select.pos.set { color: var(--text); font-weight: 700; background-image: var(--chev-ink), var(--rule); }
  .fl { font-size: 0.78rem; color: var(--text-3); display: inline-flex; align-items: center; gap: 3px; }
  .x { all: unset; cursor: pointer; color: var(--text-3); padding: 0 6px; font-size: 1.1rem; }
  .x:hover { color: var(--text); }
  .add { field-sizing: content; margin-top: 12px; font-size: 0.92rem; font-weight: 650; font-stretch: 100%; height: 32px; }
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }

  .two { display: grid; grid-template-columns: minmax(0, 2fr) minmax(260px, 1fr); gap: 0 20px; }
  .two > * { min-width: 0; }
  @media (max-width: 900px) { .two { grid-template-columns: minmax(0, 1fr); } }
  .strong { font-weight: 600; }
  .dim { color: var(--text-3); }
  .chg { font-size: 0.78rem; width: 30px; padding-left: 0; }
  .chg.up { color: var(--good); }
  .chg.down { color: var(--bad); }
  .chance { font-size: 0.85rem; }
  .chance.leads { font-weight: 600; }
  .chance.out { color: var(--text-3); }
  .more { margin-top: 10px; }

  .title .verdict { font-weight: 600; margin: 0 0 12px; }
  .title ul { list-style: none; margin: 0 0 12px; padding: 0; }
  .title li { display: flex; justify-content: space-between; gap: 8px; padding: 6px 0; border-bottom: 1px solid var(--line); }
  .title .note { margin: 6px 0 0; }
</style>
