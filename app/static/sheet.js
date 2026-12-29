// One application: what to do today, and the letter in two languages with every line tied to its twin.
import {S, $, $$, h, t, api, icon, button, tongue, langOf, toast, oops, ask, day, clockTime, font} from '/static/core.js';
import {Ear, play, hush} from '/static/voice.js';
import {cases, act, request, fetchCase, put, smallPhoto, watch, writeAgain} from '/static/work.js';
import {desk} from '/static/desk.js';
import {whose} from '/static/people.js';
import {papers} from '/static/scan.js';

const BLANK = /\[\[([^\]]*)\]\]/g, wide = matchMedia('(min-width: 1080px)');
let box, id, go, active = null, reading = 0, ear = null, opening = null, side = 0, fresh = [], stale = false, saving = Promise.resolve();

export function sheet(caseId, open) {
  [id, go, active, side, fresh] = [caseId, open, null, 0, []]; box = h('section.sheet');
  draw(); if (!cases.get(id)?.letter && !cases.get(id)?.busy?.letter) fetchCase(id).then(() => watch(caseId)).catch(e => { oops(e); go.list(); });
  return box;
}
export function leave() { quiet(); ear?.off(); opening?.off(); ear = opening = null; }
async function hears(m, lang) {                                                // one microphone at a time, and none after the person has left
  if (opening) return false; opening = m;
  try { await m.open(lang); return !m.over; } catch { m.off(); toast(t('e_mic'), true); return false; } finally { if (opening === m) opening = null; }
}
const C = () => cases.get(id), mine = () => C().letter?.copies.length - 1;

addEventListener('case', e => {
  if (!box?.isConnected || e.detail.id !== id) return; const k = e.detail.kind;
  if ($('.line[contenteditable], .fill:not(.kept)', box) && k === 'all') { stale = true; return; }   // drawn when they have finished typing
  draw();
});
addEventListener('resize', () => box?.isConnected && ribbon());

function draw() {
  const c = C(); if (!c) return box.replaceChildren(h('div.waiting', {}, h('p', {}, t('wait'))));
  stale = false; const spot = $('.sheet .bar input', box)?.value; font(c.lang); font(c.office_lang);
  box.replaceChildren(...[head(c), c.sample && h('p.sampled', {}, t('ex_note')), h('div.bench', {}, h('aside', {}, ...today(c)), h('div.main', {}, c.notice && notice(c), (c.letter || writing(c)) ? pair(c) : c.missing && unwritten(c), c.letter && empty(c), c.letter && bar(c), papers(c), how(c)))].filter(Boolean));
  if (spot) $('.bar input', box).value = spot;
  requestAnimationFrame(ribbon);
}

const writing = c => c.busy?.letter || (c.writing && !c.letter && (!c.notice || c.words?.length > 1));
const unwritten = c => h('div.unwritten', {}, h('p', {}, t('e_failed')), button('btn strong', 'paper', t('again'), () => writeAgain(c.id)));   // it failed on the way; the words are saved

function head(c) {
  const l = c.letter, to = l && l.copies[mine()].to, voice = l && l.copies.findLastIndex(x => langOf(x.lang).voice);
  return h('div.head', {},
    h('div', {}, h('h1', tongue(c.lang), c.title), h('p', tongue(c.lang), to ?? (c.notice ? c.notice.from_mine || c.notice.from : '')), whose(c)),
    l && h('div.does', {}, voice >= 0 && button('btn listen', reading ? 'stop' : 'speaker', t(reading ? 'stop' : 'listen'), () => (reading ? quiet() : aloud(voice))),
      h('a.btn', {href: `https://wa.me/?text=${encodeURIComponent(plain(c))}`, target: '_blank', rel: 'noopener'}, icon('share'), h('span', {}, t('whatsapp'))), desk && button('btn pdf', 'save', t('d_pdf'), () => paper(c, true)), h('a.btn', {href: `#/work/${c.id}/counter`}, icon('two'), h('span', {}, t('counter'))), button('btn strong', 'print', t('print'), () => paper(c))));
}
export const words = s => s.replace(BLANK, (_, b) => `________ (${b})`);
const plain = c => c.letter.copies.map(x => [`${x.labels.to}: ${x.to}`, `${x.labels.subject}: ${x.subject}`, x.labels.greeting, ...x.lines.map(l => l.text), `${x.labels.date}:            ${x.labels.sign}:`].filter(Boolean).map(words).join('\n\n')).join('\n\n----------\n\n');

