// Procedural Web Audio: no external files. All sounds are synthesized
// (noise bursts + oscillators). Created lazily on the first user gesture.
export class GameAudio {
  constructor() {
    this.ctx = null;
    this.enabled = true;
    this.engineNodes = null;
  }
  init() {
    if (this.ctx) { if (this.ctx.state === "suspended") this.ctx.resume(); return; }
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    this.ctx = new AC();
    this.master = this.ctx.createGain();
    this.master.gain.value = this.enabled ? 0.55 : 0;
    this.master.connect(this.ctx.destination);
    const len = this.ctx.sampleRate * 1.2;
    this.noiseBuf = this.ctx.createBuffer(1, len, this.ctx.sampleRate);
    const data = this.noiseBuf.getChannelData(0);
    for (let i = 0; i < len; i++) data[i] = Math.random() * 2 - 1;
  }
  setEnabled(on) {
    this.enabled = on;
    if (this.master) this.master.gain.value = on ? 0.55 : 0;
  }
  _noise(dur, { freq = 1800, q = 0.6, gain = 0.4, type = "lowpass", pan = 0, sweepTo = null } = {}) {
    if (!this.ctx || !this.enabled) return;
    const t = this.ctx.currentTime;
    const src = this.ctx.createBufferSource();
    src.buffer = this.noiseBuf;
    src.loop = true;
    src.playbackRate.value = 0.85 + Math.random() * 0.3;
    const filter = this.ctx.createBiquadFilter();
    filter.type = type; filter.frequency.value = freq; filter.Q.value = q;
    if (sweepTo) filter.frequency.exponentialRampToValueAtTime(Math.max(40, sweepTo), t + dur);
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(gain, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    let out = g;
    if (pan && this.ctx.createStereoPanner) {
      const p = this.ctx.createStereoPanner();
      p.pan.value = Math.max(-1, Math.min(1, pan));
      g.connect(p); out = p;
    }
    src.connect(filter).connect(g);
    out.connect(this.master);
    src.start(t); src.stop(t + dur + 0.02);
  }
  _tone(freq, dur, { type = "sine", gain = 0.2, slideTo = null, delay = 0 } = {}) {
    if (!this.ctx || !this.enabled) return;
    const t = this.ctx.currentTime + delay;
    const osc = this.ctx.createOscillator();
    osc.type = type; osc.frequency.setValueAtTime(freq, t);
    if (slideTo) osc.frequency.exponentialRampToValueAtTime(Math.max(20, slideTo), t + dur);
    const g = this.ctx.createGain();
    g.gain.setValueAtTime(gain, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    osc.connect(g).connect(this.master);
    osc.start(t); osc.stop(t + dur + 0.02);
  }
  click() { this._tone(880, 0.06, { type: "triangle", gain: 0.12 }); }
  shot(kind = "ar", dist = 0, pan = 0) {
    const vol = Math.max(0.03, 1 - dist / 160);
    if (kind === "sniper") {
      this._noise(0.5, { freq: 2600, gain: 0.85 * vol, sweepTo: 220, pan });
      this._tone(110, 0.32, { gain: 0.5 * vol, slideTo: 42 });
    } else if (kind === "shotgun") {
      this._noise(0.34, { freq: 1500, gain: 0.8 * vol, sweepTo: 180, pan });
      this._tone(90, 0.22, { gain: 0.45 * vol, slideTo: 40 });
    } else if (kind === "smg") {
      this._noise(0.1, { freq: 3200, gain: 0.42 * vol, sweepTo: 500, pan });
    } else {
      this._noise(0.16, { freq: 2800, gain: 0.55 * vol, sweepTo: 320, pan });
      this._tone(140, 0.1, { gain: 0.28 * vol, slideTo: 55 });
    }
  }
  dryFire() { this._noise(0.05, { freq: 4000, gain: 0.12, type: "highpass" }); }
  reload() {
    this._noise(0.06, { freq: 2400, gain: 0.16, type: "bandpass", q: 2 });
    setTimeout(() => this._noise(0.06, { freq: 1700, gain: 0.18, type: "bandpass", q: 2 }), 260);
    setTimeout(() => this._noise(0.08, { freq: 3000, gain: 0.2, type: "bandpass", q: 2 }), 620);
  }
  footstep(run = false) {
    this._noise(0.09, { freq: run ? 700 : 520, gain: run ? 0.1 : 0.06, sweepTo: 160 });
  }
  land() { this._noise(0.18, { freq: 500, gain: 0.25, sweepTo: 120 }); }
  hit(kill = false) {
    this._tone(kill ? 1320 : 990, 0.07, { type: "triangle", gain: 0.16 });
    if (kill) this._tone(1760, 0.12, { type: "triangle", gain: 0.16, delay: 0.07 });
  }
  hurt() { this._tone(160, 0.16, { type: "sawtooth", gain: 0.14, slideTo: 90 }); }
  pickup() { this._tone(660, 0.09, { type: "triangle", gain: 0.14 }); this._tone(990, 0.11, { type: "triangle", gain: 0.12, delay: 0.07 }); }
  heal() { this._tone(523, 0.18, { type: "sine", gain: 0.12 }); this._tone(784, 0.24, { type: "sine", gain: 0.12, delay: 0.14 }); }
  zoneWarn() { this._tone(740, 0.16, { type: "square", gain: 0.07 }); this._tone(740, 0.16, { type: "square", gain: 0.07, delay: 0.24 }); }
  explosion(dist = 0) {
    const vol = Math.max(0.05, 1 - dist / 180);
    this._noise(0.9, { freq: 900, gain: 0.95 * vol, sweepTo: 60 });
    this._tone(64, 0.7, { gain: 0.7 * vol, slideTo: 30 });
  }
  throwWhoosh() { this._noise(0.25, { freq: 900, gain: 0.1, type: "bandpass", q: 1.4, sweepTo: 2400 }); }
  parachute() { this._noise(0.7, { freq: 1100, gain: 0.22, sweepTo: 300 }); }
  punch() { this._noise(0.12, { freq: 600, gain: 0.3, sweepTo: 140 }); }
  engineStart() {
    if (!this.ctx || this.engineNodes) return;
    const osc = this.ctx.createOscillator();
    osc.type = "sawtooth"; osc.frequency.value = 55;
    const sub = this.ctx.createOscillator();
    sub.type = "square"; sub.frequency.value = 28;
    const filter = this.ctx.createBiquadFilter();
    filter.type = "lowpass"; filter.frequency.value = 420;
    const gain = this.ctx.createGain();
    gain.gain.value = 0.0;
    osc.connect(filter); sub.connect(filter); filter.connect(gain).connect(this.master);
    osc.start(); sub.start();
    this.engineNodes = { osc, sub, filter, gain };
  }
  engineUpdate(rpm01, throttle) {
    if (!this.engineNodes) return;
    const t = this.ctx.currentTime;
    const f = 52 + rpm01 * 130;
    this.engineNodes.osc.frequency.setTargetAtTime(f, t, 0.08);
    this.engineNodes.sub.frequency.setTargetAtTime(f / 2, t, 0.08);
    this.engineNodes.filter.frequency.setTargetAtTime(380 + rpm01 * 900, t, 0.1);
    this.engineNodes.gain.gain.setTargetAtTime(this.enabled ? 0.05 + throttle * 0.05 : 0, t, 0.1);
  }
  engineStop() {
    if (!this.engineNodes) return;
    const n = this.engineNodes;
    this.engineNodes = null;
    n.gain.gain.setTargetAtTime(0, this.ctx.currentTime, 0.06);
    setTimeout(() => { try { n.osc.stop(); n.sub.stop(); } catch { /* already stopped */ } }, 300);
  }
  jingle() {
    const notes = [523, 659, 784, 1047, 784, 1047];
    notes.forEach((f, i) => this._tone(f, 0.34, { type: "triangle", gain: 0.18, delay: i * 0.17 }));
  }
  defeat() {
    [392, 330, 262].forEach((f, i) => this._tone(f, 0.4, { type: "triangle", gain: 0.14, delay: i * 0.22 }));
  }
}
