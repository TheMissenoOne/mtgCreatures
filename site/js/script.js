// Browse page: filterable creature list + detail view. Plain DOM, state lives in the URL.
import { loadIndex, loadRecord, listSets, setCreatures, crLabel } from './data.js';
import { el, icon, renderStatBlock, artFigure, creatureLinks, colorPips, manaCost, provenance } from './ui.js';

const $ = (id) => document.getElementById(id);
const PAGE = 200;
const SITE_TITLE = document.title;
const DEFAULTS = { q: '', c: '', cm: 'any', crmin: '', crmax: '', r: '', t: '', plane: '', set: '', sort: 'name' };
const RARITY_ORDER = { common: 0, uncommon: 1, rare: 2, mythic: 3 };

const browse = $('browse');
const list = $('list');
const count = $('count');
const detailBody = $('detailBody');
const welcome = detailBody.firstElementChild;
const sentinel = el('li', null, 'sentinel');
sentinel.setAttribute('aria-hidden', 'true');

let index;
let F = { ...DEFAULTS };
let items = [];        // index rows matching the filters
let missing = [];      // Scryfall cards of the chosen set that have no conversion
let shown = 0;
let setInfo = null;    // { code, ids: Set, missing: [] } once the chosen set has loaded
let setLabels = new Map(); // datalist label -> set code
let setsPromise;
let current = null;    // id of the open creature
let listScrollY = 0;
let showArt = true;

// ---- URL <-> filter state -------------------------------------------------

const urlCard = () => new URLSearchParams(location.search).get('card');

function urlFor(card) {
  const p = new URLSearchParams();
  for (const k in DEFAULTS) if (F[k] !== DEFAULTS[k]) p.set(k, F[k]);
  if (card) p.set('card', card);
  const qs = p.toString();
  return qs ? '?' + qs : location.pathname;
}

function readUrl() {
  const p = new URLSearchParams(location.search);
  for (const k in DEFAULTS) F[k] = p.get(k) ?? DEFAULTS[k];
  F.c = [...new Set(F.c.toUpperCase())].filter((c) => 'WUBRGC'.includes(c)).join('');
  F.set = F.set.toLowerCase();
}

function syncControls() {
  for (const k in DEFAULTS) {
    const input = $('f-' + k);
    if (input && k !== 'set') input.value = F[k];
  }
  for (const b of $('colorBtns').children) b.setAttribute('aria-pressed', String(F.c.includes(b.dataset.color)));
  $('f-set').value = setLabelFor(F.set);
}

// ---- Filtering --------------------------------------------------------------

function colorMatch(rowColors, selected, mode) {
  if (!selected) return true;
  const wantColorless = selected.includes('C');
  const cols = [...selected].filter((c) => c !== 'C');
  const hasAll = cols.every((c) => rowColors.includes(c));
  if (mode === 'any') return (wantColorless && rowColors === '') || cols.some((c) => rowColors.includes(c));
  if (wantColorless) return rowColors === '' && !cols.length; // colourless plus a colour can never match
  return mode === 'all' ? hasAll : hasAll && rowColors.length === cols.length;
}

