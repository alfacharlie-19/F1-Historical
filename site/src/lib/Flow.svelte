<script>
  // Two-column flow from starting position to result. Band heights are race counts; each
  // band is split and coloured by `split` (see makeSplit in driver.js). Hover and click are
  // reported to the parent, which lists the races.
  import { GRID_BANDS, FINISH_BANDS, FLOW_TOP, FLOW_BODY, FLOW_HEIGHT, flowData } from "./driver.js";

  let { races, split, activeKey = null, onhover, onpin } = $props();

  let box = $state();
  let width = $state(0);
  $effect(() => {
    const ro = new ResizeObserver(([e]) => (width = Math.floor(e.contentRect.width)));
    ro.observe(box);
    return () => ro.disconnect();
  });

  const data = $derived(flowData(races, split));
  const total = $derived(data.links.reduce((s, l) => s + l.races.length, 0));

  const GAP = 10, NODE = 10, MIN = 16;
  const narrow = $derived(width < 520);
  const labelW = $derived(narrow ? 92 : 118);

  const layout = $derived.by(() => {
    if (!width || !total) return null;
    const x0 = labelW, x1 = width - labelW;
    const side = (bands, key) => {
      const used = bands.map((b) => ({ ...b, n: data.links.filter((l) => l[key] === b.id).reduce((s, l) => s + l.races.length, 0) })).filter((b) => b.n);
      // Small bands get a minimum height so their labels don't collide.
      const room = FLOW_BODY - GAP * (used.length - 1);
      let k = room / total;
      const small = used.filter((b) => b.n * k < MIN);
      if (small.length) k = (room - MIN * small.length) / (total - small.reduce((s, b) => s + b.n, 0) || 1);
      let y = FLOW_TOP;
      for (const b of used) { b.y = y; b.h = Math.max(MIN, b.n * k); b.off = 0; y += b.h + GAP; }
      return { nodes: used, k };
    };
    const L = side(GRID_BANDS, "from");
    const R = side(FINISH_BANDS, "to");
    const k = Math.min(L.k, R.k);
    const order = (bands, id) => bands.findIndex((b) => b.id === id);
    // Links leave each grid band in finish order, and arrive in grid order, so they don't cross needlessly.
    const sorted = [...data.links].sort((a, b) => order(GRID_BANDS, a.from) - order(GRID_BANDS, b.from) || order(FINISH_BANDS, a.to) - order(FINISH_BANDS, b.to) || a.split.order - b.split.order);
    const paths = sorted.map((l) => ({ ...l, h: l.races.length * k }));
    for (const p of paths) { const n = L.nodes.find((b) => b.id === p.from); p.y0 = n.y + n.off; n.off += p.h; }
    const byArrival = [...paths].sort((a, b) => order(FINISH_BANDS, a.to) - order(FINISH_BANDS, b.to) || order(GRID_BANDS, a.from) - order(GRID_BANDS, b.from) || a.split.order - b.split.order);
    for (const p of byArrival) { const n = R.nodes.find((b) => b.id === p.to); p.y1 = n.y + n.off; n.off += p.h; }
    const xa = x0 + NODE, xb = x1, xm = (xa + xb) / 2;
    for (const p of paths)
      p.d = `M${xa},${p.y0}C${xm},${p.y0} ${xm},${p.y1} ${xb},${p.y1}L${xb},${p.y1 + p.h}C${xm},${p.y1 + p.h} ${xm},${p.y0 + p.h} ${xa},${p.y0 + p.h}Z`;
    return { x0, x1, left: L.nodes, right: R.nodes, paths };
  });

  const bandLabel = (bands, id) => bands.find((b) => b.id === id)?.label;
  const describe = (p) => ({
    key: p.key,
    title: `${bandLabel(GRID_BANDS, p.from)} to ${bandLabel(FINISH_BANDS, p.to)}${p.split.id === p.to ? "" : `, ${p.split.label.toLowerCase()}`}`,
    races: p.races,
  });
</script>

<div class="flow" bind:this={box}>
  {#if layout}
    <svg {width} height={FLOW_HEIGHT} role="img" aria-label="Starting position to result">
      <text class="col" x={layout.x0 + NODE} y="10" text-anchor="end">Started</text>
      <text class="col" x={layout.x1} y="10">Result</text>
      <g class="links" class:dim={activeKey}>
        {#each layout.paths as p (p.key)}
          {@const info = describe(p)}
          <path d={p.d} class:on={activeKey === p.key} style:--c={p.split.color}
            role="button" tabindex="0" aria-label={`${info.title}: ${p.races.length} races`}
            onmouseenter={() => onhover?.(info)} onmouseleave={() => onhover?.(null)}
            onfocus={() => onhover?.(info)} onblur={() => onhover?.(null)}
            onclick={() => onpin?.(info)}
            onkeydown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onpin?.(info); } }}>
            <title>{info.title}: {p.races.length}</title>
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
  {:else if width}
    <p class="note">No starts to show.</p>
  {/if}
</div>

<style>
  .flow { position: relative; }
  svg { display: block; overflow: visible; font-size: 12px; font-variant-numeric: tabular-nums; }
  path { fill: var(--c); fill-opacity: 0.62; cursor: pointer; transition: fill-opacity 120ms; outline: none; }
  path:hover, path:focus-visible { fill-opacity: 0.9; }
  .dim path { fill-opacity: 0.14; }
  .dim path.on { fill-opacity: 0.95; }
  .node { fill: var(--text); }
  .node.out { fill: var(--text-3); }
  text { fill: var(--text); }
  text.col { fill: var(--text-3); }
  .lab { font-weight: 500; }
  .n { fill: var(--text-3); }
</style>
