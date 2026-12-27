// The opening screen: say it in your language, over a sunrise flight across India.
import {S, $, h, t, icon, button, tongue, langOf, officeLang, setLang, setOffice, offices, stateName, setBig, toast, oops, font, ask, api} from '/static/core.js';
import {Ear, hush, play} from '/static/voice.js';
import {request, readNotice, put, cases, fetchCase} from '/static/work.js';
import {submitted} from '/static/sheet.js';
import {India, PLACES} from '/static/india.js';
import {desk} from '/static/desk.js';

const FIRST = ['hi-IN', 'en-IN', 'bn-IN', 'mr-IN', 'te-IN', 'ta-IN', 'gu-IN', 'ur-IN', 'kn-IN', 'od-IN', 'ml-IN', 'pa-IN', 'as-IN'], BARS = 36, calm = matchMedia('(prefers-reduced-motion: reduce)');
let sky, ear = null, busy = false, shows = [], turn = 0, timer = 0, box, bars, levels = Array(BARS).fill(0), stopped = false;

export function talk(open) {
  box = h('section.talk', {'data-state': 'idle'},
    h('div.land'), h('div.shade'),
    h('div.hero', {},
      h('h1', {}, h('span', {}), h('span', {})), h('p.sub', {}, t('sub')), S.who && h('p.forwho', {}, icon('person'), h('b', {}, t('h_for', {name: S.who})), h('button', {type: 'button', 'aria-label': t('cancel'), onclick: e => { S.who = ''; e.currentTarget.parentElement.remove(); }}, icon('close'))),
      h('div.ways', {}),
      h('div.askbar', {}, h('button.mic', {type: 'button', onclick: press}, h('i', {}, icon('mic')), h('span.bars', {'aria-hidden': 'true'}, ...Array.from({length: BARS}, () => h('s'))), h('b', {role: 'status'}, t('press')))),
      h('form.typed', {hidden: true, onsubmit: e => { e.preventDefault(); const text = $('textarea', box).value.trim(); if (text) send({text}); }},
        h('textarea', {rows: 2, maxlength: 3000, placeholder: t('placeholder'), 'aria-label': t('placeholder'), onkeydown: e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); e.target.form.requestSubmit(); } }}), h('button.go', {type: 'submit'}, t('send'))),
      h('div.other', {}, button('quiet', 'keys', t('type'), typing), button('quiet', 'photo', t('photo_any'), () => $('#photo').click()), h('a.quiet', {href: '#/scan'}, icon('scan'), h('span', {}, t('s_scan'))), S.setup.video.length > 0 && h('a.quiet', {href: '#/video'}, icon('play'), h('span', {}, t('v_title'))), S.big ? h('a.quiet', {href: '#/work'}, icon('paper'), h('span', {}, t('nav_work'))) : button('quiet', 'paper', t('ex_open'), examples)),
      h('div.low1', {}, h('p.safe', {}, icon('shield'), t('safe')), button('quiet size', 'paper', t('kinds'), kinds, {'data-do': 'kinds'}), button('quiet size', 'large', t(S.big ? 'big_off' : 'big'), () => setBig(!S.big), {'data-do': 'big'}), S.setup.app && !desk && h('a.quiet.getapp', {href: S.setup.app + (/Windows/.test(navigator.userAgent) ? '/download/Arzi-Setup.exe' : ''), rel: 'noopener'}, icon('save'), h('span', {}, t('d_get'))))),
    h('div.stagebox', {}, h('article.glass'), h('article.said')),
    h('div.langs', {role: 'group', 'aria-label': t('pick_lang')}, ...FIRST.map(c => h('button', {type: 'button', 'data-c': c, ...tongue(c), onclick: () => choose(c), title: langOf(c).en}, langOf(c).native)),
      h('button.more', {type: 'button', onclick: open.languages}, t('more', {n: S.setup.langs.length - FIRST.length})), h('button.pause', {type: 'button', 'aria-label': t('stop'), onclick: () => (stopped ? resume() : halt())}, icon('pause'))));
  bars = [...box.querySelectorAll('.bars s')]; box.open = open; ways(false);
  if (!S.setup.online) { $('.mic b', box).textContent = t('type'); $('.other .quiet', box).hidden = true; }   // without a key the big button is for typing
  queueMicrotask(() => {
    const land = $('.land', box); if (!sky) sky = new India(land, PLACES[S.lang] ?? 1); else { land.replaceWith(sky.box); sky.wake(); if (S.picked) sky.go(PLACES[S.lang] ?? 1); }
    if (!shows.length) fetch('/static/examples.json').then(r => r.json()).then(x => { shows = x; begin(); }).catch(() => heads()); else begin();
  });
  return box;
}
// the person's language and the office's, side by side: what is said here, and what comes out there
export function ways(again = true) {
  const row = box && $('.ways', box); if (!row) return; const at = S.setup.states.find(x => x.code === S.place), out = officeLang();
  const way = (what, small, code, words, onclick) => h('button', {type: 'button', 'data-do': what, 'aria-haspopup': 'dialog', onclick}, h('span', {}, small && h('small', {}, small), h('b', code ? tongue(code) : {}, words)), icon('down'));
  row.replaceChildren(way('mine', t('pick_lang'), S.lang, langOf(S.lang).native, () => box.open.languages()), icon('next'),
    way('office', out && (at ? t('office_in', {state: stateName(at)}) : t('pick_state')), out, out ? langOf(out).native : t('pick_state'), () => offices().then(x => x && setOffice(...x))));
  if (out) font(out); if (again && box.isConnected && shows.length && !busy && !ear) begin();
}
export function leave() { clearInterval(timer); ear?.off(); ear = null; busy = false; }

