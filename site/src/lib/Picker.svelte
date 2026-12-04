<script>
  // Searchable list picker. Focus it to scroll through every name, or type to filter.
  // The list is grouped to match the sort (surname letter, decade last raced, or title count),
  // with a jump rail beside it.
  // items: [{ id, name, nat | cc, from, to, wins, titles }]; value: the current id.
  let { items = [], value, label, onpick, placeholder = "Search or scroll" } = $props();

  const uid = `pk-${Math.random().toString(36).slice(2, 8)}`;
  let open = $state(false);
  let query = $state("");
  let sort = $state("az");
  let active = $state(0);
  let input = $state();
  let listEl = $state();
  let onGroup = $state(null);

  const current = $derived(items.find((x) => x.id === value));
  const fold = (s) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
  // Drivers have a nationality; index them by surname. Teams index by name.
  const isPeople = $derived(items.some((x) => x.nat));
  const SUFFIX = /^(jr\.?|sr\.?|ii|iii|iv)$/i;
  const surname = (name) => {
    const w = name.split(" ").filter((p) => !SUFFIX.test(p));
    return w.at(-1) ?? name;
  };
  const indexName = (x) => (isPeople ? surname(x.name) : x.name);
  const byIndexName = (a, b) => indexName(a).localeCompare(indexName(b)) || a.name.localeCompare(b.name);
  const plural = (n, w) => `${n} ${w}${n === 1 ? "" : w.endsWith("ch") ? "es" : "s"}`;
  const years = (x) => (x.from === x.to ? String(x.from) : `${x.from}–${x.to}`);

  // Each sort says how to group the list and what the rail and each row show.
  const SORTS = [
    {
      id: "az", label: "A–Z",
      key: (x) => { const c = fold(indexName(x))[0]?.toUpperCase() ?? "#"; return /[A-Z]/.test(c) ? c : "#"; },
      order: (a, b) => (a === "#") - (b === "#") || a.localeCompare(b),
      head: (k) => k, chip: (k) => k,
      cmp: byIndexName,
    },
    {
      id: "recent", label: "Recent",
      key: (x) => Math.floor(x.to / 10) * 10,
      order: (a, b) => b - a,
      head: (k) => `${k}s`, chip: (k) => `’${String(k).slice(2)}`,
      cmp: (a, b) => b.to - a.to || b.from - a.from || byIndexName(a, b),
    },
    {
      id: "titles", label: "Most titles",
      key: (x) => x.titles ?? 0,
      order: (a, b) => b - a,
      head: (k) => (k ? plural(k, "title") : "No titles"), chip: (k) => (k ? `${k}×` : "0"),
      cmp: (a, b) => b.titles - a.titles || b.wins - a.wins || byIndexName(a, b),
    },
  ];
  const S = $derived(SORTS.find((s) => s.id === sort));

  // Rail keys come from every item so the rail stays put while you type; empty groups are disabled.
  const railKeys = $derived([...new Set(items.map(S.key))].sort(S.order));
  const groups = $derived.by(() => {
    const q = fold(query.trim());
    const xs = q ? items.filter((x) => fold(x.name).includes(q)) : items;
    const m = new Map();
    for (const x of [...xs].sort(S.cmp)) {
      const k = S.key(x);
      if (!m.has(k)) m.set(k, []);
      m.get(k).push(x);
    }
    let i = 0;
    return [...m].sort((a, b) => S.order(a[0], b[0])).map(([k, xs]) => ({ k, rows: xs.map((x) => ({ x, i: i++ })) }));
  });
  const shown = $derived(groups.flatMap((g) => g.rows.map((r) => r.x)));
  const count = $derived(shown.length);

  function show() {
    if (open) return;
    open = true;
    query = "";
    active = Math.max(0, shown.findIndex((x) => x.id === value));
    requestAnimationFrame(() => { scrollToActive(true); syncRail(); });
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
  // Scroll the list only, never the page, and keep the active row clear of the sticky heading.
  function scrollToActive(center = false) {
    const el = listEl?.querySelector(`#${uid}-${active}`);
    if (!el) return;
    const top = el.getBoundingClientRect().top - listEl.getBoundingClientRect().top + listEl.scrollTop;
    const head = 40;
    if (center) listEl.scrollTop = top - listEl.clientHeight / 2;
    else if (top - head < listEl.scrollTop) listEl.scrollTop = top - head;
    else if (top + el.offsetHeight > listEl.scrollTop + listEl.clientHeight) listEl.scrollTop = top + el.offsetHeight - listEl.clientHeight;
  }
  function syncRail() {
    if (!listEl) return;
    let on = null;
    for (const h of listEl.querySelectorAll("h4")) { if (on === null || h.offsetTop - listEl.scrollTop <= 4) on = h.dataset.g; }
    onGroup = on;
  }
  function jump(k) {
    const h = listEl?.querySelector(`h4[data-g="${k}"]`);
    if (!h) return;
    listEl.scrollTop = h.offsetTop;
    active = groups.find((g) => String(g.k) === String(k))?.rows[0]?.i ?? active;
    syncRail();
  }
  function pickSort(id) {
    sort = id;
    active = Math.max(0, shown.findIndex((x) => x.id === value));
    requestAnimationFrame(() => { if (listEl) listEl.scrollTop = 0; scrollToActive(true); syncRail(); });
  }
  function move(n) {
    active = Math.min(Math.max(active + n, 0), shown.length - 1);
    requestAnimationFrame(() => { scrollToActive(); syncRail(); });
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
    requestAnimationFrame(() => { if (listEl) listEl.scrollTop = 0; syncRail(); });
  }
  function onfocusout(e) {
    if (!e.currentTarget.contains(e.relatedTarget)) close();
  }

  // Sliding red bar under the active sort tab.
  let tabsEl = $state();
  let bar = $state({ x: 0, w: 0 });
  $effect(() => {
    sort; open;
    const b = tabsEl?.querySelector('[aria-pressed="true"]');
    if (b) bar = { x: b.offsetLeft, w: b.offsetWidth };
  });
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
      <div class="head">
        <div class="tabs" role="group" aria-label="Sort" bind:this={tabsEl}>
          {#each SORTS as s}
            <button type="button" aria-pressed={sort === s.id} onmousedown={(e) => e.preventDefault()} onclick={() => pickSort(s.id)}>{s.label}</button>
          {/each}
          <span class="bar" style:width="{bar.w}px" style:transform="translateX({bar.x}px)"></span>
        </div>
        <span class="count">{query.trim() ? plural(count, "match") : `${items.length} names`}</span>
      </div>
      <div class="body">
        <nav class="rail" aria-label="Jump to">
          {#each railKeys as k (k)}
            {@const has = groups.some((g) => g.k === k)}
            <button type="button" tabindex="-1" class:on={has && String(onGroup) === String(k)} disabled={!has} aria-label={`Jump to ${S.head(k)}`}
              onmousedown={(e) => e.preventDefault()} onclick={() => jump(k)}>{S.chip(k)}</button>
          {/each}
        </nav>
        <div class="list" id={`${uid}-list`} role="listbox" aria-label={label} bind:this={listEl} onscroll={syncRail}>
          {#each groups as g (g.k)}
            <h4 data-g={g.k} role="presentation"><b>{S.head(g.k)}</b><small>{plural(g.rows.length, isPeople ? "driver" : "team")}</small></h4>
            {#each g.rows as { x, i } (x.id)}
              <div
                id={`${uid}-${i}`}
                role="option"
                tabindex="-1"
                aria-selected={x.id === value}
                class="row"
                class:active={i === active}
                onmousedown={(e) => e.preventDefault()}
                onclick={() => choose(x)}
                onkeydown={() => {}}
                onmousemove={() => (active = i)}
              >
                {#if x.nat || x.cc}<span class={`fi fi-${x.nat ?? x.cc}`}></span>{:else}<span class="fi"></span>{/if}
                <span class="nm">{x.name}</span>
                <span class="meta num">{#if sort === "titles"}<b>{x.wins}</b> {x.wins === 1 ? "win" : "wins"}{:else}{years(x)}{/if}</span>
              </div>
            {/each}
          {:else}
            <p class="empty">No names match “{query}”.</p>
          {/each}
        </div>
      </div>
    </div>
  {/if}
</div>

<style>
  .picker { position: relative; width: 100%; }
  input {
    font: inherit; font-size: 1rem; font-weight: 700; font-stretch: 112%; letter-spacing: -0.005em; color: var(--text);
    border: 0; border-radius: 0; padding: 0 24px 0 1px; height: 38px; width: 100%; box-sizing: border-box; cursor: pointer;
    background: var(--rule) left bottom / 100% 1.5px no-repeat transparent; caret-color: var(--accent);
    transition: background-size 160ms cubic-bezier(0.16, 1, 0.3, 1);
  }
  input:hover, input[aria-expanded="true"] { background-size: 100% 3px; }
  input[aria-expanded="true"] { cursor: text; }
  input::placeholder { color: var(--text-3); font-weight: 600; }
  input:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .chev {
    position: absolute; right: 5px; top: 50%; width: 6px; height: 6px; pointer-events: none;
    border-right: 1.6px solid var(--text-3); border-bottom: 1.6px solid var(--text-3);
    transform: translateY(-75%) rotate(45deg); transition: transform 200ms cubic-bezier(0.16, 1, 0.3, 1);
  }
  input[aria-expanded="true"] + .chev { transform: translateY(-25%) rotate(225deg); border-color: var(--text); }
  .pop {
    position: absolute; z-index: 20; top: calc(100% + 6px); left: 0;
    width: max(100%, min(400px, calc(100vw - 32px)));
    background: var(--surface); border: 1px solid var(--line-strong); border-radius: var(--radius);
    box-shadow: 0 8px 24px rgb(0 0 0 / 0.12);
    animation: drop 200ms cubic-bezier(0.16, 1, 0.3, 1);
  }
  @keyframes drop { from { opacity: 0; transform: translateY(-6px); } }

  .head {
    display: flex; align-items: end; justify-content: space-between; gap: 12px;
    padding: 10px 14px 0; border-bottom: 1px solid var(--line);
  }
  .tabs { position: relative; display: inline-flex; gap: 16px; }
  .tabs button {
    font: inherit; border: 0; background: none; padding: 0 0 7px;
    font-size: 0.82rem; font-weight: 600; color: var(--text-3); white-space: nowrap;
  }
  .tabs button:hover { color: var(--text); }
  .tabs button[aria-pressed="true"] { color: var(--text); font-weight: 700; }
  .tabs .bar {
    position: absolute; bottom: 0; left: 0; height: 2px; background: var(--accent);
    transition: transform 260ms cubic-bezier(0.16, 1, 0.3, 1), width 260ms cubic-bezier(0.16, 1, 0.3, 1);
  }
  .count { font-size: 0.78rem; color: var(--text-3); white-space: nowrap; padding-bottom: 7px; }

  .body { display: grid; grid-template-columns: 40px 1fr; }
  .rail {
    display: flex; flex-direction: column; padding: 6px 0; border-right: 1px solid var(--line);
    max-height: min(380px, 55vh); overflow-y: auto; scrollbar-width: none;
  }
  .rail button {
    flex: 1 1 0; min-height: 13px; max-height: 22px; border: 0; background: none; padding: 0;
    font: inherit; font-size: 0.7rem; font-weight: 800; font-stretch: 120%; line-height: 1;
    color: var(--text-3); font-variant-numeric: tabular-nums; white-space: nowrap;
  }
  .rail button:hover:not(:disabled) { color: var(--text); }
  .rail button:disabled { color: var(--line-strong); cursor: default; opacity: 1; }
  .rail button.on { color: var(--text); box-shadow: inset 0 -2px 0 var(--accent); }

  .list {
    position: relative; max-height: min(380px, 55vh); overflow-y: auto; overscroll-behavior: contain;
    padding: 0 14px 8px;
  }
  h4 {
    position: sticky; top: 0; z-index: 1; margin: 0; padding: 12px 0 4px; background: var(--surface);
    display: flex; align-items: baseline; justify-content: space-between; gap: 10px;
    border-bottom: 1.5px solid var(--text); color: var(--text);
  }
  h4 b { font-size: 1.3rem; font-weight: 800; font-stretch: 125%; letter-spacing: -0.01em; line-height: 1; }
  h4 small { font-size: 0.75rem; font-weight: 500; color: var(--text-3); }
  .row {
    display: flex; align-items: center; gap: 10px; padding: 7px 4px; cursor: pointer; font-size: 0.9rem;
    border-bottom: 1px solid var(--line);
  }
  .row:has(+ h4), .row:last-child { border-bottom: 0; }
  .row.active { background: var(--surface-2); }
  .row[aria-selected="true"] .nm { font-weight: 750; color: var(--accent); }
  .row .fi { width: 1.1em; flex: none; margin-right: 0; }
  .nm { flex: 1; min-width: 0; font-weight: 550; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meta { color: var(--text-3); font-size: 0.8rem; white-space: nowrap; }
  .meta b { color: var(--text); font-weight: 650; }
  .empty { color: var(--text-3); margin: 0; padding: 16px 4px; }
  @media (max-width: 640px) { .pop { width: 100%; } }
  @media (prefers-reduced-motion: reduce) { .pop { animation: none; } .tabs .bar { transition: none; } }
</style>
