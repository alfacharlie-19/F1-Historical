<script>
  // Start to Finish and Finishing Positions in one card: both charts share a height, a
  // colouring (makeSplit) and one race list underneath.
  import { makeSplit, finishChart, started } from "./driver.js";
  import { href } from "./router.svelte.js";
  import Flow from "./Flow.svelte";
  import Chart from "./Chart.svelte";
  import Info from "./Info.svelte";

  let { races, sel = null, look = "ramp", onlook, base, teamOf, teamOrder = [] } = $props();
  const LOOKS = [["ramp", "Result"], ["team", "Team"], ["gain", "Places gained"]];

  const split = $derived(makeSplit(look, { base, teamOf, teamOrder }));
  const ran = $derived(races.filter(started));

  // Keys for the colours in use, in split order. The ramp needs none: the band labels say it.
  const legend = $derived.by(() => {
    if (look === "ramp") return [];
    const m = new Map();
    for (const r of ran) { const s = split(r); if (!m.has(s.id)) m.set(s.id, s); }
    return [...m.values()].sort((a, b) => a.order - b.order);
  });

  let hover = $state(null);
  let pinned = $state(null);
  $effect(() => { races; look; pinned = null; hover = null; });
  const active = $derived(hover ?? pinned);
  const pin = (info) => (pinned = pinned?.key === info.key ? null : info);

  const result = (r) => (r.f ? `P${r.f}` : r.s === "DNF" ? "Retired" : r.s);
  const start = (r) => (r.pl ? "pit lane" : r.g ? `P${r.g}` : "grid unknown");
  const pct = (n) => `${Math.round((n / ran.length) * 100)}%`;
  const noStart = $derived(races.filter((r) => r.s === "DNQ" || r.s === "DNP").length);
</script>

<section class="section card sf">
  <div class="look">
    <span class="note">Colour by</span>
    <div class="seg" role="group" aria-label="Colour by">
      {#each LOOKS as [id, label]}<button aria-pressed={look === id} onclick={() => onlook?.(id)}>{label}</button>{/each}
    </div>
  </div>

  <div class="pair">
    <div>
      <div class="section-head">
        <h2>Start to Finish<Info>Starting position against result, for every Grand Prix started{sel ? ` in ${sel}` : ""}. Band height is the number of races.</Info></h2>
      </div>
      <Flow {races} {split} activeKey={active?.key} onhover={(i) => (hover = i)} onpin={pin} />
    </div>
    <div>
      <div class="section-head">
        <h2>Finishing Positions<Info>Every Grand Prix started{sel ? ` in ${sel}` : ""}. Ret, NC and DSQ are retirements, unclassified finishes and disqualifications. Click a bar to list its races.</Info></h2>
      </div>
      <Chart label="Finishing position counts" make={(w) => finishChart({ races, width: w, split, onpick: pin })} />
    </div>
  </div>

  {#if legend.length > 1}
    <p class="legend-key keys" aria-label="Colour key">
      {#each legend as s}<span><span class="sw" style:background={s.color}></span> {s.label}</span>{/each}
    </p>
  {/if}

  <div class="detail" aria-live="polite">
    {#if active}
      <p><strong>{active.title}:</strong>
        {active.races.length} race{active.races.length === 1 ? "" : "s"} ({pct(active.races.length)}).
        {#if pinned?.key !== active.key}<span class="note">Click to keep this list open.</span>{/if}</p>
      <ul>
        {#each active.races.slice(0, 40) as r}
          <li><a href={href(["race", r.y, r.r])}>{r.y} {r.name}</a> <span class="note">{start(r)} to {result(r)}</span></li>
        {/each}
        {#if active.races.length > 40}<li class="note">and {active.races.length - 40} more</li>{/if}
      </ul>
    {:else}
      <p class="note">Hover or click a band or bar to list its races.{#if noStart} Also failed to qualify {noStart} time{noStart === 1 ? "" : "s"}.{/if}</p>
    {/if}
  </div>
</section>

<style>
  .look { display: flex; align-items: center; gap: 12px; margin: -4px 0 16px; }
  .pair { display: grid; grid-template-columns: 3fr 2fr; gap: 24px 40px; }
  .pair > * { min-width: 0; }
  @media (max-width: 980px) { .pair { grid-template-columns: 1fr; } }
  .keys { display: flex; margin: 14px 0 0; font-size: 0.85rem; color: var(--text-2); }
  .detail { margin-top: 14px; border-top: 1px solid var(--line); padding-top: 10px; min-height: 48px; }
  .detail p { margin: 0 0 6px; font-size: 0.9rem; }
  ul { list-style: none; margin: 0; padding: 0; columns: 4 220px; column-gap: 24px; font-size: 0.85rem; }
  li { break-inside: avoid; padding: 1px 0; }
  li a { text-decoration: none; font-weight: 500; }
  li a:hover { text-decoration: underline; }
</style>
