import {ASK} from '/static/ask-text.js';
import {Guilloche} from '/static/guilloche.js';

const $ = id => document.getElementById(id), lang = $('lang');
const session = 's' + Math.random().toString(36).slice(2, 10);
const art = new Guilloche($('art'), $('mic'));
let state = 'idle', error = '', rec = null, sound = null, ctx = null, meter = 0;
const words = () => ASK[lang.value] || ASK['mr-IN'];

function draw() {
  const w = words();
  document.documentElement.lang = lang.value === 'auto' ? 'mr' : lang.value.slice(0, 2);
  for (const el of document.querySelectorAll('[data-t]')) el.textContent = w[el.dataset.t];
  $('msg').placeholder = w.ph;
  $('mic-text').textContent = state === 'listening' ? w.stop : w.mic;
  $('status').textContent = error ? w[error] : w[state]; $('status').classList.toggle('error', !!error);
  document.body.dataset.state = state; art.set(state);
  const busy = state === 'thinking';
  for (const id of ['mic', 'send', 'photo-btn']) $(id).disabled = busy;
  $('tasks').replaceChildren(...w.tasks.map(([name, text]) => {
    const b = document.createElement('button'); b.className = 'quiet'; b.textContent = name; b.disabled = busy || state === 'listening';
    b.onclick = () => ask(text); return b;
  }));
}
function go(next, why = '') { state = next; error = why; draw(); }

// Move the lines with the real sound: your voice while listening, Arzi's while it speaks.
function watch(node) {
  clearInterval(meter);
  const an = ctx.createAnalyser(), buf = new Float32Array(an.fftSize = 1024); node.connect(an);
  meter = setInterval(() => { an.getFloatTimeDomainData(buf); art.level(Math.sqrt(buf.reduce((s, v) => s + v * v, 0) / buf.length)); }, 50);
}
function ready() { try { ctx ||= new AudioContext(); ctx.resume(); } catch {} }
function hush() { clearInterval(meter); if (sound) { sound.onended = null; sound.pause(); sound = null; } if (state === 'speaking') go('idle'); }

function play(b64) {
  hush();
  const a = sound = new Audio('data:audio/wav;base64,' + b64);
  if (ctx?.state === 'running') { const src = ctx.createMediaElementSource(a); src.connect(ctx.destination); watch(src); }
  a.onended = () => { clearInterval(meter); if (sound === a) { sound = null; go('idle'); } };
  a.play().then(() => { if (sound === a) go('speaking'); }, () => {});
}

const el = (tag, cls, ...kids) => { const n = document.createElement(tag); if (cls) n.className = cls; n.append(...kids); return n; };
const link = (href, text, cls = '') => Object.assign(el('a', cls, text), {href});
function stamp(text) {
  const s = el('div', 'stamp'); s.setAttribute('aria-hidden', 'true');
  s.innerHTML = '<svg viewBox="0 0 100 100" fill="none" stroke="currentColor"><circle cx="50" cy="50" r="46" stroke-width="3.5"/><circle cx="50" cy="50" r="39" stroke-width="1.2" stroke-dasharray="2 3"/><path d="M14 37h72M14 65h72" stroke-width="1.6"/><text x="50" y="58" text-anchor="middle" fill="currentColor" stroke="none" font-size="22" font-weight="750"></text></svg>';
  s.querySelector('text').textContent = text; return s;
}

function show(d) {
  const w = ASK[d.lang] || words(), parts = [];
  if (d.transcript) parts.push(el('p', 'heard', `${w.heard}: ${d.transcript}`));
  parts.push(el('p', 'reply', d.reply));
  for (const [name, items, tag] of [[w.steps, d.steps, 'ol'], [w.docs, d.documents, 'ul']])
    if (items?.length) parts.push(el('h2', '', name), el(tag, '', ...items.map(i => el('li', '', i))));
  const act = el('div', 'do');
  if (d.form_url) act.append(Object.assign(link(d.form_url, w.draft, 'quiet'), {target: '_blank'}));
  if (d.ics_url) act.append(Object.assign(link(d.ics_url, w.ics, 'quiet'), {download: ''}));
  if (d.audio_b64) { const b = el('button', 'quiet', w.replay); b.onclick = () => { ready(); play(d.audio_b64); }; act.append(b); }
  if (act.children.length) parts.push(act);
  if (d.citations?.length) {
    const f = el('p', 'foot', `${w.src}: `);
    d.citations.forEach((u, i) => f.append(i ? ', ' : '', Object.assign(link(u, new URL(u).hostname), {target: '_blank', rel: 'noopener'})));
    parts.push(f);
  }
  parts.forEach((p, i) => p.style.setProperty('--i', i));
  const card = el('article', 'card', ...parts);
  if (d.form_url) card.append(stamp(w.stamp));
  $('out').prepend(card);
  card.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start'});
}

async function post(url, fd) {
  hush(); go('thinking');
  fd.append('session', session); fd.append('lang', lang.value);
  try {
    const r = await fetch(url, {method: 'POST', body: fd});
    if (!r.ok) throw new Error(r.status);
    const d = await r.json(); go('idle'); show(d); if (d.audio_b64) play(d.audio_b64);
  } catch { go('idle', 'e_fail'); }
}
function ask(text) { ready(); const fd = new FormData(); fd.append('message', text); post('/api/text', fd); }

$('ask').onsubmit = e => { e.preventDefault(); const m = $('msg'); if (m.value.trim() && state !== 'thinking') { ask(m.value); m.value = ''; } };
$('msg').onkeydown = e => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('ask').requestSubmit(); } };
$('mic').onclick = async () => {
  if (rec?.state === 'recording') { rec.stop(); return; }
  if (state === 'thinking') return;
  hush(); ready();
  let stream; try { stream = await navigator.mediaDevices.getUserMedia({audio: true}); } catch { return go('idle', 'e_mic'); }
  const chunks = []; rec = new MediaRecorder(stream);
  rec.ondataavailable = ev => chunks.push(ev.data);
  rec.onstop = () => {
    clearInterval(meter); stream.getTracks().forEach(t => t.stop());
    const fd = new FormData(); fd.append('audio', new Blob(chunks, {type: 'audio/webm'}), 'speech.webm'); post('/api/talk', fd);
  };
  rec.start(); if (ctx) watch(ctx.createMediaStreamSource(stream)); go('listening');
};
$('photo-btn').onclick = () => { ready(); $('photo').click(); };
$('photo').onchange = e => { const f = e.target.files[0]; if (!f) return; const fd = new FormData(); fd.append('image', f); e.target.value = ''; post('/api/photo', fd); };
lang.onchange = draw;
draw();