// today -----------------------------------------------------------------------------------------------------------
function today(c) {
  if ((c.busy?.answer || c.writing) && !c.steps?.length) return [h('div.today', {}, h('small', {}, t(c.service === 'application' && !c.notice && S.setup.finds ? 'looking' : 'today')), h('div.bones', {}, h('s'), h('s'), h('s')))];
  const steps = c.steps ?? [], i = steps.findIndex(x => !x.done), x = steps[i], sent = c.submitted;
  if (!steps.length && c.missing) return c.letter ? [unwritten(c)] : [];
  const submit = !sent && c.letter && button(i < 0 ? 'btn sun' : 'btn wide', 'check', t('i_submitted'), () => submitted(c));
  return [
    h('div.today', tongue(c.lang), h('small', {}, t('today')), x ? [h('h2', {}, x.do), (x.why || x.minutes) && h('p', {}, x.why, x.why && x.minutes ? ' ' : '', x.minutes ? h('span', {}, t('minutes', {n: x.minutes})) : ''), x.at && h('p.at', {}, icon('bell'), clockTime(x.at)),
      h('div.row', {}, button('btn sun', 'check', t('done'), () => tick(i, true)), button('btn line', 'split', t('smaller'), e => smaller(e, i)), button('btn line', 'bell', t('remind'), () => plan(c, i)))] : [h('h2', {}, sent ? t('submitted_on', {date: day(sent)}) : t('i_submitted')), h('div.row', {}, sent ? button('btn sun', 'calendar', t('happened'), () => go.clock(id)) : submit)]),
    steps.length > 1 && h('section.all', tongue(c.lang), h('h3', {}, t('steps')), h('ol', {}, ...steps.map((s, k) => h('li', {class: k === i ? 'now' : ''}, h('label', {}, h('input', {type: 'checkbox', checked: !!s.done, onchange: e => tick(k, e.target.checked)}), h('span', {}, s.do, s.at && h('small', {}, clockTime(s.at)))))))),
    c.found && h('p.foundnow', {}, icon('globe'), h('span', {}, t('found1'))),
    ...(c.sources ?? []).slice(0, 2).map(u => { const link = typeof u === 'string' ? u : u.url; return h('p.src', {}, h('a', {href: link, target: '_blank', rel: 'noopener'}, t('source', {site: new URL(link).hostname.replace(/^www\./, '')}))); }),
    x && submit].flat();
}
async function tick(i, done) { try { await act(id, `/steps/${i}`, {done}); } catch (e) { oops(e); } }
async function smaller(e, i) { const b = e.currentTarget; b.disabled = true; try { if ((await act(id, `/steps/${i}/smaller`, null).catch(x => { throw x; })).same) toast(t('same')); } catch (x) { oops(x); } finally { b.disabled = false; } }

