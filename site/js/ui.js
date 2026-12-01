// Shared rendering helpers. Importing this module registers the stat-block web components.
import './stat-block.js';
import './creature-heading.js';
import './top-stats.js';
import './abilities-block.js';
import './property-line.js';
import './property-block.js';
import { scryfallUrl } from './data.js';

export function escapeHtml(s) {
  return String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

// Lucide icons (https://lucide.dev, ISC licence), 24x24 stroke paths.
const ICONS = {
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  'arrow-left': '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
  'external-link': '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
  link: '<path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/>',
  check: '<path d="M20 6 9 17l-5-5"/>',
  'chevron-down': '<path d="m6 9 6 6 6-6"/>',
  filter: '<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>',
  plus: '<path d="M5 12h14"/><path d="M12 5v14"/>',
  minus: '<path d="M5 12h14"/>',
  trash: '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/>',
  dice: '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><path d="M16 8h.01"/><path d="M8 8h.01"/><path d="M8 16h.01"/><path d="M16 16h.01"/><path d="M12 12h.01"/>',
  alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
};

export function icon(name, size = 16) {
  return `<svg class="icon" xmlns="http://www.w3.org/2000/svg" width="${Number(size)}" height="${Number(size)}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${ICONS[name] ?? ''}</svg>`;
}

// el('p', 'text', 'class') -- text always goes through textContent.
export function el(tag, text, className) {
  const e = document.createElement(tag);
  if (text != null && text !== '') e.textContent = text;
  if (className) e.className = className;
  return e;
}

const ALLOWED = new Set(['PROPERTY-BLOCK', 'H4', 'P', 'I', 'EM', 'STRONG', 'B', 'BR']);
const DROPPED = new Set(['SCRIPT', 'STYLE', 'TEMPLATE', 'IFRAME', 'OBJECT']);

function copyClean(from, to) {
  for (const n of from.childNodes) {
    if (n.nodeType === Node.TEXT_NODE) {
      to.append(n.textContent);
    } else if (n.nodeType === Node.ELEMENT_NODE && !DROPPED.has(n.tagName)) {
      const href = n.tagName === 'A' ? n.getAttribute('href') || '' : '';
      if (/^\?card=[0-9a-f-]{36}$/.test(href)) { // only links to another stat block on this site
        const link = document.createElement('a');
        link.href = href;
        copyClean(n, link);
        to.append(link);
      } else if (ALLOWED.has(n.tagName)) {
        const clean = document.createElement(n.tagName.toLowerCase()); // rebuilt: no attributes survive
        copyClean(n, clean);
        to.append(clean);
      } else {
        copyClean(n, to); // unknown tag: keep its text, drop the element
      }
    }
  }
}

// Whitelist-sanitise generated Traits/Actions HTML. Returns a DocumentFragment.
export function sanitizeHtml(html) {
  const tpl = document.createElement('template'); // inert: nothing loads or runs while parsing
  tpl.innerHTML = String(html ?? '');
  const out = document.createDocumentFragment();
  copyClean(tpl.content, out);
  return out;
}

function line(label, value) {
  const pl = document.createElement('property-line');
  pl.append(el('h4', label), ' ', el('p', String(value)));
  return pl;
}

// The one stat-block renderer. `level` is the heading level of the creature name
// (1 on a page about that creature, 2 or 3 when several blocks share a page).
export function renderStatBlock(rec, { level = 2 } = {}) {
  const sb = document.createElement('stat-block');

  const head = document.createElement('creature-heading');
  head.append(el(`h${level}`, rec.name), el('p', rec.meta));
  const origin = [rec.plane, rec.set && `Set ${String(rec.set).toUpperCase()}`].filter(Boolean).join(' · ');
  if (origin) head.append(el('p', origin));

  const top = document.createElement('top-stats');
  top.append(line('Armor Class', rec['Armor Class'] ?? 10), line('Hit Points', rec['Hit Points'] ?? 1), line('Speed', rec.Speed || '30 ft.'));
  const abilities = document.createElement('abilities-block');
  for (const a of ['STR', 'DEX', 'CON', 'INT', 'WIS', 'CHA']) abilities.setAttribute('data-' + a.toLowerCase(), parseInt(rec[a], 10) || 10);
  top.append(abilities);
  for (const key of ['Skills', 'Damage Resistances', 'Damage Immunities', 'Condition Immunities', 'Senses', 'Languages', 'Challenge']) {
    if (rec[key]) top.append(line(key, rec[key]));
  }
  if (rec.bonus != null && rec.bonus !== '') top.append(line('Proficiency Bonus', '+' + rec.bonus));

  sb.append(head, top);
  if (rec.tactics) { const t = el('p', null, 'tactics'); t.append(el('strong', 'Tactics. '), String(rec.tactics)); sb.append(t); }
  sb.append(sanitizeHtml(rec.Traits));
  if (rec.Actions) sb.append(el(`h${Math.min(level + 1, 6)}`, 'Actions'), sanitizeHtml(rec.Actions));
  return sb;
}

export function provenance(rec) {
  const src = rec.sources;
  if (!src) return null;
  const box = document.createElement('details');
  box.className = 'provenance';
  box.append(el('summary', 'How this stat block was built'));
  if (src.basis) box.append(el('p', src.basis));
  const list = el('ul');
  for (const field of ['Traits', 'Actions']) {
    const titles = [...String(rec[field] || '').matchAll(/<h4>(.*?)<\/h4>/g)].map(m => m[1].replace(/<[^>]+>/g, ''));
    titles.forEach((t, i) => {
      const li = el('li');
      li.append(el('strong', t + ' '), String((src[field] || [])[i] || 'engine'));
      list.append(li);
    });
  }
  box.append(list);
  const cov = rec.coverage;
  if (cov && cov.missing && cov.missing.length) {
    box.append(el('p', 'Card abilities with no translation rule yet (left out rather than guessed): ' + cov.missing.join(' / ')));
  }
  if (Array.isArray(src.priced_out) && src.priced_out.length) {
    box.append(el('p', 'Left out by the price check (the block would have read above its CR): ' + src.priced_out.join('; ') + '.'));
  }
  if (Array.isArray(src.cr_package) && src.cr_package.length) {
    box.append(el('p', 'Added back to match its CR (its own body/role abilities, left out earlier for room): ' + src.cr_package.join('; ') + '.'));
  }
  const llm = src.llm;
  const note = llm
    ? `LLM role: reworded ${llm[0]} of ${llm[1]} paragraphs${llm[2] ? ' and wrote the tactics line' : ''}; numbers, dice, DCs and abilities are frozen and machine-checked.`
    : 'LLM role: none for this creature; all wording is procedural.';
  box.append(el('p', note));
  const more = document.createElement('a');
  more.href = 'about.html#how';
  more.textContent = 'How the generator works';
  box.append(more);
  return box;
}

export function credit(rec) {
  return el('p', `${rec.artist ? `Illustration by ${rec.artist}. ` : ''}© Wizards of the Coast.`, 'credit');
}

function externalLink(href, label) {
  const a = document.createElement('a');
  a.href = href;
  a.target = '_blank';
  a.rel = 'noopener';
  a.className = 'btn';
  a.innerHTML = icon('external-link');
  a.append(el('span', label), el('span', ' (opens in a new tab)', 'sr-only'));
  return a;
}

export function creatureLinks(rec) {
  const box = el('div', null, 'creature-links');
  box.append(externalLink(scryfallUrl(rec), 'View on Scryfall'));
  if (rec.wiki && /^https:\/\//.test(rec.wiki)) box.append(externalLink(rec.wiki, 'MTG Wiki'));
  return box;
}

export function artFigure(rec) {
  const fig = el('figure', null, 'art');
  if (rec.art && /^https:\/\//.test(rec.art)) {
    const img = document.createElement('img');
    img.loading = 'lazy';
    img.decoding = 'async';
    img.alt = `Art of ${rec.name}`;
    img.referrerPolicy = 'no-referrer';
    img.addEventListener('error', () => img.remove());
    img.src = rec.art;
    fig.append(img);
  }
  const cap = document.createElement('figcaption');
  cap.append(credit(rec));
  fig.append(cap);
  return fig;
}

const COLOR_NAMES = { W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green', C: 'Colorless' };

// Small colour dots for a colours string/array ("WU", ["W","U"], "" = colourless).
export function colorPips(colors) {
  const list = [...(colors ?? [])].filter((c) => COLOR_NAMES[c]);
  if (!list.length) list.push('C');
  const box = el('span', null, 'pips');
  box.setAttribute('role', 'img');
  box.setAttribute('aria-label', list.map((c) => COLOR_NAMES[c]).join(', '));
  for (const c of list) box.append(el('span', null, `pip pip-${c}`));
  return box;
}

// "{2}{W}{U}" -> lettered mana symbols (text, not Wizards artwork).
export function manaCost(cost) {
  const box = el('span', null, 'mana-cost');
  const symbols = String(cost ?? '').match(/\{[^}]+\}|\/\//g) ?? [];
  box.setAttribute('role', 'img');
  box.setAttribute('aria-label', 'Mana cost ' + (symbols.join(' ').replace(/[{}]/g, '') || 'none'));
  for (const s of symbols) {
    const sym = s.replace(/[{}]/g, '');
    box.append(el('span', sym, 'mana' + (/^[WUBRG]$/.test(sym) ? ` mana-${sym}` : '')));
  }
  return box;
}
