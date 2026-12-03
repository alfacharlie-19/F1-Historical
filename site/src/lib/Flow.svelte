<script>
  // Two-column flow from starting position to result. Band heights are race counts.
  // Hovering or clicking a band lists its races underneath.
  import { GRID_BANDS, FINISH_BANDS, flowData } from "./driver.js";
  import { href } from "./router.svelte.js";

  let { races, color = "var(--text)" } = $props();

  let box = $state();
  let width = $state(0);
  $effect(() => {
    const ro = new ResizeObserver(([e]) => (width = Math.floor(e.contentRect.width)));
    ro.observe(box);
    return () => ro.disconnect();
  });

  const data = $derived(flowData(races));
  const total = $derived(data.links.reduce((s, l) => s + l.races.length, 0));
  let hover = $state(null);
  let pinned = $state(null);
  $effect(() => { races; pinned = null; hover = null; });
  const active = $derived(hover ?? pinned);

  const H = 300, GAP = 10, NODE = 10, MIN = 16;
  const narrow = $derived(width < 520);
  const labelW = $derived(narrow ? 92 : 120);

  const layout = $derived.by(() => {
    if (!width || !total) return null;
    const x0 = labelW, x1 = width - labelW;
    const side = (bands, key) => {
      const used = bands.map((b) => ({ ...b, n: data.links.filter((l) => l[key] === b.id).reduce((s, l) => s + l.races.length, 0) })).filter((b) => b.n);
      // Small bands get a minimum height so their labels don't collide.
      const room = H - GAP * (used.length - 1);
      let k = room / total;
      const small = used.filter((b) => b.n * k < MIN);
      if (small.length) k = (room - MIN * small.length) / (total - small.reduce((s, b) => s + b.n, 0) || 1);
      let y = 0;
      for (const b of used) { b.y = y; b.h = Math.max(MIN, b.n * k); b.off = 0; y += b.h + GAP; }
      return { nodes: used, k };
    };
    const L = side(GRID_BANDS, "from");
    const R = side(FINISH_BANDS, "to");
    const k = Math.min(L.k, R.k);
    L.k = k;
    const order = (bands, id) => bands.findIndex((b) => b.id === id);
    // Links leave each grid band in finish order, and arrive in grid order, so they don't cross needlessly.
    const sorted = [...data.links].sort((a, b) => order(GRID_BANDS, a.from) - order(GRID_BANDS, b.from) || order(FINISH_BANDS, a.to) - order(FINISH_BANDS, b.to));
    const paths = sorted.map((l) => ({ ...l, h: l.races.length * L.k }));
    for (const p of paths) { const n = L.nodes.find((b) => b.id === p.from); p.y0 = n.y + n.off; n.off += p.h; }
    const byArrival = [...paths].sort((a, b) => order(FINISH_BANDS, a.to) - order(FINISH_BANDS, b.to) || order(GRID_BANDS, a.from) - order(GRID_BANDS, b.from));
    for (const p of byArrival) { const n = R.nodes.find((b) => b.id === p.to); p.y1 = n.y + n.off; n.off += p.h; }
    const xa = x0 + NODE, xb = x1, xm = (xa + xb) / 2;
    for (const p of paths)
      p.d = `M${xa},${p.y0}C${xm},${p.y0} ${xm},${p.y1} ${xb},${p.y1}L${xb},${p.y1 + p.h}C${xm},${p.y1 + p.h} ${xm},${p.y0 + p.h} ${xa},${p.y0 + p.h}Z`;
    return { x0, x1, left: L.nodes, right: R.nodes, paths };
  });

  const bandLabel = (bands, id) => bands.find((b) => b.id === id)?.label;
  const result = (r) => (r.f ? `P${r.f}` : r.s === "DNF" ? "Retired" : r.s);
  const start = (r) => (r.pl ? "pit lane" : `P${r.g}`);
  const pct = (n) => `${Math.round((n / total) * 100)}%`;
</script>