const site = u => new URL(u).hostname.replace(/^www\./, '');
export function submitted(c, given = '', on = '') {                            // given and on: the number and the day, when the office or a photo has told them
  ask(end => {
    const iso = n => { const d = new Date(Date.now() - n * 864e5); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); }, other = h('input', {type: 'date', max: iso(0), min: iso(364), 'aria-label': t('other_day')}), receipt = h('input', {type: 'text', maxlength: 60, autocomplete: 'off', value: given}); let when = iso(0);
    const note = h('p.checkit', {hidden: true, role: 'status'}, t('snap_ok')), snap = S.setup.online && button('btn snapit', 'photo', t('snap'), () => {
      const file = h('input', {type: 'file', accept: 'image/*,application/pdf', hidden: true}); snap.after(file); file.onchange = async () => {
        file.remove(); if (!file.files[0]) return; const w = $('span', snap); snap.disabled = true; w.textContent = t('reading_any');
        try { const f = new FormData(); f.set('image', await smallPhoto(file.files[0]), 'receipt'); read(await api(`/api/cases/${c.id}/receipt`, f)); } catch (e) { oops(e); } finally { snap.disabled = false; w.textContent = t('snap'); }
      }; file.click();
    });
    const read = d => { if (d.number) receipt.value = d.number; if (d.date) { other.value = d.date; pick(d.date); } note.hidden = false; };
    const pick = v => { when = v; $$('.pick button', form).forEach((b, k) => b.setAttribute('aria-pressed', [iso(0), iso(1)][k] === v)); }, form = h('form', {onsubmit: e => { e.preventDefault(); end({date: when, receipt: receipt.value}); }},
      h('h2', {}, t('when_submitted')), h('div.pick', {}, h('button', {type: 'button', 'aria-pressed': 'true', onclick: () => pick(iso(0))}, t('today')), h('button', {type: 'button', 'aria-pressed': 'false', onclick: () => pick(iso(1))}, t('yesterday')), h('label', {}, t('other_day'), other)), h('label.field', {}, t('receipt'), receipt), snap, note, h('button.btn.strong', {type: 'submit'}, t('save')));
    other.onchange = () => other.value && pick(other.value); if (on) read({date: on, number: given}); return form;
  }).then(async v => { if (!v) return; try { await act(c.id, '/submitted', v); go.clock(c.id); } catch (e) { oops(e); } });
}
function plan(c, i) {
  let talk = null; ask(end => {
    const at = h('input', {type: 'datetime-local', 'aria-label': t('when')}), say = h('input', {type: 'text', placeholder: t('when_hint'), 'aria-label': t('when_hint')});
    const set = async more => { const f = new FormData(); f.set('step', i); for (const [k, v] of Object.entries(more)) Array.isArray(v) ? f.set(k, ...v) : f.set(k, v); try { end(await act(id, '/plan', f)); } catch (e) { oops(e); } };
    const mic = S.setup.online && button('btn sun', 'mic', t('press'), async e => { const b = e.currentTarget, w = $('span', b); if (talk) { const m = talk; talk = null; w.textContent = t('wait'); const got = await m.close(); await set(got.text ? {text: got.text} : {audio: [got.blob, got.name]}); w.textContent = t('press'); return; }
      const m = new Ear({words: x => { say.value = x; }, quiet: () => talk && b.click()}); if (await hears(m, c.lang)) { talk = m; w.textContent = t('listening'); } });
    return h('form', {onsubmit: e => { e.preventDefault(); if (at.value) set({at: at.value}); else if (say.value.trim()) set({text: say.value.trim()}); }}, h('h2', {}, t('when')), h('p', {}, c.steps[i].do), mic, h('label.field', {}, S.setup.online ? say : null), h('label.field', {}, at), h('button.btn.strong', {type: 'submit'}, t('save')));
  }).then(done => { talk?.off(); opening?.off(); talk = null; if (!done) return; const x = done.steps[i]; toast(clockTime(x.at)); if ('Notification' in window && Notification.permission === 'default') Notification.requestPermission(); ask(() => h('div', {}, h('h2', {}, clockTime(x.at)), h('p', {}, x.do), h('a.btn.strong', {href: `/api/cases/${id}/reminder.ics`, download: 'arzi-reminder.ics'}, icon('calendar'), h('span', {}, t('calendar'))))); });
}

