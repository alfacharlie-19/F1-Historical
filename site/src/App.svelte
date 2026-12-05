<script>
  import { route } from "./lib/router.svelte.js";
  import { getIndex } from "./lib/data.js";
  import { fmtDate } from "./lib/format.js";
  import Home from "./pages/Home.svelte";
  import Season from "./pages/Season.svelte";
  import Race from "./pages/Race.svelte";
  import Driver from "./pages/Driver.svelte";
  import Constructor from "./pages/Constructor.svelte";
  import Eras from "./pages/Eras.svelte";
  import AllTime from "./pages/AllTime.svelte";
  import HeadToHead from "./pages/HeadToHead.svelte";
  import Scenarios from "./pages/Scenarios.svelte";
  import Later from "./pages/Later.svelte";
  import { PAGES } from "./lib/pages.js";


  let index = $state(null);
  let error = $state(null);
  getIndex().then((d) => (index = d)).catch((e) => (error = e.message));

  const page = $derived(route.parts[0] ?? "");
  let menuOpen = $state(false);
  $effect(() => {
    page;
    menuOpen = false;
  });
</script>

<header class="top">
  <div class="wrap bar">
    <a class="brand" href="#/"><svg class="mark" viewBox="0 0 153 100" aria-hidden="true"><path d="M0 100h30l26.93-74h-30zM52 100h30l36.4-100h-30zM104 100h30l18.93-52h-30z" /></svg>F1 Historical</a>
    <button class="menu btn" aria-expanded={menuOpen} aria-controls="nav" onclick={() => (menuOpen = !menuOpen)}>Menu</button>
    <nav id="nav" class:open={menuOpen} aria-label="Pages">
      {#each PAGES as p}
        <a href={`#/${p.id}`} aria-current={page === p.id ? "page" : undefined} class:later={p.later}>{p.label}</a>
      {/each}
    </nav>
  </div>
</header>

<main>
  {#if error}
    <div class="wrap"><p class="card">Couldn't load the data: {error}</p></div>
  {:else if !index}
    <div class="wrap"><p class="note">Loading…</p></div>
  {:else if page === ""}
    <Home {index} pages={PAGES} />
  {:else if page === "season"}
    <Season {index} />
  {:else if page === "race"}
    <Race {index} />
  {:else if page === "driver"}
    <Driver {index} />
  {:else if page === "constructor"}
    <Constructor {index} />
  {:else if page === "eras"}
    <Eras {index} />
  {:else if page === "all-time"}
    <AllTime {index} />
  {:else if page === "head-to-head"}
    <HeadToHead {index} />
  {:else if page === "scenarios"}
    <Scenarios {index} />
  {:else}
    <Later page={PAGES.find((p) => p.id === page)} />
  {/if}
</main>

<footer class="wrap foot">
  {#if index}
    <p>
      Data up to round {index.last_race.round} of {index.last_race.season} ({fmtDate(index.last_race.date)}),
      F1DB {index.f1db_version}.
    </p>
  {/if}
  <p>
    Data from <a href="https://github.com/f1db/f1db">F1DB</a> (CC BY 4.0). Track outlines from
    Formula 1 timing data via <a href="https://github.com/theOehrly/Fast-F1">FastF1</a>, and from
    <a href="https://github.com/bacinger/f1-circuits">f1-circuits</a> (MIT, © 2019-2025 Tomislav
    Bacinger) for circuits not raced since 2018. Points are recalculated
    with each season's scoring rules. This is an unofficial site, not affiliated with Formula 1
    or the FIA.
  </p>
</footer>

<style>
  .top {
    position: sticky; top: 0; z-index: 10;
    background: var(--surface);
    border-bottom: 1px solid var(--line);
  }
  .bar { display: flex; align-items: center; gap: 24px; height: 56px; }
  .brand {
    font-weight: 800; font-stretch: 125%; font-size: 1.15rem; letter-spacing: -0.01em;
    text-decoration: none; display: flex; align-items: baseline; gap: 9px; white-space: nowrap;
  }
  /* Podium mark: three bars slanted -20° at 2nd, 1st, 3rd heights; the tallest matches the cap height. */
  .mark { height: 0.71em; width: auto; flex: none; fill: var(--accent); }
  nav { display: flex; gap: 4px; overflow-x: auto; }
  nav a {
    text-decoration: none; color: var(--text-2); font-weight: 500; font-size: 0.92rem;
    padding: 6px 10px; border-radius: var(--radius); white-space: nowrap;
  }
  nav a:hover { color: var(--text); background: var(--surface-2); }
  nav a[aria-current="page"] { color: var(--text); font-weight: 600; box-shadow: inset 0 -2px 0 var(--accent); border-radius: 0; }
  nav a.later { color: var(--text-3); }
  .menu { display: none; margin-left: auto; text-decoration: none; border: 1px solid var(--line-strong); border-radius: var(--radius); padding: 0 12px; }
  @media (max-width: 820px) {
    .menu { display: block; }
    nav {
      display: none; position: absolute; top: 56px; left: 0; right: 0; flex-direction: column;
      background: var(--surface); border-bottom: 1px solid var(--line); padding: 8px 16px 12px;
    }
    nav.open { display: flex; }
  }
  main { min-height: 70vh; padding-bottom: 48px; }
  .foot { border-top: 1px solid var(--line); padding-top: 16px; padding-bottom: 32px; color: var(--text-3); font-size: 0.82rem; }
  .foot p { margin: 0 0 6px; }
</style>
