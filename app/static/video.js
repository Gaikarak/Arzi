// Hear a video in your language: choose a short video, wait while it gets a new voice, then watch, save or send it.
import {S, $, h, t, api, icon, button, tongue, langOf, oops, toast, Fail} from '/static/core.js';
import {hush} from '/static/voice.js';

const MOST = 60, EVERY = 5000, LARGEST = 80 * 1024 * 1024;
let box, turn = 0, file = null, links = [], want = null;                       // turn: which visit to this screen is asking, so an older one stops

export function video(given) {
  leave(); want = S.setup.video.includes(want) ? want : S.setup.video.includes(S.lang) ? S.lang : 'hi-IN';
  box = h('section.table.film2'); const mine = turn;
  if (given) choose(given); else { start(); if (S.setup.video.length) api('/api/video').then(x => { if (x && x.state !== 'failed' && mine === turn && !file) follow(x); }).catch(() => {}); }   // one that is still being made, or was made today
  return box;
}
export function leave() { turn++; file = null; links.splice(0).forEach(URL.revokeObjectURL); }
const link = blob => { const url = URL.createObjectURL(blob); links.push(url); return url; };
const show = (...kids) => box.replaceChildren(h('h1', {}, t('v_title')), ...kids);
const stay = () => h('p.stay', {}, icon('shield'), h('span', {}, t('v_safe')));

function start() {
  const pick = h('input', {type: 'file', accept: 'video/mp4,video/quicktime,video/*', hidden: true, onchange: e => e.target.files[0] && choose(e.target.files[0])});
  if (!S.setup.video.length) return show(h('p.lead', {}, t('e_key')));
  show(h('p.lead', {}, t('v_about')), pick, h('div.row', {}, button('btn strong', 'play', t('v_pick'), () => pick.click())), h('p.mute', {}, t('v_rule')), stay());
}

async function choose(f) {
  const mine = ++turn; hush(); if (f.size > LARGEST) { start(); return toast(t('v_long'), true); }
  const film = h('video', {src: link(f), controls: true, playsinline: true, preload: 'metadata'});
  const long = await new Promise(done => { film.onloadedmetadata = () => done(film.duration); film.onerror = () => done(0); });
  if (mine !== turn) return;
  if (long > MOST + 1) { start(); return toast(t('v_long'), true); }             // the server measures again, and has the last word
  file = f; const into = h('select', {onchange: e => { want = e.target.value; name(); }}, ...S.setup.video.map(c => h('option', {value: c, selected: c === want}, langOf(c).native)));
  const go = button('btn strong', 'speaker', ' ', () => send(go)), name = () => { $('span', go).textContent = t('v_go', {lang: langOf(want).native}); }; name();
  show(long ? film : h('p.mute', {}, f.name), h('label.field', {}, t('v_lang'), into), h('div.row', {}, go, button('btn', 'back', t('back'), () => { leave(); start(); })), stay());
}

async function send(go) {
  const mine = turn, form = new FormData(); form.set('film', file); form.set('lang', want); go.disabled = true; $('span', go).textContent = t('wait');
  try { const x = await api('/api/video', form); if (mine === turn) follow(x); } catch (e) { if (mine !== turn) return; oops(e); go.disabled = false; $('span', go).textContent = t('v_go', {lang: langOf(want).native}); }
}

async function follow(x) {
  const mine = turn, bar = h('progress', {max: 100, 'aria-label': t('v_work')}); let missed = 0;
  show(h('p.lead', {role: 'status'}, t('v_work')), bar, h('p.mute', {}, t('v_leave')));
  for (;;) {
    if (mine !== turn) return;
    if (x.state === 'ready') return ready(x, mine);
    if (x.state === 'failed') { start(); return toast(t('v_bad'), true); }
    if (x.progress) bar.value = x.progress;
    await new Promise(r => setTimeout(r, EVERY)); if (mine !== turn) return;
    try { x = await api(`/api/video/${x.id}`); missed = 0; } catch (e) { if (mine !== turn) return; if (e.code === 'no_video' || ++missed > 5) { start(); return oops(e); } }
  }
}

async function ready(x, mine) {
  let blob; try { const r = await fetch(`/api/video/${x.id}/file`); if (!r.ok) throw new Fail('failed'); blob = await r.blob(); } catch (e) { if (mine === turn) { start(); oops(e); } return; }
  if (mine !== turn) return;
  const made = new File([blob], `Arzi ${langOf(x.lang).en}.mp4`, {type: 'video/mp4'}), url = link(made), can = navigator.canShare?.({files: [made]});
  show(h('p.lead', {role: 'status'}, t('v_ready')), h('video', {src: url, controls: true, playsinline: true, ...tongue(x.lang)}), h('p.checkit', {}, t('v_note')),
    h('div.row', {}, can && button('btn strong', 'share', t('s_share'), () => navigator.share({files: [made]}).catch(e => { if (e.name !== 'AbortError') oops(e); })),
      h('a.btn', {class: `btn${can ? '' : ' strong'}`, href: url, download: made.name}, icon('save'), h('span', {}, t('save'))), h('a.btn', {href: '#/'}, icon('mic'), h('span', {}, t('say_new'))), button('btn', 'play', t('v_pick'), () => { leave(); start(); })));
}
