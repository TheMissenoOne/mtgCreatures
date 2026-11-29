import config from './site-config.js';

const NOTICE = 'MTG Creatures is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards. Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC.';
const NAV = [
  ['browse', 'index.html', 'Creatures'],
  ['encounters', 'encounters.html', 'Encounters'],
  ['library', 'library.html', 'Spells & Items'],
  ['about', 'about.html', 'About'],
];

function el(tag, attrs = {}, text) {
  const e = document.createElement(tag);
  for (const k in attrs) e.setAttribute(k, attrs[k]);
  if (text !== undefined) e.textContent = text;
  return e;
}

const adsOn = () => !!config.adsenseClient;

function loadAdScript() {
  if (!adsOn() || document.querySelector('script[data-adsense]')) return;
  const s = el('script', {
    async: '',
    crossorigin: 'anonymous',
    'data-adsense': '1',
    src: 'https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=' + encodeURIComponent(config.adsenseClient),
  });
  document.head.appendChild(s);
}

export function fillAdSlots(root = document) {
  const slots = root.querySelectorAll('.ad-slot[data-ad]');
  if (!adsOn()) {
    slots.forEach((s) => { s.hidden = true; });
    return;
  }
  loadAdScript();
  slots.forEach((s) => {
    if (s.dataset.filled) return;
    const id = (config.adSlots || {})[s.dataset.ad];
    if (!id) { s.hidden = true; return; }
    s.hidden = false;
    s.dataset.filled = '1';
    s.appendChild(el('span', { class: 'ad-label' }, 'Advertisement'));
    s.appendChild(el('ins', {
      class: 'adsbygoogle',
      style: 'display:block',
      'data-ad-client': config.adsenseClient,
      'data-ad-slot': id,
      'data-ad-format': 'auto',
      'data-full-width-responsive': 'true',
    }));
    try { (window.adsbygoogle = window.adsbygoogle || []).push({}); } catch (e) { /* ad blocked */ }
  });
}

export function mountChrome({ active } = {}) {
  const head = document.getElementById('site-header');
  if (head) {
    const header = el('header', { class: 'site-header' });
    header.appendChild(el('a', { class: 'site-name', href: 'index.html' }, config.siteName));
    const nav = el('nav', { 'aria-label': 'Main', class: 'site-nav' });
    for (const [key, href, label] of NAV) {
      const a = el('a', { href }, label);
      if (key === active) a.setAttribute('aria-current', 'page');
      nav.appendChild(a);
    }
    header.appendChild(nav);
    head.replaceChildren(header);
  }
  const foot = document.getElementById('site-footer');
  if (foot) {
    const footer = el('footer', { class: 'site-footer' });
    footer.appendChild(el('p', { class: 'fan-notice' }, NOTICE));
    footer.appendChild(el('p', {}, 'Card data and images provided by Scryfall. Not produced or endorsed by Scryfall.'));
    const links = el('p', { class: 'footer-links' });
    links.appendChild(el('a', { href: 'about.html' }, 'About'));
    links.appendChild(el('a', { href: 'privacy.html' }, 'Privacy'));
    if (adsOn()) {
      const b = el('button', { type: 'button', class: 'link-button' }, 'Cookie settings');
      b.addEventListener('click', () => {
        if (window.googlefc && typeof window.googlefc.showRevocationMessage === 'function') window.googlefc.showRevocationMessage();
      });
      links.appendChild(b);
    }
    footer.appendChild(links);
    foot.replaceChildren(footer);
  }
  fillAdSlots();
}
