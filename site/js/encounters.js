import { loadIndex, loadRecord, listSets, setCreatures, crXp, crLabel } from './data.js';

let CREATURES_DATABASE = null;
let _encounterCreaturesData = [];
let _usedCreatureNames = new Set();

// colors: WUBRG letters allowed (empty = no restriction). types: subtypes that fit (soft weight only).
const ENVIRONMENTS = {
    forest: {
        name: "Deep Forest",
        subtitle: "Ancient trees, tangled undergrowth, and things that watch from the canopy",
        colors: ["G"],
        types: ["beast", "elf", "treefolk", "spider", "wolf", "druid", "dryad"],
        threat: "Ambush, getting lost, and territorial predators.",
        hooks: [
            "A trail marker has been moved and the path now leads somewhere it should not.",
            "Something is felling trees at night and leaving the trunks stripped bare.",
            "A hunter's camp is empty, the fire still warm and the gear untouched.",
        ]
    },
    swamp: {
        name: "Fetid Swamp",
        subtitle: "Black water, rot, and fog that hides what lives beneath it",
        colors: ["B", "G"],
        types: ["zombie", "horror", "snake", "lizard", "hydra", "fungus", "insect"],
        threat: "Disease, drowning, and attackers rising from the mire.",
        hooks: [
            "A village on stilts has stopped answering signal fires.",
            "Lanterns bob out in the fog, leading travelers off the safe path.",
            "A healer pays well for a rare moss that only grows where the water is deadliest.",
        ]
    },
    mountains: {
        name: "Mountain Crags",
        subtitle: "Jagged cliffs, rockslides, and smoking vents",
        colors: ["R"],
        types: ["giant", "dragon", "goblin", "elemental", "ogre", "wurm", "drake"],
        threat: "Falls, avalanches, and raiders who hold the high ground.",
        hooks: [
            "The only pass is blocked and the toll collectors are not who they claim to be.",
            "A rockslide has uncovered a sealed door in the cliff face.",
            "Miners fled their shaft after hearing something hammering back from deep inside.",
        ]
    },
    plains: {
        name: "Open Plains",
        subtitle: "Wide grasslands, lonely roads, and sky in every direction",
        colors: ["W", "G"],
        types: ["human", "soldier", "knight", "angel", "cat", "horse", "unicorn", "centaur"],
        threat: "Nowhere to hide, and enemies seen from far away.",
        hooks: [
            "A caravan has circled its wagons and will not say what it is protecting.",
            "A border banner has been burned and each side blames the other.",
            "The herds are fleeing in one direction and something is following them.",
        ]
    },
    coast: {
        name: "Coast and Open Sea",
        subtitle: "Harbors, reefs, and waters no chart can be trusted on",
        colors: ["U"],
        types: ["merfolk", "fish", "octopus", "kraken", "serpent", "leviathan", "crab", "pirate"],
        threat: "Storms, boarding parties, and what lurks below the waves.",
        hooks: [
            "A ship drifts into port with a full cargo and no crew.",
            "The tide has pulled back far enough to reveal a drowned stairway.",
            "A smuggler offers passage to an island that appears on no map.",
        ]
    },
    caverns: {
        name: "Underground Caverns",
        subtitle: "Lightless tunnels, echoing halls, and glittering veins of ore",
        colors: ["B", "R"],
        types: ["goblin", "dwarf", "troll", "worm", "bat", "spider", "ooze", "rat"],
        threat: "Darkness, cave-ins, and creatures that never see daylight.",
        hooks: [
            "The tunnel behind the party collapses and a faint light shows ahead.",
            "An abandoned mining crew left a trail of markings that grows more frantic with depth.",
            "Something has been tunneling beneath the town and the cellars are starting to sink.",
        ]
    },
    ruins: {
        name: "Forgotten Ruins",
        subtitle: "Broken halls, buried vaults, and guardians that never stopped working",
        colors: [],
        types: ["golem", "construct", "spirit", "skeleton", "gargoyle", "sphinx", "wall", "guardian"],
        threat: "Traps, collapsing stone, and sentinels that still follow their orders.",
        hooks: [
            "A scholar needs an inscription copied before the next rainfall washes it away.",
            "The vault door is already open and the dust inside is disturbed.",
            "A rival expedition went in a week ago and has not come out.",
        ]
    },
    city: {
        name: "City Streets",
        subtitle: "Crowded alleys, rooftop routes, and business no one admits to",
        colors: [],
        types: ["human", "rogue", "wizard", "soldier", "assassin", "citizen", "advisor", "devil"],
        threat: "Witnesses, pursuit, and trouble that spreads into the crowd.",
        hooks: [
            "A courier presses a sealed package into the party's hands and runs.",
            "The night watch has been replaced and no one will say by whom.",
            "A public festival is the perfect cover for something that is about to go wrong.",
        ]
    },
    peaks: {
        name: "Sky and Peaks",
        subtitle: "Windswept summits, floating stone, and thin air",
        colors: ["W", "U"],
        types: ["bird", "dragon", "angel", "griffin", "sphinx", "elemental", "wurm", "pegasus"],
        threat: "Falls, flying attackers, and weather that turns without warning.",
        hooks: [
            "A rope bridge is the only way across and something has been cutting at it.",
            "A sky-borne ruin drifts closer each night.",
            "A storm is gathering around one peak, and it is not moving with the wind.",
        ]
    },
    desert: {
        name: "Scorched Desert",
        subtitle: "Shifting dunes, dry wells, and half-buried monuments",
        colors: ["R", "W"],
        types: ["scorpion", "lizard", "snake", "nomad", "sphinx", "mummy", "camel", "elemental"],
        threat: "Thirst, heat, and sudden storms that bury everything.",
        hooks: [
            "The oasis on every map has dried to cracked clay, and fresh tracks lead from it.",
            "A sandstorm uncovers the top of a monument no one has seen before.",
            "Nomads offer water in exchange for clearing something from their sacred well.",
        ]
    },
    graveyard: {
        name: "Graveyard and Crypts",
        subtitle: "Overgrown tombs, restless dead, and mist between the headstones",
        colors: ["B", "W"],
        types: ["zombie", "skeleton", "spirit", "vampire", "wraith", "horror", "ghoul", "specter"],
        threat: "Undead, curses, and a place that resists the living.",
        hooks: [
            "Every grave in one row has been dug up from the inside.",
            "The caretaker begs the party to stay out of the old crypt after dark.",
            "A ghost keeps repeating the same warning and cannot finish it.",
        ]
    },
    anywhere: {
        name: "Anywhere",
        subtitle: "No setting in particular, drawn from every color",
        colors: [],
        types: [],
        threat: "Anything.",
        hooks: [
            "A stranger offers a fortune for a simple escort, then refuses to say where.",
            "Something is blocking the road and it is not interested in negotiating.",
            "The party finds a camp that was abandoned in a hurry, with tracks leading away.",
        ]
    },
};

