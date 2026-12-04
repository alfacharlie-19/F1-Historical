<script>
  // Renders an Observable Plot figure at the container's width and re-renders on resize
  // or when `make` changes. `make(width)` returns the Plot element. If the element carries
  // a dataTable (see withTable in charts.js), its numbers sit behind a "Show data" toggle.
  let { make, label = "", children } = $props();

  let box = $state();
  let width = $state(0);
  let plotEl = $state(null);

  $effect(() => {
    const ro = new ResizeObserver(([e]) => (width = Math.floor(e.contentRect.width)));
    ro.observe(box);
    return () => ro.disconnect();
  });

  $effect(() => {
    if (!width) return;
    const el = make(width);
    box.replaceChildren(el);
    plotEl = el;
    return () => el.remove();
  });

  const table = $derived(plotEl?.dataTable);
</script>

<figure class="plot" role="group" aria-label={label}>
  <div bind:this={box}></div>
  {@render children?.(plotEl, width)}
  {#if table?.rows.length}
    <details class="data">
      <summary>Show data</summary>
      <div class="scroll">
        <table>
          <caption class="sr">{label}</caption>
          <thead><tr>{#each table.columns as c, i}<th class:num={i > 0} scope="col">{c}</th>{/each}</tr></thead>
          <tbody>
            {#each table.rows as r}
              <tr>{#each r as v, i}{#if i === 0}<th scope="row">{v}</th>{:else}<td class="num">{v}</td>{/if}{/each}</tr>
            {/each}
          </tbody>
        </table>
      </div>
    </details>
  {/if}
</figure>

<style>
  figure { margin: 0; position: relative; }
  .data { margin-top: 10px; }
  summary {
    cursor: pointer; width: max-content; font-size: 0.85rem; font-weight: 500; color: var(--text-3);
    text-decoration: underline; text-underline-offset: 0.18em; text-decoration-thickness: 1px;
  }
  summary:hover { color: var(--text); }
  .scroll { overflow: auto; max-height: 360px; margin-top: 8px; border-top: 1px solid var(--line); }
  table { font-size: 0.8rem; }
  th[scope="row"] { text-align: left; font-weight: 500; color: var(--text); white-space: nowrap; }
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
</style>
