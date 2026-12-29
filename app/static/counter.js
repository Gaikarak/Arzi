// At the counter: one phone between the person and the officer. Each side shows everything in its own language.
import {S, $, h, t, icon, button, tongue, officeLang, toast, oops, api, clockTime, font, ask} from '/static/core.js';
import {Ear, play, hush} from '/static/voice.js';
import {cases, act} from '/static/work.js';
import {submitted} from '/static/sheet.js';

let box, id, go, theirs, theirWords, talk, ready, ear, busy, turned = false;
const mine = () => cases.get(id).lang, side = who => $(`.side.${who}`, box);

export function counter(caseId, open) {
  [id, go, talk, ready, ear, busy] = [caseId, open, [], [], null, false]; const c = cases.get(id);
  theirs = c.office_lang !== c.lang ? c.office_lang : officeLang() ?? c.office_lang; box = h('section.counter'); font(theirs); font(c.lang);
  draw(); load(); return box;
}
export function leave() { hush(); ear?.m.off(); ear = null; }

async function load() {                                                        // the officer's side speaks the officer's language, buttons too
  const code = theirs; font(code); theirWords = null;
  const [words, d] = await Promise.all([fetch(`/static/text/${code}.json`).then(r => r.json()).catch(() => ({})), api(`/api/cases/${id}/counter?desk=${code}`).catch(e => { oops(e); return {phrases: []}; })]);
  if (code !== theirs || !box.isConnected) return; theirWords = words; ready = d.phrases; draw();
}
const their = key => theirWords?.[key] ?? '';

function draw() {
  const c = cases.get(id), voice = S.setup.online;
  const lines = who => h('ol', {'aria-live': 'polite'}, ...talk.map(x => h('li', {class: x.who === who ? 'own' : 'other'}, h('span', {}, x.who === who ? x.said : x.shown), x.doubt && x.who !== who && h('small', {}, who === 'desk' ? their('doubt') : t('doubt')))));
  const mic = who => voice && h('button.talkkey', {type: 'button', onclick: () => press(who)}, h('i', {}, icon('mic')), h('b', {}, who === 'desk' ? their('press') : t('press')));
  box.classList.toggle('turned', turned);
  box.replaceChildren(
    h('header', {}, h('a.back2', {href: `#/work/${id}/letter`, 'aria-label': t('back')}, icon('back')), h('h1', {}, t('counter')),
      h('label', {}, h('span', {}, t('ct_lang')), h('select', {onchange: e => { theirs = e.target.value; talk = []; draw(); load(); }}, ...S.setup.langs.map(l => h('option', {value: l.code, selected: l.code === theirs}, l.native)))),
      button('btn turn', 'turn', t('ct_turn'), () => { turned = !turned; box.classList.toggle('turned', turned); }, {'aria-label': t('ct_turn')}), button('btn sun', 'check', t('ct_finish'), finish)),
    h('div.side.desk', tongue(theirs), h('div.said1', {}, talk.length ? lines('desk') : h('p.first', {}, their('ct_officer'))), mic('desk')),
    h('div.side.me', tongue(c.lang), h('div.said1', {}, talk.length ? lines('me') : h('p.first', {}, t('ct_intro'))),
      h('div.quick', {role: 'group', 'aria-label': t('ct_say')}, h('small', {}, t('ct_say')), h('div', {}, ...ready.map(p => h('button', {type: 'button', onclick: () => tell(p)}, p.mine)))),
      h('div.speak', {}, mic('me'), !voice && typed(), h('p.keep', {}, icon('shield'), t('ct_private')))));
  for (const o of box.querySelectorAll('.said1')) o.scrollTop = o.scrollHeight;
}
function typed() { return h('form.typed1', {onsubmit: e => { e.preventDefault(); const i = $('input', e.target), v = i.value.trim(); if (v) { i.value = ''; send('me', {text: v}); } }}, h('input', {type: 'text', 'aria-label': t('type'), placeholder: t('type')}), h('button.btn.sun', {type: 'submit'}, t('send'))); }

function tell(p) {                                                             // a ready sentence: nothing has to be translated
  hush(); talk.push({who: 'me', said: p.mine, shown: p.theirs, en: p.en}); draw();
  if (p.say) play(`/api/say/${p.say}`).catch(() => {});
}

const mark = (who, name, words) => { const s = side(who); if (!s) return; s.dataset.state = name; const b = $('.talkkey b', s); if (b && words) b.textContent = words; };
async function press(who) {
  if (busy) return;
  if (ear) { if (ear.who === who) finishTurn(); return; }
  hush(); const say = key => (who === 'desk' ? their(key) : t(key)), lang = who === 'desk' ? theirs : mine();
  const m = new Ear({quiet: finishTurn, words: x => { const s = side(who); let p = $('.now', s); if (!p) { p = h('p.now', {}); $('.said1', s).append(p); } p.textContent = x; p.scrollIntoView({block: 'nearest'}); },
    level: v => { const i = side(who) && $('.talkkey i', side(who)); if (i) i.style.boxShadow = `0 0 0 ${Math.min(22, v * 160)}px #ffb51c47`; }});
  ear = {m, who}; mark(who, 'open', say('wait'));
  try { await m.open(lang); mark(who, 'hearing', say('listening')); } catch { m.off(); ear = null; mark(who, '', say('press')); toast(t('e_mic'), true); }
}
async function finishTurn() {
  if (!ear) return; const {m, who} = ear; ear = null; busy = true; mark(who, 'waiting', who === 'desk' ? their('wait') : t('wait'));
  try { const got = await m.close(); await send(who, got.text ? {text: got.text} : {audio: [got.blob, got.name]}); } catch (e) { oops(e); } finally { busy = false; if (box.isConnected) draw(); }
}
async function send(who, what) {
  const f = new FormData(); f.set('who', who); f.set('desk', theirs); for (const [k, v] of Object.entries(what)) Array.isArray(v) ? f.set(k, ...v) : f.set(k, v);
  try { const d = await api(`/api/cases/${id}/counter`, f); talk.push(d); draw(); if (d.say) play(`/api/say/${d.say}`).catch(() => {}); } catch (e) { oops(e); }
}

async function finish(e) {                                                     // what the officer said becomes the next steps
  leave(); const back = () => { location.hash = `#/work/${id}/letter`; };
  if (!talk.some(x => x.who === 'desk')) return back();
  const b = e.currentTarget; b.disabled = true; $('span', b).textContent = t('wait');
  let d; try { d = await act(id, '/counter/done', {talk: talk.slice(-80).map(x => ({who: x.who, en: x.en}))}); } catch (x) { oops(x); return draw(); }
  const c = cases.get(id), steps = c.steps.filter(x => x.desk && !x.done).slice(0, d.told); back();
  if (d.told) await ask(end => h('div.told', tongue(c.lang), h('h2', {}, t('ct_told')), h('ol', {}, ...steps.map(x => h('li', {}, h('b', {}, x.do), x.at && h('small', {}, icon('bell'), clockTime(x.at))))),
    h('div.row', {}, button('btn strong', 'check', t('close'), () => end(true)), steps.some(x => x.at) && h('a.btn', {href: `/api/cases/${id}/reminder.ics`, download: 'arzi-reminder.ics'}, icon('calendar'), h('span', {}, t('calendar'))))));
  else if (!d.accepted) toast(t('ct_nothing'));
  if (d.accepted && !c.submitted) submitted(c, d.given);
}
