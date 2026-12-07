<script>
  import { fmtDate, fmtGap, fmtPts } from "../lib/format.js";
  import { getRace, getSeason } from "../lib/data.js";
  import { href } from "../lib/router.svelte.js";

  let { index, pages } = $props();

  const daysTo = $derived.by(() => {
    if (!index.next_race) return null;
    const d = Math.ceil((new Date(index.next_race.date + "T12:00:00Z") - Date.now()) / 86400000);
    return d;
  });

  // The last race and the current season load after the page shows; their blocks appear when ready.
  let race = $state(null);
  let season = $state(null);
  $effect(() => {
    const { season: y, round } = index.last_race;
    getRace(y, round).then((d) => (race = d)).catch(() => (race = null));
  });
  $effect(() => {
    const y = index.current_season;
    getSeason(y).then((d) => (season = d)).catch(() => (season = null));
  });

  const podium = $derived(
    race ? (race.results.race ?? []).filter((r) => r.finish >= 1 && r.finish <= 3).sort((a, b) => a.finish - b.finish) : [],
  );

  // Championship leaders, shown once at least one round of the current season has run.
  const leaders = $derived.by(() => {
    if (!season || !season.completed) return null;
    const d = season.standings.driver.competitors[0];
    const c = season.has_constructors ? season.standings.constructor.competitors[0] : null;
    const dTeam = season.teams[d.results?.findLast((r) => r.t)?.t];
    return {
      driver: { ...d, ...season.drivers[d.id], team: dTeam },
      team: c ? { ...c, ...season.teams[c.id] } : null,
    };
  });

  const lastYear = $derived(index.seasons.find((s) => s.season === index.current_season - 1));
  const wins = (n) => `${n} win${n === 1 ? "" : "s"}`;
</script>