<div class="flow" bind:this={box}>
  {#if layout}
    <svg {width} height={H} role="img" aria-label="Starting position to result">
      <g class="links" class:dim={active}>
        {#each layout.paths as p (p.key)}
          <path d={p.d} class:on={active?.key === p.key} style:--c={color}
            role="button" tabindex="0" aria-label={`${bandLabel(GRID_BANDS, p.from)} to ${bandLabel(FINISH_BANDS, p.to)}: ${p.races.length} races`}
            onmouseenter={() => (hover = p)} onmouseleave={() => (hover = null)}
            onfocus={() => (hover = p)} onblur={() => (hover = null)}
            onclick={() => (pinned = pinned?.key === p.key ? null : p)}
            onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pinned = pinned?.key === p.key ? null : p; } }}>
            <title>{bandLabel(GRID_BANDS, p.from)} to {bandLabel(FINISH_BANDS, p.to)}: {p.races.length}</title>
          </path>
        {/each}
      </g>
      {#each layout.left as n}
        <rect x={layout.x0} y={n.y} width={NODE} height={Math.max(1, n.h)} class="node" />
        <text x={layout.x0 - 8} y={n.y + n.h / 2} text-anchor="end" dominant-baseline="middle">
          <tspan class="lab">{n.label}</tspan><tspan class="n" dx="6">{n.n}</tspan>
        </text>
      {/each}
      {#each layout.right as n}
        <rect x={layout.x1} y={n.y} width={NODE} height={Math.max(1, n.h)} class="node" class:out={n.id === "out"} />
        <text x={layout.x1 + NODE + 8} y={n.y + n.h / 2} dominant-baseline="middle">
          <tspan class="lab">{n.label}</tspan><tspan class="n" dx="6">{n.n}</tspan>
        </text>
      {/each}
    </svg>
    <div class="cols note" aria-hidden="true"><span>Started</span><span>Result</span></div>
    <div class="detail" aria-live="polite">
      {#if active}
        <p><strong>{bandLabel(GRID_BANDS, active.from)} to {bandLabel(FINISH_BANDS, active.to)}:</strong>
          {active.races.length} race{active.races.length === 1 ? "" : "s"} ({pct(active.races.length)}).
          {#if !pinned}<span class="note">Click to keep this list open.</span>{/if}</p>
        <ul>
          {#each active.races.slice(0, 40) as r}
            <li><a href={href(["race", r.y, r.r])}>{r.y} {r.name}</a> <span class="note">{start(r)} to {result(r)}</span></li>
          {/each}
          {#if active.races.length > 40}<li class="note">and {active.races.length - 40} more</li>{/if}
        </ul>
      {:else}
        <p class="note">Hover or click a band to list its races.</p>
      {/if}
    </div>
  {:else if width}
    <p class="note">No starts to show.</p>
  {/if}
</div>

<style>
  .flow { position: relative; }
  svg { display: block; overflow: visible; font-size: 12px; font-variant-numeric: tabular-nums; }
  path { fill: var(--c); fill-opacity: 0.16; cursor: pointer; transition: fill-opacity 120ms; outline: none; }
  path:hover, path:focus-visible { fill-opacity: 0.45; }
  .dim path { fill-opacity: 0.07; }
  .dim path.on { fill-opacity: 0.5; }
  .node { fill: var(--text); }
  .node.out { fill: var(--text-3); }
  text { fill: var(--text); }
  .lab { font-weight: 500; }
  .n { fill: var(--text-3); }
  .cols { display: flex; justify-content: space-between; margin-top: 6px; }
  .detail { margin-top: 12px; border-top: 1px solid var(--line); padding-top: 10px; min-height: 48px; }
  .detail p { margin: 0 0 6px; font-size: 0.9rem; }
  ul { list-style: none; margin: 0; padding: 0; columns: 3 220px; column-gap: 24px; font-size: 0.85rem; }
  li { break-inside: avoid; padding: 1px 0; }
  li a { text-decoration: none; font-weight: 500; }
  li a:hover { text-decoration: underline; }
</style>
