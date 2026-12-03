<script>
  let { page } = $props();
</script>

<div class="wrap">
  <div class="card later">
    <h1>{page?.label ?? "Not found"}</h1>
    {#if page}
      <p>This page isn't built yet. The Season, Races, Drivers, Constructors, Eras and All-time pages are ready.</p>
    {:else}
      <p>There's no page at this address.</p>
    {/if}
    <p><a href="#/season">Go to the Season page</a></p>
  </div>
</div>

<style>
  .later { margin-top: 32px; max-width: 560px; }
  .later p { color: var(--text-2); }
</style>
