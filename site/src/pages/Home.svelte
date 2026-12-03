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
    <p class="kicker">{firstYear}–{index.current_season} · {index.seasons.length} seasons</p>
    <h1>Every Formula 1 championship, race by race.</h1>
    <p class="lede">
      Standings rebuilt from each season's own scoring rules, so points read the way they did at
      the time: dropped scores, shared drives, half points and all.
    </p>
    <div class="cta">
      <a class="primary" href={href(["season", index.current_season])}>{index.current_season} season</a>
      <a href={href(["race", index.last_race.season, index.last_race.round])}>Latest race</a>
    </div>
  </section>

  <div class="grid-top">
    {#if index.next_race}
      {@const n = index.next_race}
      <a class="card next" href={href(["race", n.season, n.round])}>
        <h3>Next race</h3>
        <p class="big"><span class={`fi fi-${n.cc}`}></span>{n.name}</p>
        <p>{n.circuit} · round {n.round}{n.sprint ? " · sprint weekend" : ""}</p>
        <p class="when num">
          {fmtDate(n.date, { weekday: "short", day: "numeric", month: "long" })}
          {#if daysTo != null && daysTo >= 0}<span class="tag accent">{daysTo === 0 ? "today" : `in ${daysTo} day${daysTo === 1 ? "" : "s"}`}</span>{/if}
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

  <section class="section">
    <h2>Pages</h2>
    <div class="pages">
      {#each pages as p}
        <a class="card page" class:later={p.later} href={`#/${p.id}`}>
          <span class="name">{p.label}</span>
          {#if p.later}<span class="tag">Coming later</span>{/if}
          <span class="blurb">{p.blurb}</span>
        </a>
      {/each}
    </div>
  </section>
</div>

<style>
  .hero { padding: 56px 0 32px; max-width: 760px; }
  .kicker { font-family: var(--font-mono); color: var(--accent); font-size: 0.85rem; margin: 0 0 12px; }
  .hero h1 { font-size: clamp(2.4rem, 6vw, 3.8rem); text-transform: uppercase; }
  .lede { color: var(--text-2); font-size: 1.08rem; max-width: 620px; }
  .cta { display: flex; gap: 10px; flex-wrap: wrap; margin-top: 20px; }
  .cta a {
    text-decoration: none; font-weight: 600; padding: 10px 16px; border-radius: var(--radius);
    border: 1px solid var(--line-strong);
  }
  .cta a.primary { background: var(--accent); color: var(--accent-ink); border-color: var(--accent); }
  .grid-top { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; }
  .next { text-decoration: none; display: block; }
  .next:hover, .page:hover { border-color: var(--line-strong); }
  .next p { margin: 4px 0 0; color: var(--text-2); }
  .next .big { font-family: var(--font-display); font-size: 1.7rem; font-weight: 600; color: var(--text); margin-top: 8px; }
  .when { display: flex; gap: 8px; align-items: center; }
  .pages { display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 12px; margin-top: 12px; }
  .page { text-decoration: none; display: flex; flex-direction: column; gap: 6px; padding: 16px; }
  .page .name { font-family: var(--font-display); font-size: 1.3rem; font-weight: 600; text-transform: uppercase; }
  .page .blurb { color: var(--text-2); font-size: 0.9rem; }
  .page.later { background: transparent; }
  .page.later .name { color: var(--text-2); }
  .page .tag { align-self: flex-start; }
</style>