// the examples: real letters that Arzi wrote, one for each land --------------------------------------------------
function begin() {
  const here = sky?.place ?? 0, other = shows.filter(x => x.office_lang !== S.lang); turn = shows.indexOf(shows.find(x => x.office_lang === officeLang()) ?? other.find(x => x.place === here) ?? other[0]); show(false);
  clearInterval(timer); if (!officeLang() && !stopped && !calm.matches) timer = setInterval(() => { turn = (turn + 1) % shows.length; show(); }, 11000);
  $('.pause', box).hidden = !!officeLang() || calm.matches;
}
function halt() { stopped = true; clearInterval(timer); const p = $('.pause', box); p?.replaceChildren(icon('play')); p?.setAttribute('aria-label', t('listen')); }
function resume() { stopped = false; $('.pause', box).replaceChildren(icon('pause')); begin(); }
function show(fly = true) {
  const x = shows[turn]; if (!x || !box?.isConnected) return; const spoke = S.lang, text = t(x.key);
  if (fly && !S.picked) sky?.go(x.place); font(spoke); font(x.office_lang);
  const line = (l, i) => h('p', {}, i === x.mark ? h('mark', {}, l) : l);
  $('.glass', box).replaceChildren(h('header', {}, h('span', {}, t('example')), h('span', tongue(x.office_lang), langOf(x.office_lang).native)), h('div.letter', tongue(x.office_lang), !x.to.includes('[[') && h('p.to', {}, x.to), h('p.subj', {}, x.subject), ...x.lines.map(line)));
  $('.said', box).replaceChildren(h('small', {}, t('said')), h('p', tongue(spoke), text));
  $('.stagebox', box).animate?.([{opacity: 0}, {opacity: 1}], {duration: calm.matches ? 0 : 900, easing: 'ease-out'}); heads(x);
}
function heads(x) {
  const mine = S.lang, office = officeLang() ?? x?.office_lang ?? 'mr-IN', [a, b] = $('h1', box).children;
  const fill = (el, key, code) => { const [l, r] = t(key, {lang: '\u0000'}).split('\u0000'); el.replaceChildren(l, h('em', tongue(code), langOf(code).native), r ?? ''); };
  fill(a, 'hero1', mine); fill(b, 'hero2', office);
  fitter.disconnect(); for (const el of [a, b, a.parentElement]) fitter.observe(el);
  fit(); for (const l of box.querySelectorAll('.langs [data-c]')) l.setAttribute('aria-pressed', l.dataset.c === mine);
}
const LEAST = 30, fitter = new ResizeObserver(() => fit());                      // the text changes width when its font arrives
function fit() {                                                                // both lines at one size, each on one line where the screen allows it
  const h1 = box && $('h1', box); if (!h1?.isConnected) return; h1.style.fontSize = ''; h1.classList.add('one');
  const need = Math.max(...[...h1.children].map(x => x.offsetWidth)), have = h1.clientWidth, to = Math.floor(parseFloat(getComputedStyle(h1).fontSize) * have / need);
  if (need <= have) return;
  if (to >= LEAST) h1.style.fontSize = `${to}px`; else h1.classList.remove('one');
}
async function choose(code) { clearInterval(timer); await setLang(code, true); }                 // which redraws this screen