// the two copies --------------------------------------------------------------------------------------------------
function pair(c) {
  const l = c.letter, two = l ? l.copies : [{lang: c.office_lang}, ...(c.lang !== c.office_lang ? [{lang: c.lang}] : [])];
  const top = (x, n) => h('header', {}, n === 0 && l ? h('select', {'aria-label': t('for_office'), onchange: e => office(e.target.value)}, ...S.setup.langs.map(k => h('option', {value: k.code, selected: k.code === x.lang}, k.native))) : h('b', tongue(x.lang), langOf(x.lang).native), h('span', {}, t(n === 0 ? 'for_office' : 'for_you')));
  return h('section.pair', {'data-n': two.length, 'data-side': side},
    two.length > 1 && h('div.tabs', {role: 'group'}, ...two.map((x, n) => h('button', {type: 'button', 'aria-pressed': n === side, onclick: () => { side = n; $('.pair', box).dataset.side = n; $$('.tabs button', box).forEach((b, k) => b.setAttribute('aria-pressed', k === n)); }}, langOf(x.lang).native))),
    ...two.map((x, n) => h('div.copy', {}, top(x, n), h('article.page', {...tongue(x.lang), 'data-copy': n}, ...(l ? page(x, n) : [h('div.bones', {}, ...Array.from({length: 7}, () => h('s')))])))),
    c.format && h('p.follows', {}, icon('check'), (() => { const [a, b] = t('follows', {site: '\u0000'}).split('\u0000'); return h('span', {}, a, h('a', {href: c.format.url, target: '_blank', rel: 'noopener', dir: 'ltr'}, site(c.format.url)), b ?? ''); })()),
    (() => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); s.setAttribute('class', 'rib'); s.setAttribute('aria-hidden', 'true'); return s; })());
}
function page(x, n) {
  const line = (lid, text, cls = '', doubt = false) => h(`p.line${cls}`, {'data-id': lid, tabindex: 0, class: `line${cls.replaceAll('.', ' ')}${doubt ? ' doubt' : ''}${fresh.includes(lid) ? ' fresh' : ''}`, title: doubt ? t('doubt') : null, onpointerenter: e => e.pointerType === 'mouse' && link(lid), onfocus: () => link(lid), onclick: e => tap(e, n, lid), onkeydown: e => { if (e.key === 'Enter' && !e.currentTarget.isContentEditable && e.target === e.currentTarget) { e.preventDefault(); edit(e.currentTarget, n, lid); } }}, h('span.ink', {}, ...ink(text, n, lid)));
  return [h('div.addr', {}, h('span', {}, x.labels.to), line('to', x.to), n === mine() && C().letter.guess && h('small.guess', {}, t('guess'))), h('div.addr', {}, h('span', {}, x.labels.subject), line('subject', x.subject, '.subj')), h('p.greet', {}, x.labels.greeting), ...x.lines.map(l => line(l.id, l.text, '', l.doubt)), h('div.sig', {}, h('span', {}, x.labels.date), h('span', {}, x.labels.sign))];
}
function ink(text, n, lid) {
  const out = []; let at = 0, k = 0;
  for (const m of text.matchAll(BLANK)) { const which = k++; out.push(text.slice(at, m.index), h('button.blank', {type: 'button', onclick: e => { e.stopPropagation(); fill(e.currentTarget, n, lid, which); }}, m[1])); at = m.index + m[0].length; }
  return [...out, text.slice(at)];
}
const textOf = (n, lid, c = C()) => { const x = c.letter.copies[n]; return lid === 'to' ? x.to : lid === 'subject' ? x.subject : x.lines.find(l => l.id === lid)?.text ?? ''; };

