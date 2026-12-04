<script>
  // An (i) button that opens a short note about a chart or table: methodology, caveats,
  // and click hints. Opens on hover or click; click pins it open. Esc or clicking
  // elsewhere closes it, and the note stays open while the pointer is over it (WCAG 1.4.13).
  // Encoding keys don't belong here: anything needed to read the chart stays visible.
  let { label = "About this chart", children } = $props();

  let el = $state();
  let pinned = $state(false);
  let hover = $state(false);
  const open = $derived(pinned || hover);
  const id = `info-${Math.random().toString(36).slice(2, 8)}`;

  $effect(() => {
    if (!open) return;
    const away = (e) => { if (!el.contains(e.target)) { pinned = false; hover = false; } };
    const esc = (e) => { if (e.key === "Escape") { pinned = false; hover = false; } };
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  });
</script>

<span class="info" bind:this={el}
  onmouseenter={() => (hover = true)} onmouseleave={() => (hover = false)}>
  <button type="button" aria-label={label} aria-expanded={open} aria-controls={id}
    onclick={() => { pinned = !pinned; if (!pinned) hover = false; }}>
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true">
      <circle cx="8" cy="8" r="7.25" fill="none" stroke="currentColor" stroke-width="1.5" />
      <circle cx="8" cy="4.9" r="1" fill="currentColor" />
      <path d="M8 7.2v4.6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" />
    </svg>
  </button>
  {#if open}
    <span class="pop" {id} role="note">{@render children()}</span>
  {/if}
</span>

<style>
  .info {
    position: relative; display: inline-flex; vertical-align: -0.1em; margin-left: 6px;
    font-family: var(--font-body); font-stretch: 100%; letter-spacing: 0;
  }
  button {
    all: unset; cursor: pointer; display: inline-grid; place-items: center;
    width: 24px; height: 24px; margin: -4px; border-radius: 50%; color: var(--text-3);
  }
  button:hover, button[aria-expanded="true"] { color: var(--text); }
  button:focus-visible { outline: 2px solid var(--text); outline-offset: 1px; }
  .pop {
    position: absolute; z-index: 20; top: calc(100% + 8px); left: -8px;
    display: block; width: max-content; max-width: min(340px, calc(100vw - 48px));
    padding: 10px 12px; background: var(--surface); color: var(--text-2);
    border: 1px solid var(--line-strong); border-radius: var(--radius);
    box-shadow: 0 4px 16px rgb(0 0 0 / 0.08);
    font-size: 0.85rem; font-weight: 400; line-height: 1.45; text-align: left; white-space: normal;
  }
  /* Bridge the gap so moving from the button to the note keeps it open. */
  .pop::before { content: ""; position: absolute; left: 0; right: 0; top: -9px; height: 9px; }
  .pop :global(p) { margin: 0; }
  .pop :global(p + p) { margin-top: 6px; }
</style>
