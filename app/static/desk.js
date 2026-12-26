// Only in the laptop app: what this page tells the shell around it, and what the shell asks of the page (desktop/main.js).
import {S, t, day} from '/static/core.js';

export const desk = window.arziDesktop ?? null;
if (desk) document.documentElement.classList.add('desk', ...(desk.mac ? ['mac'] : []));

const SAYS = {talk: 'say_new', notice: 'photo_any', work: 'nav_work', login: 'd_login', quit: 'd_quit', stays: 'd_stays', offline: 'e_net', again: 'again'};
export function coming(list, now = Date.now()) {                               // the next dates to know about, soonest first
  const all = list.filter(c => !c.closed).flatMap(c => [...(c.plans ?? []).map(p => [p.at, c]), ...(c.submitted && !c.next && !c.clock.late ? [[c.clock.last, c]] : []), ...(c.notice_by && !c.submitted ? [[c.notice_by, c]] : [])]);
  return all.map(([on, c]) => ({id: c.id, title: c.title, on, at: +new Date(on.length === 10 ? `${on}T23:59` : on)})).filter(x => x.at >= now).sort((a, b) => a.at - b.at);
}
export function look() {                                                       // the window's own buttons lie on the page: light ones where it is dark there
  const view = document.body.dataset.view; desk?.look(view === 'talk' || (view === 'work' && document.documentElement.dir === 'rtl' && innerWidth > 860));
}
if (desk) addEventListener('resize', look);
export function tell(list) {                                                   // for the menu near the clock
  desk?.menu({lang: S.lang, words: Object.fromEntries(Object.entries(SAYS).map(([k, w]) => [k, t(w)])), dates: coming(list).slice(0, 3).map(x => ({id: x.id, title: x.title, when: day(x.on)}))});
}
