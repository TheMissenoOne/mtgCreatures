import { mountChrome } from './chrome.js';
import { el } from './ui.js';

const PAGE = 60;
const ORD = (n) => n + ({ 1: 'st', 2: 'nd', 3: 'rd' }[n] || 'th');
const data = {};
let tab = new URLSearchParams(location.search).get('tab') === 'items' ? 'items' : 'spells';
let shown = PAGE;

async function load(kind) {
  if (!data[kind]) {
    const rows = await (await fetch(`data/${kind}.json`)).json();
    if (kind === 'spells') {  // SRD spell text is stored once and joined here
      const text = await (await fetch('data/srd_spells.json')).json();
      for (const r of rows) Object.assign(r.spell, text[r.spell.name] || {});
    }
    data[kind] = rows;
  }
  return data[kind];
}

function paras(list) {
  return (list || []).map(t => el('p', String(t)));
}

function spellBody(r) {
  const s = r.spell;
  const out = [el('p', `${s.level ? ORD(s.level) + '-level ' : ''}${s.school.toLowerCase()}${s.level ? '' : ' cantrip'}${s.ritual ? ' (ritual)' : ''}`)];
  for (const [k, v] of [['Casting Time', s.casting_time], ['Range', s.range], ['Components', s.components],
    ['Duration', (s.concentration ? 'Concentration, ' : '') + s.duration], ['Classes', s.classes.join(', ')]]) {
    if (!v) continue;
    const p = el('p'); p.append(el('strong', k + ': '), String(v)); out.push(p);
  }
  if (s.cast_at) { const p = el('p'); p.append(el('strong', `Cast at ${ORD(s.cast_at)} level`), s.cast_damage ? ` (${s.cast_damage} damage).` : '.'); out.push(p); }
  out.push(...paras(s.desc));
  if (s.higher_level.length) { const p = el('p'); p.append(el('strong', 'At Higher Levels. '), String(s.higher_level.join(' '))); out.push(p); }
  out.push(el('p', s.custom
    ? `Built from the card on the SRD 5.1 spell "${s.based_on}": ${s.source}.`
    : `How it was chosen: ${s.source}. Spell text: SRD 5.1 "${s.based_on || s.name}", adapted.`, 'lib-src'));
  return out;
}

function itemBody(r) {
  const it = r.item;
  const out = [el('p', `${it.category}${it.bonus ? `, +${it.bonus}` : ''}, ${it.rarity.toLowerCase()}`)];
  if (it.stats) { const p = el('p'); p.append(el('strong', 'Base: '), it.stats); out.push(p); }
  if (it.bonus) out.push(el('p', `You have a +${it.bonus} bonus to ${/Armor/.test(it.category) ? 'AC while wearing' : 'attack and damage rolls made with'} this item.`));
  out.push(...paras(it.desc));
  for (const pr of it.properties) {
    const p = el('p'); p.append(el('strong', `${pr.keyword[0].toUpperCase() + pr.keyword.slice(1)} (as ${pr.from}). `), String(pr.text.join(' ')));
    out.push(p);
  }
  out.push(el('p', `How it was built: ${it.source.join('; ')}. Item text: SRD 5.1.`, 'lib-src'));
  return out;
}

function entry(r) {
  const d = el('details', null, 'card lib-entry');
  const s = el('summary');
  const sub = tab === 'spells'
    ? `${r.spell.custom ? 'based on ' + r.spell.based_on : r.spell.based_on || r.spell.name} · ${r.spell.level ? 'level ' + r.spell.level : 'cantrip'}`
    : `${r.item.category} · ${r.item.rarity}`;
  s.append(el('span', r.name, 'lib-name'), el('span', `${sub} · ${r.mana_cost || ''} ${r.type_line}`, 'lib-meta'));
  d.append(s);
  d.addEventListener('toggle', () => {
    if (!d.open || d.querySelector('.lib-body')) return;
    const body = el('div', null, 'lib-body');
    const text = el('div');
    text.append(...(tab === 'spells' ? spellBody(r) : itemBody(r)));
    body.append(text);
    if (r.art && /^https:\/\//.test(r.art)) {
      const fig = el('figure');
      const img = document.createElement('img'); img.src = r.art; img.alt = ''; img.loading = 'lazy';
      fig.append(img, el('figcaption', `${r.artist ? 'Illustration by ' + r.artist + '. ' : ''}© Wizards of the Coast.`, 'lib-meta'));
      body.append(fig);
    }
    d.append(body);
  });
  return d;
}

async function render() {
  const rows = await load(tab);
  const q = document.getElementById('lib-q').value.trim().toLowerCase();
  const hits = q ? rows.filter(r => (r.name + ' ' + (r.spell ? r.spell.name : r.item.base + ' ' + r.item.category)).toLowerCase().includes(q)) : rows;
  const list = document.getElementById('lib-list');
  list.replaceChildren(...hits.slice(0, shown).map(entry));
  document.getElementById('lib-count').textContent = `${hits.length} ${tab}`;
  document.getElementById('lib-more').hidden = hits.length <= shown;
}

mountChrome({ active: 'library' });
document.querySelectorAll('[data-tab]').forEach(b => b.addEventListener('click', () => {
  tab = b.dataset.tab; shown = PAGE;
  document.querySelectorAll('[data-tab]').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
  history.replaceState(null, '', tab === 'items' ? '?tab=items' : location.pathname);
  render();
}));
document.querySelector(`[data-tab="${tab}"]`).click();
document.getElementById('lib-q').addEventListener('input', () => { shown = PAGE; render(); });
document.getElementById('lib-more').addEventListener('click', () => { shown += PAGE; render(); });