function link(lid) { if (reading || $('.line[contenteditable]', box)) return; active = lid; ribbon(); }
function ribbon() {
  const p = $('.pair', box), r = p && $('.rib', p); if (!r) return;
  $$('.line', p).forEach(x => x.classList.toggle('on', x.dataset.id === active)); const [a, b] = $$('.line.on', p).map(x => $('.ink', x).getBoundingClientRect()); r.replaceChildren();
  if (!wide.matches || !a || !b) return;
  const o = p.getBoundingClientRect(), rtl = a.left > b.left, [l, q] = rtl ? [b, a] : [a, b], x1 = l.right + 6 - o.x, x2 = q.left - 6 - o.x, m = (x1 + x2) / 2, [t1, b1, t2, b2] = [l.top - 5 - o.y, l.bottom + 5 - o.y, q.top - 5 - o.y, q.bottom + 5 - o.y];
  for (const [d, cls] of [[`M${x1} ${t1}C${m} ${t1} ${m} ${t2} ${x2} ${t2}V${b2}C${m} ${b2} ${m} ${b1} ${x1} ${b1}z`, 'body'], [`M${x1} ${t1}C${m} ${t1} ${m} ${t2} ${x2} ${t2}M${x2} ${b2}C${m} ${b2} ${m} ${b1} ${x1} ${b1}`, 'edge']]) { const s = document.createElementNS('http://www.w3.org/2000/svg', 'path'); s.setAttribute('d', d); s.setAttribute('class', cls); r.append(s); }
}
function tap(e, n, lid) {
  const p = e.currentTarget; if (p.isContentEditable || e.target.closest('.blank')) return;
  if (wide.matches || p.classList.contains('open')) return edit(p, n, lid);
  $$('.twin', box).forEach(x => x.remove()); $$('.line.open', box).forEach(x => x.classList.remove('open')); active = lid; ribbon(); p.classList.add('open');
  const o = C().letter.copies[1 - n]; if (o) p.after(h('div.twin', tongue(o.lang), words(textOf(1 - n, lid))));
}
function edit(p, n, lid) {
  quiet(); active = lid; ribbon(); const old = textOf(n, lid); try { p.contentEditable = 'plaintext-only'; } catch { p.contentEditable = 'true'; }
  p.textContent = old; p.focus(); getSelection().selectAllChildren(p); getSelection().collapseToEnd(); let over = false;
  const end = async keep => {
    if (over) return; over = true; tools.remove(); const text = p.innerText.replace(/\s+/g, ' ').trim(); p.removeAttribute('contenteditable'); p.replaceChildren(h('span.ink', {}, ...ink(keep && text ? text : old, n, lid)));
    if (keep && text && text !== old) await change(n, lid, () => text); else if (stale) draw(); else ribbon();
  };
  const voice = langOf(C().letter.copies[n].lang).voice, tools = h('div.tools', {onpointerdown: e => e.preventDefault()}, button('btn strong', 'check', t('save'), () => end(true)), button('btn', '', t('cancel'), () => end(false)), voice && button('btn', 'speaker', t('listen'), () => play(`/api/cases/${id}/copies/${n}/say?line=${lid}`).catch(oops)));
  p.after(tools); p.onkeydown = e => { if (e.key === 'Enter') { e.preventDefault(); end(true); } if (e.key === 'Escape') end(false); }; p.onblur = () => setTimeout(() => { if (!tools.contains(document.activeElement)) end(true); }, 120);
}
function fill(b, n, lid, which) {
  const name = b.textContent, after = [...textOf(n, lid).matchAll(BLANK)].slice(which + 1).filter(m => m[1] === name).length;   // the one before it may be gone by the time this is saved
  const i = h('input.fill', {type: 'text', placeholder: b.textContent, 'aria-label': b.textContent, size: Math.max(12, b.textContent.length + 2), onclick: e => e.stopPropagation()}); b.replaceWith(i); i.focus(); let over = false;
  const end = async keep => { if (over) return; over = true; const v = i.value.trim(); if (!keep || !v) return stale ? draw() : i.replaceWith(b); i.classList.add('kept'); i.readOnly = true;
    await change(n, lid, now => { const m = [...now.matchAll(BLANK)].filter(x => x[1] === name).at(-1 - after); return m ? now.slice(0, m.index) + v + now.slice(m.index + m[0].length) : now; }); };
  i.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') { e.preventDefault(); end(true); } if (e.key === 'Escape') end(false); }; i.onblur = () => end(true);
}
function change(n, line, make) {                                               // one after the other, each on what the last one left, so nothing typed is lost
  const of = id; $$(`.line[data-id="${line}"]`, box).forEach(x => x.classList.add('moving'));
  return saving = saving.then(async () => {
    try { await act(of, '/line', {copy: n, line, text: make(textOf(n, line, cases.get(of)))}); if (of === id) { active = line; ribbon(); } }
    catch (e) { oops(e); if (of === id) { if ($('.fill:not(.kept)', box)) stale = true; else draw(); } }
  });
}
async function office(lang) { $('.pair', box).classList.add('moving'); try { await act(id, '/office', {lang}); } catch (e) { oops(e); draw(); } }

// reading aloud, one line at a time ----------------------------------------------------------------------------------
function quiet() { if (!reading) return; reading = 0; hush(); if (box?.isConnected) draw(); }
async function aloud(n) {
  const me = reading = Date.now(), x = C().letter.copies[n], ids = ['subject', ...x.lines.map(l => l.id)]; draw(); side = n; const pairEl = $('.pair', box); pairEl.dataset.side = n;
  try { for (const lid of ids) { if (reading !== me) return; active = lid; ribbon(); $(`.page[data-copy="${n}"] [data-id="${lid}"]`, box)?.scrollIntoView({block: 'nearest', behavior: 'smooth'}); if (!await play(`/api/cases/${id}/copies/${n}/say?line=${lid}`)) break; } } catch (e) { oops(e); }
  if (reading === me) { reading = 0; draw(); }
}

