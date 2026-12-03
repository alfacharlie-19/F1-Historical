<script>
  // Renders an Observable Plot figure at the container's width and re-renders on resize
  // or when `make` changes. `make(width)` returns the Plot element.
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
</script>

<figure class="plot" aria-label={label}>
  <div bind:this={box}></div>
  {@render children?.(plotEl, width)}
</figure>

<style>
  figure { margin: 0; position: relative; }
</style>