// speaking ------------------------------------------------------------------------------------------------------
const state = (name, words) => { box.dataset.state = name; $('.mic b', box).textContent = words; };
function said(text, lang) { $('.said', box).replaceChildren(h('small', {}, t('said')), h('p', tongue(lang), text)); }
function wave(level) { levels.push(Math.min(1, level * 7)); levels.shift(); sky?.level(level); bars.forEach((b, i) => { b.style.transform = `scaleY(${.10 + .90 * levels[i] * (1 - Math.abs(i - BARS / 2) / BARS)})`; }); }

async function press() {
  if (busy) return;
  if (ear) return finish();
  if (!S.setup.online) return typing();
  clearInterval(timer); hush();
  const mine = ear = new Ear({level: wave, words: x => said(x, S.lang), quiet: finish});
  state('open', t('wait'));
  try { await mine.open(S.picked ? S.lang : 'auto'); } catch { mine.off(); ear = null; state('idle', t('press')); toast(t('e_mic'), true); return typing(); }
  if (ear !== mine) return mine.off();
  state('hearing', t('listening')); $('.said', box).replaceChildren(h('small', {}, t('said')), h('p.hint', {}, t('finish')));
}
async function finish() {
  if (!ear) return; const mine = ear; ear = null; busy = true; state('waiting', t('wait')); wave(0);
  try { send(await mine.close()); } catch (e) { busy = false; state('idle', t('press')); oops(e); }
}
async function send({text, blob, name, key}) {
  if (!text && !blob) { busy = false; return state('idle', t('press')); }
  clearInterval(timer); $('.resend', box)?.remove(); busy = true; state('waiting', t('writing')); if (text) said(text, S.lang);
  const idle = () => { busy = false; if (box.isConnected) state('idle', t('press')); };
  await request('/api/ask', {key, ...(text ? {text} : {audio: [blob, name]})}, {
    lost: k => resend(() => send({text, blob, name, key: k})),
    heard: e => { said(e.text, e.lang); state('waiting', t('writing')); }, nothing: idle, case: id => { busy = false; box.open.work(id); },
    reply: e => { idle(); $('.glass', box).replaceChildren(h('header', {}, h('span', {}, 'Arzi')), h('div.letter', tongue(e.lang), h('p', {}, e.text))); }});
  idle();
}
function resend(again) {                                                       // nothing has to be said or photographed twice
  if (!box?.isConnected) return; $('.resend', box)?.remove(); $('.other', box).before(h('div.resend', {}, button('btn sun', 'back', t('again'), again)));
}
export function say(text) { send({text}); }
export function listen() { if (!box?.isConnected || busy || ear) return; if ($('.typed', box).hidden) press(); else $('textarea', box).focus(); }   // the laptop app's shortcut
function typing() { const f = $('.typed', box), open = f.hidden; f.hidden = !open; $('.askbar', box).hidden = open && true; $('.other .quiet', box).replaceChildren(icon(open ? 'mic' : 'keys'), h('span', {}, t(open ? 'speak' : 'type'))); if (open) $('textarea', f).focus(); }

