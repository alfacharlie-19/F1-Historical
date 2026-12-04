<script>
  import { fmtDate } from "../lib/format.js";
  import { href } from "../lib/router.svelte.js";

  let { index, pages } = $props();

  const daysTo = $derived.by(() => {
    if (!index.next_race) return null;
    const d = Math.ceil((new Date(index.next_race.date + "T12:00:00Z") - Date.now()) / 86400000);
    return d;
  });
</script>

<div class="wrap">
  <section class="hero">
    <h1>Every Formula&nbsp;1 Season</h1>
    <div class="cta">
      <a class="primary" href={href(["season", index.current_season])}>Open the {index.current_season} season</a>
      <a href={href(["race", index.last_race.season, index.last_race.round])}>Latest race</a>
    </div>
  </section>

  <div class="grid-top">
    {#if index.next_race}
      {@const n = index.next_race}
      <a class="card next" href={href(["race", n.season, n.round])}>
        <h3>Next Race</h3>
        <p class="big"><span class={`fi fi-${n.cc}`}></span>{n.name}</p>
        <p>{n.circuit}, round {n.round}{n.sprint ? ", sprint weekend" : ""}</p>
        <p class="when">
          {fmtDate(n.date, { weekday: "short", day: "numeric", month: "long" })}
          {#if daysTo != null && daysTo >= 0}<span class="tag accent">{daysTo === 0 ? "Today" : `In ${daysTo} day${daysTo === 1 ? "" : "s"}`}</span>{/if}
        </p>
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
  /* Same tracks as the page list below, so the card lines up with its first column. */
  .grid-top { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); column-gap: 32px; }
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