// Per-character XP thresholds by level (DMG p.82).
const XP_BY_LEVEL = [
  [25, 50, 75, 100], [50, 100, 150, 200], [75, 150, 225, 400], [125, 250, 375, 500],
  [250, 500, 750, 1100], [300, 600, 900, 1400], [350, 750, 1100, 1700], [450, 900, 1400, 2100],
  [550, 1100, 1600, 2400], [600, 1200, 1900, 2800], [800, 1600, 2400, 3600], [1000, 2000, 3000, 4500],
  [1100, 2200, 3400, 5100], [1250, 2500, 3800, 5700], [1400, 2800, 4300, 6400], [1600, 3200, 4800, 7200],
  [2000, 3900, 5900, 8800], [2100, 4200, 6300, 9500], [2400, 4900, 7300, 10900], [2800, 5700, 8500, 12700],
];
export const DIFFICULTIES = ['easy', 'medium', 'hard', 'deadly'];
const STEPS = [0.5, 1, 1.5, 2, 2.5, 3, 4, 5];

export function partyThresholds(size, level) {
  const row = XP_BY_LEVEL[Math.min(Math.max(level, 1), 20) - 1];
  return Object.fromEntries(DIFFICULTIES.map((d, i) => [d, row[i] * size]));
}

export function encounterMultiplier(count, partySize) {
  let i = count <= 1 ? 1 : count === 2 ? 2 : count <= 6 ? 3 : count <= 10 ? 4 : count <= 14 ? 5 : 6;
  if (partySize < 3) i++;
  else if (partySize >= 6) i--;
  return STEPS[Math.min(Math.max(i, 0), STEPS.length - 1)];
}

