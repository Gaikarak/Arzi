// Whose papers these are, and handing them over: a code for the person's own phone, or a slip on paper.
import {S, $, h, t, icon, button, tongue, day, clockTime, ask, api, oops, setLang, wordsIn, font} from '/static/core.js';
import {act, put} from '/static/work.js';

export const whose = c => h('div.whose', {},
  button('quiet', 'person', c.who ? t('h_for', {name: c.who}) : t('h_name'), async () => { const who = await named(c.who); if (who != null) act(c.id, '/who', {who}).catch(oops); }),
  button('quiet', 'code', t('h_give'), () => give(c), {'data-do': 'give'}), button('quiet', 'print', t('h_slip'), () => slip(c), {'data-do': 'slip'}));

export function named(now = '') {                                              // asks for a name; gives back undefined when closed
  return ask(end => { const i = h('input', {type: 'text', maxlength: 60, autocomplete: 'off', value: now}); queueMicrotask(() => i.focus());
    return h('form', {onsubmit: e => { e.preventDefault(); end(i.value.trim()); }}, h('h2', {}, t('h_who')), h('label.field', {}, h('span', {}, t('h_name')), i), h('p.mute', {}, t('h_ok')), h('button.btn.strong', {type: 'submit'}, t('save'))); });
}

// the code ----------------------------------------------------------------------------------------------------------
function code(rows) {                                                         // drawn from the server's squares, with the empty border that cameras need
  const n = rows.length + 8, s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  s.setAttribute('viewBox', `0 0 ${n} ${n}`); s.setAttribute('class', 'qr'); s.setAttribute('role', 'img'); s.setAttribute('aria-label', t('h_give')); s.setAttribute('shape-rendering', 'crispEdges');
  p.setAttribute('d', rows.flatMap((r, y) => [...r.matchAll(/1+/g)].map(m => `M${m.index + 4} ${y + 4}h${m[0].length}v1h-${m[0].length}z`)).join('')); s.append(p); return s;
}
async function give(c) {
  let d; try { d = await api(`/api/cases/${c.id}/hand`, null, 'POST'); } catch (e) { return oops(e); }
  ask(() => h('div.give', {}, h('h2', {}, t('h_give')), h('div', {}, code(d.qr), h('div', {}, h('p', {}, t('h_scan', {time: clockTime(d.until)})), h('p.mute', {}, t('h_copy')),
    h('a.btn', {href: `https://wa.me/?text=${encodeURIComponent(d.link)}`, target: '_blank', rel: 'noopener'}, icon('share'), h('span', {}, t('whatsapp'))), button('btn', 'print', t('h_slip'), () => slip(c))))));
}

// the slip, in the person's own language. Offices are closed on Sunday, so it names the Monday instead ----------------------------------------------------------------------------
const later = (iso, n) => { const d = new Date(`${iso}T12:00`); d.setDate(d.getDate() + n); if (!d.getDay()) d.setDate(d.getDate() + 1); return new Date(d - d.getTimezoneOffset() * 6e4).toISOString().slice(0, 10); };
async function slip(c) {
  const w = await wordsIn(c.lang), k = c.clock, l = c.letter, next = c.steps?.find(x => !x.done), on = (d, more) => day(d, {day: 'numeric', month: 'long', year: 'numeric', ...more}, c.lang), waits = c.submitted && !c.closed;
  const back = waits ? !k.late && on(later(k.last, k.official ? 1 : 0), {weekday: 'long'}) : next?.at && clockTime(next.at, c.lang); font(c.lang);
  $('#paper').replaceChildren(h('article.slip', tongue(c.lang), h('header', {}, h('img', {src: '/static/logo.svg', alt: ''}), h('b', {}, 'Arzi'), h('span', {}, on(Date.now() / 1000))), c.who && h('p.who1', {}, c.who), h('h1', {}, c.title), h('p', {}, l?.copies.at(-1).to ?? c.notice?.from_mine ?? ''),
    c.submitted && h('p', {}, w('submitted_on', {date: on(c.submitted)}), c.receipt && ` (${c.receipt})`), waits && k.late && h('p.back1', {}, w(k.official ? 'late' : 'answered')), back && h('p.back1', {}, w('h_back', {date: back})), !c.submitted && next && h('p', {}, w('next_step', {step: next.do}))));
  await document.fonts.ready; await $('#paper img').decode().catch(() => {}); print();
}

// on the person's own phone -----------------------------------------------------------------------------------------
export function take(token) {
  const b = button('btn strong', 'paper', t('tk_open'), async () => {
    b.disabled = true;
    try { const c = put(await api('/api/take', {token})); history.replaceState(null, '', `#/work/${c.id}`); await setLang(c.lang, true); } catch (e) { b.disabled = false; oops(e); }
  });
  return h('section.take', {}, h('h1', {}, t('tk_title')), h('p', {}, t('tk_text')), b);
}
