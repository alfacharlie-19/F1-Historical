<script>
  import { fmtDate } from "../lib/format.js";
  import { href } from "../lib/router.svelte.js";

  let { index, pages } = $props();

  const lastDone = $derived(index.seasons.findLast((s) => s.champion_driver));
  const firstYear = $derived(index.seasons[0].season);
  const daysTo = $derived.by(() => {
    if (!index.next_race) return null;
    const d = Math.ceil((new Date(index.next_race.date + "T12:00:00Z") - Date.now()) / 86400000);
    return d;
  });
</script>

<div class="wrap">
  <section class="hero">
    <h1>Every Formula 1 championship, race by race.</h1>
    <p class="lede">
      All {index.seasons.length} seasons from {firstYear} to {index.current_season}, with standings rebuilt from
      each season's own scoring rules. Points read the way they did at the time: dropped scores,
      shared drives, half points and all.
    </p>
    <div class="cta">
      <a class="primary" href={href(["season", index.current_season])}>Open the {index.current_season} season</a>
      <a href={href(["race", index.last_race.season, index.last_race.round])}>Latest race</a>
    </div>
  </section>

  <div class="grid-top">
    {#if index.next_race}
      {@const n = index.next_race}
      <a class="card next" href={href(["race", n.season, n.round])}>
        <h3>Next race</h3>
        <p class="big"><span class={`fi fi-${n.cc}`}></span>{n.name}</p>
        <p>{n.circuit}, round {n.round}{n.sprint ? ", sprint weekend" : ""}</p>
        <p class="when">
          {fmtDate(n.date, { weekday: "short", day: "numeric", month: "long" })}
          {#if daysTo != null && daysTo >= 0}<span class="tag accent">{daysTo === 0 ? "Today" : `In ${daysTo} day${daysTo === 1 ? "" : "s"}`}</span>{/if}
        </p>
      </a>
    {/if}
    {#if lastDone}
      <a class="card next" href={href(["season", lastDone.season])}>
        <h3>{lastDone.season} champions</h3>
        <p class="big"><span class={`fi fi-${lastDone.champion_driver.nat}`}></span>{lastDone.champion_driver.name}</p>
        {#if lastDone.champion_team}
          <p><span class="swatch" style:background={lastDone.champion_team.color}></span>{lastDone.champion_team.label}</p>
        {/if}
      </a>
    {/if}
  </div>

  <section class="section pages-wrap">
    <h2>Pages</h2>
    <ul class="pages">
      {#each pages as p}
        <li class:later={p.later}>
          <a href={`#/${p.id}`}>
            <span class="name">{p.label}{#if p.later} <span class="tag">Coming later</span>{/if}</span>
            <span class="blurb">{p.blurb}</span>
          </a>
        </li>
      {/each}
    </ul>
  </section>
</div>

<style>
  .hero { padding: 64px 0 36px; max-width: 820px; }
  .hero h1 { font-size: clamp(2.3rem, 5.6vw, 4rem); line-height: 1.02; }
  .lede { color: var(--text-2); font-size: 1.08rem; max-width: 62ch; margin: 18px 0 0; }
  .cta { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 24px; }
  .cta a {
    text-decoration: none; font-weight: 600; padding: 10px 16px; border-radius: var(--radius);
    border: 1px solid var(--line-strong); background: var(--surface);
  }
  .cta a.primary { background: var(--text); color: var(--surface); border-color: var(--text); }
  .cta a:hover { border-color: var(--text); }
  .grid-top { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; }
  .next { text-decoration: none; display: block; }
  .next:hover { border-color: var(--line-strong); }
  .next p { margin: 4px 0 0; color: var(--text-2); }
  .next .big { font-size: 1.75rem; font-weight: 800; font-stretch: 118%; letter-spacing: -0.015em; color: var(--text); margin-top: 6px; }
  .when { display: flex; gap: 8px; align-items: center; }
  .pages-wrap { margin-top: 44px; }
  .pages-wrap h2 { padding-bottom: 10px; border-bottom: 1.5px solid var(--text); }
  .pages { list-style: none; margin: 0; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); column-gap: 32px; }
  .pages li { border-bottom: 1px solid var(--line); }
  .pages a { display: flex; flex-direction: column; gap: 2px; padding: 12px 0; text-decoration: none; }
  .pages a:hover .name { text-decoration: underline; }
  .pages .name { font-weight: 700; font-stretch: 112%; font-size: 1.05rem; }
  .pages .blurb { color: var(--text-2); font-size: 0.9rem; }
  .pages li.later .name { color: var(--text-2); }
  .pages .tag { margin-left: 6px; font-stretch: 100%; font-weight: 500; }
</style>
