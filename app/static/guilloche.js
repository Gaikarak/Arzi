// The security lines of stamp paper, alive. A voice comes in from the left as waves, passes through the seal,
// and leaves on the right as straight ruled lines: speech in, paperwork out.
const INK = {idle: [43, 47, 158], connecting: [196, 124, 0], thinking: [196, 124, 0], listening: [12, 122, 84],
             speaking: [43, 47, 158], ended: [85, 89, 127], muted: [185, 47, 69]};
const calm = matchMedia('(prefers-reduced-motion: reduce)');

export class Guilloche {
  constructor(canvas, focus) {
    Object.assign(this, {canvas, focus, g: canvas.getContext('2d'), state: 'idle', ink: [...INK.idle], want: 0, loud: 0, t: 0, spin: 0, drawn: calm.matches ? 1 : 0, last: 0});
    new ResizeObserver(() => this.size()).observe(canvas);
    calm.addEventListener('change', () => this.wake());
    document.addEventListener('visibilitychange', () => this.wake());
    this.size(); this.wake();
  }
  set(state) { this.state = state; if (state !== 'listening' && state !== 'speaking') this.want = 0; if (calm.matches) this.frame(); }
  level(rms) { this.want = Math.min(1, rms * 5); }
  size() {
    const d = Math.min(devicePixelRatio || 1, 2), c = this.canvas;
    this.w = c.clientWidth; this.h = c.clientHeight; c.width = this.w * d; c.height = this.h * d;
    this.g.setTransform(d, 0, 0, d, 0, 0); this.frame();
  }
  wake() {
    cancelAnimationFrame(this.raf);
    if (calm.matches) { this.drawn = 1; this.frame(); return; }
    const tick = now => {
      const dt = Math.min(.05, (now - (this.last || now)) / 1000); this.last = now;
      const busy = this.state === 'thinking' || this.state === 'connecting';
      this.t += dt * (1 + this.loud * 1.6); this.spin += dt * (busy ? 1.5 : .12 + this.loud * .5);
      this.loud += (this.want - this.loud) * Math.min(1, dt * 9); this.want *= 1 - Math.min(1, dt * 2);
      this.drawn = Math.min(1, this.drawn + dt / 1.5);
      this.frame();
      if (!document.hidden) this.raf = requestAnimationFrame(tick);
    };
    this.last = 0; if (!document.hidden) this.raf = requestAnimationFrame(tick);
  }
  frame() {
    const {g, w, h, t, loud} = this; if (!w) return;
    const to = INK[this.state] || INK.idle, k = calm.matches ? 1 : .07;
    this.ink = this.ink.map((v, i) => v + (to[i] - v) * k);
    const rgb = this.ink.map(Math.round).join(','), a = this.canvas.getBoundingClientRect(), b = this.focus.getBoundingClientRect();
    const cx = b.left + b.width / 2 - a.left, cy = b.top + b.height / 2 - a.top, R = b.width / 2 + 34 + loud * 12;
    const grown = 1 - (1 - this.drawn) ** 3;
    g.clearRect(0, 0, w, h); g.lineWidth = 1;
    const N = 15, gap = Math.min(15, h / 42), left = Math.max(cx, 1), right = Math.max(w - cx, 1);
    for (let j = 0; j < N; j++) {
      const s = j - (N - 1) / 2;
      g.strokeStyle = `rgba(${rgb},${.62 - Math.abs(s) * .045})`; g.beginPath();                       // the voice
      for (let x = 0; x <= left * grown; x += 5) {
        const u = x / left, env = Math.sin(Math.PI * Math.min(1, u * 1.02)) * (1 - u * .35);
        const y = cy + s * gap * (.15 + u * .28) + env * (24 + loud * 62) * Math.sin(u * 11 - t * 1.7 + s * .27) * Math.cos(u * 4.1 + t * .5 + s * .13);
        x ? g.lineTo(x, y) : g.moveTo(x, y);
      }
      g.stroke();
      const y0 = cy + s * gap * .43, y1 = cy + s * gap * 1.15; g.beginPath(); g.moveTo(cx, y0);         // the ruled page
      for (let x = 0; x <= right * grown; x += 8) { const u = Math.min(1, x / Math.min(right, 260)), e = u * u * (3 - 2 * u); g.lineTo(cx + x, y0 + (y1 - y0) * e); }
      g.stroke();
    }
    g.fillStyle = '#eef3ee'; g.beginPath(); g.arc(cx, cy, R + 13, 0, 7); g.fill();
    const petals = 12, depth = 13 + loud * 16;                                                            // the seal
    for (let i = 0; i < 10; i++) {
      g.strokeStyle = `rgba(${rgb},${i % 5 ? .5 : .95})`; g.beginPath();
      const p = i / 10 * Math.PI * 2, turn = (i % 2 ? 1 : -1) * this.spin, end = Math.PI * 2 * grown;
      for (let q = 0; q <= end + .001; q += Math.PI / 90) {
        const r = R - 6 + depth * Math.sin(petals * q + p) * (.75 + .25 * Math.sin(3 * q + t * .8)), x = cx + r * Math.cos(q + turn), y = cy + r * Math.sin(q + turn);
        q ? g.lineTo(x, y) : g.moveTo(x, y);
      }
      g.stroke();
    }
  }
}