const typeWords = (type) => type.toLowerCase().split(/[^a-z'-]+/).filter(Boolean);

function applyFilters() {
  const terms = F.q.toLowerCase().split(/\s+/).filter(Boolean);
  const min = F.crmin === '' ? -Infinity : Number(F.crmin);
  const max = F.crmax === '' ? Infinity : Number(F.crmax);
  const type = F.t.trim().toLowerCase();
  const setReady = F.set && setInfo?.code === F.set;

  // ponytail: linear scan that rebuilds the haystack per row per change; fine for ~17k rows,
  // precompute a lowercase search column if the index grows 10x.
  items = F.set && !setReady ? [] : index.rows.filter((r) => {
    if (setReady && !setInfo.ids.has(r.id)) return false;
    if (r.cr < min || r.cr > max) return false;
    if (F.plane && r.plane !== F.plane) return false;
    if (F.r && r.rarity !== F.r) return false;
    if (!colorMatch(r.colors, F.c, F.cm)) return false;
    if (type && !typeWords(r.type).includes(type)) return false;
    if (terms.length) {
      const hay = `${r.name} ${r.type} ${r.kw.join(' ')}`.toLowerCase();
      if (!terms.every((t) => hay.includes(t))) return false;
    }
    return true;
  });
  missing = setReady ? setInfo.missing : [];

  // The index is sorted by name and Array.sort is stable, so name is the tie-break.
  if (F.sort === 'name' && terms.length) { // typeahead feel: names starting with the search come first
    const rank = (r) => (r.name.toLowerCase().startsWith(terms[0]) ? 0 : r.name.toLowerCase().includes(terms[0]) ? 1 : 2);
    items.sort((a, b) => rank(a) - rank(b));
  }
  if (F.sort === 'cr') items.sort((a, b) => a.cr - b.cr);
  else if (F.sort === 'cr-desc') items.sort((a, b) => b.cr - a.cr);
  else if (F.sort === 'rarity') items.sort((a, b) => (RARITY_ORDER[a.rarity] ?? 4) - (RARITY_ORDER[b.rarity] ?? 4));

  history.replaceState(history.state, '', urlFor(urlCard()));
  renderList();
}

// ---- List -------------------------------------------------------------------

function rowEl(r) {
  const li = document.createElement('li');
  const a = el('a', null, 'row');
  a.href = urlFor(r.id);
  a.dataset.id = r.id;
  if (r.id === current) a.setAttribute('aria-current', 'true');
  const main = el('span', null, 'row-main');
  main.append(el('span', r.name, 'row-name'), el('span', 'CR ' + crLabel(r.cr), 'tag'));
  const sub = el('span', null, 'row-sub');
  sub.append(colorPips(r.colors), el('span', r.type.replace(/^Creature — /, ''), 'row-type'), el('span', r.plane || String(r.set).toUpperCase(), 'row-rarity'));
  a.append(main, sub);
  li.append(a);
  return li;
}

function missingRowEl(card) {
  const li = el('li', null, 'row row-missing');
  li.setAttribute('aria-disabled', 'true');
  const main = el('span', null, 'row-main');
  main.append(el('span', card.name, 'row-name'));
  const sub = el('span', null, 'row-sub');
  sub.append(el('span', 'Not converted yet', 'row-type'));
  if (String(card.scryfall_uri).startsWith('https://scryfall.com/')) {
    const a = el('a', 'View on Scryfall');
    a.href = card.scryfall_uri;
    a.target = '_blank';
    a.rel = 'noopener';
    sub.append(a);
  }
  li.append(main, sub);
  return li;
}

function appendRows() {
  const frag = document.createDocumentFragment();
  for (const r of items.slice(shown, shown + PAGE)) frag.append(rowEl(r));
  shown = Math.min(items.length, shown + PAGE);
  const done = shown >= items.length;
  if (done) for (const c of missing) frag.append(missingRowEl(c));
  observer.unobserve(sentinel);
  sentinel.remove();
  list.append(frag);
  if (!done) {
    list.append(sentinel);
    observer.observe(sentinel); // re-observing always reports the current state once
  }
}

const observer = new IntersectionObserver((entries) => {
  if (entries.some((e) => e.isIntersecting)) appendRows();
}, { rootMargin: '400px' });

function renderList() {
  shown = 0;
  list.replaceChildren();
  $('listWrap').scrollTop = 0; // new results start at the top
  appendRows();
  const loadingSet = F.set && setInfo?.code !== F.set;
  if (!items.length && !missing.length && !loadingSet) {
    const li = el('li', 'No creatures match these filters.', 'list-note empty-note');
    const b = el('button', 'Clear filters', 'btn');
    b.type = 'button';
    b.addEventListener('click', () => $('clearFilters').click());
    li.append(document.createElement('br'), b);
    list.append(li);
  }
  const active = ['q', 'c', 'crmin', 'crmax', 'r', 't', 'plane', 'set'].filter((k) => F[k] !== DEFAULTS[k]).length;
  $('filterN').textContent = active ? `(${active} active)` : '';
  const n = items.length;
  count.classList.remove('error');
  count.textContent = loadingSet ? 'Loading set…'
    : `${n} of ${index.rows.length} creature${index.rows.length === 1 ? '' : 's'}`
      + (missing.length ? `, plus ${missing.length} not converted yet` : '');
}

// ---- Set picker -------------------------------------------------------------

function setStatus(text, isError = false) {
  const s = $('setStatus');
  s.textContent = text;
  s.classList.toggle('error', isError);
}

function setLabelFor(code) {
  for (const [label, c] of setLabels) if (c === code) return label;
  return code.toUpperCase();
}

function ensureSets() {
  if (setsPromise) return;
  const prev = $('setStatus').textContent;
  setStatus('Loading sets…');
  setsPromise = listSets().then((sets) => {
    setLabels = new Map(sets.map((s) => [`${s.name} (${String(s.code).toUpperCase()})`, s.code]));
    const frag = document.createDocumentFragment();
    for (const label of setLabels.keys()) frag.append(Object.assign(document.createElement('option'), { value: label }));
    $('setList').replaceChildren(frag);
    if ($('setStatus').textContent === 'Loading sets…') setStatus(prev);
    if (F.set && document.activeElement !== $('f-set')) $('f-set').value = setLabelFor(F.set);
  }).catch((e) => {
    setsPromise = undefined; // the next focus tries again (through the rate-limited queue)
    setStatus(e.message, true);
  });
}

function chooseSet(value) {
  const v = value.trim();
  const code = setLabels.get(v) ?? (/^[a-z0-9]{2,6}$/i.test(v) ? v.toLowerCase() : null);
  if (v && !code) { setStatus('Pick a set from the suggestions, or type its code.', true); return; }
  if ((code ?? '') === F.set) return;
  F.set = code ?? '';
  loadSet();
  applyFilters();
}

async function loadSet() {
  const code = F.set;
  setInfo = null;
  if (!code) { setStatus(''); return; }
  setStatus(`Loading creatures in ${code.toUpperCase()}…`);
  let cards = [];
  let error = null;
  try { cards = await setCreatures(code); } catch (e) { error = e; }
  if (F.set !== code) return; // the user moved on
  const ids = new Set();
  const seen = new Set();
  const notConverted = [];
  for (const c of cards) {
    const oid = c.oracle_id ?? c.card_faces?.[0]?.oracle_id;
    if (index.byId.has(oid)) ids.add(oid);
    else if (!seen.has(oid ?? c.id)) { seen.add(oid ?? c.id); notConverted.push(c); }
  }
  setInfo = { code, ids, missing: notConverted };
  if (error) setStatus(error.message, true);
  else setStatus(cards.length ? `${cards.length} creature${cards.length === 1 ? '' : 's'} in this set.` : 'No creatures found in this set.');
  applyFilters();
}

// ---- Detail -----------------------------------------------------------------

function setListHeading(tag) {
  const old = $('listTitle');
  if (old.localName === tag) return;
  const h = el(tag, old.textContent, old.className);
  h.id = old.id;
  h.tabIndex = -1;
  old.replaceWith(h);
}

function backButton() {
  const b = el('button', null, 'btn back-btn');
  b.type = 'button';
  b.innerHTML = icon('arrow-left');
  b.append('Back to list');
  b.addEventListener('click', () => {
    if (history.state?.inApp) { history.back(); return; }
    history.pushState(null, '', urlFor(null));
    route();
  });
  return b;
}

function copyLinkButton(id) {
  const b = el('button', null, 'btn');
  b.type = 'button';
  const label = el('span', 'Copy link');
  b.innerHTML = icon('link');
  b.append(label);
  const live = el('span', null, 'sr-only');
  live.setAttribute('aria-live', 'polite');
  b.addEventListener('click', async () => {
    const url = new URL('?card=' + encodeURIComponent(id), location.href).href;
    const result = await navigator.clipboard.writeText(url).then(() => 'Link copied', () => 'Copy failed');
    label.textContent = live.textContent = result;
    setTimeout(() => { label.textContent = 'Copy link'; live.textContent = ''; }, 2000);
  });
  const wrap = el('span');
  wrap.append(b, live);
  return wrap;
}

function linkBtn(href, label, iconName) {
  const a = el('a', null, 'btn');
  a.href = href;
  a.innerHTML = icon(iconName);
  a.append(label);
  return a;
}
const encounterLink = (rec) => linkBtn('encounters.html?c=' + encodeURIComponent(rec.id), 'Add to encounter', 'plus');
function similarLink(rec) {
  const p = new URLSearchParams();
  const sub = (String(rec.type_line).split(' // ')[0].split(' — ')[1] ?? '').split(' ')[0];
  if (sub) p.set('t', sub);
  const cr = index.byId.get(rec.id)?.cr;
  if (cr != null) { p.set('crmin', cr); p.set('crmax', cr); }
  if (rec.plane) p.set('plane', rec.plane);
  p.set('sort', 'cr');
  return linkBtn('?' + p, 'Find similar', 'search');
}
function printButton() {
  const b = el('button', null, 'btn');
  b.type = 'button';
  b.innerHTML = icon('external-link');
  b.append('Print');
  b.addEventListener('click', () => window.print());
  return b;
}

function messageView(title, text) {
  const box = el('div', null, 'card');
  const h = el('h1', title, 'plain');
  h.tabIndex = -1;
  box.append(h, el('p', text));
  return [backButton(), box];
}

function detailView(rec) {
  const bar = el('div', null, 'card card-bar');
  bar.append(el('span', rec.rarity, `rarity-badge ${RARITY_ORDER[rec.rarity] != null ? rec.rarity : ''}`));
  if (rec.mana_cost) bar.append(manaCost(rec.mana_cost));
  if (rec.cmc != null) bar.append(el('span', `Mana value ${rec.cmc}`, 'tag'));
  if (rec.power != null && rec.toughness != null) bar.append(el('span', `P/T ${rec.power}/${rec.toughness}`, 'tag'));
  if (rec.type_line) bar.append(el('span', rec.type_line, 'type-line'));
  const cov = rec.coverage;
  if (cov && cov.lines) {
    const full = cov.translated >= cov.lines;
    bar.append(el('span', full ? 'All card abilities translated' : `${cov.translated} of ${cov.lines} card abilities translated`,
      `tag coverage ${full ? 'coverage-full' : 'coverage-partial'}`));
  }

  const actions = el('div', null, 'detail-actions');
  actions.append(encounterLink(rec), similarLink(rec), ...creatureLinks(rec).children, copyLinkButton(rec.id), printButton());

  const parts = [backButton(), el('p', `Unofficial conversion of the Magic card ${rec.name}`, 'unofficial')];
  if (showArt) parts.push(artFigure(rec));
  parts.push(bar, renderStatBlock(rec, { level: 1 }), actions);
  const how = provenance(rec);
  if (how) parts.push(how);
  return parts;
}

async function showCard(id, name) {
  const wasList = browse.dataset.view === 'list';
  if (id && wasList) listScrollY = window.scrollY;
  current = id;
  browse.dataset.view = id ? 'detail' : 'list';
  setListHeading(id ? 'h2' : 'h1'); // exactly one <h1>: the list title, or the open creature
  for (const a of list.querySelectorAll('a[aria-current]')) a.removeAttribute('aria-current');
  $('detailAd').hidden = true;

  if (!id) {
    document.title = SITE_TITLE;
    detailBody.replaceChildren(welcome);
    if (!wasList) {
      window.scrollTo(0, listScrollY);
      $('listTitle').focus({ preventScroll: true });
    }
    return;
  }
  list.querySelector(`a[data-id="${CSS.escape(id)}"]`)?.setAttribute('aria-current', 'true');

  const row = index.byId.get(id);
  let view;
  if (!row) {
    document.title = 'Creature not found | MTG Creatures';
    view = messageView('Creature not found', `There is no converted creature for "${name ?? id}". It may have been renamed or not converted yet.`);
  } else {
    document.title = `${row.name} | MTG Creatures`;
    detailBody.replaceChildren(...messageView(row.name, 'Loading stat block…'));
    try {
      const rec = await loadRecord(id);
      if (current !== id) return; // another creature was opened meanwhile
      view = rec ? detailView(rec) : messageView(row.name, 'The stat block for this creature is missing from the site data.');
      $('detailAd').hidden = !rec; // the ad slot only ever sits below a real stat block
      if (rec) import('./chrome.js').then((m) => m.fillAdSlots($('detailAd'))).catch(() => {});
    } catch (e) {
      if (current !== id) return;
      view = messageView(row.name, `The stat block could not be loaded. ${e.message}`);
    }
  }
  detailBody.replaceChildren(...view);
  window.scrollTo(0, 0);
  const h1 = detailBody.querySelector('h1'); // light-DOM heading, also when slotted into the stat block
  if (h1) {
    h1.tabIndex = -1;
    h1.focus({ preventScroll: true });
  }
}

// Render whatever the URL says. Never pushes history, so Back/Forward cannot get trapped.
function route() {
  const param = urlCard();
  let id = param;
  if (param && !index.byId.has(param)) {
    // Legacy links used ?card=<Card Name>.
    const wanted = param.toLowerCase();
    const hit = index.rows.find((r) => r.name.toLowerCase() === wanted);
    if (hit) {
      id = hit.id;
      history.replaceState(history.state, '', urlFor(id));
    }
  }
  if (id !== current || !id) showCard(id || null, param);
}

// ---- Wiring -----------------------------------------------------------------

function fillOptions() {
  const crs = [...new Set(index.rows.map((r) => r.cr))].sort((a, b) => a - b);
  for (const id of ['f-crmin', 'f-crmax']) {
    for (const cr of crs) $(id).append(Object.assign(document.createElement('option'), { value: String(cr), textContent: crLabel(cr) }));
  }
  const planes = [...new Set(index.rows.map((r) => r.plane).filter(Boolean))].sort();
  $('f-plane').append(...planes.map((n) => Object.assign(document.createElement('option'), { value: n, textContent: n })));
  // ponytail: subtypes are split on spaces, so two-word subtypes ("Time Lord") appear as two entries.
  const types = new Set();
  for (const r of index.rows) {
    for (const face of r.type.split(' // ')) {
      for (const w of (face.split(' — ')[1] ?? '').split(' ')) if (w) types.add(w);
    }
  }
  $('typeList').append(...[...types].sort().map((t) => Object.assign(document.createElement('option'), { value: t })));
}

function wire() {
  const form = $('filters');
  let debounce;
  form.addEventListener('submit', (e) => e.preventDefault());
  form.addEventListener('input', (e) => {
    const k = e.target.name;
    if (!(k in DEFAULTS) || k === 'set') return;
    F[k] = e.target.value;
    clearTimeout(debounce);
    debounce = setTimeout(applyFilters, e.target.type === 'search' || e.target.type === 'text' ? 200 : 0);
  });
  $('f-q').addEventListener('keydown', (e) => { // Enter opens the top hit, Down moves into the list
    const first = list.querySelector('a.row');
    if (e.key === 'Enter' && first) first.click();
    else if (e.key === 'ArrowDown' && first) { e.preventDefault(); first.focus(); }
  });
  list.addEventListener('keydown', (e) => {
    const a = document.activeElement;
    if (!a?.classList.contains('row') || !['ArrowDown', 'ArrowUp'].includes(e.key)) return;
    const li = e.key === 'ArrowDown' ? a.parentElement.nextElementSibling : a.parentElement.previousElementSibling;
    const next = li?.querySelector('a.row');
    if (next) { e.preventDefault(); next.focus(); } else if (e.key === 'ArrowUp') { e.preventDefault(); $('f-q').focus(); }
  });
  $('f-set').addEventListener('focus', ensureSets);
  $('f-set').addEventListener('change', (e) => chooseSet(e.target.value));
  $('f-set').addEventListener('input', (e) => { if (setLabels.has(e.target.value)) chooseSet(e.target.value); });
  $('colorBtns').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-color]');
    if (!b) return;
    const c = b.dataset.color;
    F.c = F.c.includes(c) ? F.c.replace(c, '') : F.c + c;
    b.setAttribute('aria-pressed', String(F.c.includes(c)));
    applyFilters();
  });
  $('clearFilters').addEventListener('click', () => {
    F = { ...DEFAULTS };
    setInfo = null;
    setStatus('');
    syncControls();
    applyFilters();
  });
  list.addEventListener('click', (e) => {
    const a = e.target.closest('a.row');
    if (!a || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return; // let new-tab clicks through
    e.preventDefault();
    history.pushState({ inApp: true }, '', urlFor(a.dataset.id));
    route();
  });
  window.addEventListener('popstate', () => {
    const before = JSON.stringify(F);
    const setBefore = F.set;
    readUrl();
    if (JSON.stringify(F) !== before) { // same filters: keep the rendered list and its scroll position
      syncControls();
      if (F.set !== setBefore) loadSet();
      applyFilters();
    }
    route();
  });
}

async function init() {
  $('filterIcon').innerHTML = icon('filter');
  if (matchMedia('(max-width: 767px)').matches) $('moreFilters').open = false;
  const config = import('./site-config.js').catch(() => null);
  try {
    index = await loadIndex();
    showArt = (await config)?.default?.showArt !== false;
  } catch (e) {
    count.classList.add('error');
    count.textContent = `The creature list could not be loaded. ${e.message}`;
    return;
  }
  fillOptions();
  readUrl();
  syncControls();
  wire();
  if (F.set) loadSet();
  applyFilters();
  route();
}

init();
