<script>
  // Searchable list picker. Focus it to scroll through every name, or type to filter.
  // items: [{ id, name, nat, from, to, wins, titles }]; value: the current id.
  let { items = [], value, label, onpick, placeholder = "Search or scroll" } = $props();

  const uid = `pk-${Math.random().toString(36).slice(2, 8)}`;
  let open = $state(false);
  let query = $state("");
  let sort = $state("az");
  let active = $state(0);
  let input = $state();
  let listEl = $state();

  const current = $derived(items.find((x) => x.id === value));
  const fold = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

  const SORTS = [
    { id: "az", label: "A–Z", cmp: (a, b) => a.name.localeCompare(b.name) },
    { id: "recent", label: "Recent", cmp: (a, b) => b.to - a.to || b.from - a.from || a.name.localeCompare(b.name) },
    { id: "wins", label: "Most titles", cmp: (a, b) => b.titles - a.titles || b.wins - a.wins || a.name.localeCompare(b.name) },
  ];

  const shown = $derived.by(() => {
    const cmp = SORTS.find((s) => s.id === sort).cmp;
    const q = fold(query.trim());
    if (!q) return [...items].sort(cmp);
    // Matches at the start of a word come first, then matches anywhere.
    const starts = [], inside = [];
    for (const x of items) {
      const n = fold(x.name);
      if (n.startsWith(q) || n.includes(" " + q) || n.includes("-" + q)) starts.push(x);
      else if (n.includes(q)) inside.push(x);
    }
    return [...starts.sort(cmp), ...inside.sort(cmp)];
  });

  function show() {
    if (open) return;
    open = true;
    query = "";
    const i = shown.findIndex((x) => x.id === value);
    active = Math.max(0, i);
    requestAnimationFrame(() => scrollToActive("center"));
  }
  function close() {
    open = false;
    query = "";
  }
  function choose(x) {
    if (!x) return;
    close();
    input?.blur();
    if (x.id !== value) onpick?.(x.id);
  }
  function scrollToActive(block = "nearest") {
    listEl?.querySelector(`#${uid}-${active}`)?.scrollIntoView({ block });
  }
  function move(n) {
    active = Math.min(Math.max(active + n, 0), shown.length - 1);
    requestAnimationFrame(() => scrollToActive());
  }
  function onkeydown(e) {
    if (!open && (e.key === "ArrowDown" || e.key === "Enter")) { show(); e.preventDefault(); return; }
    if (e.key === "ArrowDown") { move(1); e.preventDefault(); }
    else if (e.key === "ArrowUp") { move(-1); e.preventDefault(); }
    else if (e.key === "PageDown") { move(10); e.preventDefault(); }
    else if (e.key === "PageUp") { move(-10); e.preventDefault(); }
    else if (e.key === "Enter") { choose(shown[active]); e.preventDefault(); }
    else if (e.key === "Escape") { close(); input?.blur(); }
  }
  function oninput(e) {
    query = e.currentTarget.value;
    active = 0;
    if (listEl) listEl.scrollTop = 0;
  }
  function onfocusout(e) {
    if (!e.currentTarget.contains(e.relatedTarget)) close();
  }
  const years = (x) => (x.from === x.to ? String(x.from) : `${x.from}–${x.to}`);
</script>

<div class="picker" {onfocusout}>
  <input
    bind:this={input}
    type="text"
    role="combobox"
    aria-label={label}
    aria-expanded={open}
    aria-controls={`${uid}-list`}
    aria-autocomplete="list"
    aria-activedescendant={open && shown.length ? `${uid}-${active}` : undefined}
    autocomplete="off"
    spellcheck="false"
    value={open ? query : (current?.name ?? "")}
    placeholder={open ? (current?.name ?? placeholder) : placeholder}
    onfocus={show}
    onclick={show}
    {oninput}
    {onkeydown}
  />
  <span class="chev" aria-hidden="true"></span>
  {#if open}
    <div class="pop">
      <div class="sorts" role="group" aria-label="Sort">
        <span>{query.trim() ? `${shown.length} match${shown.length === 1 ? "" : "es"}` : `${items.length} names`}</span>
        <div class="seg small">
          {#each SORTS as s}
            <button type="button" aria-pressed={sort === s.id} onmousedown={(e) => e.preventDefault()}
              onclick={() => { sort = s.id; active = 0; if (listEl) listEl.scrollTop = 0; }}>{s.label}</button>
          {/each}
        </div>
      </div>
      <ul id={`${uid}-list`} role="listbox" aria-label={label} bind:this={listEl}>
        {#each shown as x, i (x.id)}
          <li
            id={`${uid}-${i}`}
            role="option"
            aria-selected={x.id === value}
            class:active={i === active}
            onmousedown={(e) => e.preventDefault()}
            onclick={() => choose(x)}
            onmousemove={() => (active = i)}
          >
            {#if x.nat || x.cc}<span class={`fi fi-${x.nat ?? x.cc}`}></span>{:else}<span class="fi"></span>{/if}
            <span class="nm">{x.name}</span>
            <span class="meta num">{years(x)}{#if x.titles}<span class="ch" title={`${x.titles} championship${x.titles === 1 ? "" : "s"}`}>{x.titles}×</span>{/if}</span>
          </li>
        {:else}
          <li class="empty">No names match “{query}”.</li>
        {/each}
      </ul>
    </div>
  {/if}
</div>

<style>
  .picker { position: relative; width: 100%; }
  input {
    font: inherit; font-size: 0.92rem; color: var(--text); background: var(--surface);
    border: 1px solid var(--line-strong); border-radius: var(--radius);
    padding: 0 32px 0 10px; height: 36px; width: 100%; box-sizing: border-box; cursor: pointer;
  }
  input[aria-expanded="true"] { cursor: text; }
  input:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .chev {
    position: absolute; right: 12px; top: 50%; width: 7px; height: 7px; pointer-events: none;
    border-right: 1.5px solid var(--text-2); border-bottom: 1.5px solid var(--text-2);
    transform: translateY(-70%) rotate(45deg);
  }
  .pop {
    position: absolute; z-index: 20; top: calc(100% + 4px); left: 0; right: 0; min-width: 280px;
    background: var(--surface); border: 1px solid var(--line-strong); border-radius: var(--radius);
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.12);
  }
  .sorts {
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    padding: 8px 10px; border-bottom: 1px solid var(--line); font-size: 0.8rem; color: var(--text-3);
  }
  .seg.small { height: 28px; }
  .seg.small button { font-size: 0.8rem; padding: 0 8px; }
  ul { list-style: none; margin: 0; padding: 4px 0; max-height: min(360px, 55vh); overflow-y: auto; overscroll-behavior: contain; }
  li {
    display: flex; align-items: center; gap: 8px; padding: 6px 10px; cursor: pointer; font-size: 0.9rem;
  }
  li.active { background: var(--surface-2); }
  li[aria-selected="true"] .nm { font-weight: 700; }
  li .fi { width: 1.1em; flex: none; }
  .nm { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meta { color: var(--text-3); font-size: 0.8rem; white-space: nowrap; }
  .ch { margin-left: 6px; color: var(--text-2); font-weight: 600; }
  li.empty { color: var(--text-3); cursor: default; }
</style>
