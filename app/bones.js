// Bone weights (which bone moves which part of the cloth) and chains made by hand (cloth that swings).
import { best4 } from './model.js';
export const CODE = 10000, code = (chain, joint) => CODE + chain.id * 32 + joint, chainOf = b => b >= CODE ? (b - CODE) >> 5 : -1;
/** a state whose points all carry their own weights, ready to be changed in place */
export function ownWeights(M) { const st = M.st, n = M.nv, w = M.weights(); return { ...st, wo: st.wo ? st.wo.slice() : new Uint8Array(n), wb: w.b.slice(), wv: w.v.slice() }; }
const read = (b, v, i, f = 1, m = new Map) => { for (let k = i * 4; k < i * 4 + 4; k++) if (v[k]) m.set(b[k], (m.get(b[k]) || 0) + v[k] * f); return m; };
/** weights of nodes as numbers with fractions, for painting: bytes alone would swallow light strokes */
export class Paint {
  constructor(M, T) { this.M = M; this.T = T; this.w = new Map; const { b, v } = M.weights(); this.b = b; this.v = v; }
  get(i) { let m = this.w.get(i); if (!m) { m = read(this.b, this.v, this.T.rep[i], 1 / 255); this.w.set(i, m); } return m; }
  put(i, m, keep) { const { T } = this, st = this.M.st, [B, V] = best4(m, keep); for (let k = T.first[i]; k < T.first[i + 1]; k++) { const x = T.verts[k]; st.wo[x] = 1; st.wb.set(B, x * 4); st.wv.set(V, x * 4); } this.w.set(i, m); }
  /** one touch. how: add, less, smooth. up(bone): where the share goes when a bone is taken away completely */
  touch(spots, bone, how, power, dt, up) {
    const { T } = this, mask = this.M.st.mask, seen = new Set; for (const [s, bn] of spots) {
      if (how === 'smooth') { const out = s.L.filter(i => !seen.has(i)).map(i => { seen.add(i); const m = new Map, n = T.nf[i + 1] - T.nf[i], k = Math.min(1, power * dt * 14) * s.W[i] * (1 - mask[T.rep[i]] / 255); for (const [b, w] of this.get(i)) m.set(b, w * (1 - k)); for (let j = T.nf[i]; j < T.nf[i + 1]; j++) for (const [b, w] of this.get(T.nb[j])) m.set(b, (m.get(b) || 0) + w * k / n); return [i, n ? m : null]; }); for (const [i, m] of out) if (m) this.put(i, m); continue; }
      for (const i of s.L) { const m = this.get(i), a = m.get(bn) || 0, k = power * dt * 5 * s.W[i] * (1 - mask[T.rep[i]] / 255), x = Math.max(0, Math.min(1, a + (how === 'add' ? k : -k))); if (x === a) continue; const r = new Map, rest = 1 - a; for (const [b, w] of m) if (b !== bn) r.set(b, rest > 1e-6 ? w / rest * (1 - x) : 0); if (rest <= 1e-6 && x < 1) r.set(up(bn), 1 - x); if (x > 0) r.set(bn, x); this.put(i, r, how === 'add' ? bn : -1); }
    }
  }
}
/** share of one bone on every point, 0..255 */
export function heat(M, bone) { const { b, v } = M.weights(), r = new Uint8Array(M.nv); for (let i = 0; i < b.length; i++) if (b[i] === bone) r[i >> 2] = Math.min(255, r[i >> 2] + v[i]); return r; }
export function smoothWeights(M, T, rounds = 1) { const st = ownWeights(M); for (let r = 0; r < rounds; r++) { const P = new Paint({ st, weights: () => ({ b: st.wb.slice(), v: st.wv.slice() }) }, T), L = [...Array(T.n).keys()], W = new Float32Array(T.n).fill(1); P.touch([[{ L, W }, 0]], 0, 'smooth', 1, 1, x => x); } return st; }
/** cloth takes the weights of the skin closest to it. body: {b, v} of the skin's points, S: Surface of the skin, tri: its triangles as point numbers */
export function fromSkin(M, T, S, node, body) {
  const st = ownWeights(M), mask = M.st.mask; let far = 0; for (let i = 0; i < T.n; i++) { const free = 1 - mask[T.rep[i]] / 255; if (!free) continue; const c = S.closest(T.at(i), 12); if (!c) { far++; continue; } const m = new Map; if (free < 1) read(st.wb, st.wv, T.rep[i], 1 - free, m); c.w.forEach((f, k) => read(body.b, body.v, node[S.tri[c.tri * 3 + k]], f * free, m)); const [B, V] = best4(m); for (let k = T.first[i]; k < T.first[i + 1]; k++) { const x = T.verts[k]; st.wo[x] = 1; st.wb.set(B, x * 4); st.wv.set(V, x * 4); } } return { st, far };
}

