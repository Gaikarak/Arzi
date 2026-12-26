// Starts Arzi in the browser: which screen is showing, the language, photos dropped on the page, and reminders.
import {S, $, $$, h, t, api, setLang, setPlace, remembered, langOf, tongues, toast, day} from '/static/core.js';
import * as talk from '/static/talk.js';
import * as sheet from '/static/sheet.js';
import * as clock from '/static/clock.js';
import * as counter from '/static/counter.js';
import {take as taking} from '/static/people.js';
import {table} from '/static/scan.js';
import {video, leave as unwatch} from '/static/video.js';
import {cases, fetchCase} from '/static/work.js';
import {desk, look, tell} from '/static/desk.js';

const main = $('#main'); let screen = null, dropped = null;                    // dropped: a video put on the page, for its own screen
const go = {work: id => { location.hash = `#/work/${id}`; }, clock: id => { if (location.hash === `#/work/${id}`) route(); else location.hash = `#/work/${id}`; }, list: () => { location.hash = '#/work'; }, languages};

async function route() {
  unwatch(); const [, view, id, part] = location.hash.split('/'), alone = {take: () => taking(id), scan: table, video: () => { const f = dropped; dropped = null; return video(f); }}[view]; if (alone) { screen?.leave?.(); screen = null; document.body.dataset.view = view; main.replaceChildren(alone()); $$('[data-nav]').forEach(a => a.removeAttribute('aria-current')); scrollTo(0, 0); return; }
  let c = id && cases.get(id);
  if (id && !c) { try { c = await fetchCase(id); } catch { return go.list(); } }
  screen?.leave?.(); const which = view === 'work' ? (part === 'counter' && c.letter ? 'counter' : id && (part === 'letter' || !(c.submitted || c.closed)) ? 'sheet' : 'work') : 'talk';
  document.body.dataset.view = which; screen = {talk, sheet, counter, work: clock}[which];
  main.replaceChildren(which === 'talk' ? talk.talk(go) : which === 'sheet' ? sheet.sheet(id, go) : which === 'counter' ? counter.counter(id, go) : clock.clock(id, go));
  $$('[data-nav]').forEach(a => a.toggleAttribute('aria-current', a.dataset.nav === (which === 'talk' ? 'talk' : 'work'))); scrollTo(0, 0);
  document.title = which === 'talk' ? 'Arzi' : `${c?.title ?? t('nav_work')} | Arzi`; look(); if (desk) remind();
}

function languages() { tongues().then(code => code && setLang(code, true)); }
function places() {
  const s = $('#place'); s.replaceChildren(h('option', {value: ''}, t('pick_state')), ...S.setup.states.map(x => h('option', {value: x.code, selected: x.code === S.place}, t(`state_${x.code}`) || x.name))); s.setAttribute('aria-label', t('pick_state'));
  $('#lang span').textContent = langOf(S.lang).native; $('#lang').setAttribute('aria-label', `${t('pick_lang')}: ${langOf(S.lang).en}`);
}

// a reminder rings here while Arzi is open, also in the desktop app when its window is closed; the calendar file covers the rest
const rung = new Set((() => { try { return JSON.parse(localStorage.getItem('arzi-rung') ?? '[]'); } catch { return []; } })());
async function remind() {
  let all; try { all = await api('/api/cases'); } catch { return; } tell(all); const now = Date.now(), due = [];
  for (const b of all.filter(x => !x.closed)) {
    if (b.submitted && b.clock.late && !b.next) due.push([`${b.id}:late`, b.title, t(b.clock.official ? 'late' : 'answered'), b.id]);
    if (b.notice_by && !b.submitted) { const left = Math.ceil((new Date(`${b.notice_by}T23:59`) - now) / 864e5); if (left >= 0 && left <= 2) due.push([`${b.id}:by${left}`, b.title, `${t('n_by')}: ${day(b.notice_by)}`, b.id]); }
    for (const x of b.plans ?? []) if (new Date(x.at) <= now && now - new Date(x.at) < 864e5) due.push([`${b.id}:${x.at}`, x.do, b.title, b.id]);
  }
  for (const [key, what, body, id] of due) {
    const who = all.find(b => b.id === id).who, title = who ? `${who}: ${what}` : what; if (rung.has(key)) continue; rung.add(key); try { localStorage.setItem('arzi-rung', JSON.stringify([...rung].slice(-200))); } catch { /* private window */ }
    toast(`${title}. ${body}`); if ('Notification' in window && Notification.permission === 'granted') { const n = new Notification(title, {body, icon: '/static/icon-192.png', tag: key}); n.onclick = () => { desk?.show(); focus(); go.work(id); }; }
  }
}

async function start() {
  try { S.setup = await api('/api/setup'); } catch { await setLang('en-IN'); $('#main').replaceChildren(h('div.down', {}, h('p', {}, t('e_net') || 'No connection. Check the internet and try again.'), h('button.btn.strong', {type: 'button', onclick: () => location.reload()}, t('again') || 'Try again'))); return; }
  await setLang(...remembered()); places(); $('.top a[href="/line"]').hidden = !S.setup.line;                              // no call button before calls are set up
  addEventListener('hashchange', () => { $$('dialog[open]').forEach(d => d.dataset.at !== location.hash && d.close()); route(); }); addEventListener('lang', () => { places(); route(); }); addEventListener('place', places);
  $('#lang').onclick = languages; $('#place').onchange = e => setPlace(e.target.value);
  $('#photo').onchange = e => { const f = e.target.files[0]; e.target.value = ''; if (f) take(f); };
  for (const x of ['dragover', 'drop']) addEventListener(x, e => { if (![...e.dataTransfer?.types ?? []].includes('Files')) return; e.preventDefault(); document.body.classList.toggle('dropping', x === 'dragover'); if (x === 'drop' && e.dataTransfer.files[0]) take(e.dataTransfer.files[0]); });
  addEventListener('dragleave', e => { if (!e.relatedTarget) document.body.classList.remove('dropping'); });
  desk?.on(x => { if (x.do === 'talk') { location.hash = '#/'; setTimeout(talk.listen, 60); } else if (x.do === 'open') location.hash = `#/work${x.id ? `/${x.id}` : ''}`; else if (x.do === 'notice') take(new File([x.bytes], 'notice', {type: x.type})); else toast(t('e_big'), true); });
  await route(); setInterval(remind, 60000); setTimeout(remind, 4000);
}
async function take(file) {
  if (/^video\//.test(file.type)) { dropped = file; if (location.hash === '#/video') route(); else location.hash = '#/video'; return; }
  if (document.body.dataset.view !== 'talk') { location.hash = '#/'; await new Promise(r => setTimeout(r, 60)); } talk.notice(file);
}
start();
