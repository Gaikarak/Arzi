import {ConversationAgent, BrowserAudioInterface} from '/static/vendor/samvaad-sdk.js';
import {WORDS, mask} from '/static/line-text.js';
import {Guilloche} from '/static/guilloche.js';

const MAX_MS = 10 * 60 * 1000;                     // a forgotten call must not run on and use up credits
const $ = id => document.getElementById(id);
const lang = $('lang');
const art = new Guilloche($('art'), {getBoundingClientRect() {      // the seal stays put when Call becomes End
  const b = $('seal').getBoundingClientRect();
  return {left: b.left + b.width / 2 - 66, top: b.top + b.height / 2 - 66, width: 132, height: 132};
}});
let state = 'idle', error = '', muted = false, agent = null, cut = 0, called = false;

const live = () => ['connecting', 'listening', 'speaking'].includes(state);

function draw() {
  const w = WORDS[lang.value];
  document.documentElement.lang = lang.value.slice(0, 2);
  document.title = `${w.title} | Arzi`;
  for (const el of document.querySelectorAll('[data-t]')) el.textContent = w[el.dataset.t];
  document.body.dataset.state = muted && live() ? 'muted' : state;
  art.set(document.body.dataset.state);
  $('status').textContent = error ? w[error] : muted && state === 'listening' ? w.muted : w[state];
  $('status').classList.toggle('error', !!error);
  $('call').hidden = live();
  $('call-text').textContent = called ? w.again : w.call;
  $('end').hidden = !live();
  $('mute').hidden = !live() || state === 'connecting';
  $('mute').textContent = muted ? w.unmute : w.mute;
  $('mute').setAttribute('aria-pressed', muted);
  lang.disabled = live();
  for (const el of document.querySelectorAll('[data-who]')) el.textContent = w[el.dataset.who];
}

function say(role, text) {
  if (!text || !text.trim()) return;
  const who = role === 'user' ? 'you' : 'arzi';
  const line = document.createElement('li'), name = document.createElement('b'), words = document.createElement('span');
  line.className = who; name.dataset.who = who; words.textContent = mask(text);
  line.append(name, words); $('talk').append(line);
  line.scrollIntoView({block: 'nearest'});
  draw();
}

function finish(mine, why = '') {
  if (agent !== mine) return;                      // an older call, already over
  agent = null; clearTimeout(cut);
  state = 'ended'; error = why; muted = false; called = true;
  mine?.stop().catch(() => {});
  draw();
  $('call').focus();
}

async function call() {
  if (live()) return;
  const w = WORDS[lang.value];
  state = 'connecting'; error = ''; muted = false; $('talk').replaceChildren(); draw();
  $('end').focus();
  let mine = null;
  const fail = why => { if (agent === mine) finish(mine, why); };
  const open = {stop: async () => {}};             // stands for the call until the SDK's own object exists
  agent = mine = open;
  try {
    const ids = await (await fetch('/api/line-config')).json();
    if (agent !== mine) return;
    if (!ids.ready) return fail('e_setup');
    try {                                          // ask before connecting: a call without a microphone still costs
      (await navigator.mediaDevices.getUserMedia({audio: true})).getTracks().forEach(t => t.stop());
    } catch { return fail('e_mic'); }
    if (agent !== mine) return;

    const now = new ConversationAgent({
      apiKey: '', baseUrl: '/api/sarvam/', platform: 'browser',
      config: {
        org_id: ids.org_id, workspace_id: ids.workspace_id, app_id: ids.app_id,
        user_identifier_type: 'custom', user_identifier: 'web-' + Math.random().toString(36).slice(2, 12),
        interaction_type: 'call', input_sample_rate: 16000, output_sample_rate: 16000,
        initial_language_name: w.sdk, initial_bot_message: w.greeting,
      },
      audioInterface: new BrowserAudioInterface(),
      transcriptCallback: async m => { if (agent === now) say(m.role, m.content); },
      stateCallback: s => {
        if (agent === now && (s === 'listening' || s === 'speaking')) { state = s; draw(); }
      },
      audioLevelCallback: l => art.level(l.rms),
      endCallback: async () => finish(now),
    });
    agent = mine = now;
    await now.start();
    const connected = await now.waitForConnect(15);
    if (agent !== now) return;
    if (!connected) return fail('e_connect');
    cut = setTimeout(() => finish(now, 'e_long'), MAX_MS);
    now.waitForDisconnect().then(() => finish(now, 'e_dropped'), () => finish(now, 'e_dropped'));
  } catch (e) {
    fail(e?.name === 'RateLimitError' ? 'e_busy' : 'e_connect');
  }
}

$('call').onclick = call;
$('end').onclick = () => finish(agent);
$('mute').onclick = () => { muted = !muted; muted ? agent.mute() : agent.unmute(); draw(); };
lang.onchange = () => { error = ''; try { localStorage.setItem('arzi-line-lang', lang.value); } catch {} draw(); };
window.addEventListener('pagehide', () => agent?.stop().catch(() => {}));
try { const saved = localStorage.getItem('arzi-line-lang'); if (WORDS[saved]) lang.value = saved; } catch {}
draw();