<div class="wrap">
  <section class="hero">
    <h1>Every Formula&nbsp;1 Season</h1>
    <div class="cta">
      <a class="primary" href={href(["season", index.current_season])}>Open the {index.current_season} season</a>
      <a href={href(["race", index.last_race.season, index.last_race.round])}>Latest race</a>
    </div>
  </section>

  <div class="board">
    <div class="races">
      {#if race}
        <a class="card race" href={href(["race", race.season, race.round])}>
          <h3>Last Race</h3>
          <p class="big"><span class={`fi fi-${race.circuit.cc}`}></span>{race.name}</p>
          <p>{race.circuit.name}, round {race.round} · {fmtDate(race.date, { weekday: "short", day: "numeric", month: "long" })}</p>
          {#if podium.length}
            <table class="podium">
              <tbody>
                {#each podium as r}
                  {@const dr = race.drivers[r.driver_id]}
                  <tr class:win={r.finish === 1}>
                    <td class="p num">{r.finish}</td>
                    <td class="d"><span class={`fi fi-${dr?.nat}`}></span>{dr?.name ?? r.driver_id}</td>
                    <td class="g num">{fmtGap(r)}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          {/if}
        </a>
      {/if}
      {#if index.next_race}
        {@const n = index.next_race}
        <a class="card race" href={href(["race", n.season, n.round])}>
          <h3>Next Race</h3>
          <p class="big"><span class={`fi fi-${n.cc}`}></span>{n.name}</p>
          <p>{n.circuit}, round {n.round}{season ? ` of ${season.rounds_total}` : ""}{n.sprint ? ", sprint weekend" : ""}</p>
          <p class="when">
            {fmtDate(n.date, { weekday: "short", day: "numeric", month: "long" })}
            {#if daysTo != null && daysTo >= 0}<span class="tag accent">{daysTo === 0 ? "Today" : `In ${daysTo} day${daysTo === 1 ? "" : "s"}`}</span>{/if}
          </p>
        </a>
      {:else if race}
        <!-- Between seasons there's no next race; the card keeps its place so the board stays balanced. -->
        <div class="card race off">
          <h3>Next Race</h3>
          <p class="big">Off season</p>
          <p>The {index.current_season} season is over. The {index.current_season + 1} races show here once their calendar is in the data.</p>
        </div>
      {/if}
    </div>

    <aside class="rail">
      {#if leaders}
        <section class="ruled">
          <h2><a href={href(["season", index.current_season])}>{index.current_season} Leaders</a></h2>
          <div class="lead">
            <div>
              <span class="lab">Drivers</span>
              <a class="who" href={href(["driver", leaders.driver.id])}><span class={`fi fi-${leaders.driver.nat}`}></span>{leaders.driver.name}</a>
              <p class="num">
                {fmtPts(leaders.driver.points)} pts, {wins(leaders.driver.wins)}{#if leaders.driver.team}<span class="sep">·</span><span class="swatch" style:background={leaders.driver.team.color}></span>{leaders.driver.team.name}{/if}
              </p>
            </div>
            {#if leaders.team}
              <div>
                <span class="lab">Constructors</span>
                <a class="who" href={href(["constructor", leaders.team.constructor_id])}><span class="swatch" style:background={leaders.team.color}></span>{leaders.team.name}</a>
                <p class="num">{fmtPts(leaders.team.points)} pts, {wins(leaders.team.wins)}</p>
              </div>
            {/if}
          </div>
        </section>
      {/if}
      {#if lastYear?.champion_driver}
        <section class="ruled prev">
          <h2><a href={href(["season", lastYear.season])}>{lastYear.season} Champions</a></h2>
          <div class="pair">
            <div>
              <span class="lab">Drivers</span>
              <a class="who" href={href(["driver", lastYear.champion_driver.id])}><span class={`fi fi-${lastYear.champion_driver.nat}`}></span>{lastYear.champion_driver.name}</a>
            </div>
            {#if lastYear.champion_team}
              <div>
                <span class="lab">Constructors</span>
                <a class="who" href={href(["constructor", lastYear.champion_team.constructor_id])}><span class="swatch" style:background={lastYear.champion_team.color}></span>{lastYear.champion_team.name}</a>
              </div>
            {/if}
          </div>
        </section>
      {/if}
    </aside>
  </div>

  <section class="section pages-wrap">
    <h2>Pages</h2>
    <ul class="pages">
      {#each pages as p}
        <li class:later={p.later}>
          {#if p.later}
            <!-- Not built yet, so not a link: there's nowhere to go. -->
            <div class="item">
              <span class="name">{p.label} <span class="tag">Future state</span></span>
              <span class="blurb">{p.blurb}</span>
            </div>
          {:else}
            <a class="item" href={`#/${p.id}`}>
              <span class="name">{p.label}</span>
              <span class="blurb">{p.blurb}</span>
            </a>
          {/if}
        </li>
      {/each}
    </ul>
  </section>
</div>

<style>
  /* The heading scales with the hero's width so it stays on one line on a laptop or desktop. */
  .hero { padding: 64px 0 36px; container-type: inline-size; }
  .hero h1 { font-size: clamp(2.3rem, 6.4cqi, 5rem); line-height: 1.02; }
  .cta { display: flex; gap: 10px 24px; flex-wrap: wrap; align-items: center; margin-top: 24px; }
  /* Ruled Line actions, matching button.btn in app.css. */
  .cta a {
    font-weight: 650; height: 38px; display: inline-flex; align-items: center;
    text-decoration: underline; text-decoration-thickness: 1.5px; text-underline-offset: 5px;
    transition: text-underline-offset 160ms cubic-bezier(0.16, 1, 0.3, 1);
  }
  .cta a:hover { text-underline-offset: 7px; }
  .cta a.primary { text-decoration: none; background: var(--text); color: var(--surface); padding: 0 16px; border-radius: 2px; }
  .cta a.primary:hover { background: #2c2e35; }

  /* Board and rail: races on the left, championships on the right; stacks below 900px. */
  /* Board and rail share one height: the race cards stretch to the rail, and the rail closes on a
     hairline level with the cards' bottom edge, so both columns start and end on the same lines. */
  .board { display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr); gap: 32px; align-items: stretch; }
  .races { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr); gap: 16px; align-items: stretch; }
  .rail { align-content: start; border-bottom: 1px solid var(--line); padding-bottom: 20px; }
  @media (max-width: 900px) {
    .board { grid-template-columns: 1fr; }
    .rail { grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); column-gap: 32px; border-bottom: 0; padding-bottom: 0; }
  }
  @media (max-width: 640px) { .races { grid-template-columns: 1fr; } }

  .race { text-decoration: none; display: block; }
  .race:not(.off):hover { border-color: var(--line-strong); }
  .race p { margin: 4px 0 0; color: var(--text-2); }
  .race .big { font-size: 1.75rem; font-weight: 800; font-stretch: 118%; letter-spacing: -0.015em; color: var(--text); margin-top: 6px; }
  .when { display: flex; gap: 8px; align-items: center; }

  .podium { width: 100%; border-collapse: collapse; margin-top: 10px; table-layout: fixed; }
  .podium td { padding: 8px 0; border-bottom: 1px solid var(--line); }
  .podium tr:last-child td { border-bottom: 0; }
  .podium .p { text-align: left; width: 28px; font-weight: 800; font-stretch: 115%; }
  .podium .d { font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .podium .win .d { font-weight: 800; }
  .podium .g { width: 104px; text-align: right; color: var(--text-2); white-space: nowrap; }

  .rail { display: grid; gap: 24px; }
  .ruled { border-top: 1.5px solid var(--text); padding-top: 12px; }
  .ruled.prev { border-top: 1px solid var(--line-strong); }
  .ruled h2 a { text-decoration: none; }
  .ruled h2 a:hover { text-decoration: underline; }
  .prev h2 { font-size: 1rem; }
  .lead { display: grid; gap: 14px; margin-top: 12px; }
  .pair { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; margin-top: 10px; }
  .lab { display: block; color: var(--text-3); font-size: 0.8rem; font-weight: 500; }
  .who { display: inline-flex; align-items: center; text-decoration: none; font-weight: 800; font-stretch: 115%; letter-spacing: -0.01em; font-size: 1.2rem; line-height: 1.2; margin-top: 2px; }
  .prev .who { font-size: 1rem; }
  .who:hover { text-decoration: underline; }
  .lead p { margin: 2px 0 0; color: var(--text-2); }
  .sep { margin: 0 8px; }

  .pages-wrap { margin-top: 44px; }
  .pages-wrap h2 { padding-bottom: 10px; border-bottom: 1.5px solid var(--text); }
  .pages { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); column-gap: 32px; }
  .pages li { border-bottom: 1px solid var(--line); }
  .pages .item { display: flex; flex-direction: column; gap: 2px; padding: 12px 0; text-decoration: none; }
  .pages a:hover .name { text-decoration: underline; }
  .pages .name { font-weight: 700; font-stretch: 112%; font-size: 1.05rem; }
  .pages .blurb { color: var(--text-2); font-size: 0.9rem; }
  .pages li.later .name { color: var(--text-2); }
  .pages .tag { margin-left: 6px; font-stretch: 108%; font-weight: 650; }
</style>