// a photo of a notice ---------------------------------------------------------------------------------------------
export async function notice(file, key) {
  if (busy) return; busy = true; $('.resend', box)?.remove(); clearInterval(timer);
  if (box?.isConnected) { state('waiting', t('reading_any')); const src = /^image\//.test(file.type) ? URL.createObjectURL(file) : null; $('.glass', box).replaceChildren(h('header', {}, h('span', {}, t('reading_any')), h('span', {}, t('not_kept'))), src ? h('div.scan', {}, h('img', {src, alt: ''})) : ''); $('.said', box).replaceChildren(); }
  const idle = () => { busy = false; if (box?.isConnected) { state('idle', t('press')); show(false); } };
  await readNotice(file, {nothing: idle, lost: k => resend(() => notice(file, k)), reply: e => { idle(); ask(() => h('p.told2', tongue(e.lang), e.text)); }, receipt: e => { idle(); belongs(e); }, case: id => { busy = false; box.open.work(id); }}, key); busy = false;
}

// a receipt: which paperwork is it for? Then the usual dialog, filled in, for the person to check
function belongs(d) {
  ask(end => h('div', {}, h('h2', {}, t('rc_which')), h('div.kinds', {}, ...d.cases.map(c => h('button', {type: 'button', onclick: () => end(c.id)}, h('b', tongue(c.lang), c.title), c.who && h('small', {}, c.who))))))
    .then(async id => { if (!id) return; try { if (!cases.get(id)?.letter) await fetchCase(id); box.open.work(id); setTimeout(() => submitted(cases.get(id), d.number, d.date), 250); } catch (e) { oops(e); } });
}
async function kinds() {                                                       // everything that Arzi has checked steps for
  let all; try { all = (await api(`/api/setup?lang=${S.lang}`)).services; } catch (e) { return oops(e); }
  const x = await ask(end => h('div', {}, h('h2', {}, t('kinds')), h('button.day1.film', {type: 'button', onclick: () => end('film')}, icon('play'), h('b', {}, t('howto'))), h('div.kinds', {}, ...all.map(s => h('button', {type: 'button', onclick: () => end(s.title)}, h('b', {}, s.title))))));
  if (x === 'film') return howto();
  if (!x) return; if ($('.typed', box).hidden) typing(); const f = $('textarea', box); f.value = `${x}. `; f.focus();
}

// a short film of the real screens, with a line for each part in the person's language, and a voice where there is one
async function howto() {
  const {starts, voices} = await fetch('/static/howto.json').then(r => r.json()).catch(() => ({starts: [], voices: []})), line = h('p.line2', {...tongue(S.lang), 'aria-live': 'polite'});
  const say = voices.includes(S.lang) ? new Audio(`/static/howto-${S.lang}.m4a`) : null, tell = () => { const i = starts.findLastIndex(x => x <= film.currentTime); if (i >= 0 && line.textContent !== t(`hw${i + 1}`)) line.textContent = t(`hw${i + 1}`); };
  const film = h('video', {src: '/static/howto.mp4', controls: true, playsinline: true, muted: true, preload: 'auto', ontimeupdate: tell, onplay: () => { hush(); if (say) { say.currentTime = film.currentTime; say.play().catch(() => {}); } }, onpause: () => say?.pause(), onseeked: () => { if (say) say.currentTime = film.currentTime; }});
  tell(); const shown = ask(() => h('div.film1', {}, h('h2', {}, t('howto')), film, line)); film.play().catch(() => {}); await shown; film.pause();
}

// examples that open at once: whole results that Arzi made before, so they need no credit ---------------------------
async function open1(name) { if (busy) return; busy = true; try { const c = put(await api(`/api/examples/${name}?lang=${S.lang}`, null, 'POST')); box.open.clock(c.id); } catch (e) { oops(e); } finally { busy = false; } }
async function example_day() { try { await api(`/api/examples/day?lang=${S.lang}`, null, 'POST'); location.hash = '#/work'; } catch (e) { oops(e); } }
function examples() {
  const own = {answer: ['rp_title', 'sample-reply.jpg'], notice: ['n_title', 'sample-notice.jpg']};
  ask(end => h('div.shows', {}, h('h2', {}, t('ex_open')), h('button.day1', {type: 'button', onclick: () => end('day')}, icon('person'), h('b', {}, t('h_day'))), h('div', {}, ...Object.entries(own).map(([k, [title, pic]]) => h('button.pic', {type: 'button', onclick: () => end(k)}, h('img', {src: `/static/${pic}`, alt: ''}), h('b', {}, t(title)))),
    ...shows.map(x => h('button', {type: 'button', onclick: () => end(x.key)}, h('b', {}, t(x.key)), h('small', {}, `${langOf(x.said.lang).native}, ${langOf(x.office_lang).native}`)))))).then(k => k && (k === 'day' ? example_day() : open1(k)));
}

