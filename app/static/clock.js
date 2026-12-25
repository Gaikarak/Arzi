// My paperwork: everything the person has started, and for each one how long the office still has to answer.
import {S, $, h, t, icon, button, tongue, langOf, toast, oops, ask, day, api} from '/static/core.js';
import {play, hush} from '/static/voice.js';
import {cases, put, act, fetchCase, smallPhoto} from '/static/work.js';
import {words} from '/static/sheet.js';

let box, id, go, list = null;

export function clock(caseId, open) {
  [id, go] = [caseId, open]; box = h(`section.work${caseId ? '.one' : ''}`); draw(); refresh(); return box;
}
export const leave = () => hush();
export async function refresh() {
  try { list = await api('/api/cases'); for (const c of list) put(c, 'brief'); } catch (e) { oops(e); list ??= []; }
  if (!box?.isConnected) return; const show = id ?? list[0]?.id; if (show && cases.get(show) && !('events' in cases.get(show))) await fetchCase(show).catch(() => {}); draw();
}
addEventListener('case', e => { if (box?.isConnected && e.detail.kind === 'all') draw(); });

function status(c) {
  if (c.closed) return t('finished', {date: day(c.closed)});
  if (c.submitted) return c.clock.late ? t(c.clock.official ? 'late' : 'answered') : c.clock.official ? t('left_short', {n: c.clock.left}) : t('ask_day', {date: day(c.clock.last)});
  return c.notice_by ? `${t('n_by')}: ${day(c.notice_by)}` : c.next_do ? t('next_step', {step: c.next_do}) : t('not_submitted');
}
function draw() {
  const shown = id ?? list?.[0]?.id, c = cases.get(shown);
  box.replaceChildren(
    h('aside.shelf', {}, h('a.brand', {href: '#/'}, h('img', {src: '/static/logo-light.svg', alt: ''}), h('span', {}, 'Arzi')), h('a.btn.sun', {href: '#/'}, icon('mic'), h('span', {}, t('say_new'))),
      h('ul', {}, ...(list ?? []).map(x => h('li', {}, h('a', {href: `#/work/${x.id}`, 'aria-current': x.id === shown ? 'true' : null, class: x.closed ? 'old' : x.clock.late ? 'late' : ''}, h('b', tongue(x.lang), x.title), h('span', {}, status(x)))))),
      h('footer', {}, h('p', {}, t('kept', {n: S.setup.keep_days})), list?.length > 0 && button('quiet', 'trash', t('delete_all'), () => sure(async () => { await api('/api/me', null, 'DELETE'); cases.clear(); list = []; id = null; go.list(); draw(); })))),
    h('div.page1', {}, ...(c && 'events' in c ? main(c) : list && !list.length ? [h('div.none', {}, h('h1', {}, t('empty_title')), h('p', {}, t('empty')), h('a.btn.strong', {href: '#/'}, icon('mic'), h('span', {}, t('say_new'))))] : [h('p.waiting', {}, t('wait'))])));
}
const sure = then => ask(end => h('div', {}, h('h2', {}, t('sure')), h('div.row', {}, button('btn danger', 'trash', t('delete'), () => end(true)), button('btn', '', t('cancel'), () => end(false))))).then(async yes => { if (yes) try { await then(); } catch (e) { oops(e); } });