// ---- chains
const len = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
export function resample(P, k) { const d = [0]; for (let i = 1; i < P.length; i++) d.push(d[i - 1] + len(P[i], P[i - 1])); const L = d[d.length - 1]; return Array.from({ length: k }, (_, j) => { const s = L * j / (k - 1); let i = 1; while (i < P.length - 1 && d[i] < s) i++; const f = (s - d[i - 1]) / (d[i] - d[i - 1] || 1); return [0, 1, 2].map(c => P[i - 1][c] + (P[i][c] - P[i - 1][c]) * f); }); }
/** where a chain should hang from: by the bone that holds the cloth at its top */
export function place(name, p, tip = p) {
  const s = p[0] > 0 ? 'L' : 'R'; if (p[2] < 118 && p[2] > 84 && tip[2] < 104 && Math.abs(p[0]) < 24 && !/Arm|Hand|Finger|Wrist|Elbow/.test(name)) return 'hips';   // skirts, coat tails, belts
  if (/Neck|Head/.test(name)) return 'neck'; if (/Forearm|Hand|Finger|Wrist|Elbow/.test(name)) return 'forearm' + s; if (/UpperArm|Shoulder|Armpit/.test(name)) return 'arm' + s; if (/Clavicle/.test(name)) return p[1] < 0 ? 'back' : 'shoulder' + s;
  if (/Calf|Foot|Toe|Knee/.test(name)) return 'calf' + s; if (/Thigh/.test(name) && p[2] < 84) return 'thigh' + s; if (/Pelvis|Glute|Thigh|Crotch|Skirt/.test(name)) return 'hips'; if (/Spine1|Bip001-Spine$|_Spine$/.test(name)) return p[2] < 112 ? 'hips' : 'belly'; return p[1] < 0 ? 'back' : 'chest';
}
export const otherPlace = at => at.replace(/([LR])$/, s => s === 'L' ? 'R' : 'L');
/** joints along a line of points on the cloth: one every 10 cm, 2 to 10. The last one sits a bit before the tip, so it still has cloth to move */
export function joints(P) { let L = 0; for (let i = 1; i < P.length; i++) L += len(P[i], P[i - 1]); const k = Math.max(2, Math.min(10, Math.round(L / 10))), n = 200, F = resample(P, n + 1); return Array.from({ length: k }, (_, j) => F[Math.round(n * j / (k - .35))]); }
/** closest place on a chain: [distance, way along it in cm (negative: above its top)] */
function along(J, D, p) {
  let b = 1e9, s = 0; for (let i = 0; i < J.length - 1; i++) { const a = J[i], u = [0, 1, 2].map(k => J[i + 1][k] - a[k]), L = D[i + 1] - D[i] || 1e-6, t0 = ((p[0] - a[0]) * u[0] + (p[1] - a[1]) * u[1] + (p[2] - a[2]) * u[2]) / (L * L), t = Math.max(i ? 0 : -50, Math.min(i === J.length - 2 ? 50 : 1, t0)), q = Math.max(0, Math.min(1, t)), d = Math.hypot(a[0] + u[0] * t - p[0], a[1] + u[1] * t - p[1], a[2] + u[2] * t - p[2]); if (d < b - 1e-9) { b = d; s = D[i] + t * L; } } return [b, s];
}
/** cloth of T follows the chains. Masked parts keep their weights. Above a chain's top the cloth stays with the body, one joint lower it only follows the chain.
    Cloth further than REACH cm from every chain stays with the body too */
