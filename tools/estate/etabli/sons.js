"use strict";
/* Les sons : de vrais enregistrements, rangés bout à bout dans deux bandes. Rien ne joue avant le premier geste, un
   bouton coupe tout, et une bande qui ne se charge pas laisse la page muette, sans la bloquer. */
class Sons {
  constructor(places, quiet) { this.places = places; this.quiet = quiet; this.tapes = {}; this.want = null; this.loop = null; }

  /* À appeler sur un geste : les navigateurs refusent qu'un son parte tout seul. */
  wake() {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (this.quiet || !Context) return;
    if (this.ctx) { if (this.ctx.state === "suspended") this.ctx.resume(); return; }
    const c = this.ctx = new Context(), room = c.createConvolver(), wet = c.createGain();
    this.all = c.createGain(); this.dry = c.createGain(); this.air = c.createGain();
    room.buffer = this._room(); wet.gain.value = .32; this.air.gain.value = .5;
    this.dry.connect(this.all); this.dry.connect(room).connect(wet).connect(this.all);      // les bruits sonnent dans la salle, pas les ambiances
    this.air.connect(this.all); this.all.connect(c.destination);
    for (const tape of new Set(Object.values(this.places).map(x => x[0]))) this._tape(tape);   // prêt avant qu'on en ait besoin
    if (this.want) this.place(this.want);
  }
  /* Une page cachée se tait. */
  rest(hidden) { if (this.ctx) hidden ? this.ctx.suspend() : this.ctx.resume(); }
  /* L'écho d'une salle en bois : un bruit qui s'éteint. */
  _room() {
    const n = Math.floor(this.ctx.sampleRate * 1.3), b = this.ctx.createBuffer(2, n, this.ctx.sampleRate);
    for (let side = 0; side < 2; side++) { const d = b.getChannelData(side); let low = 0; for (let i = 0; i < n; i++) { low += .35 * (Math.random() * 2 - 1 - low); d[i] = low * (1 - i / n) ** 3.2; } }
    return b;
  }
  _tape(name) { return this.tapes[name] ||= fetch(`sons/${name}.mp3`).then(r => r.arrayBuffer()).then(b => this.ctx.decodeAudioData(b)).catch(() => null); }

  async play(name, { gain = 1, rate = 1, pan = 0, after = 0 } = {}) {
    if (this.quiet || !this.ctx || !this.places[name]) return;
    const asked = this.ctx.currentTime, [tape, start, length] = this.places[name], buffer = await this._tape(tape);
    if (!buffer || this.quiet || this.ctx.currentTime - asked > .6) return;                 // arrivé trop tard : mieux vaut le silence qu'un bruit en retard
    const s = this.ctx.createBufferSource(), g = this.ctx.createGain();
    s.buffer = buffer; s.playbackRate.value = rate; g.gain.value = gain;
    const end = this.ctx.createStereoPanner ? this.ctx.createStereoPanner() : null;
    if (end) { end.pan.value = pan; s.connect(g).connect(end).connect(this.dry); } else s.connect(g).connect(this.dry);
    s.start(this.ctx.currentTime + after, start, length);
  }

  /* L'air d'un lieu, en boucle : chaque passage se fond dans le suivant. */
  async place(name) {
    this.want = name;
    if (this.quiet || !this.ctx || this.loop && this.loop.name === name) return;
    if (this.loop) this._fade(this.loop);
    const loop = this.loop = { name, out: this.ctx.createGain(), on: true }, [tape, start, length] = this.places[name], buffer = await this._tape(tape);
    if (!buffer || !loop.on) return;
    loop.out.connect(this.air);
    const turn = at => {
      if (!loop.on) return;
      const s = this.ctx.createBufferSource(), g = this.ctx.createGain(), t = Math.max(at, this.ctx.currentTime);
      s.buffer = buffer; s.connect(g).connect(loop.out);
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(1, t + 2.5); g.gain.setValueAtTime(1, t + length - 2.5); g.gain.linearRampToValueAtTime(0, t + length);
      s.start(t, start, length);
      loop.timer = setTimeout(() => turn(t + length - 2.5), (length - 4) * 1000);
    };
    turn(this.ctx.currentTime);
  }
  _fade(loop) { loop.on = false; clearTimeout(loop.timer); const g = loop.out.gain, t = this.ctx.currentTime; g.setValueAtTime(g.value, t); g.linearRampToValueAtTime(0, t + 1.5); setTimeout(() => loop.out.disconnect(), 1700); }
  /* Baisse l'air du lieu le temps d'une scène. */
  hush(seconds) { if (!this.ctx) return; const g = this.air.gain, t = this.ctx.currentTime; g.cancelScheduledValues(t); g.setValueAtTime(g.value, t); g.linearRampToValueAtTime(.12, t + .5); g.setValueAtTime(.12, t + seconds); g.linearRampToValueAtTime(.5, t + seconds + 2); }

  mute(on) {
    this.quiet = on;
    if (on && this.ctx) { if (this.loop) { this.loop.on = false; clearTimeout(this.loop.timer); this.loop = null; } this.ctx.close(); this.ctx = null; this.tapes = {}; }
    if (!on) this.wake();
  }
}