export function adjustedXp(xps, partySize) {
  if (!xps.length) return 0;
  return xps.reduce((a, b) => a + b, 0) * encounterMultiplier(xps.length, partySize);
}

export function rateDifficulty(adj, th) {
  let r = 'trivial';
  for (const d of DIFFICULTIES) if (adj >= th[d]) r = d;
  return r;
}

// ---- Selection ------------------------------------------------------------

const subtypes = (type) => {
  const i = String(type).indexOf(' — ');
  return i < 0 ? [] : type.slice(i + 3).split(' ').filter(Boolean);
};
const tagsOf = (r) => new Set([...(r.kw || []), ...subtypes(r.type)].map((t) => t.toLowerCase()));

function synergy(a, b) {
  const ta = tagsOf(a), tb = tagsOf(b);
  let s = 0;
  for (const t of ta) if (tb.has(t)) s += 3;
  if (a.colors && a.colors === b.colors) s += 2;
  return s;
}

function pickWeighted(items, weight) {
  const total = items.reduce((s, x) => s + weight(x), 0);
  let r = Math.random() * total;
  for (const x of items) { r -= weight(x); if (r <= 0) return x; }
  return items[items.length - 1];
}

const MAX_CREATURES = 12;

// Returns rows (duplicates allowed) or [] when nothing fits. Aims for adjusted XP in [threshold, next threshold).
export function selectEncounter(pool, partySize, th, difficulty, types = []) {
  const fit = (r) => (types.length && subtypes(r.type).some((t) => types.includes(t.toLowerCase())) ? 3 : 1); // soft weight
  const need = th[difficulty];
  const di = DIFFICULTIES.indexOf(difficulty);
  const limit = di < 3 ? th[DIFFICULTIES[di + 1]] - 1 : Math.floor(th.deadly * 1.5);
  const fits = (xps) => adjustedXp(xps, partySize) <= limit;
  const seeds = pool.filter((r) => fits([crXp(r.cr)]));
  if (!seeds.length) return [];
  const seed = pickWeighted(seeds, (r) => fit(r) * (0.2 + crXp(r.cr) / need));
  const picked = [seed];
  const xps = [crXp(seed.cr)];
  while (picked.length < MAX_CREATURES && adjustedXp(xps, partySize) < need) {
    const cands = pool.filter((r) => fits([...xps, crXp(r.cr)]));
    if (!cands.length) break;
    const next = pickWeighted(cands, (r) => fit(r) * (1 + synergy(seed, r)) * (0.2 + crXp(r.cr) / need));
    picked.push(next);
    xps.push(crXp(next.cr));
  }
  return picked;
}

const idsKey = (ids) => [...ids].sort().join(',');

// ---- DOM ------------------------------------------------------------------

