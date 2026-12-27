// What every screen shares: the person's language, small DOM helpers, and requests to Arzi's server.
import {NAMES} from '/static/dates.js';

export const S = {lang: 'en-IN', picked: false, place: '', office: '', who: '', big: false, setup: null, mine: {}, english: {}};   // office: the letter's language, when it is not the state's usual one; who: the person whose papers are about to be made
const keep = {get: k => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* private window */ } }};
export const $ = (s, r = document) => r.querySelector(s);
export const $$ = (s, r = document) => [...r.querySelectorAll(s)];

export const t = (key, vals) => put(S.mine[key] ?? S.english[key] ?? '', vals);
function put(s, vals) {
  return vals ? s.replace(/\{(\w+)\}/g, (_, k) => vals[k] ?? '') : s;
}

const PATHS = {
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5.500 11.500a6.500 6.500 0 0 0 13 0M12 18v3"/>',
  speaker: '<path d="M4 10v4h4l5 4V6L8 10zM16.500 9a4 4 0 0 1 0 6M19 6.500a8 8 0 0 1 0 11"/>', stop: '<rect x="6.500" y="6.500" width="11" height="11" rx="2"/>',
  save: '<path d="M12 4v11M7.500 10.500l4.500 4.500 4.500-4.500M5 19.500h14"/>', print: '<path d="M7 9V4h10v5M7 17H4v-7h16v7h-3M7 14h10v6H7z"/>', check: '<path d="m5 12.500 4.500 4.500L19 7.500"/>', close: '<path d="m6 6 12 12M18 6 6 18"/>',
  share: '<path d="M20 11.500a8 8 0 0 1-11.800 7L4 20l1.500-4.200A8 8 0 1 1 20 11.500z"/><path d="M9.200 8.800c0 3.400 2.600 6 6 6l.9-1.700-2.100-1.100-.9.900a4.700 4.700 0 0 1-2-2l.9-.9-1.100-2.100z"/>',
  photo: '<path d="M4 8h3.500L9 5.500h6L16.500 8H20v11H4z"/><circle cx="12" cy="13" r="3.500"/>', keys: '<path d="M4 7h16v10H4zM7 10h.01M10.300 10h.01M13.600 10h.01M17 10h.01M8 14h8"/>',
  bell: '<path d="M6 16.500V11a6 6 0 1 1 12 0v5.500l1.500 1.500h-15zM10 20.500h4"/>', split: '<path d="M4 12h5M15 6h5M15 18h5M9 12c4 0 2-6 6-6M9 12c4 0 2 6 6 6"/>', shield: '<path d="M12 3.500 5 6v5.500c0 4.300 2.900 7.600 7 9 4.100-1.400 7-4.700 7-9V6zM9 12l2.200 2.200L15.200 10"/>',
  globe: '<circle cx="12" cy="12" r="8.500"/><path d="M3.500 12h17M12 3.500c5 5.300 5 11.700 0 17-5-5.300-5-11.700 0-17z"/>', phone: '<path d="M5 4h4l1.500 5-2.300 1.500a12 12 0 0 0 5.300 5.300L15 13.500l5 1.500v4a1.500 1.500 0 0 1-1.500 1.500A15.500 15.500 0 0 1 3.500 5.500 1.500 1.500 0 0 1 5 4z"/>',
  two: '<path d="M4 5h9.500v7H8.500L5.500 14.500V12H4zM16 9.500h4v7h-1.500V19L15.500 16.500H11V14.500"/>', turn: '<path d="M18.500 9A7 7 0 0 0 6 8M5.500 4.500V8.500H9.500M5.500 15A7 7 0 0 0 18 16M18.500 19.500V15.500H14.500"/>',
  paper: '<path d="M6 3h8l5 5v13H6zM14 3v5h5M9.500 14.500l2 2 3.500-4"/>', pause: '<path d="M9 6v12M15 6v12"/>', play: '<path d="M8 5.500v13l10.500-6.500z"/>', trash: '<path d="M5 7h14M9.500 7V4.500h5V7M7 7l1 13h8l1-13"/>', back: '<path d="m14.500 5.500-6.500 6.500 6.500 6.500"/>', pin: '<path d="M12 21c4.500-5 6.800-8.400 6.800-11.200a6.800 6.800 0 1 0-13.600 0C5.200 12.600 7.500 16 12 21z"/><circle cx="12" cy="9.800" r="2.400"/>',
  calendar: '<path d="M4.500 6h15v14h-15zM4.500 10.500h15M8.500 3.500V7M15.500 3.500V7"/>', pen: '<path d="m5 19 1-4L16.500 4.500l3 3L9 18z"/>', person: '<circle cx="12" cy="8" r="3.700"/><path d="M4.800 20c.6-4.200 3.400-6.300 7.200-6.300s6.600 2.100 7.200 6.300"/>', code: '<path d="M4.500 4.500h5.500v5.500H4.500zM14 4.500h5.500v5.500H14zM4.500 14h5.500v5.500H4.500zM14 14h2.200v2.200M19.500 14v5.500H14"/>',
  scan: '<path d="M4.500 8.500v-4h4M15.500 4.500h4v4M19.500 15.500v4h-4M8.500 19.500h-4v-4M8 8.500h8M8 12h8M8 15.500h5"/>', large: '<path d="M3.500 18.500 8.500 6l5 12.500M5.300 14.300h6.400M14.500 18.500l3-7.500 3 7.500M15.600 16h3.800"/>',
  down: '<path d="m6 9.500 6 6 6-6"/>', next: '<path d="m9.500 5.500 6.500 6.500-6.500 6.500"/>', warn: '<path d="M12 4 2.800 19.500h18.400zM12 10v4.500M12 17h.01"/>',
};
export function icon(name) {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  s.setAttribute('viewBox', '0 0 24 24'); s.setAttribute('class', 'i'); s.setAttribute('aria-hidden', 'true'); s.innerHTML = PATHS[name];   // fixed drawings only, never text from outside
  return s;
}