// what the letter still needs, said in one go ------------------------------------------------------------------------------
function empty(c) {
  if (c.submitted || c.busy?.letter || !S.setup.online) return null;
  const x = c.letter.copies[mine()], left = [...new Set([x.to, x.subject, ...x.lines.map(l => l.text)].flatMap(s => [...s.matchAll(BLANK)].map(m => m[1])))]; if (!left.length) return null;
  const b = button('btn sun', 'mic', t('press'), async () => {
    const w = $('span', b);
    if (ear) {
      const m = ear; ear = null; card.classList.remove('hearing'); b.disabled = true; w.textContent = t('wait');
      try {
        const got = await m.close(), f = new FormData(), had = lines(); f.set('audio', got.blob, got.name); const d = await api(`/api/cases/${id}/details`, f); if (!box.isConnected || d.id !== id) return;
        fresh = d.filled ? Object.keys(had).filter(k => had[k] !== lines(d)[k]) : []; const {filled, said, ...now} = d; put(now);
        if (!filled) { $('.bar input', box).value = said; $('.bar input', box).focus(); }   // it was something else: they can send it as a change
        else if (fresh.length) $('.line.fresh', box)?.scrollIntoView({block: 'center', behavior: 'smooth'});
      } catch (e) { oops(e); draw(); }
      return;
    }
    quiet(); const m = new Ear({live: false, longest: 28, level: v => card.style.setProperty('--v', Math.min(1, v * 7).toFixed(2)), quiet: () => ear === m && b.click()});
    if (await hears(m, S.lang)) { ear = m; card.classList.add('hearing'); w.textContent = t('listening'); }
  }), card = h('section.empty', {}, h('div', {}, h('h3', {}, t('blanks')), h('ul', tongue(x.lang), ...left.map(s => h('li', {}, s))), h('p', {}, t('fill_any'))), b);
  return card;
}
const lines = (c = C()) => { const x = c.letter.copies[0]; return {to: x.to, subject: x.subject, ...Object.fromEntries(x.lines.map(l => [l.id, l.text]))}; };

// say it, and both copies change ----------------------------------------------------------------------------------------
function bar(c) {
  const blanks = JSON.stringify(c.letter.copies).includes('[['), hint = t(blanks && !S.setup.online ? 'fill' : 'change'); if (c.submitted) return null;
  const tell = async f => { fresh = []; b.classList.add('busy'); await request('/api/ask', {...f, case: id}, {}); };
  const text = h('input', {type: 'text', placeholder: hint, 'aria-label': hint, maxlength: 1000}), bars = Array.from({length: 24}, () => h('s')), b = h('form.bar', {onsubmit: e => { e.preventDefault(); const v = text.value.trim(); if (v) { text.value = ''; tell({text: v}); } }},
    S.setup.online && h('button.mic', {type: 'button', 'aria-label': t('press'), onclick: async () => {
      if (ear) { const m = ear; ear = null; b.classList.remove('hearing'); b.classList.add('busy'); const got = await m.close(); text.value = got.text ?? ''; return tell(got.text ? {text: got.text} : {audio: [got.blob, got.name]}); }
      quiet(); const m = new Ear({level: v => bars.forEach((x, k) => { x.style.transform = `scaleY(${.12 + Math.min(1, v * 7) * Math.abs(Math.sin(k * 1.7 + performance.now() / 160))})`; }), words: x => { text.value = x; }, quiet: () => ear && $('.mic', b).click()});
      if (await hears(m, S.lang)) { ear = m; b.classList.add('hearing'); text.value = ''; } else if (!opening) text.focus();
    }}, icon('mic')), text, h('span.bars', {'aria-hidden': 'true'}, ...bars), h('em', {}, icon('shield'), t('no_ids')), h('button.go', {type: 'submit', 'aria-label': t('send')}, icon('check')));
  if (c.busy?.letter) b.classList.add('busy'); return b;
}

