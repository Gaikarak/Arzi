// Hearing the person and speaking to them.
// While they speak, sound goes two ways: live to Sarvam's realtime model, which shows the words at once, and into a
// recording. If the live words don't arrive, the recording is sent instead, so nothing is ever lost.

const LONGEST = 120, QUIET = 3.5;                                              // seconds: the longest message, and the silence that ends one

export class Ear {
  constructor({level = () => {}, words = () => {}, quiet = () => {}, longest = LONGEST, live = true} = {}) { Object.assign(this, {level, words, quiet, longest, wantsLive: live, heard: '', final: null, waiting: [], spoke: 0, silent: 0, floor: .01, secs: 0}); }

  async open(lang) {
    this.mic = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true}});
    if (this.over) return this.off();                                          // they left while the browser was still asking
    const kind = ['audio/webm;codecs=opus', 'audio/mp4', 'audio/ogg;codecs=opus'].find(k => window.MediaRecorder?.isTypeSupported(k));
    this.rec = new MediaRecorder(this.mic, kind ? {mimeType: kind, audioBitsPerSecond: 32000} : {}); this.parts = []; this.rec.ondataavailable = e => e.data.size && this.parts.push(e.data); this.rec.start(500);
    if (lang !== 'auto' && this.wantsLive) this.live(lang);
    try {
      const c = this.ctx = new AudioContext(); await c.audioWorklet.addModule('/static/pcm.js');
      const node = new AudioWorkletNode(c, 'pcm'); node.port.onmessage = e => this.piece(e.data); c.createMediaStreamSource(this.mic).connect(node); await c.resume();
    } catch { this.ws?.close(); }                                              // an old browser still records
  }
  live(lang) {
    const ws = this.ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/live?lang=${lang}`); ws.binaryType = 'arraybuffer';
    ws.onmessage = e => {
      const m = JSON.parse(e.data);
      if (m.type === 'ready') { this.ready = true; for (const p of this.waiting.splice(0)) ws.send(p); if (this.ending) ws.send('end'); }
      else if (m.type === 'partial' && m.text) this.words(this.heard = m.text);
      else if (m.type === 'final') { this.words(this.heard = m.text || this.heard); this.final?.(this.heard); this.over = true; }
      else if (m.type === 'off') { this.ws = null; this.final?.(''); }
    };
    ws.onclose = ws.onerror = () => { if (!this.over) { this.ws = null; this.final?.(''); } };
  }
  piece({piece, level}) {
    if (this.ending) return;
    if (this.ready) this.ws?.send(piece); else if (this.ws && this.waiting.length < 100) this.waiting.push(piece);
    this.level(level); this.secs += .1; this.floor += (Math.min(level, this.floor * 2) - this.floor) * .05;
    if (level > Math.max(.012, this.floor * 2.6)) { this.spoke += .1; this.silent = 0; } else this.silent += .1;
    if (this.secs > this.longest || (this.spoke > .6 && this.silent > QUIET)) { this.secs = -1e9; this.quiet(); }
  }
  async close() {                                                              // {text} or {blob, name}
    this.ending = true;
    const blob = new Promise(done => { if (this.rec.state === 'inactive') return done(this.parts.length ? new Blob(this.parts, {type: this.rec.mimeType}) : null); this.rec.onstop = () => done(new Blob(this.parts, {type: this.rec.mimeType})); this.rec.stop(); });
    let text = '';
    if (this.ws) {
      const words = new Promise(done => { this.final = done; setTimeout(() => done(''), 1800); });
      if (this.ready) this.ws.send('end');
      text = await words;
    }
    const sound = await blob; this.off();
    return text.trim() ? {text} : {blob: sound, name: `speech.${/mp4/.test(sound?.type) ? 'mp4' : /ogg/.test(sound?.type) ? 'ogg' : 'webm'}`};
  }
  off() { this.over = true; this.ws?.close(); this.mic?.getTracks().forEach(x => x.stop()); this.ctx?.close().catch(() => {}); if (this.rec?.state === 'recording') this.rec.stop(); }
}

let now = null;
export const hush = () => { const n = now; now = null; if (n) { n.sound.pause(); n.done(false); } };
const clips = new Map();
export function clip(url) {                                                    // fetched whole: some browsers can't play a sound of unknown length
  if (!clips.has(url)) { clips.set(url, fetch(url).then(async r => { if (!r.ok) throw new Error(r.status); return URL.createObjectURL(await r.blob()); }).catch(e => { clips.delete(url); throw e; })); if (clips.size > 60) clips.delete(clips.keys().next().value); }
  return clips.get(url);
}
export async function play(url) {                                              // true when it was heard to the end
  hush(); const src = await clip(url);
  return new Promise((done, bad) => { const sound = new Audio(src), me = now = {sound, done}; sound.onended = () => { if (now === me) now = null; done(true); }; sound.onerror = bad; sound.play().catch(bad); });
}
