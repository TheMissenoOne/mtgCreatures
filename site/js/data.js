// Data access: the local index/shards built into site/data/, plus a polite Scryfall client.
// No DOM access at import time, so the pure helpers can be imported from Node.

const DATA = new URL('../data/', import.meta.url);

async function getJson(url) {
  const res = await fetch(url);
  if (!res.ok) {
    const err = new Error(`Could not load ${String(url).split('/').pop()} (HTTP ${res.status}).`);
    err.status = res.status;
    throw err;
  }
  return res.json();
}

let indexPromise;
export function loadIndex() {
  return (indexPromise ??= getJson(new URL('index.json', DATA)).then((d) => {
    const rows = d.rows.map((r) => Object.fromEntries(d.cols.map((c, i) => [c, r[i]])));
    return { built: d.built, rows, byId: new Map(rows.map((r) => [r.id, r])) };
  }).catch((e) => { indexPromise = undefined; throw e; }));
}

const shards = new Map();
export async function loadRecord(id) {
  const key = String(id).slice(0, 2).toLowerCase();
  if (!/^[0-9a-f]{2}$/.test(key)) return null;
  if (!shards.has(key)) {
    shards.set(key, getJson(new URL(`shards/${key}.json`, DATA)).catch((e) => {
      if (e.status === 404) return {};
      shards.delete(key); // let a later call retry after a network failure
      throw e;
    }));
  }
  return (await shards.get(key))[id] ?? null;
}

export function loadRecords(ids) {
  return Promise.all(ids.map(loadRecord));
}

// ---- Scryfall -------------------------------------------------------------
// One serial queue, >= 500 ms between requests, 24 h cache, hard stop on 429.

const API = 'https://api.scryfall.com/';
const GAP_MS = 500;
const TTL_MS = 24 * 60 * 60 * 1000;
const mem = new Map(); // same-session memo; also the only cache when the Cache API is unavailable
let queue = Promise.resolve();
let lastAt = 0;
let blockedUntil = 0;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function openCache() {
  try { return await caches.open('scryfall-v1'); } catch { return null; } // no `caches` on insecure origins
}

async function scryfallNow(url) {
  if (mem.has(url)) return mem.get(url);
  const cache = await openCache();
  const hit = cache && await cache.match(url).catch(() => null);
  if (hit && Date.now() - Number(hit.headers.get('x-cached-at')) < TTL_MS) {
    const data = await hit.json();
    mem.set(url, data);
    return data;
  }
  if (Date.now() < blockedUntil) {
    throw new Error(`Scryfall asked us to slow down. Try again in ${Math.ceil((blockedUntil - Date.now()) / 1000)} seconds.`);
  }
  const wait = lastAt + GAP_MS - Date.now();
  if (wait > 0) await sleep(wait);
  let res;
  try {
    res = await fetch(url, { headers: { Accept: 'application/json' } });
  } catch {
    throw new Error('Could not reach Scryfall. Check your connection and try again.');
  } finally {
    lastAt = Date.now();
  }
  if (res.status === 429) {
    blockedUntil = Date.now() + 60_000;
    throw new Error('Scryfall asked us to slow down. Try again in 60 seconds.');
  }
  if (res.status === 404) return null; // not cached: callers decide what "missing" means
  if (!res.ok) throw new Error(`Scryfall returned an error (HTTP ${res.status}).`);
  const data = await res.json();
  mem.set(url, data);
  // ponytail: stale entries are only overwritten on refetch, never swept; add a sweep if the cache grows.
  cache?.put(url, new Response(JSON.stringify(data), {
    headers: { 'content-type': 'application/json', 'x-cached-at': String(Date.now()) },
  })).catch(() => {});
  return data;
}

function scryfall(url) {
  const run = queue.then(() => scryfallNow(url));
  queue = run.catch(() => {});
  return run;
}

const SKIP_SET_TYPES = new Set(['token', 'memorabilia', 'minigame']);
export async function listSets() {
  const res = await scryfall(API + 'sets');
  return (res?.data ?? [])
    .filter((s) => !s.digital && !SKIP_SET_TYPES.has(s.set_type))
    .sort((a, b) => String(b.released_at).localeCompare(String(a.released_at)));
}

export async function setCreatures(code) {
  const cards = [];
  let url = `${API}cards/search?q=e%3A${encodeURIComponent(code)}+t%3Acreature&unique=cards`;
  while (url) {
    const page = await scryfall(url);
    if (!page) break; // 404 = no creatures in this set
    cards.push(...page.data);
    url = page.has_more && String(page.next_page).startsWith(API) ? page.next_page : null;
  }
  return cards;
}

// ---- Pure helpers ---------------------------------------------------------

export function scryfallUrl(rec) {
  return `https://scryfall.com/card/${encodeURIComponent(rec.set)}/${encodeURIComponent(rec.cn)}`;
}

const FRACTIONS = { 0.125: '1/8', 0.25: '1/4', 0.5: '1/2' };
export function crLabel(cr) {
  return FRACTIONS[cr] ?? String(cr);
}

const XP = {
  0: 10, 0.125: 25, 0.25: 50, 0.5: 100, 1: 200, 2: 450, 3: 700, 4: 1100, 5: 1800, 6: 2300, 7: 2900, 8: 3900,
  9: 5000, 10: 5900, 11: 7200, 12: 8400, 13: 10000, 14: 11500, 15: 13000, 16: 15000, 17: 18000, 18: 20000,
  19: 22000, 20: 25000, 21: 33000, 22: 41000, 23: 50000, 24: 62000, 25: 75000, 26: 90000, 27: 105000,
  28: 120000, 29: 135000, 30: 155000,
};
for (let cr = 31; cr <= 60; cr++) XP[cr] = 155000 + 20000 * (cr - 30);  // no CR 30 ceiling (backend/config.py)
export function crXp(cr) {
  return XP[cr] ?? 0;
}
