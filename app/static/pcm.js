// Runs beside the page, on the sound thread: turns the microphone into 16 kHz, 16-bit sound in pieces of 100 ms, with its loudness.
class Pcm extends AudioWorkletProcessor {
  constructor() { super(); this.step = sampleRate / 16000; this.at = 0; this.sum = 0; this.n = 0; this.out = new Int16Array(1600); this.k = 0; this.power = 0; }
  process([input]) {
    const x = input[0]; if (!x) return true;
    for (let i = 0; i < x.length; i++) {
      this.sum += x[i]; this.n++; this.at++;
      if (this.at >= this.step) {
        const v = Math.max(-1, Math.min(1, this.sum / this.n)); this.at -= this.step; this.sum = this.n = 0;
        this.out[this.k++] = v * 32767; this.power += v * v;
        if (this.k === 1600) { const piece = this.out.slice(); this.port.postMessage({piece: piece.buffer, level: Math.sqrt(this.power / 1600)}, [piece.buffer]); this.k = 0; this.power = 0; }
      }
    }
    return true;
  }
}
registerProcessor('pcm', Pcm);
