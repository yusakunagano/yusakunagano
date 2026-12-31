// ---- 効果音（WebAudioで合成。音声ファイルは使わない）----
let actx = null;
function audio(){ if (!actx) { try { actx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { return null; } } if (actx.state === 'suspended') actx.resume(); return actx; }
addEventListener('pointerdown', audio, { once: false, passive: true }); addEventListener('keydown', audio, { passive: true });
// 本物の打球音に近づける：ピッチが動く「ピコッ」ではなく、ガットにボールが当たる短い「ボコッ」という破裂音
// ＝ 帯域を絞ったノイズの一瞬のアタック ＋ 低い胴鳴り ＋ ごく短いガットの響き ＋ スタジアムの軽い残響
let noiseBuf = null, verb = null;
function noise(a){ if (!noiseBuf) { noiseBuf = a.createBuffer(1, a.sampleRate * 0.25, a.sampleRate); const d = noiseBuf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1; } const n = a.createBufferSource(); n.buffer = noiseBuf; return n; }
function out(a){
  if (!verb) { // 会場の響き：最初に客席からの反射、続いてゆっくり消える残響
    const len = Math.floor(a.sampleRate * 1.5), ir = a.createBuffer(2, len, a.sampleRate), conv = a.createConvolver();
    for (let ch = 0; ch < 2; ch++) {
      const d = ir.getChannelData(ch); let low = 0;
      for (let i = 0; i < len; i++) { const t = i / a.sampleRate, cut = .16 + .5 * Math.exp(-t * 5); low += ((Math.random() * 2 - 1) - low) * cut; d[i] = t < .03 ? 0 : low * Math.exp(-t * 4.6) * .5; }
      for (const [t, g] of [[.043, .8], [.061, -.55], [.083, .5], [.112, -.34], [.147, .26]]) d[Math.floor((t + ch * .0037) * a.sampleRate)] += g;
    }
    conv.buffer = ir;
    const dry = a.createGain(), wet = a.createGain(); wet.gain.value = .3;
    const cap = a.createWaveShaper(); cap.curve = Float32Array.from({ length: 2049 }, (_, i) => { const x = i / 512 - 2, m = Math.abs(x); return m < .7 ? x : Math.sign(x) * (.7 + .28 * Math.tanh((m - .7) / .28)); }); // 大きすぎる音だけを丸めて、音割れさせない
    const fit = a.createGain(); fit.gain.value = .5; fit.connect(cap); cap.connect(a.destination);
    dry.connect(fit); dry.connect(conv); conv.connect(wet); wet.connect(fit);
    verb = dry;
  }
  return verb;
}
// 音の場所：左右、距離による小ささ・こもり・遅れ（遠いコートの音は一瞬あとに届く）
function placed(a, at){
  const o = out(a);
  if (!at || typeof viewSign !== 'function' || state === 'menu') return { o, late: 0, far: 0 };
  const s = viewSign(), depth = Math.max(0, HL + 5 - at.y * s), far = Math.min(1, depth / 34);
  const g = a.createGain(), lp = a.createBiquadFilter(); g.gain.value = 1 / (1 + 1.25 * far * far + .35 * far);
  lp.type = 'lowpass'; lp.frequency.value = 15000 * Math.pow(.26, far); g.connect(lp);
  if (a.createStereoPanner) { const p = a.createStereoPanner(); p.pan.value = Math.max(-.7, Math.min(.7, at.x * s / 9)) * (1 - .4 * far); lp.connect(p); p.connect(o); }
  else lp.connect(o);
  return { o: g, late: depth / 343, far };
}
function env(a, g, t, peak, dec){ g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(peak, t + 0.0015); g.gain.exponentialRampToValueAtTime(0.0001, t + dec); }
// kind: '' 平らな当たり、slice 切る音、volley 短く乾いた音、serve 高く鋭い音、frame わくに当たる音
function playHit(power = 1, at = null, kind = ''){
  const a = actx; if (!a || a.state !== 'running') return;
  const { o, late } = placed(a, at), t = a.currentTime + late, v = Math.min(1.35, power), jitter = .95 + Math.random() * .1;
  const burst = (type, f, q, peak, dec, when = 0) => { const n = noise(a), b = a.createBiquadFilter(), g = a.createGain(); b.type = type; b.frequency.value = f * jitter; b.Q.value = q; env(a, g, t + when, peak, dec); n.connect(b); b.connect(g); g.connect(o); n.start(t + when, Math.random() * .15); n.stop(t + when + dec + .02); };
  const ring = (f, peak, dec, drop = 1) => { const w = a.createOscillator(), g = a.createGain(); w.type = 'sine'; w.frequency.setValueAtTime(f * jitter, t); if (drop !== 1) w.frequency.exponentialRampToValueAtTime(f * jitter * drop, t + dec); env(a, g, t, peak, dec); w.connect(g); g.connect(o); w.start(t); w.stop(t + dec + .02); };
  if (kind === 'frame') { burst('bandpass', 2100, 2.5, .5, .02); ring(870, .22, .09); ring(1930, .1, .06); ring(210, .2, .04); return; }
  const slice = kind === 'slice', volley = kind === 'volley', serve = kind === 'serve';
  burst('bandpass', (slice ? 1900 : volley ? 1500 : 1050) + 620 * v, .8, (slice ? .48 : .95) * v, volley ? .022 : slice ? .05 : .032); // ガットに当たる瞬間
  burst('highpass', 3600, .5, (serve ? .34 : .2) * v, .011);
  if (slice) burst('bandpass', 3000, .9, .13 * v, .095, .004); // ボールの表面をこする音
  ring((serve ? 235 : volley ? 225 : 180) + 45 * v, (slice ? .2 : .42) * v, volley ? .036 : .052, .72); // 胴鳴り
  ring(serve ? 610 : 480 + 60 * Math.random(), .1 * v, volley ? .05 : .085); // ガットの響き
  if (v > .92) { // 強打の重み：腹に響く低い音と、ガットがはじける高い音
    const w = Math.min(1, (v - .92) / .4);
    ring(92, .2 + .5 * w, .11, .7); ring(58, .16 + .5 * w, .17, .72); burst('lowpass', 520, .7, .14 + .34 * w, .07);
    burst('bandpass', 2700, .7, .2 + .45 * w, .02, .001);
  }
}
// 踏み込んだ足が地面をたたく音
function playStomp(v, at = null){
  const a = actx; if (!a || a.state !== 'running') return;
  const { o, late } = placed(a, at), t = a.currentTime + late, on = footing(), n = noise(a), f = a.createBiquadFilter(), g = a.createGain();
  f.type = 'lowpass'; f.frequency.value = on === 'clay' ? 900 : on === 'grass' ? 420 : 620; env(a, g, t, .34 * v, .075); n.connect(f); f.connect(g); g.connect(o); n.start(t, Math.random() * .15); n.stop(t + .1);
  const w = a.createOscillator(), h = a.createGain(); w.type = 'sine'; w.frequency.setValueAtTime(118, t); w.frequency.exponentialRampToValueAtTime(56, t + .1); env(a, h, t, .3 * v, .12); w.connect(h); h.connect(o); w.start(t); w.stop(t + .15);
}
// 強く打つ時に漏れる声：息の混じった短い声を計算で作る（選手ごとに高さが少し違う）
const grunts = {};
function playGrunt(p, v){
  const a = actx; if (!a || a.state !== 'running') return;
  const woman = p.char?.sex === 'f', key = woman ? 'f' : 'm';
  const set = grunts[key] ??= [0, 1, 2].map(i => { const b = a.createBuffer(1, 22050 * .5 | 0, 22050), d = b.getChannelData(0), len = [.17, .24, .2][i];
    addVoice(d, 22050, { start: 0, span: .05, vowel: [0, 5, 1][i], len: [len, len], gap: [9, 9], pause: 0, pitch: woman ? 330 : 158, size: woman ? 1.16 : .98, glide: -.35, air: 1.15, rise: .14, fall: .55, gain: 1 }); evenOut(d, .2); return b; });
  const { o, late } = placed(a, p), n = a.createBufferSource(), g = a.createGain(), id = p.char?.id || ''; let h = 0; for (const c of id) h = (h * 31 + c.charCodeAt(0)) % 97;
  n.buffer = set[Math.random() * 3 | 0]; n.playbackRate.value = .93 + .14 * h / 97 + .05 * Math.random(); g.gain.value = .34 * v; n.connect(g); g.connect(o); n.start(a.currentTime + late);
}
// タイトルとメニューで流す音楽：128BPM、Am-F-C-G の4小節ループ（キック・スネア・ハイハット・ベース・アルペジオ・パッド）
const music = { on: false, timer: null, step: 0, next: 0, bus: null };
function musicStart(song){
  song = song || (document.getElementById('title') && !document.getElementById('title').classList.contains('hidden') ? 'title' : 'menu');
  if (music.on && music.song !== song) musicStop();
  const a = audio(); if (!a || music.on) return; if (a.state !== 'running') { a.resume().then(() => { if (!music.on) musicStart(song); }).catch(() => {}); return; }
  music.song = song; const MENU = song === 'title'; // トップ画面はゆったりした曲、2画面目はテンポの速い曲
  try { if (lsGet('tennis-music', '1') === '0') return; } catch (e) {}
  music.on = true; music.bus = a.createGain(); music.bus.gain.setValueAtTime(0.0001, a.currentTime); music.bus.gain.exponentialRampToValueAtTime(0.22, a.currentTime + 0.8); music.bus.connect(a.destination);
  music.step = 0; music.next = a.currentTime + 0.05;
  const SPB = 60 / (MENU ? 112 : 128) / 4; // 16分音符
  const CH = MENU ? [[48, 52, 55], [57, 60, 64], [53, 57, 60], [55, 59, 62]] : [[57, 60, 64], [53, 57, 60], [48, 52, 55], [55, 59, 62]]; // 選手選択：C Am F G（明るくはずむ）／タイトル：Am F C G
  const hz = n => 440 * Math.pow(2, (n - 69) / 12);
  const tone = (type, f, t, d, g, cut) => { const o = a.createOscillator(), e = a.createGain(); o.type = type; o.frequency.value = f; let node = o; if (cut) { const lp = a.createBiquadFilter(); lp.type = 'lowpass'; lp.frequency.setValueAtTime(cut, t); lp.frequency.exponentialRampToValueAtTime(cut * 0.3, t + d); o.connect(lp); node = lp; } e.gain.setValueAtTime(0.0001, t); e.gain.exponentialRampToValueAtTime(g, t + 0.005); e.gain.exponentialRampToValueAtTime(0.0001, t + d); node.connect(e); e.connect(music.bus); o.start(t); o.stop(t + d + 0.02); };
  const nz = (t, d, g, f, type) => { const n = noise(a), bp = a.createBiquadFilter(), e = a.createGain(); bp.type = type; bp.frequency.value = f; e.gain.setValueAtTime(g, t); e.gain.exponentialRampToValueAtTime(0.0001, t + d); n.connect(bp); bp.connect(e); e.connect(music.bus); n.start(t, Math.random() * 0.1); n.stop(t + d + 0.02); };
  const kick = t => { const o = a.createOscillator(), e = a.createGain(); o.frequency.setValueAtTime(150, t); o.frequency.exponentialRampToValueAtTime(42, t + 0.12); e.gain.setValueAtTime(0.9, t); e.gain.exponentialRampToValueAtTime(0.0001, t + 0.28); o.connect(e); e.connect(music.bus); o.start(t); o.stop(t + 0.3); };
  const sched = () => {
    if (!music.on) return;
    while (music.next < a.currentTime + 0.15) {
      const st = music.step, t = music.next, bar = Math.floor(st / 16) % 4, k = st % 16, ch = CH[bar];
      if (k % 4 === 0) kick(t);
      if ((k === 4 || k === 12) || (MENU && k === 14)) { nz(t, 0.16, MENU && k === 14 ? 0.25 : 0.5, 1800, 'bandpass'); tone('triangle', 190, t, 0.08, 0.15); }
      if (k % 2 === 0) nz(t, k % 4 === 2 ? 0.07 : 0.03, k % 4 === 2 ? 0.22 : 0.1, 8000, 'highpass');
      if (k % 2 === 0) tone('sawtooth', hz(ch[0] - 24 + (k % 4 === 2 ? 12 : 0)), t, SPB * 1.8, 0.16, 900);
      if (MENU) { if (k % 2 === 0 || k === 7 || k === 15) tone('triangle', hz(ch[[0, 2, 1, 2, 0, 1, 2, 1][(k >> 1) % 8]] + 24), t, SPB * 1.4, 0.06, 4000); if (k === 6 || k === 14) tone('sine', hz(ch[2] + 36), t, SPB * 2, 0.03); }
      else tone('square', hz(ch[[0, 1, 2, 1][k % 4]] + 12 + (k >= 8 ? 12 : 0)), t, SPB * 0.9, 0.045, 3200);
      if (k === 0) ch.forEach(n => tone('sawtooth', hz(n), t, SPB * 15, 0.035, 1400));
      if (bar === 3 && k >= 12) nz(t, 0.1, 0.25, 1200 + k * 200, 'bandpass'); // つなぎのフィル
      music.step++; music.next += SPB;
    }
  };
  sched(); music.timer = setInterval(sched, 40);
}
function musicStop(){
  if (!music.on) return; music.on = false; clearInterval(music.timer);
  const a = actx, b = music.bus; if (a && b) { b.gain.cancelScheduledValues(a.currentTime); b.gain.setValueAtTime(b.gain.value, a.currentTime); b.gain.exponentialRampToValueAtTime(0.0001, a.currentTime + 0.6); setTimeout(() => b.disconnect(), 800); }
}
const footing = () => typeof surf === 'string' ? surf : 'hard';
function playStep(v, at = null){ // 足音：ハードはゴム底、クレーは砂、芝は鈍い音
  const a = actx; if (!a || a.state !== 'running') return;
  const { o, late } = placed(a, at), t = a.currentTime + late, on = footing(), n = noise(a), f = a.createBiquadFilter(), g = a.createGain();
  f.type = 'bandpass'; f.frequency.value = (on === 'clay' ? 1500 : on === 'grass' ? 260 : 520) + Math.random() * 300; f.Q.value = on === 'clay' ? .5 : 1.2;
  env(a, g, t, (on === 'grass' ? .12 : .085) * v, on === 'clay' ? .06 : .04); n.connect(f); f.connect(g); g.connect(o); n.start(t, Math.random() * 0.15); n.stop(t + 0.08);
}
// 急に止まる・切り返す時：ハードは「キュッ」、クレーは「ザーッ」と滑る、芝はこする音
let lastSkid = 0;
function playSkid(v, at = null, force = false){
  const a = actx; if (!a || a.state !== 'running' || a.currentTime - lastSkid < (force ? .08 : .22)) return;
  lastSkid = a.currentTime;
  const { o, late } = placed(a, at), t = a.currentTime + late, on = footing();
  if (on === 'hard') {
    const len = .055 + .07 * Math.random() * v, base = 880 + 520 * Math.random(), g = a.createGain(), bp = a.createBiquadFilter();
    bp.type = 'bandpass'; bp.frequency.value = base * 2.1; bp.Q.value = 1.1;
    for (const k of [1, 1.013]) { const w = a.createOscillator(); w.type = 'sawtooth'; w.frequency.setValueAtTime(base * k * .8, t); w.frequency.linearRampToValueAtTime(base * k * 1.18, t + len * .35); w.frequency.linearRampToValueAtTime(base * k * .96, t + len); w.connect(bp); w.start(t); w.stop(t + len + .03); }
    g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime(.05 * v, t + .012); g.gain.setValueAtTime(.045 * v, t + len * .7); g.gain.linearRampToValueAtTime(.0001, t + len + .02);
    bp.connect(g); g.connect(o); return;
  }
  const len = on === 'clay' ? .2 + .28 * v : .12 + .1 * v, n = noise(a), f = a.createBiquadFilter(), g = a.createGain(); n.loop = true;
  f.type = 'bandpass'; f.Q.value = .6; f.frequency.setValueAtTime(on === 'clay' ? 2100 : 700, t); f.frequency.linearRampToValueAtTime(on === 'clay' ? 1050 : 420, t + len);
  g.gain.setValueAtTime(.0001, t); g.gain.linearRampToValueAtTime((on === 'clay' ? .11 : .07) * v, t + .03); g.gain.exponentialRampToValueAtTime(.0001, t + len);
  n.connect(f); f.connect(g); g.connect(o); n.start(t, Math.random() * .15); n.stop(t + len + .02);
}
function playBounce(speed = 14, at = null){
  const a = actx; if (!a || a.state !== 'running') return;
  const { o, late } = placed(a, at), t = a.currentTime + late, on = footing(), v = Math.max(.12, Math.min(1.25, speed / 16));
  const n = noise(a), lp = a.createBiquadFilter(), gn = a.createGain();
  lp.type = 'lowpass'; lp.frequency.value = on === 'hard' ? 1250 : on === 'clay' ? 950 : 620; env(a, gn, t, (on === 'grass' ? .3 : .42) * v, on === 'grass' ? .05 : .036);
  n.connect(lp); lp.connect(gn); gn.connect(o); n.start(t, Math.random() * 0.15); n.stop(t + 0.07);
  const b = a.createOscillator(), gb = a.createGain(), f = on === 'grass' ? 96 : on === 'clay' ? 128 : 152; b.type = 'sine'; b.frequency.setValueAtTime(f * 1.25, t); b.frequency.exponentialRampToValueAtTime(f * .8, t + .06);
  env(a, gb, t, .24 * v, .06); b.connect(gb); gb.connect(o); b.start(t); b.stop(t + 0.08);
  if (on !== 'hard') { const r = noise(a), h = a.createBiquadFilter(), g = a.createGain(); h.type = 'highpass'; h.frequency.value = on === 'clay' ? 2600 : 1800; env(a, g, t, .06 * v, on === 'clay' ? .07 : .045); r.connect(h); h.connect(g); g.connect(o); r.start(t, Math.random() * .1); r.stop(t + .09); }
}

// ---- 観客の声と拍手。何十人分の声・手拍子を計算で作り、繰り返し流す ----
const arena = { made: 0, beds: {}, level: {}, on: false };
const VOWEL = [[700, 1150, 2500], [450, 900, 2400], [480, 1750, 2500], [330, 2100, 2800], [360, 800, 2300], [600, 1050, 2400]];
// Voices: a buzzing source through three resonances, cut into syllables. Wraps around so it loops.
function addVoice(d, rate, o){
  const N = d.length, dt = 1 / rate; let at = o.start * rate | 0, spent = 0;
  while (spent < o.span) {
    const len = o.len[0] + Math.random() * (o.len[1] - o.len[0]), n = len * rate | 0, vow = VOWEL[o.vowel ?? (Math.random() * VOWEL.length | 0)];
    const f0 = o.pitch * (.88 + .24 * Math.random()), size = o.size, r = vow.map((f, i) => { const w = 2 * Math.PI * f * size * dt, k = Math.exp(-Math.PI * [90, 110, 170][i] * dt); return [2 * k * Math.cos(w), -k * k, (1 - k) * [1, .7, .35][i]]; });
    const y1 = [0, 0, 0], y2 = [0, 0, 0]; let ph = Math.random();
    for (let i = 0; i < n; i++) {
      const u = i / n; ph += f0 * (1 + o.glide * (u - .4)) * dt; if (ph > 1) ph -= 1;
      const src = (ph < .35 ? ph * 5.7 - 1 : 1 - (ph - .35) * 3.08) + (Math.random() - .5) * o.air; let s = 0;
      for (let j = 0; j < 3; j++) { const y = src * r[j][2] + r[j][0] * y1[j] + r[j][1] * y2[j]; y2[j] = y1[j]; y1[j] = y; s += y; }
      d[(at + i) % N] += s * Math.min(1, u / o.rise) * Math.min(1, (1 - u) / o.fall) * o.gain;
    }
    const gap = o.gap[0] + Math.random() * (o.gap[1] - o.gap[0]) + (Math.random() < o.pause ? .5 + Math.random() : 0);
    at = (at + n + (gap * rate | 0)) % N; spent += len + gap;
  }
}
function evenOut(d, peak){ let m = 0, sum = 0; for (const v of d) { m = Math.max(m, Math.abs(v)); sum += v * v; } const k = peak / Math.max(.001, Math.sqrt(sum / d.length)); for (let i = 0; i < d.length; i++) d[i] = Math.tanh(d[i] * k); }
const ARENA_JOBS = [
  a => { arena.beds.talk = a.createBuffer(1, 22050 * 6, 22050); },
  ...Array.from({ length: 9 }, () => a => { const d = arena.beds.talk.getChannelData(0); for (let i = 0; i < 4; i++) { const woman = Math.random() < .5; addVoice(d, 22050, { start: Math.random() * 6, span: 5, len: [.09, .24], gap: [.02, .09], pause: .16, pitch: woman ? 215 : 118, size: woman ? 1.16 : 1, glide: -.25, air: .3, rise: .18, fall: .35, gain: .3 + .7 * Math.random() ** 2 }); } }),
  () => evenOut(arena.beds.talk.getChannelData(0), .16),
  a => { // 拍手：1人ずつ音色と速さが違う
    const b = arena.beds.clap = a.createBuffer(1, 22050 * 4, 22050), d = b.getChannelData(0), N = d.length;
    for (let p = 0; p < 95; p++) {
      const rate = 3.3 + Math.random() * 2, f = 700 + 1700 * Math.random(), w = 2 * Math.PI * f / 22050, k = .955 + .025 * Math.random(), c1 = 2 * k * Math.cos(w), c2 = -k * k, near = .25 + Math.random() ** 3;
      for (let t = Math.random() / rate; t < 4; t += (1 / rate) * (.93 + .14 * Math.random())) { const s = t * 22050 | 0, g = near * (.7 + .3 * Math.random()); let y1 = 0, y2 = 0; for (let i = 0; i < 520; i++) { const y = (Math.random() - .5) * Math.exp(-i / 34) + c1 * y1 + c2 * y2; y2 = y1; y1 = y; d[(s + i) % N] += y * g; } }
    }
    evenOut(d, .17);
  },
  a => { arena.beds.cheer = a.createBuffer(1, 22050 * 5, 22050); },
  ...Array.from({ length: 6 }, () => a => { const d = arena.beds.cheer.getChannelData(0); for (let i = 0; i < 5; i++) { const woman = Math.random() < .5; addVoice(d, 22050, { start: Math.random() * 5, span: 4, vowel: Math.random() < .6 ? 0 : 5, len: [.5, 1.3], gap: [.1, .6], pause: .2, pitch: woman ? 390 : 235, size: woman ? 1.18 : 1.05, glide: -.2, air: .5, rise: .12, fall: .45, gain: .3 + .7 * Math.random() }); } }),
  () => evenOut(arena.beds.cheer.getChannelData(0), .15),
  a => { const b = arena.beds.ooh = a.createBuffer(1, 22050 * 1.7 | 0, 22050), d = b.getChannelData(0); for (let i = 0; i < 26; i++) { const woman = Math.random() < .5, len = .8 + .55 * Math.random(); addVoice(d, 22050, { start: Math.random() * .16, span: .1, vowel: Math.random() < .7 ? 4 : 1, len: [len, len], gap: [9, 9], pause: 0, pitch: woman ? 300 : 165, size: woman ? 1.15 : 1, glide: -.45, air: .5, rise: .16, fall: .6, gain: .4 + .6 * Math.random() }); } evenOut(d, .15); }
];
// 重い計算は少しずつ。準備ができしだい会場の音が始まる
function makeArena(){
  const a = actx; if (!a || arena.made >= ARENA_JOBS.length) return;
  ARENA_JOBS[arena.made++](a);
  if (arena.made >= ARENA_JOBS.length) startArena(a);
}
function startArena(a){
  arena.bus = a.createGain(); arena.bus.gain.value = 1; arena.bus.connect(out(a));
  for (const [name, cut] of [['talk', 2600], ['clap', 5200], ['cheer', 3600]]) {
    const g = arena.level[name] = a.createGain(); g.gain.value = 0; g.connect(arena.bus);
    for (const [side, rate] of [[-.75, .96], [.75, 1.05]]) { // 左右のスタンド
      const n = a.createBufferSource(), lp = a.createBiquadFilter(); n.buffer = arena.beds[name]; n.loop = true; n.playbackRate.value = rate; lp.type = 'lowpass'; lp.frequency.value = cut; n.connect(lp);
      if (a.createStereoPanner) { const p = a.createStereoPanner(); p.pan.value = side; lp.connect(p); p.connect(g); } else lp.connect(g);
      n.start(0, Math.random() * n.buffer.duration);
    }
  }
}
// 毎フレーム：サーブの前は静まり、ラリーが続くとざわつき、点が入ると沸く
function soundArena(){
  const a = actx; if (!a || a.state !== 'running') return;
  const playing = state !== 'menu' && !!ball && !(typeof VIEWER !== 'undefined' && VIEWER);
  if (playing || arena.made) makeArena();
  if (!arena.bus) return;
  const t = a.currentTime, set = (name, v, time) => arena.level[name].gain.setTargetAtTime(v, t, time);
  if (!playing || document.hidden) { set('talk', 0, .3); set('clap', 0, .3); set('cheer', 0, .3); return; }
  const e = crowd.energy || 0, quiet = state === 'serve' ? (tossing ? .1 : .3) : state === 'rally' ? .16 + Math.min(.3, Math.max(0, rallyHits - 5) * .035) : .85;
  set('talk', .24 * Math.max(quiet, e), state === 'dead' ? .35 : .6);
  set('clap', .4 * Math.pow(e, 1.25), e > .1 ? .16 : .45);
  set('cheer', .34 * Math.max(0, e - .38) * 1.6, e > .1 ? .14 : .4);
}
function playVoice(name, gain, rate = 1){
  const a = actx; if (!a || a.state !== 'running' || !arena.bus) return;
  const n = a.createBufferSource(), g = a.createGain(); n.buffer = arena.beds[name]; n.playbackRate.value = rate; g.gain.value = gain; n.connect(g); g.connect(arena.bus); n.start();
}
// 点が入ったとき。miss はミスで決まった点（ため息）
function playCrowd(mine, power = .6, miss = false){
  crowdReact(Math.max(power, .2));
  playVoice('ooh', (miss ? .5 : .3) * (.5 + .5 * power), miss ? .93 : 1.12);
}