function main(c) {
  const k = c.clock, l = c.letter, to = l?.copies.at(-1).to ?? c.notice?.from_mine ?? '', ahead = c.ahead?.copies;
  const top = [h('a.back', {href: '#/work'}, icon('back'), t('nav_work')), h('h1', tongue(c.lang), c.title), h('p.to', tongue(c.lang), to), c.sample && h('p.sampled', {}, t('ex_note'))];
  const log = h('section', {}, h('h2', {}, t('happened')), h('ul.log', {}, ...(c.events ?? []).map(e => h('li', {}, h('time', {}, day(e.on ?? e.at, {day: 'numeric', month: 'short'})), icon('check'), h('span', {}, happened(e)))), c.submitted && !c.closed && !k.late && h('li.next', {}, h('time', {}, day(k.last, {day: 'numeric', month: 'short'})), h('i'), h('span', {}, t('ev_next')))),
    h('div.row', {}, l && h('a.btn', {href: `#/work/${c.id}/letter`}, icon('paper'), h('span', {}, t('open'))), button('quiet', 'trash', t('delete'), () => sure(async () => { await api(`/api/cases/${c.id}`, null, 'DELETE'); cases.delete(c.id); id = null; list = null; go.list(); refresh(); }))));
  if (c.closed) return [...top, h('div.big.settled', {}, icon('check'), h('p', {}, t('r_done'), h('small', {}, t('finished', {date: day(c.closed)})))), h('div.low', {}, log)];
  if (!c.submitted) { const x = c.steps?.find(s => !s.done); return [...top, h('div.big.wait', {}, h('p', {}, t('not_submitted'), x && h('small', tongue(c.lang), t('next_step', {step: x.do})))), h('div.row', {}, h('a.btn.strong', {href: `#/work/${c.id}/letter`}, icon('paper'), h('span', {}, t('open')))), h('div.low', {}, log)]; }
  const start = new Date(`${c.submitted}T12:00`), dates = Array.from({length: k.days}, (_, i) => new Date(+start + (i + 1) * 864e5));
  const answered = h('section.answered', {}, h('h2', {}, t('answered')), h('div.row', {}, button('btn', 'check', t('r_done'), () => came(c, 'done')), button('btn', '', t('r_refused'), () => came(c, 'refused')), (k.late || !k.official) && button('btn', '', t('r_none'), () => came(c, 'none')), h('a.btn', {href: `#/work/${c.id}/counter`}, icon('two'), h('span', {}, t('counter')))),
    S.setup.online && !c.came && h('div.snap', {}, button('btn strong', 'photo', t('rp_photo'), e => photo(c, e.currentTarget)), h('p', {}, t('rp_hint'))));
  return [...top,
    k.late ? h('div.big.over', {}, h('p', {}, t(k.official ? 'late' : 'answered'), h('small', {}, k.official ? t('last_day', {date: day(k.last)}) : t('no_limit')))) : h('div.big', {}, h('b', {}, k.left), h('p', {}, t(k.official ? 'days_left' : 'check_days'), h('small', {}, k.why || t('no_limit')))),
    h('ol.strip', {class: `strip${k.official ? '' : ' soft'}`, style: `--n:${k.days}`, 'aria-hidden': 'true'}, ...dates.map((d, i) => h('li', {class: k.late || i < k.gone - 1 ? 'past' : i === k.gone - 1 ? 'now' : ''}, h('span', {}, d.getDate())))),
    h('p.ends', {}, h('span', {}, t('submitted_on', {date: day(c.submitted)}), c.receipt && h('small', {}, ` ${c.receipt}`)), h('b', {}, t(k.official ? 'last_day' : 'ask_day', {date: day(k.last)}))),
    k.source && h('p.src', {}, h('a', {href: k.source, target: '_blank', rel: 'noopener'}, t('source', {site: new URL(k.source).hostname.replace(/^www\./, '')}))), c.came ? compared(c) : answered,
    h('div.low', {}, log, ahead && h('section.ahead', {}, h('h2', {}, t(c.came ? 'ready' : k.late ? 'late' : 'if_none')), !c.came && h('p', {}, t('ready')), h('div.letter', tongue(ahead.at(-1).lang), h('p.subj', {}, ahead.at(-1).subject), ...ahead.at(-1).lines.slice(1, 3).map(x => h('p', {}, words(x.text)))),
      h('div.row', {}, k.late || !k.official ? button('btn strong', 'paper', t('use_it'), () => came(c, c.came ? 'refused' : 'none')) : null, button(k.late || !k.official ? 'btn' : 'btn strong', 'paper', t('read_it'), () => read(ahead)), langOf(ahead.at(-1).lang).voice && button('btn', 'speaker', t('listen'), () => play(`/api/cases/${c.id}/copies/${ahead.length - 1}/say?ahead=1`).catch(oops)))),
      c.next && h('section.ahead', {}, h('h2', {}, t('ready')), h('div.row', {}, h('a.btn.strong', {href: `#/work/${c.next}`}, icon('paper'), h('span', {}, t('read_it'))))))];
}
// the office's answer, beside what was asked: each request is answered, or it is not
function compared(c) {
  const lines = c.letter.copies.at(-1).lines, all = c.came.points.every(x => x.answered);
  return h('section.came', tongue(c.lang), h('h2', {}, t('rp_title'), c.came.date && h('small', {}, day(c.came.date))),
    h('ol', {}, ...c.came.points.map(x => h('li', {class: x.answered ? 'yes' : 'no'}, h('p', {}, words(lines.find(l => l.id === x.id)?.text ?? '')), h('b', {}, icon(x.answered ? 'check' : 'close'), t(x.answered ? 'rp_yes' : 'rp_no')), x.says && h('q', {}, x.says)))),
    !c.next && h('div.row', {}, button(all ? 'btn' : 'btn strong', 'paper', t('rp_next'), () => came(c, 'refused')), button(all ? 'btn strong' : 'btn', 'check', t('r_done'), () => came(c, 'done')), S.setup.online && button('quiet', 'photo', t('rp_photo'), e => photo(c, e.currentTarget))));
}
function photo(c, b) {
  const pick = h('input', {type: 'file', accept: 'image/*,application/pdf'});
  pick.onchange = async () => {
    if (!pick.files[0]) return; b.disabled = true; $('span', b).textContent = t('rp_reading'); b.classList.add('reading');
    try { const small = await smallPhoto(pick.files[0]), f = new FormData(); f.set('image', small, 'answer'); await act(c.id, '/came', f); $('.came', box)?.scrollIntoView({block: 'center', behavior: 'smooth'}); } catch (e) { oops(e); draw(); }
  };
  pick.click();
}
const read = copies => ask(() => h('div.both', {}, ...copies.map(x => h('article', tongue(x.lang), h('p', {}, `${x.labels.to}: ${words(x.to)}`), h('p.subj', {}, `${x.labels.subject}: ${x.subject}`), ...x.lines.map(l => h('p', {}, words(l.text)))))));
function happened(e) {
  const langs = (e.langs ?? []).map(l => langOf(l).native).join(', ');
  return {said: t('ev_said', {lang: langOf(e.lang).native}), notice: t('ev_notice'), written: t('ev_written', {langs}), submitted: t('ev_submitted'), none: t('ev_none'), refused: t('ev_refused'), done: t('ev_done'), counter: t('ev_counter'), came: t('ev_came')}[e.kind] ?? '';
}
async function came(c, result) {
  try { const n = await act(c.id, '/reply', {result}); if (n.id !== c.id) { await fetchCase(c.id); go.work(n.id); } else { toast(t('ev_done')); refresh(); } } catch (e) { oops(e); }
}
