// The Sahayak Line: a phone-like call with Arzi's Samvaad voice agent. When it ends, what the caller said becomes an application.
import {ConversationAgent, BrowserAudioInterface} from '/static/vendor/samvaad-sdk.js';
import {S, $, h, t, button, icon, api, setLang, remembered, langOf, tongues, toast} from '/static/core.js';
import {request} from '/static/work.js';
import {grows, mask} from '/static/line-text.js';
import {look} from '/static/desk.js';

const MAX_MS = 10 * 60 * 1000, BARS = 44;                                     // a forgotten call must not run on and use up credits
const main = $('.call'), bars = Array.from({length: BARS}, () => h('s')); $('#bars').append(...bars);
let state = 'idle', error = '', muted = false, agent = null, cut = 0, called = false, said = [], last = {}, ids = null, began = 0;
const live = () => ['connecting', 'listening', 'speaking'].includes(state);

function draw() {
  main.dataset.state = muted && live() ? 'muted' : state; document.title = t('nav_call');
  const line = error ? t(error) : muted && live() ? t('c_muted') : t({idle: ids?.ready === false ? 'c_off' : 'c_idle', connecting: 'c_connecting', listening: 'listening', speaking: 'c_speaking', ended: 'c_ended', writing: 'writing'}[state]);
  $('#state').textContent = line; $('#state').classList.toggle('bad', !!error);
  $('.keys').replaceChildren(...(live()
    ? [state !== 'connecting' && button('btn line', muted ? 'mic' : 'pause', t(muted ? 'c_unmute' : 'c_mute'), mute, {'aria-pressed': muted}), button('btn danger', 'phone', t('c_end'), () => finish(agent))].filter(Boolean)
    : ids?.ready === false ? [h('a.btn.sun', {href: '/#/'}, icon('mic'), h('span', {}, t('nav_talk')))]
    : [button('btn sun', 'phone', t(called ? 'c_again' : 'nav_call'), call, {disabled: state === 'writing'})]));
  $('.talked .hint').hidden = $('#talk').childElementCount > 0;
  const after = $('.after'); after.hidden = live() || !said.join(' ').trim();
  after.replaceChildren(button('btn strong', 'paper', t(state === 'writing' ? 'writing' : 'c_write'), write, {disabled: state === 'writing'}));
  $('#lang').disabled = live(); $('#lang span').textContent = langOf(S.lang).native; for (const x of document.querySelectorAll('[data-who]')) x.textContent = x.dataset.who === 'you' ? t('you') : 'Arzi';
}
function heard(role, text) {
  if (!text?.trim()) return; const who = role === 'user' ? 'you' : 'arzi', words = mask(text);
  if (who === 'you') { if (grows(last.text, text, $('#talk').lastElementChild !== last.li)) { said.pop(); last.li.remove(); } said.push(words); }
  const li = h('li', {class: who}, h('b', {'data-who': who}), h('span', {}, words)); $('#talk').append(li); li.scrollIntoView({block: 'nearest'}); if (who === 'you') last = {li, text}; draw();
}
function level(v) { const now = performance.now() / 140; bars.forEach((b, i) => { const mid = 1 - Math.abs(i - BARS / 2) / (BARS / 2); b.style.transform = `scaleY(${.06 + Math.min(1, v * 7) * mid * (.45 + .55 * Math.abs(Math.sin(i * .9 + now)))})`; }); }
function mute() { muted = !muted; muted ? agent.mute() : agent.unmute(); draw(); }
function finish(mine, why = '') {
  if (agent !== mine) return;                                                  // an older call, already over
  agent = null; clearTimeout(cut); state = 'ended'; error = why; muted = false; called = true; mine?.stop().catch(() => {}); level(0); draw(); ($('.after:not([hidden]) .btn') ?? $('.keys .btn')).focus();
}

async function call() {
  if (live()) return;
  state = 'connecting'; error = ''; muted = false; said = []; last = {}; $('#talk').replaceChildren(); draw();
  const fail = why => { if (agent === mine) finish(mine, why); }, open = {stop: async () => {}}; let mine = agent = open;   // stands for the call until the SDK's own object exists
  try {
    try { (await navigator.mediaDevices.getUserMedia({audio: true})).getTracks().forEach(x => x.stop()); } catch { return fail('e_mic'); }   // ask first: a call without a microphone still costs
    if (agent !== mine) return;
    const spoken = langOf(S.lang).voice ? S.lang : 'hi-IN', now = new ConversationAgent({
      apiKey: '', baseUrl: '/api/sarvam/', platform: 'browser',
      config: {org_id: ids.org_id, workspace_id: ids.workspace_id, app_id: ids.app_id, user_identifier_type: 'custom', user_identifier: `web-${Math.random().toString(36).slice(2, 12)}`,
        interaction_type: 'call', input_sample_rate: 16000, output_sample_rate: 16000, initial_language_name: langOf(spoken).en, ...(spoken === S.lang ? {initial_bot_message: t('c_hello')} : {})},
      audioInterface: new BrowserAudioInterface(), transcriptCallback: async m => { if (agent === now) heard(m.role, m.content); },
      stateCallback: s => { if (agent === now && (s === 'listening' || s === 'speaking')) { state = s; draw(); } }, audioLevelCallback: l => level(l.rms), endCallback: async () => finish(now),
    });
    agent = mine = now; await now.start(); const connected = await now.waitForConnect(15);
    if (agent !== now) return; if (!connected) return fail('c_connect');
    cut = setTimeout(() => finish(now, 'c_long'), MAX_MS); now.waitForDisconnect().then(() => finish(now, 'c_dropped'), () => finish(now, 'c_dropped'));
  } catch (e) { fail(e?.name === 'RateLimitError' ? 'c_busy' : 'c_connect'); }
}
async function write() {                                                       // the same path as words said on the first screen
  state = 'writing'; error = ''; draw(); let went = false;
  const id = await request('/api/ask', {text: said.join('\n').slice(0, 3000), lang: S.lang}, {case: () => { went = true; }, reply: e => toast(e.text)});
  if (went && id) location.href = `/#/work/${id}`; else { state = 'ended'; draw(); }   // only now: a page opened earlier would not have the letter
}

try { [S.setup, ids] = await Promise.all([api('/api/setup'), api('/api/line-config')]); } catch { ids = {ready: false}; S.setup ??= {langs: [], states: []}; }
await setLang(...remembered()); draw(); level(0);
$('#lang').onclick = () => tongues().then(code => code && setLang(code, true)); addEventListener('lang', draw);
look(); addEventListener('beforeunload', e => { if (live()) e.preventDefault(); });   // leaving would cut the call
addEventListener('pagehide', () => agent?.stop().catch(() => {}));
