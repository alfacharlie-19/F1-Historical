<script>
  // A row of country flags under a Plot chart's x axis, one per round.
  let { plotEl, races, rounds, onpick } = $props();

  const xs = $derived.by(() => {
    if (!plotEl?.scale) return [];
    const x = plotEl.scale("x");
    const all = rounds.map((r) => ({ r, left: x.apply(r), race: races.find((z) => z.round === r) }));
    // Keep flags at least 17px apart on narrow charts.
    const gap = all.length > 1 ? all[1].left - all[0].left : 99;
    const step = Math.max(1, Math.ceil(17 / Math.max(gap, 1)));
    return all.filter((_, i) => i % step === 0);
  });
</script>

<div class="flags" aria-hidden="true">
  {#each xs as f (f.r)}
    <button
      tabindex="-1"
      title={`R${f.r} ${f.race?.name ?? ""}`}
      style:left={`${f.left}px`}
      onclick={() => onpick?.(f.r)}
    ><span class={`fi fi-${f.race?.cc}`}></span></button>
  {/each}
</div>

<style>
  .flags { position: relative; height: 18px; margin-top: 2px; }
  button {
    all: unset; cursor: pointer; position: absolute; top: 0; transform: translateX(-50%);
    font-size: 10px; line-height: 1; opacity: 0.85;
  }
  button:hover { opacity: 1; }
  button :global(.fi) { margin: 0; }
</style>
