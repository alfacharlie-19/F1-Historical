<script>
  import { route, setQuery, href } from "../lib/router.svelte.js";
  import { getDrivers, getDriver } from "../lib/data.js";
  import { fmtPts, fmtDate, STATUS_LABEL } from "../lib/format.js";
  import { seasonsChart, shareChart, compareChart, finishChart, started } from "../lib/driver.js";
  import Chart from "../lib/Chart.svelte";
  import Flow from "../lib/Flow.svelte";

  let { index } = $props();

  let list = $state(null);
  getDrivers().then((d) => (list = d));

  const id = $derived(route.parts[1] || list?.default);
  let d = $state(null);
  let error = $state(null);
  $effect(() => {
    const want = id;
    if (!want) return;
    error = null;
    getDriver(want)
      .then((x) => { if (want === id) d = x; })
      .catch(() => (error = `There's no driver called "${want}".`));
  });

  // ---- driver picker (search by name) ----
  let query = $state("");
  $effect(() => { query = d?.name ?? ""; });
  const byName = $derived(new Map((list?.drivers ?? []).map((x) => [x.name.toLowerCase(), x.id])));
  function pick(name) {
    const found = byName.get(name.trim().toLowerCase());
    if (found && found !== d?.id) location.hash = href(["driver", found]);
  }

  // ---- season rows with main team and share of team points ----
  const seasons = $derived.by(() => {
    if (!d) return [];
    return d.seasons.map((s) => {
      const count = new Map();
      for (const r of d.races) if (r.y === s.season) count.set(r.t, (count.get(r.t) ?? 0) + 1);
      const main = [...count].sort((a, b) => b[1] - a[1])[0]?.[0];
      return {
        ...s,
        team: s.teams.find((t) => t.id === main) ?? s.teams[0],
        share: s.team_points > 0 ? (s.own_team_points / s.team_points) * 100 : null,
        own: s.own_team_points, total: s.team_points,
      };
    });
  });
  const teamOf = (season, tid) => seasons.find((s) => s.season === season)?.teams.find((t) => t.id === tid);

  const sel = $derived.by(() => {
    const y = Number(route.query.s);
    return seasons.some((s) => s.season === y) ? y : null;
  });
  const selRow = $derived(seasons.find((s) => s.season === sel));
  const scope = $derived(d ? (sel ? d.races.filter((r) => r.y === sel) : d.races) : []);
  function pickSeason(y) {
    setQuery({ s: y && y !== sel ? y : undefined, vs: undefined });
  }

  // Teams in career order, one entry per constructor.
  const careerTeams = $derived.by(() => {
    const m = new Map();
    for (const s of seasons) for (const t of s.teams) if (!m.has(t.constructor_id)) m.set(t.constructor_id, t);
    return [...m.values()];
  });

  // ---- tiles ----
  const totals = $derived(sel ? selRow : d?.career);
  const pctOf = (n, of) => (of ? `${Math.round((n / of) * 100)}%` : "");
  const tiles = $derived.by(() => {
    if (!totals) return [];
    const s = totals.starts;
    const first = sel
      ? { label: "Championship", value: selRow.pos ? `P${selRow.pos}` : "–", sub: selRow.champion ? "Champion" : selRow.complete ? "Final standing" : "So far" }
      : { label: "Titles", value: d.career.titles, sub: `${seasons.length} season${seasons.length === 1 ? "" : "s"}` };
    return [
      first,
      { label: "Starts", value: s, sub: sel ? "" : `${d.career.entries - s ? `${d.career.entries - s} more entered` : ""}` },
      { label: "Wins", value: totals.wins, sub: pctOf(totals.wins, s) && `${pctOf(totals.wins, s)} of starts` },
      { label: "Poles", value: totals.poles, sub: pctOf(totals.poles, s) && `${pctOf(totals.poles, s)} of starts` },
      { label: "Podiums", value: totals.podiums, sub: pctOf(totals.podiums, s) && `${pctOf(totals.podiums, s)} of starts` },
      { label: "Points", value: fmtPts(totals.points), sub: sel ? (selRow.points !== selRow.gross ? `${fmtPts(selRow.gross)} before drops` : "") : "As scored each season" },
    ];
  });

  // ---- season comparison ----
  const compA = $derived(selRow ?? seasons.findLast((s) => s.by_round));
  const compOptions = $derived(seasons.filter((s) => s.by_round && s.season !== compA?.season));
  const compB = $derived.by(() => {
    if (route.query.vs === "none") return null;
    const want = Number(route.query.vs);
    return compOptions.find((s) => s.season === want) ?? compOptions.findLast((s) => s.season < compA?.season) ?? compOptions[0] ?? null;
  });
  const systemsDiffer = $derived(compA && compB && compA.system !== compB.system);

  // ---- teammates ----
  const mates = $derived.by(() => {
    if (!d) return [];
    const m = new Map();
    for (const r of scope) {
      for (const x of r.m) {
        if (!m.has(x.id)) m.set(x.id, { id: x.id, seasons: new Set(), teams: new Map(), races: 0, qa: 0, qb: 0, ra: 0, rb: 0, pa: 0, pb: 0 });
        const h = m.get(x.id);
        if (!started(r) && !started(x)) continue;
        h.races++;
        h.seasons.add(r.y);
        const tm = teamOf(r.y, r.t);
        if (tm) h.teams.set(tm.constructor_id, tm);
        if (r.q != null && x.q != null && r.q !== x.q) r.q < x.q ? h.qa++ : h.qb++;
        if (r.f != null && x.f != null) r.f < x.f ? h.ra++ : h.rb++;
        h.pa += r.p; h.pb += x.p;
      }
    }
    return [...m.values()].filter((h) => h.races).map((h) => {
      const ys = [...h.seasons].sort();
      return { ...h, years: ys.length > 1 ? `${ys[0]}–${ys.at(-1)}` : String(ys[0]), first: ys[0], teams: [...h.teams.values()] };
    }).sort((a, b) => b.first - a.first || b.races - a.races);
  });
  let matesLimit = $state(true);
  $effect(() => { scope; matesLimit = true; });

  // ---- tables ----
  const resultText = (r) => (r.f && r.s === "Finished" ? `P${r.f}` : r.s === "DNF" ? "Ret" : r.s);
  const resultTitle = (r) => (r.s === "Finished" ? "" : [STATUS_LABEL[r.s], r.why].filter(Boolean).join(": "));
  const mateLabel = (x) => {
    const m = d.drivers[x.id];
    return m?.code || m?.last || m?.name || x.id;
  };
  const gained = (r) => (r.f != null && r.g != null && !r.pl ? r.g - r.f : null);
  const fmtGain = (n) => (n == null ? "" : n > 0 ? `▲${n}` : n < 0 ? `▼${-n}` : "–");

  function age(born, until) {
    const b = new Date(born + "T12:00:00Z"), u = until ? new Date(until + "T12:00:00Z") : new Date();
    let a = u.getUTCFullYear() - b.getUTCFullYear();
    if (u.getUTCMonth() < b.getUTCMonth() || (u.getUTCMonth() === b.getUTCMonth() && u.getUTCDate() < b.getUTCDate())) a--;
    return a;
  }