// a notice they photographed -----------------------------------------------------------------------------------------------
function notice(c) {
  const n = c.notice, spots = (n.boxes ?? []).filter(x => ['asks', 'deadline', 'subject'].includes(x.field)), fact = (k, v, ...more) => v && h('div', {}, h('dt', {}, t(k)), h('dd', {}, v, ...more));
  return h('section.notice', {},
    c.photo && h('figure', {}, h('div', {}, h('img', {src: c.photo, alt: ''}), ...spots.map(x => { const [a, b, d, e] = x.box; return h('i', {class: x.field, style: `left:${a * 100}%;top:${b * 100}%;width:${(d - a) * 100}%;height:${(e - b) * 100}%`}); })), h('figcaption', {}, t('not_kept'))),
    h('div', tongue(c.lang), h('h2', {}, t(n.kind && n.kind !== 'notice' ? 'n_paper' : 'n_title')), h('dl', {}, fact('n_from', n.from_mine || n.from), fact('n_about', n.about_mine || n.about), n.kind !== 'form' && h('div.by', {}, h('dt', {}, t('n_by')), h('dd', {}, n.deadline ? [h('b', {}, day(n.deadline)), h('span', {}, t('n_left', {n: n.left})), n.counted && h('small', {}, t('n_counted'))] : t('n_none')))),
      !c.letter && c.choices && h('div.choices', {}, h('p', {}, c.choices.ask), ...c.choices.items.map(x => h('button', {type: 'button', onclick: () => reply({text: x})}, x)), S.setup.online && button('btn sun', 'mic', t('press'), async e => {
        const w = $('span', e.currentTarget); if (ear) { const m = ear; ear = null; w.textContent = t('wait'); const got = await m.close(); return reply(got.text ? {text: got.text} : {audio: [got.blob, got.name]}); }
        const m = new Ear({quiet: () => ear && w.parentElement.click(), words: x => { w.textContent = x; }}); if (await hears(m, S.lang)) { ear = m; w.textContent = t('listening'); } }))));
}

async function reply(words) {                                                   // the answer to a notice is written, and the page moves to it
  const made = request('/api/ask', {...words, case: id}, {}); await new Promise(requestAnimationFrame); $('.pair', box)?.scrollIntoView({block: 'start', behavior: 'smooth'}); return made;
}

// how it was made -------------------------------------------------------------------------------------------------------------
function how(c) {
  const rows = new Map(); for (const x of c.trace ?? []) { if (!x.ok || !t(`how_${x.what}`)) continue; const r = rows.get(x.what) ?? {n: 0, ms: 0, models: new Set()}; r.n++; r.ms = Math.max(r.ms, x.ms); r.models.add(x.model); rows.set(x.what, r); }
  if (!rows.size) return null; const total = (c.trace ?? []).reduce((a, x) => a + x.rupees, 0), most = Math.max(...[...rows.values()].map(r => r.ms));
  return h('details.how', {}, h('summary', {}, t('how')), h('p', {}, t('how_total', {seconds: ((c.took_ms ?? 0) / 1000).toFixed(1), rupees: total.toFixed(2)})),
    h('table', {}, h('tbody', {}, ...[...rows].map(([k, r]) => h('tr', {}, h('th', {scope: 'row'}, t(`how_${k}`)), h('td', {dir: 'ltr'}, [...r.models].join(', ')), h('td', {}, r.n > 1 ? t('times', {n: r.n}) : ''), h('td', {dir: 'ltr'}, h('i', {style: `width:${Math.max(3, r.ms / most * 100)}%`}), `${(r.ms / 1000).toFixed(2)} s`))))));
}

export async function paper(c, pdf = false) {
  const p = $('#paper'); p.replaceChildren(...c.letter.copies.map((x, n) => h('article', tongue(x.lang), h('p', {}, `${x.labels.to},`), h('p.to', {}, words(x.to)), h('p.subj', {}, `${x.labels.subject}: ${words(x.subject)}`), h('p', {}, x.labels.greeting), ...x.lines.map(l => h('p', {}, words(l.text))), h('div.sig', {}, h('span', {}, `${x.labels.date}:`), h('span', {}, `${x.labels.sign}:`)), n > 0 && h('footer', {}, t('not_submit')))));
  await document.fonts.ready; if (pdf) desk.pdf(c.title).catch(oops); else print();
}
