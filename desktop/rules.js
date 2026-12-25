// What the shell allows, kept apart from Electron so that it can be tested (test/rules.test.js).
'use strict';

const WORDS = {   // English until the page sends the person's own language
  talk: 'Say what you need', notice: 'Read a notice', work: 'My paperwork', login: 'Open when the laptop starts', quit: 'Quit Arzi',
  stays: 'Arzi stays open near the clock, so that reminders can ring. You can quit it from there.',
  offline: 'No connection. Check the internet and try again.', again: 'Try again',
};
const MOST = 10 * 1024 * 1024;

const same = (url, home) => { try { return /^https?:/.test(url) && new URL(url).origin === new URL(home).origin; } catch { return false; } };
const outside = url => /^(https:\/\/[^/]|mailto:|tel:)/i.test(url);

function kind(bytes) {
  const b = Buffer.from(bytes.subarray(0, 12)), has = (word, at = 0) => b.subarray(at, at + word.length).toString('latin1') === word;
  if (b[0] === 0xff && b[1] === 0xd8) return 'image/jpeg';
  if (has('PNG', 1)) return 'image/png';
  if (has('%PDF')) return 'application/pdf';
  return has('RIFF') && has('WEBP', 8) ? 'image/webp' : null;
}

// One line without control characters, and without the marks that turn the writing direction around.
const plain = (x, most) => [...String(x).replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]/g, ' ').replace(/\s+/g, ' ').trim()].slice(0, most).join('');
const fileName = title => plain(plain(title, 400).replace(/[<>:"/\\|?*]/g, ' ').replace(/^[.\s]+/, ''), 80).replace(/[.\s]+$/, '') || 'Arzi';

function menu(x) {
  const sent = x?.words ?? {}, words = {...WORDS};
  for (const k of Object.keys(WORDS)) if (typeof sent[k] === 'string' && sent[k].trim()) words[k] = plain(sent[k], 200);
  const dates = (Array.isArray(x?.dates) ? x.dates : []).filter(d => typeof d?.id === 'string' && /^[\w-]{1,64}$/.test(d.id) && typeof d.title === 'string' && typeof d.when === 'string');
  return {words, lang: /^[a-z]{2,3}-IN$/.test(x?.lang) ? x.lang : 'en-IN', dates: dates.slice(0, 3).map(d => ({id: d.id, title: plain(d.title, 60), when: plain(d.when, 60)}))};
}

// The menu near the clock. keys: the shortcut, if this system let us have it. login: null where it cannot be set.
function tray({words, dates, keys, login}, act) {
  const line = {type: 'separator'}, clear = x => x.replaceAll('&', '&&');
  return [
    {label: clear(words.talk), ...(keys && {accelerator: keys, registerAccelerator: false}), click: () => act.talk()}, {label: clear(words.notice), click: () => act.notice()}, line,
    ...dates.map(d => ({label: clear(`${d.title}: ${d.when}`), click: () => act.open(d.id)})), {label: clear(words.work), click: () => act.open('')}, line,
    ...(login == null ? [] : [{label: clear(words.login), type: 'checkbox', checked: login, click: x => act.login(x.checked)}]), {label: clear(words.quit), click: () => act.quit()},
  ];
}

// Where the window was, as long as a good part of it is still on a screen.
function place(was, screens) {
  const ok = n => Number.isFinite(n) && Math.abs(n) < 1e5, [first] = screens, size = ok(was?.width) && ok(was?.height) && was.width >= 400 && was.height >= 400;
  const width = Math.min(size ? was.width : 1280, first.width), height = Math.min(size ? was.height : 820, first.height);
  const seen = size && ok(was.x) && ok(was.y) && screens.some(s => was.x + width - 120 > s.x && was.x + 120 < s.x + s.width && was.y >= s.y - 8 && was.y + 60 < s.y + s.height);
  return seen ? {x: was.x, y: was.y, width: was.width, height: was.height} : {width, height};
}

const given = argv => argv.slice(1).find(a => !a.startsWith('-') && /\.(jpe?g|png|webp|pdf)$/i.test(a)) ?? null;

module.exports = {WORDS, MOST, same, outside, kind, fileName, menu, tray, place, given};