</script>

<div class="wrap">
  <div class="controls card bar" role="group" aria-label="Driver filters">
    <label class="field grow"><span>Driver</span>
      <input type="search" list="driver-list" bind:value={query} placeholder="Type a name"
        onchange={(e) => pick(e.currentTarget.value)} onkeydown={(e) => e.key === "Enter" && pick(e.currentTarget.value)} />
      <datalist id="driver-list">
        {#each list?.drivers ?? [] as x (x.id)}<option value={x.name}>{x.from === x.to ? x.from : `${x.from}–${x.to}`}{x.titles ? `, ${x.titles}× champion` : ""}</option>{/each}
      </datalist>
    </label>
    <label class="field"><span>Season</span>
      <select value={sel ?? ""} onchange={(e) => pickSeason(Number(e.currentTarget.value) || null)} disabled={!d}>
        <option value="">Whole career</option>
        {#each [...seasons].reverse() as s}<option value={s.season}>{s.season}, {s.teams.map((t) => t.label).join(" / ")}</option>{/each}
      </select>
    </label>
  </div>

  {#if error}
    <p class="card section">{error}</p>
  {:else if !d}
    <p class="note">Loading…</p>
  {:else}
    <div class="head">
      <h1>{#if d.nat}<span class={`fi fi-${d.nat}`}></span>{/if}{d.name}</h1>
      <p class="sub">
        {#if d.nationality}<span>{d.nationality}</span>{/if}
        {#if d.born}<span>Born {fmtDate(d.born)}{#if d.died}, died {fmtDate(d.died)} aged {age(d.born, d.died)}{:else}{" "}(age {age(d.born)}){/if}</span>{/if}
        {#if d.number}<span>Car number {d.number}</span>{/if}
        <span>{seasons.length === 1 ? seasons[0].season : `${seasons.length} seasons, ${seasons[0].season}–${seasons.at(-1).season}`}</span>
      </p>
      <p class="teams">
        {#each careerTeams as t}<span class="team"><span class="swatch" style:background={t.color}></span>{t.name}</span>{/each}
      </p>
    </div>

    <section class="card tiles" aria-label={sel ? `${sel} season totals` : "Career totals"}>
      {#each tiles as t}
        <div class="tile">
          <h3>{t.label}</h3>
          <div class="val num">{t.value}</div>
          {#if t.sub}<div class="tsub">{t.sub}</div>{/if}
        </div>
      {/each}
    </section>
    <p class="note scope">
      {#if sel}Showing {sel} only. <button class="link" onclick={() => pickSeason(null)}>Show whole career</button>{:else}Whole career. Pick a season above or click a bar to narrow the page to one year.{/if}
      Wins, poles and podiums count Grands Prix only.
    </p>

    {#if seasons.length > 1}
      <section class="section card">
        <div class="section-head">
          <h2>Points by Season</h2>
          <span class="note">Bar colour is the team driven for most that year. Label is the championship position. Points aren't comparable across eras: scoring changed many times.</span>
        </div>
        <Chart label="Points per season" make={(w) => seasonsChart({ rows: seasons, selected: sel, width: w, onpick: pickSeason })} />
      </section>
    {/if}

    <section class="section card">
      <div class="section-head">
        <h2>Share of Team Points</h2>
        <span class="note">Points scored as a share of all points the team's drivers scored. The dashed line is an even split with one teammate.</span>
      </div>
      {#if seasons.some((s) => s.share != null)}
        <Chart label="Share of team points per season" make={(w) => shareChart({ rows: seasons, selected: sel, width: w })} />
      {:else}
        <p class="note">The team scored no points.</p>
      {/if}
    </section>

    {#if compA}
      <section class="section card">
        <div class="section-head">
          <h2>{compA.season} Points by Round</h2>
          <div class="inline">
            {#if systemsDiffer}<span class="tag" title={`${compA.season}: ${compA.system}\n${compB.season}: ${compB.system}`}>Different points systems</span>{/if}
            {#if compOptions.length}
              <label class="field row"><span>Compare with</span>
                <select value={compB?.season ?? "none"} onchange={(e) => setQuery({ vs: e.currentTarget.value })}>
                  <option value="none">No other season</option>
                  {#each [...compOptions].reverse() as s}<option value={s.season}>{s.season}</option>{/each}
                </select>
              </label>
            {/if}
          </div>
        </div>
        <Chart label="Cumulative points by round, two seasons" make={(w) => compareChart({ a: compA, b: compB, width: w })} />
        <p class="note foot">
          Points that count toward the championship, after each round.
          {#if systemsDiffer}{compA.season} scored {compA.system}; {compB.season} scored {compB.system}.{/if}
        </p>
      </section>
    {/if}

    <div class="two">
      <section class="section card">
        <div class="section-head">
          <h2>Start to Finish</h2>
          <span class="note">Starting position against result{sel ? ` in ${sel}` : ""}.</span>
        </div>
        <Flow races={scope} color={selRow ? selRow.team.color : "var(--text)"} />
      </section>

      <section class="section card">
        <div class="section-head">
          <h2>Finishing Positions</h2>
          <span class="note">Every Grand Prix started{sel ? ` in ${sel}` : ""}.</span>
        </div>
        <Chart label="Finishing position counts" make={(w) => finishChart({ races: scope, width: w })} />
        {#if scope.some((r) => r.s === "DNQ" || r.s === "DNP")}
          <p class="note foot">Also failed to qualify {scope.filter((r) => r.s === "DNQ" || r.s === "DNP").length} times.</p>
        {/if}
      </section>
    </div>

    <section class="section card">
      <div class="section-head">
        <h2>Against Teammates</h2>
        <span class="note">Qualifying: who qualified ahead. Race: who finished ahead, when both were classified. Points include sprints.</span>
      </div>
      {#if mates.length}
        <div class="table-wrap">
          <table class="mates">
            <thead>
              <tr><th>Teammate</th><th>Years</th><th class="num">Races</th><th>Qualifying</th><th>Race</th><th class="num">Points</th></tr>
            </thead>
            <tbody>
              {#each matesLimit ? mates.slice(0, 12) : mates as h (h.id)}
                <tr>
                  <td>
                    {#each h.teams as t}<span class="swatch" style:background={t.color} title={t.label}></span>{/each}
                    <a href={href(["driver", h.id])}>{d.drivers[h.id]?.name ?? h.id}</a>
                  </td>
                  <td class="dim">{h.years}</td>
                  <td class="num">{h.races}</td>
                  {#each [[h.qa, h.qb], [h.ra, h.rb]] as [a, b]}
                    <td>
                      {#if a + b}
                        <span class="split" title={`${d.last ?? d.name} ${a}, ${d.drivers[h.id]?.last ?? "teammate"} ${b}`}>
                          <span class="score num" class:ahead={a > b}>{a}–{b}</span>
                          <span class="bar"><span style:width={`${(a / (a + b)) * 100}%`}></span></span>
                        </span>
                      {:else}<span class="dim">–</span>{/if}
                    </td>
                  {/each}
                  <td class="num"><span class:ahead={h.pa > h.pb}>{fmtPts(h.pa)}</span><span class="dim">–{fmtPts(h.pb)}</span></td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        {#if mates.length > 12}
          <button class="btn more" onclick={() => (matesLimit = !matesLimit)}>{matesLimit ? `Show all ${mates.length} teammates` : "Show fewer"}</button>
        {/if}
      {:else}
        <p class="note">No teammates in this period.</p>
      {/if}
    </section>

    {#if sel}
      <section class="section card">
        <div class="section-head">
          <h2>{sel} Race by Race</h2>
          <span class="note">Click a race for the full result.</span>
        </div>
        <div class="table-wrap">
          <table class="races">
            <thead>
              <tr><th class="num">Rnd</th><th>Grand Prix</th>{#if selRow.teams.length > 1}<th>Team</th>{/if}<th class="num">Qual</th><th class="num">Grid</th><th class="num">Result</th><th class="num">+/–</th><th class="num">Pts</th><th>Teammate</th></tr>
            </thead>
            <tbody>
              {#each scope as r (r.r)}
                {@const g = gained(r)}
                <tr onclick={() => (location.hash = href(["race", r.y, r.r]))}>
                  <td class="num dim">{r.r}</td>
                  <td><a class="gp" href={href(["race", r.y, r.r])}><span class={`fi fi-${r.cc}`}></span>{r.name}</a>
                    {#if r.pole}<span class="tag">Pole</span>{/if}{#if r.fl}<span class="tag">Fastest lap</span>{/if}</td>
                  {#if selRow.teams.length > 1}<td><span class="swatch" style:background={teamOf(r.y, r.t)?.color}></span>{teamOf(r.y, r.t)?.label}</td>{/if}
                  <td class="num">{r.q ?? ""}</td>
                  <td class="num">{r.pl ? "PL" : r.g ?? ""}</td>
                  <td class="num strong" class:dim={!r.f} title={resultTitle(r)}>{resultText(r)}{#if r.sp}<sup>S{r.sp}</sup>{/if}</td>
                  <td class="num" class:up={g > 0} class:down={g < 0}>{fmtGain(g)}</td>
                  <td class="num">{r.p ? fmtPts(r.p) : ""}</td>
                  <td class="dim">{r.m.map((x) => `${mateLabel(x)} ${x.f ? `P${x.f}` : x.s === "DNF" ? "Ret" : x.s}`).join(", ")}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </section>
    {:else}
      <section class="section card">
        <div class="section-head">
          <h2>Season by Season</h2>
          <span class="note">Click a season to narrow the page to it.</span>
        </div>
        <div class="table-wrap">
          <table class="seasons">
            <thead>
              <tr><th>Season</th><th>Team</th><th class="num">Pos</th><th class="num">Points</th><th class="num">Wins</th><th class="num">Poles</th><th class="num">Podiums</th><th class="num">Starts</th><th class="num">Team share</th></tr>
            </thead>
            <tbody>
              {#each [...seasons].reverse() as s (s.season)}
                <tr onclick={() => pickSeason(s.season)}>
                  <td><button class="link strong" onclick={(e) => { e.stopPropagation(); pickSeason(s.season); }}>{s.season}</button>
                    {#if s.champion}<span class="tag accent">Champion</span>{/if}{#if s.excluded}<span class="tag">Excluded</span>{/if}</td>
                  <td>{#each s.teams as t, i}{i ? " / " : ""}<span class="swatch" style:background={t.color}></span>{t.label}{/each}</td>
                  <td class="num">{s.pos ?? "–"}</td>
                  <td class="num strong">{fmtPts(s.points)}</td>
                  <td class="num">{s.wins || ""}</td>
                  <td class="num">{s.poles || ""}</td>
                  <td class="num">{s.podiums || ""}</td>
                  <td class="num">{s.starts}</td>
                  <td class="num dim">{s.share != null ? `${Math.round(s.share)}%` : ""}</td>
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
  input[type="search"] {
    font: inherit; font-size: 0.92rem; color: var(--text); background: var(--surface);
    border: 1px solid var(--line-strong); border-radius: var(--radius); padding: 0 10px; height: 36px; width: 100%;
  }
  input[type="search"]:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .head { padding: 24px 0 16px; }
  .head h1 .fi { font-size: 0.6em; vertical-align: 0.25em; margin-right: 12px; }
  .sub { color: var(--text-2); margin: 8px 0 0; display: flex; flex-wrap: wrap; gap: 4px 0; }
  .sub span + span::before { content: "·"; margin: 0 8px; color: var(--text-3); }
  .teams { margin: 8px 0 0; display: flex; flex-wrap: wrap; gap: 4px 16px; font-weight: 500; }
  .team .swatch { margin-right: 6px; }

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

  .inline { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
  .field.row { flex-direction: row; align-items: center; gap: 8px; }
  .foot { margin: 8px 0 0; }
  .two { display: grid; grid-template-columns: 3fr 2fr; gap: 0 20px; }
  .two > * { min-width: 0; }
  @media (max-width: 980px) { .two { grid-template-columns: 1fr; } }

  .strong { font-weight: 600; }
  .dim { color: var(--text-3); }
  .ahead { font-weight: 700; }
  .split { display: inline-flex; align-items: center; gap: 8px; }
  .score { min-width: 44px; }
  .split .bar { display: inline-block; width: 80px; height: 6px; background: var(--muted-series); border-radius: 3px; overflow: hidden; padding: 0; margin: 0; }
  .split .bar span { display: block; height: 100%; background: var(--text); }
  .mates a { text-decoration: none; font-weight: 500; }
  .mates a:hover { text-decoration: underline; }
  .more { margin-top: 10px; }

  .races tbody tr, .seasons tbody tr { cursor: pointer; }
  .races .gp { text-decoration: none; font-weight: 600; margin-right: 6px; }
  .races .tag { margin-left: 4px; }
  .races sup { font-size: 0.62rem; margin-left: 2px; color: var(--text-3); font-weight: 400; }
  .up { color: var(--good); }
  .down { color: var(--bad); }
  .seasons .tag { margin-left: 8px; }
</style>