export const REACH = [10, 17];
export function attach(M, T, chains) {
  const st = ownWeights(M), base = { b: new Uint16Array(M.nv * 4), v: new Uint8Array(M.nv * 4) }, st0 = { ...M.st, wo: null, wb: null, wv: null }, keep = M._w; { const now = M.st; M.st = st0; M._w = null; const w = M.weights(); base.b = w.b; base.v = w.v; M.st = now; M._w = keep; }
  const C = chains.map(c => { const D = [0]; for (let i = 1; i < c.J.length; i++) D.push(D[i - 1] + len(c.J[i], c.J[i - 1])); return { c, D, mid: D.map((d, i) => i < D.length - 1 ? (d + D[i + 1]) / 2 : d + (d - D[i - 1]) / 2) }; }), out = [];
  for (let i = 0; i < T.n; i++) {
    const p = T.at(i), v = T.rep[i], body = new Map; let own = 0; for (let k = v * 4; k < v * 4 + 4; k++) if (st.wv[k] && st.wb[k] < CODE) { body.set(st.wb[k], (body.get(st.wb[k]) || 0) + st.wv[k]); own += st.wv[k]; } if (own < 50) { body.clear(); read(base.b, base.v, v, 1, body); own = 255; } for (const [b, w] of body) body.set(b, w / own);
    const near = C.map(x => [...along(x.c.J, x.D, p), x]).sort((a, b) => a[0] - b[0]).slice(0, 2), wide = near.length ? Math.max(0, Math.min(1, (REACH[1] - near[0][0]) / (REACH[1] - REACH[0]))) : 0, sum = near.reduce((t, x) => t + 1 / (x[0] + .3) ** 3, 0), m = new Map; let hang = 0;
    for (const [d, s, x] of near) { const f = 1 / (d + .3) ** 3 / sum, step = x.D[1] || 1; let g = Math.max(0, Math.min(1, s / step)); g = g * g * (3 - 2 * g) * wide; hang += f * g; if (!g) continue; const L = x.mid; let j = 0; while (j < L.length - 2 && s > L[j + 1]) j++; const e = Math.max(0, Math.min(1, (s - L[j]) / (L[j + 1] - L[j]))); for (const [q, w] of [[j, 1 - e], [j + 1, e]]) if (w > 0) { const b = code(x.c, q); m.set(b, (m.get(b) || 0) + f * g * w); } }
    if (hang < 1) for (const [b, w] of body) m.set(b, (m.get(b) || 0) + w * (1 - hang)); out.push(m);
  }
  for (let r = 0; r < 2; r++) { const old = out.map(m => new Map(m)); for (let i = 0; i < T.n; i++) { const n = T.nf[i + 1] - T.nf[i]; if (!n) continue; const m = new Map; for (const [b, w] of old[i]) m.set(b, w * .5); for (let k = T.nf[i]; k < T.nf[i + 1]; k++) for (const [b, w] of old[T.nb[k]]) m.set(b, (m.get(b) || 0) + w * .5 / n); out[i] = m; } }
  const pair = T.pair; for (let i = 0; i < T.n; i++) {   // thick cloth: both sides move the same
    let m = out[i]; if (pair[i] >= 0) { const o = out[pair[i]]; m = new Map([...m].map(([b, w]) => [b, w * .5])); for (const [b, w] of o) m.set(b, (m.get(b) || 0) + w * .5); }
    const hold = M.st.mask[T.rep[i]] / 255; if (hold === 1) continue; if (hold) { m = new Map([...m].map(([b, w]) => [b, w * (1 - hold)])); read(st.wb, st.wv, T.rep[i], hold / 255, m); } const [B, V] = best4(m); for (let k = T.first[i]; k < T.first[i + 1]; k++) { const x = T.verts[k]; st.wo[x] = 1; st.wb.set(B, x * 4); st.wv.set(V, x * 4); }
  } return st;
}
/** a chain goes away: its cloth goes back to the body */
export function detach(M, id) {
  if (!M.st.wo) return { ...M.st, chains: M.st.chains.filter(c => c.id !== id) }; const st = ownWeights(M), n = M.nv, now = M.st, keep = M._w; M.st = { ...now, wo: null, wb: null, wv: null }; M._w = null; const base = M.weights(); M.st = now; M._w = keep;
  for (let i = 0; i < n; i++) { let hit = false; const m = new Map; for (let k = i * 4; k < i * 4 + 4; k++) if (st.wv[k]) { if (chainOf(st.wb[k]) === id) hit = true; else m.set(st.wb[k], (m.get(st.wb[k]) || 0) + st.wv[k]); } if (!hit) continue; if (![...m.values()].some(w => w > 40)) { m.clear(); read(base.b, base.v, i, 1, m); } const [B, V] = best4(m); st.wb.set(B, i * 4); st.wv.set(V, i * 4); } return { ...st, chains: now.chains.filter(c => c.id !== id) };
}