async function start() {
  const [ui, chrome, cfg] = await Promise.all([import('./ui.js'), import('./chrome.js'), import('./site-config.js')]);
  const { renderStatBlock, credit, creatureLinks, colorPips, icon, el } = ui;
  const showArt = cfg.default.showArt;
  chrome.mountChrome({ active: 'encounters' });

  const $ = (id) => document.getElementById(id);
  const form = $('encForm'), msg = $('formMsg'), out = $('results'), envSel = $('enc-env');
  const records = new Map();
  let index = null, sets = null, setsPromise = null, prevKey = '', cards = [];

  const say = (text, isError) => { msg.textContent = text; msg.classList.toggle('error', !!isError); };
  const cap = (s) => s[0].toUpperCase() + s.slice(1);
  const envColors = (env) => (env.colors.length ? new Set(env.colors) : null);

  // Environment select, built from ENVIRONMENTS.
  const groups = { 'Colour-themed': [], 'Any colour': [] };
  for (const [k, e] of Object.entries(ENVIRONMENTS)) {
    const o = el('option', e.name); o.value = k;
    groups[e.colors.length ? 'Colour-themed' : 'Any colour'].push(o);
  }
  const rnd = el('option', 'Random'); rnd.value = 'random';
  envSel.append(rnd);
  for (const [label, opts] of Object.entries(groups)) {
    const g = document.createElement('optgroup'); g.label = label; g.append(...opts); envSel.append(g);
  }
  const envBox = $('envDesc');
  const showEnvDesc = () => {
    const e = ENVIRONMENTS[envSel.value];
    envBox.replaceChildren();
    if (!e) { envBox.append(el('p', 'A random theme is picked when you generate.', 'status')); return; }
    const cols = envColors(e);
    envBox.append(el('strong', e.name), ' ', colorPips(cols ? [...cols].join('') : 'WUBRG'), el('p', e.subtitle), el('p', 'Threat: ' + e.threat, 'status'));
  };
  envSel.addEventListener('change', showEnvDesc);
  showEnvDesc();

  // Set filter, loaded lazily.
  const setInput = $('enc-set'), setStatus = $('setStatus');
  function loadSets() {
    return (setsPromise ??= listSets().then((list) => {
      sets = list;
      const dl = $('setList');
      for (const s of list) { const o = document.createElement('option'); o.value = s.code; o.label = s.name; dl.append(o); }
      setStatus.textContent = '';
    }).catch((e) => { setsPromise = null; setStatus.textContent = 'Could not load the set list: ' + e.message; setStatus.classList.add('error'); }));
  }
  setInput.addEventListener('focus', () => { if (!sets) { setStatus.classList.remove('error'); setStatus.textContent = 'Loading sets...'; loadSets(); } }, { once: false });

  async function resolveSet(text) {
    const t = text.trim().toLowerCase();
    if (!t) return '';
    if (!sets) await loadSets();
    const hit = (sets || []).find((s) => s.code === t || s.name.toLowerCase() === t);
    return hit ? hit.code : null;
  }

  function readForm() {
    const size = Number($('enc-size').value), level = Number($('enc-level').value);
    if (!Number.isInteger(size) || size < 1 || size > 8) return { error: 'Party size must be a whole number from 1 to 8.' };
    if (!Number.isInteger(level) || level < 1 || level > 20) return { error: 'Party level must be a whole number from 1 to 20.' };
    return { size, level, diff: $('enc-diff').value, env: envSel.value };
  }

  async function generate() {
    const f = readForm();
    if (f.error) { say(f.error, true); return; }
    const setCode = await resolveSet(setInput.value);
    if (setCode === null) { say('Unknown set. Pick one from the list, or clear the field.', true); return; }
    const btn = $('enc-go');
    btn.disabled = true;
    say(setCode ? 'Fetching set creatures...' : 'Building encounter...');
    try {
      index ??= await loadIndex();
      const envKey = f.env === 'random' ? Object.keys(ENVIRONMENTS)[Math.floor(Math.random() * Object.keys(ENVIRONMENTS).length)] : f.env;
      const cols = envColors(ENVIRONMENTS[envKey]);
      let rows = index.rows.filter((r) => !cols || ([...r.colors].length > 0 && [...r.colors].every((c) => cols.has(c))));
      const plane = $('enc-plane').value;
      if (plane) rows = rows.filter((r) => r.plane === plane);
      if (setCode) {
        const ids = new Set((await setCreatures(setCode)).map((c) => c.oracle_id ?? c.card_faces?.[0]?.oracle_id));
        rows = rows.filter((r) => ids.has(r.id));
      }
      const th = partyThresholds(f.size, f.level);
      let picked = [];
      for (let i = 0; i < 8; i++) {
        picked = selectEncounter(rows, f.size, th, f.diff, ENVIRONMENTS[envKey].types);
        if (!picked.length || idsKey(picked.map((r) => r.id)) !== prevKey) break;
      }
      if (!picked.length) {
        out.replaceChildren(); cards = [];
        say(`No matching creature is cheap enough for a ${f.diff} encounter with this party. Try another theme or set, a higher level or a larger party.`, true);
        return;
      }
      prevKey = idsKey(picked.map((r) => r.id));
      say('');
      await show({ ...f, env: envKey, set: setCode }, picked.map((r) => r.id));
      history.replaceState(null, '', shareUrl({ ...f, env: envKey, set: setCode }, picked.map((r) => r.id)));
    } catch (e) {
      say('Could not build the encounter: ' + e.message, true);
    } finally {
      btn.disabled = false;
    }
  }

  function shareUrl(s, ids) {
    const q = new URLSearchParams({ p: s.size, l: s.level, d: s.diff, e: s.env });
    if ($('enc-plane').value) q.set('pl', $('enc-plane').value);
    if (s.set) q.set('s', s.set);
    q.set('c', ids.join(','));
    return new URL('encounters.html?' + q, location.href).href;
  }

  const getRec = async (id) => records.get(id) ?? (records.set(id, await loadRecord(id)), records.get(id));

  async function show(s, ids) {
    const counts = new Map();
    for (const id of ids) counts.set(id, (counts.get(id) || 0) + 1);
    const th = partyThresholds(s.size, s.level);
    const xps = ids.map((id) => crXp(index.byId.get(id).cr));
    const total = xps.reduce((a, b) => a + b, 0), adj = adjustedXp(xps, s.size), rating = rateDifficulty(adj, th);
    const env = ENVIRONMENTS[s.env] || ENVIRONMENTS.anywhere;
    if (showArt) await Promise.all([...counts.keys()].map(getRec)).catch(() => {});

    const sum = el('section', null, 'card enc-summary');
    sum.setAttribute('aria-labelledby', 'enc-sum-h');
    const h = el('h2', env.name); h.id = 'enc-sum-h';
    const badge = el('span', cap(rating), `enc-badge enc-${rating}`);
    const top = el('p', null, 'enc-rating'); top.append(badge);
    if (rating !== s.diff) top.append(el('span', ' requested: ' + cap(s.diff), 'status'));
    const stats = document.createElement('dl'); stats.className = 'enc-stats';
    const add = (k, v) => { const d = document.createElement('div'); d.append(el('dt', k), el('dd', v)); stats.append(d); };
    add('Total XP', String(total));
    add('Adjusted XP', String(Math.round(adj)));
    for (const d of DIFFICULTIES) add(cap(d), String(th[d]));
    const hook = env.hooks[Math.floor(Math.random() * env.hooks.length)];
    const actions = el('div', null, 'enc-actions');
    const mk = (label, ic, fn, cls = 'btn') => {
      const b = el('button', null, cls); b.type = 'button';
      if (ic) b.insertAdjacentHTML('afterbegin', icon(ic));
      b.append(el('span', label)); b.addEventListener('click', fn); actions.append(b); return b;
    };
    mk('Regenerate', 'dice', generate);
    mk('Copy link', 'link', copyLink);
    mk('Expand all', 'plus', () => cards.forEach((c) => c.toggle(true)));
    mk('Collapse all', 'minus', () => cards.forEach((c) => c.toggle(false)));
    mk('Print', null, () => window.print());
    sum.append(h, el('p', env.subtitle, 'status'), top, el('p', `Party of ${s.size}, level ${s.level}. Thresholds are for the whole party.`, 'status'), stats);
    sum.append(el('p', null, 'enc-hook'));
    sum.lastChild.append(el('strong', 'Adventure hook: '), hook);
    sum.append(actions);

    cards = [];
    const list = el('div', null, 'enc-list');
    for (const [id, n] of counts) list.append(buildCard(index.byId.get(id), n));
    out.replaceChildren(sum, list);
    out.dataset.url = shareUrl(s, ids);
  }

  function buildCard(row, n) {
    const card = el('article', null, 'card enc-card');
    const head = el('div', null, 'enc-head');
    const rec = records.get(row.id);
    if (showArt && rec?.art && /^https:\/\//.test(rec.art)) {
      const img = document.createElement('img');
      img.className = 'enc-thumb'; img.loading = 'lazy'; img.alt = ''; img.width = 56; img.height = 56;
      img.referrerPolicy = 'no-referrer';
      img.addEventListener('error', () => img.remove());
      img.src = rec.art;
      head.append(img);
    }
    const btn = el('button', null, 'enc-toggle'); btn.type = 'button';
    btn.setAttribute('aria-expanded', 'false');
    const body = el('div', null, 'enc-body'); body.hidden = true;
    body.id = 'enc-body-' + row.id;
    btn.setAttribute('aria-controls', body.id);
    const title = el('span', null, 'enc-title');
    if (n > 1) title.append(el('span', 'x' + n, 'tag'), ' ');
    title.append(row.name);
    const meta = el('span', null, 'enc-meta');
    meta.append(el('span', 'CR ' + crLabel(row.cr), 'tag'), ' ', el('span', `${crXp(row.cr)} XP each`), ' ', colorPips(row.colors), ' ', el('span', row.type));
    const chev = el('span', null, 'enc-chev'); chev.innerHTML = icon('chevron-down', 20);
    const text = el('span', null, 'enc-text'); text.append(title, meta);
    btn.append(text, chev);
    const h3 = el('h3', null, 'enc-h3'); h3.append(btn);
    head.append(h3);
    card.append(head);
    if (showArt && rec?.artist) card.append(credit(rec));
    const link = document.createElement('a');
    link.href = 'index.html?card=' + encodeURIComponent(row.id); link.className = 'enc-open';
    link.textContent = 'Open in bestiary';
    card.append(link, body);

    let built = false;
    async function toggle(open) {
      open = open ?? btn.getAttribute('aria-expanded') !== 'true';
      btn.setAttribute('aria-expanded', String(open));
      card.classList.toggle('open', open);
      body.hidden = !open;
      if (open && !built) {
        built = true;
        try {
          const r = await getRec(row.id);
          if (!r) throw new Error('Stat block not found.');
          body.append(renderStatBlock(r, { level: 4 }), credit(r), creatureLinks(r));
        } catch (e) { built = false; body.append(el('p', 'Could not load this stat block: ' + e.message, 'status error')); }
      }
    }
    btn.addEventListener('click', () => toggle());
    cards.push({ toggle });
    return card;
  }

  async function copyLink() {
    const url = out.dataset.url || location.href;
    try { await navigator.clipboard.writeText(url); say('Link copied.'); }
    catch { say('Copy failed. Copy the address bar instead: ' + url); }
  }

  form.addEventListener('submit', (e) => { e.preventDefault(); generate(); });
  window.addEventListener('beforeprint', () => cards.forEach((c) => c.toggle(true)));

  // Restore from the URL. The index is needed for the plane list, so load it first.
  const q = new URLSearchParams(location.search);
  try {
    index = await loadIndex();
    const planes = [...new Set(index.rows.map((r) => r.plane).filter(Boolean))].sort();
    $('enc-plane').append(...planes.map((n) => { const o = el('option', n); o.value = n; return o; }));
    if (planes.includes(q.get('pl'))) $('enc-plane').value = q.get('pl');
  } catch { /* generate() reports the load failure */ }
  if (q.get('p')) $('enc-size').value = q.get('p');
  if (q.get('l')) $('enc-level').value = q.get('l');
  if (DIFFICULTIES.includes(q.get('d'))) $('enc-diff').value = q.get('d');
  if (ENVIRONMENTS[q.get('e')]) { envSel.value = q.get('e'); showEnvDesc(); }
  if (q.get('s')) setInput.value = q.get('s');
  if (q.get('c')) {
    const f = readForm();
    if (f.error) { say(f.error, true); return; }
    say('Loading encounter...');
    try {
      index = await loadIndex();
      const ids = q.get('c').split(',').filter((id) => index.byId.has(id)).slice(0, 40);
      if (!ids.length) { say('None of the creatures in this link were found.', true); return; }
      prevKey = idsKey(ids);
      await show({ ...f, env: ENVIRONMENTS[q.get('e')] ? q.get('e') : 'anywhere', set: q.get('s') || '' }, ids);
      say('');
    } catch (e) { say('Could not load the encounter: ' + e.message, true); }
  } else if (ENVIRONMENTS[q.get('e')] && !q.get('s')) {
    generate();
  }
}

if (typeof document !== 'undefined') {
  start().catch((e) => {
    const m = document.getElementById('formMsg');
    if (m) { m.textContent = 'Could not start the encounter builder: ' + e.message; m.classList.add('error'); }
  });
}