export function h(tag, props = {}, ...kids) {
  const [, name, id, cls] = tag.match(/^(\w+)(?:#([\w-]+))?((?:\.[\w-]+)*)$/), el = document.createElement(name);
  if (id) el.id = id;
  if (cls) el.className = cls.slice(1).replaceAll('.', ' ');
  for (const [k, v] of Object.entries(props ?? {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k in el && !k.startsWith('aria') && typeof v !== 'string') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...kids.flat().filter(k => k != null && k !== false));
  return el;
}
export const button = (cls, pic, words, onclick, more = {}) => h(`button.${cls.trim().replace(/\s+/g, '.')}`, {type: 'button', onclick, ...more}, pic && icon(pic), words && h('span', {}, words));

// language ----------------------------------------------------------------------------------------------------
export const langOf = code => S.setup?.langs.find(l => l.code === code) ?? {code, en: code, native: code, voice: false, rtl: false};
export const officeLang = () => S.office || S.setup?.states.find(s => s.code === S.place)?.lang;
export const tongue = code => ({lang: code, dir: langOf(code).rtl ? 'rtl' : 'ltr'});

const EXTRA = {'ur-IN': 'Noto+Nastaliq+Urdu:wght@400..700', 'ks-IN': 'Noto+Nastaliq+Urdu:wght@400..700', 'sat-IN': 'Noto+Sans+Ol+Chiki:wght@400..700', 'mni-IN': 'Noto+Sans+Meetei+Mayek:wght@400..700'};
const loaded = new Set();
export function font(code) {
  const f = EXTRA[code]; if (!f || loaded.has(f)) return;
  loaded.add(f); document.head.append(h('link', {rel: 'stylesheet', href: `https://fonts.googleapis.com/css2?family=${f}&display=swap`}));
}
const words = async code => { const r = await fetch(`/static/text/${code}.json`); return r.ok ? r.json() : {}; };

export async function setLang(code, picked = S.picked) {
  if (!Object.keys(S.english).length) S.english = await words('en-IN').catch(() => ({}));
  const mine = code === 'en-IN' ? S.english : await words(code).catch(() => ({}));
  Object.assign(S, {lang: code, mine, picked}); font(code);
  keep.set('arzi-lang', code); keep.set('arzi-picked', picked ? '1' : '');
  const l = langOf(code); document.documentElement.lang = code; document.documentElement.dir = l.rtl ? 'rtl' : 'ltr';
  for (const el of $$('[data-t]')) el.textContent = t(el.dataset.t);
  dispatchEvent(new CustomEvent('lang'));
}
export const wordsIn = async code => { const its = code === S.lang ? S.mine : await words(code).catch(() => ({})); return (key, vals) => put(its[key] ?? S.english[key] ?? '', vals); };   // one paper in the person's language, whatever the screen is in
export function setBig(on) { S.big = on; keep.set('arzi-big', on ? '1' : ''); document.documentElement.toggleAttribute('data-big', on); dispatchEvent(new CustomEvent('lang')); }
export function setOffice(place, office = '') { Object.assign(S, {place, office}); keep.set('arzi-place', place); keep.set('arzi-office', office); dispatchEvent(new CustomEvent('place')); }
export function remembered() {
  const known = S.setup.langs.map(l => l.code), like = (navigator.languages ?? []).map(x => known.find(k => k.slice(0, 2) === x.slice(0, 2))).find(k => k && k !== 'en-IN'), last = keep.get('arzi-lang');
  S.big = !!keep.get('arzi-big'); document.documentElement.toggleAttribute('data-big', S.big);
  S.place = S.setup.states.some(s => s.code === keep.get('arzi-place')) ? keep.get('arzi-place') : ''; S.office = known.includes(keep.get('arzi-office')) ? keep.get('arzi-office') : '';
  return known.includes(last) ? [last, !!keep.get('arzi-picked')] : [like ?? 'en-IN', false];
}

export function day(iso, how = {day: 'numeric', month: 'long'}, lang = S.lang) {
  if (!iso) return '';
  const at = new Date(typeof iso === 'number' ? iso * 1000 : iso.length === 10 ? `${iso}T12:00` : iso), code = writes(lang) ? lang : 'en-IN';
  const f = new Intl.DateTimeFormat(code, {...how, numberingSystem: 'latn'}), [months, days] = code === lang ? [] : NAMES[lang] ?? [];
  return months ? f.formatToParts(at).map(p => p.type === 'weekday' ? days.split('|')[at.getDay()] : p.type === 'month' && isNaN(p.value) ? months.split(' ')[at.getMonth()] : p.value).join('') : f.format(at);
}
// Chrome says that it knows Punjabi and Nepali, but then writes "M12" for December
const writes = lang => Intl.DateTimeFormat.supportedLocalesOf([lang]).length && !/\d/.test(new Intl.DateTimeFormat(lang, {month: 'long', numberingSystem: 'latn'}).format(0));
export const clockTime = (iso, lang) => day(iso, {weekday: 'long', day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit'}, lang);

// requests ----------------------------------------------------------------------------------------------------
const SAY = {empty: 'e_empty', big: 'e_big', not_a_photo: 'e_big', no_key: 'e_key', slow: 'e_slow', budget: 'e_budget', no_time: 'e_time', unread: 'e_unread', offline: 'e_net', link_gone: 'tk_gone', video_long: 'v_long', video_bad: 'v_bad', video_limit: 'v_limit'};
export class Fail extends Error { constructor(code) { super(code); this.code = code; } get words() { return t(SAY[this.code] ?? 'e_failed'); } }

const MOST = {'/api/video': 80, other: 10};                                   // MB; the server refuses more, but a phone would first have to send it all
async function send(path, options) {
  const files = options.body instanceof FormData ? [...options.body.values()].filter(v => v instanceof Blob) : [];
  if (files.reduce((n, f) => n + f.size, 0) > (MOST[path] ?? MOST.other) * 1048576) throw new Fail('big');
  let r;
  try { r = await fetch(path, options); } catch { throw new Fail('offline'); }
  if (r.ok) return r;
  const d = await r.json().catch(() => ({})); throw new Fail(typeof d.detail === 'string' ? d.detail : 'failed');
}
export async function api(path, body, method = body === undefined ? 'GET' : 'POST') {
  const form = body instanceof FormData, r = await send(path, {method, ...(body === undefined || body === null ? {} : form ? {body} : {body: JSON.stringify(body), headers: {'Content-Type': 'application/json'}})});
  return r.status === 204 ? null : r.json();
}
const SILENT = 40000;                                                         // the server sends a sign of life every 15 seconds; longer silence is a dead connection
export async function* stream(path, form) {                                   // one JSON object per line, as each part is ready; first whether this is work that went on without us
  const stop = new AbortController(); let watch = 0; const alive = () => { clearTimeout(watch); watch = setTimeout(() => stop.abort(), SILENT); };
  const r = await send(path, {method: 'POST', body: form, signal: stop.signal}), from = r.body.getReader(), text = new TextDecoder(); let rest = '';
  alive(); yield {type: 'joined', again: r.headers.has('x-arzi-again')};
  try {
    for (;;) {
      let part; try { part = await from.read(); } catch { throw new Fail('offline'); }
      alive(); rest += text.decode(part.value ?? new Uint8Array(), {stream: !part.done});
      const lines = rest.split('\n'); rest = lines.pop();
      for (const l of lines) if (l.trim()) yield JSON.parse(l);
      if (part.done) return;
    }
  } finally { clearTimeout(watch); }
}

let fade;
export function toast(words, bad = false) {
  const box = $('#toast'); box.replaceChildren(words); box.className = bad ? 'bad on' : 'on'; clearTimeout(fade); fade = setTimeout(() => box.classList.remove('on'), 3500 + words.length * 45);
  if (box.showPopover) { box.popover = 'manual'; if (box.matches(':popover-open')) box.hidePopover(); box.showPopover(); }   // an open dialog covers everything else on the page
}
export const oops = e => { if (!(e instanceof Fail)) console.error(e); toast(e instanceof Fail ? e.words : t('e_failed'), true); };

export function ask(build) {                                                  // a dialog that gives back what was chosen, or undefined
  return new Promise(done => {
    let out; const box = h('dialog.ask', {'data-at': location.hash, onclose: () => { box.remove(); done(out); }, onclick: e => { if (e.target === box) box.close(); }});
    const end = v => { out = v; box.close(); };
    box.append(h('div.askin', {}, button('x', 'close', '', () => box.close(), {'aria-label': t('close')}), build(end))); document.body.append(box); box.showModal();
  });
}

export function tongues() {                                                    // every language, in its own script
  S.setup.langs.forEach(l => font(l.code));
  return ask(end => h('div.tongues', {}, h('h2', {}, t('pick_lang')), h('div', {}, ...S.setup.langs.map(l => h('button', {type: 'button', 'aria-pressed': l.code === S.lang, onclick: () => end(l.code)}, h('b', tongue(l.code), l.native), h('small', {}, l.en))))));
}
export const stateName = x => t(`state_${x.code}`) || x.name;
export function offices() {                                                    // the state says which language the letter is in; some offices take another one
  const all = S.setup.states.map(x => [stateName(x), x]).sort((a, b) => a[0].localeCompare(b[0], S.lang)), now = officeLang() ?? ''; all.forEach(([, x]) => font(x.lang));
  return ask(end => h('div.tongues', {}, h('h2', {}, t('pick_state')),
    h('div', {}, ...all.map(([name, x]) => h('button', {type: 'button', 'aria-pressed': x.code === S.place, onclick: () => end([x.code])}, h('b.name', {}, name), h('small', tongue(x.lang), langOf(x.lang).native)))),
    h('label.field', {}, t('for_office'), h('select', {onchange: e => end([S.place, e.target.value])}, !now && h('option', {value: ''}, ''), ...S.setup.langs.map(l => h('option', {value: l.code, selected: l.code === now}, l.code === 'en-IN' ? l.en : `${l.native} (${l.en})`))))));
}
