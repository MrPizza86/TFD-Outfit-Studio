// Poses, moves and swinging cloth in the window. Only for looking: nothing here goes into the mod.
// The swinging is my own small sum with the game's numbers (gravity, stiffness, the shapes on her legs and hips), so it is close to the game, not the same.
import { code } from './bones.js';
const rot = (x, y, z) => { const c = Math.cos, s = Math.sin, r = Math.PI / 180; x *= r; y *= r; z *= r; const [a, b, d, e, f, g] = [c(x), s(x), c(y), s(y), c(z), s(z)]; return [d * f, b * e * f - a * g, a * e * f + b * g, d * g, b * e * g + a * f, a * e * g - b * f, -e, b * d, a * d]; };   // around x, then y, then z
const mul = (A, B) => { const r = new Array(9); for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) r[i * 3 + j] = A[i * 3] * B[j] + A[i * 3 + 1] * B[j + 3] + A[i * 3 + 2] * B[j + 6]; return r; };
const turn = (A, v) => [A[0] * v[0] + A[1] * v[1] + A[2] * v[2], A[3] * v[0] + A[4] * v[1] + A[5] * v[2], A[6] * v[0] + A[7] * v[1] + A[8] * v[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], plus = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], norm = a => Math.hypot(a[0], a[1], a[2]), unit = a => { const l = norm(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
/** smallest turn that takes direction a to b */
function between(a, b) { const c = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], d = dot(a, b), k = 1 / (1 + Math.max(d, -.995)); return [d + c[0] * c[0] * k, c[0] * c[1] * k - c[2], c[0] * c[2] * k + c[1], c[0] * c[1] * k + c[2], d + c[1] * c[1] * k, c[1] * c[2] * k - c[0], c[0] * c[2] * k - c[1], c[1] * c[2] * k + c[0], d + c[2] * c[2] * k]; }
const W = 2 * Math.PI, S = Math.sin, pos = v => Math.max(0, v), arms = (down, fl, fr, el, er) => ({ 'L-UpperArm': [fl, down, 0], 'R-UpperArm': [fr, -down, 0], 'L-Forearm': [el, 0, 0], 'R-Forearm': [er, 0, 0] });
/** pose name -> turns in degrees around x (leg or arm to the front), y, z for each main bone, at time t (seconds). air: wind from the front, rise: up and down */
export const POSES = {
  rest: { name: 'No motion', f: () => ({}) }, stand: { name: 'Standing', f: () => arms(34, 4, 4, 12, 12) },
  lean: { name: 'Leaning forward', f: () => ({ 'Pelvis': [-20, 0, 0], 'Spine1': [-12, 0, 0], 'L-Thigh': [22, 0, 0], 'R-Thigh': [18, 0, 0], ...arms(30, 14, 14, 20, 20) }) },
  step: { name: 'Big step', f: () => ({ 'L-Thigh': [38, 0, 0], 'L-Calf': [-22, 0, 0], 'R-Thigh': [-24, 0, 0], 'R-Calf': [-14, 0, 0], ...arms(32, -28, 28, 15, 25) }) },
  sit: { name: 'Sitting', f: () => ({ 'L-Thigh': [84, 0, 4], 'R-Thigh': [84, 0, -4], 'L-Calf': [-84, 0, 0], 'R-Calf': [-84, 0, 0], ...arms(30, 34, 34, 30, 30) }) },
  crouch: { name: 'Crouching', f: () => ({ 'Pelvis': [-22, 0, 0], 'L-Thigh': [96, 0, 8], 'R-Thigh': [64, 0, -8], 'L-Calf': [-92, 0, 0], 'R-Calf': [-108, 0, 0], ...arms(30, 34, 24, 45, 45) }) },
  up: { name: 'Arms up', f: () => ({ 'L-UpperArm': [0, -92, 0], 'R-UpperArm': [0, 92, 0], 'L-Clavicle': [0, -12, 0], 'R-Clavicle': [0, 12, 0] }) },
  aim: { name: 'Arms to the front', f: () => ({ 'L-UpperArm': [74, 26, 12], 'R-UpperArm': [74, -26, -12], 'L-Forearm': [12, 0, 0], 'R-Forearm': [12, 0, 0] }) },
  walk: { name: 'Walking', move: true, f: t => { const a = t * W * .95, s = S(a), l = S(a - .9), r = S(a + Math.PI - .9); return { rise: 1.2 * Math.abs(s), air: 35, 'Pelvis': [-3, 0, 5 * s], 'Spine1': [0, 0, -7 * s], 'L-Thigh': [24 * s + 3, 0, 0], 'R-Thigh': [-24 * s + 3, 0, 0], 'L-Calf': [-34 * pos(l) - 4, 0, 0], 'R-Calf': [-34 * pos(r) - 4, 0, 0], ...arms(33, -20 * s, 20 * s, 16, 16) }; } },
  run: { name: 'Running', move: true, f: t => { const a = t * W * 1.45, s = S(a), l = S(a - 1.1), r = S(a + Math.PI - 1.1); return { rise: 5 * Math.abs(s), air: 110, 'Pelvis': [-12, 0, 8 * s], 'Spine1': [-6, 0, -12 * s], 'L-Thigh': [44 * s + 18, 0, 0], 'R-Thigh': [-44 * s + 18, 0, 0], 'L-Calf': [-78 * pos(l) - 14, 0, 0], 'R-Calf': [-78 * pos(r) - 14, 0, 0], ...arms(30, -42 * s, 42 * s, 72, 72) }; } },
  spin: { name: 'Turning around', move: true, f: t => ({ whole: 150 * S(t * 2.4), ...arms(26, 0, 0, 12, 12) }) },
  jump: { name: 'Jumping', move: true, f: t => { const p = (t % 1.5) / 1.5, h = p < .6 ? 4 * (p / .6) * (1 - p / .6) : 0, k = p > .6 ? S((p - .6) / .4 * Math.PI) : 0; return { rise: 55 * h - 14 * k, 'L-Thigh': [22 * h + 48 * k, 0, 0], 'R-Thigh': [10 * h + 48 * k, 0, 0], 'L-Calf': [-34 * h - 82 * k, 0, 0], 'R-Calf': [-20 * h - 82 * k, 0, 0], ...arms(30 - 40 * h, 10, 10, 20, 20) }; } }
};
const FEEL = { light: { stiff: .010, drag: .965, pull: 1 }, normal: { stiff: .022, drag: .95, pull: 1.15 }, heavy: { stiff: .045, drag: .93, pull: 1.3 } };
/** shapes cloth bumps into, at rest: [main bone, end, end, radius]. The same as in the game's physics file */
const SHAPES = [['L-Thigh', [9.5, -2.4, 97.5], [8.2, -4, 66], 10.75], ['R-Thigh', [-9.5, -2.1, 97.5], [-8.2, -3.7, 66], 10.75], ['L-Calf', [8.3, -3.3, 68.9], [6.6, -7.2, 24.1], 8.5], ['R-Calf', [-8.3, -3.3, 68.9], [-6.6, -7.2, 24.1], 8.5], ['Pelvis', [0, -3.7, 98], [0, -3.7, 98], 12]], BACK = ['Spine2', [0, -1, 112], [0, -2.5, 134], 9.5];
export class Motion {
  /** chains: [{J, feel, at (main bone name) or bone (number), codes: bone numbers of the joints in the weights}] */
  constructor(M, chains, weights) {
    const b = M.base, n = b.names.length; this.M = M; this.par = b.par; this.rest = b.bones; this.n = n; this.at = new Map(b.names.map((x, i) => [x.replace('Bip001-', ''), i])); this.t = 0; this.wind = 0; this.chains = []; const slot = new Map; let next = n;
    for (const c of chains) { const J = c.J.map(p => p.slice()), up = c.bone !== undefined ? b.par[c.bone] : this.at.get(c.at.replace('Bip001-', '')) ?? 0; if (J.length < 2) continue; const ids = c.codes.map(k => { if (k < n) return k; slot.set(k, next); return next++; }); let L = J.slice(1).map((p, i) => norm(sub(p, J[i]))); const last = plus(J[J.length - 1], unit(sub(J[J.length - 1], J[J.length - 2])), L[L.length - 1] * .8); J.push(last); L.push(L[L.length - 1] * .8); this.chains.push({ J, L, ids, up, feel: FEEL[c.feel] || FEEL.light, X: J.map(p => p.slice()), O: J.map(p => p.slice()), free: c.free !== false }); }
    this.driven = new Set(this.chains.flatMap(c => c.ids)); this.R = Array.from({ length: next }, () => [1, 0, 0, 0, 1, 0, 0, 0, 1]); this.T = new Float32Array(next * 3); const w = weights || M.weights(), B = this.B = new Uint16Array(w.b.length); for (let i = 0; i < B.length; i++) { const x = w.b[i]; B[i] = x < n ? x : slot.get(x) ?? 0; } this.V = w.v;
    this.P = new Float32Array(M.now); this.N = new Int8Array(M.nor);
    this.shapes = SHAPES.map(([bone, p, q, r]) => ({ bone: this.at.get(bone), p, q, r })).filter(s => s.bone !== undefined); if (chains.some(c => /Spine|Neck|Clavicle/.test(c.at || ''))) this.shapes.push({ bone: this.at.get(BACK[0]), p: BACK[1], q: BACK[2], r: BACK[3] });
  }
  /** bones for this pose. Every turn is around the bone's own place, on top of what its parent does */
  pose(name, amount = 1) {
    const p = POSES[name].f(this.t), { R, T, rest, par, n } = this, own = new Map; for (const k in p) if (Array.isArray(p[k]) && this.at.has(k)) own.set(this.at.get(k), p[k]); this.air = (p.air || 0); const whole = rot(0, 0, (p.whole || 0) * amount), rise = (p.rise || 0) * amount;
    for (let i = 0; i < n; i++) { if (this.driven.has(i)) continue; const a = par[i], q = own.get(i), A = a >= 0 ? R[a] : whole, x = [rest[i * 3], rest[i * 3 + 1], rest[i * 3 + 2]]; let t = a >= 0 ? [T[a * 3], T[a * 3 + 1], T[a * 3 + 2]] : [0, 0, rise], r = A; if (q) { const c = plus(turn(A, x), t); r = mul(A, rot(q[0] * amount, q[1] * amount, q[2] * amount)); t = sub(c, turn(r, x)); } R[i] = r; T.set(t, i * 3); }
  }
  place(i, p) { return plus(turn(this.R[i], p), [this.T[i * 3], this.T[i * 3 + 1], this.T[i * 3 + 2]]); }
  /** chains swing for dt seconds */
  swing(dt) {
    const steps = Math.max(1, Math.min(6, Math.round(dt * 240))), h = dt / steps, sh = this.shapes.map(s => ({ a: this.place(s.bone, s.p), b: this.place(s.bone, s.q), r: s.r }));
    for (const c of this.chains) {
      const top = this.place(c.up, c.J[0]), A = this.R[c.up], { X, O, J, L, feel } = c; for (let s = 0; s < steps; s++) {
        const from = X[0], pin = plus(from, sub(top, from), 1 / (steps - s)); X[0] = pin; O[0] = pin; let dir = A;
        for (let j = 1; j < X.length; j++) { const v = sub(X[j], O[j]), k = feel.drag ** (h * 240); O[j] = X[j]; const gust = this.wind || this.air ? .75 + .25 * S(this.t * 7 + j) : 0; X[j] = [X[j][0] + v[0] * k, X[j][1] + v[1] * k - (this.wind * 9 + this.air) * gust * h * h, X[j][2] + v[2] * k - 980 * feel.pull * h * h]; }
        for (let j = 1; j < X.length; j++) { const want = turn(dir, sub(J[j], J[j - 1])), g = plus(X[j - 1], want), f = Math.min(1, feel.stiff * (h * 240)); X[j] = plus(X[j], sub(g, X[j]), f); dir = mul(between(unit(want), unit(sub(X[j], X[j - 1]))), dir); }
        for (let r = 0; r < 3; r++) { for (const q of sh) for (let j = 1; j < X.length; j++) { const d = sub(q.b, q.a), l = dot(d, d), t = l > 1e-9 ? Math.max(0, Math.min(1, dot(sub(X[j], q.a), d) / l)) : 0, m = plus(q.a, d, t), w = sub(X[j], m), e = norm(w); if (e < q.r && e > 1e-6) X[j] = plus(m, w, q.r / e); } for (let j = 1; j < X.length; j++) { const w = sub(X[j], X[j - 1]), e = norm(w) || 1; X[j] = plus(X[j - 1], w, L[j - 1] / e); } }
      }
    } this.shapesNow = sh;
  }
  /** bones of the chains follow their joints */
  follow() { for (const c of this.chains) { let A = this.R[c.up]; for (let j = 0; j < c.ids.length; j++) { const r = unit(turn(A, sub(c.J[j + 1], c.J[j]))), d = unit(sub(c.X[j + 1], c.X[j])); A = mul(between(r, d), A); const i = c.ids[j]; this.R[i] = A; this.T.set(sub(c.X[j], turn(A, c.J[j])), i * 3); } } }
  /** cloth and skin on the bones */
  skin() {
    const { M, B, V, R, T, P, N } = this, n = M.nv, Q = M.now, F = M.nor, m = R.length, A = this.A || (this.A = new Float32Array(m * 12)); for (let i = 0; i < m; i++) { const r = R[i]; for (let k = 0; k < 9; k++) A[i * 12 + k] = r[k]; A[i * 12 + 9] = T[i * 3]; A[i * 12 + 10] = T[i * 3 + 1]; A[i * 12 + 11] = T[i * 3 + 2]; }
    for (let i = 0; i < n; i++) { const x = Q[i * 3], y = Q[i * 3 + 1], z = Q[i * 3 + 2]; let a = 0, b = 0, c = 0, top = 0, tb = 0; for (let k = i * 4; k < i * 4 + 4; k++) { const w = V[k]; if (!w) continue; const j = B[k] * 12, f = w / 255; if (w > top) { top = w; tb = j; } a += f * (A[j] * x + A[j + 1] * y + A[j + 2] * z + A[j + 9]); b += f * (A[j + 3] * x + A[j + 4] * y + A[j + 5] * z + A[j + 10]); c += f * (A[j + 6] * x + A[j + 7] * y + A[j + 8] * z + A[j + 11]); } P[i * 3] = a; P[i * 3 + 1] = b; P[i * 3 + 2] = c; const u = F[i * 4], v = F[i * 4 + 1], w = F[i * 4 + 2]; N[i * 4] = A[tb] * u + A[tb + 1] * v + A[tb + 2] * w; N[i * 4 + 1] = A[tb + 3] * u + A[tb + 4] * v + A[tb + 5] * w; N[i * 4 + 2] = A[tb + 6] * u + A[tb + 7] * v + A[tb + 8] * w; }
  }
  /** lets the cloth come to rest in a still pose */
  settle(name, amount) { this.pose(name, amount); for (const c of this.chains) { c.X = c.J.map(p => this.place(c.up, p)); c.O = c.X.map(p => p.slice()); } for (let i = 0; i < 110; i++) this.swing(1 / 60); this.follow(); this.skin(); }
  frame(name, dt, amount) { this.t += dt; this.pose(name, amount); this.swing(dt); this.follow(); this.skin(); }
}
export const chainFor = (c, main) => ({ J: c.J, feel: c.feel, at: main, codes: c.J.map((_, j) => code(c, j)) });
