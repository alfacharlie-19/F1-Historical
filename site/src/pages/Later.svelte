<script>
  let { page } = $props();
</script>

<div class="wrap">
  <div class="card later">
    <h1>{page?.label ?? "Not found"}</h1>
    {#if page}
      <p>This page is planned and comes in a later build phase. Season and Race pages are live now.</p>
    {:else}
      <p>There's no page at this address.</p>
    {/if}
    <p><a href="#/season">Go to the season view</a></p>
  </div>
</div>

<style>
  .later { margin-top: 32px; max-width: 560px; }
  .later p { color: var(--text-2); }
</style>
