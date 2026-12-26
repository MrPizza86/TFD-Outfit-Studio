// The open outfit: what came from the Studio's server (base) and what the user made of it (state).
// A state is never changed after it was put in the history: every edit makes a new state that shares the unchanged arrays. That makes undo simple.
const FIELDS = [['o', Uint32Array, 'nv', 3], ['w', Float32Array, 'nv', 3], ['mir', Uint8Array, 'nv', 1], ['tri', Uint32Array, 'nt', 3], ['tp', Uint16Array, 'nt', 1], ['ts', Uint8Array, 'nt', 1], ['B', Float32Array, 'nv', 3], ['mask', Uint8Array, 'nv', 1],
  ['wo', Uint8Array, 'nv', 1], ['wb', Uint16Array, 'nv', 4], ['wv', Uint8Array, 'nv', 4]];   // wo, wb, wv: points with bone weights of their own
const META = ['pieces', 'sliders', 'bare', 'feel', 'chains', 'stand', 'whole'], OWN = ['wo', 'wb', 'wv'];
const up4 = n => (n + 3) & ~3;

export function parse(buf) {
  const len = new DataView(buf).getUint32(0, true), h = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, len))); let p = 4 + len;
  const get = (T, c) => { const a = new T(buf, p, c); p += up4(a.byteLength); return a; };
  const n = h.nverts, t = h.ntris, base = { ...h, n, pos: get(Float32Array, n * 3), nor: get(Int8Array, n * 4), tri: get(Uint32Array, t * 3), tp: get(Uint16Array, t), ts: get(Uint8Array, t), hid: get(Uint8Array, t), bi: get(Uint16Array, n * 4), bw: get(Uint8Array, n * 4), bones: Float32Array.from(h.bones), D: {} };
  for (const k of h.sliders) base.D[k] = get(Float32Array, n * 3);
  base.bare = h.bare ? get(Float32Array, n * 3) : null;
  let st = null;
  if (h.state) {
    st = Object.fromEntries(META.map(k => [k, h.state[k]]));
    for (const [k, T, c, d] of FIELDS) st[k] = k === 'w' && h.state.plain || OWN.includes(k) && !h.state.own ? null : get(T, h.state[c] * d);
  }
  return { base, st: st || start(base) };
}
/** cut: 1 for every triangle of an added body that clothes cover (kept in the edit, left out of the game) */
export function pack(st, cut) {
  const h = new TextEncoder().encode(JSON.stringify({ nv: st.mir.length, nt: st.tp.length, plain: !st.w, own: !!st.wo, cut: !!cut, ...Object.fromEntries(META.map(k => [k, st[k]])) }));
  const parts = FIELDS.filter(([k]) => st[k]).map(([k]) => st[k]).concat(cut ? [cut] : []), len = up4(h.length), out = new Uint8Array(4 + len + parts.reduce((s, a) => s + up4(a.byteLength), 0));
  new DataView(out.buffer).setUint32(0, len, true); out.fill(32, 4, 4 + len); out.set(h, 4); let p = 4 + len;
  for (const a of parts) { out.set(new Uint8Array(a.buffer, a.byteOffset, a.byteLength), p); p += up4(a.byteLength); }
  return out;
}
export function start(base) {
  const n = base.n, o = new Uint32Array(n * 3); for (let i = 0; i < n; i++) o[i * 3] = o[i * 3 + 1] = o[i * 3 + 2] = i;
  const st = { o, w: null, mir: new Uint8Array(n), tri: base.tri, tp: base.tp, ts: base.ts, B: new Float32Array(n * 3), mask: new Uint8Array(n), pieces: base.pieces.map(p => ({ ...p })), sliders: {}, bare: false, feel: base.feel, wo: null, wb: null, wv: null, chains: [], stand: 'auto', whole: true };
  return base.hid.some(v => v) ? keepTriangles(st, i => !base.hid[i], true) : st;
}

// ---- cutting, copying, joining. All of these take a state and give a new one
/** piece of every point */
export function pieceOfPoint(st) { const r = new Int32Array(st.mir.length).fill(-1); for (let i = 0; i < st.tp.length; i++) for (let k = 0; k < 3; k++) r[st.tri[i * 3 + k]] = st.tp[i]; return r; }
const pick = (A, list, d) => { if (!A) return null; const r = new A.constructor(list.length * d); for (let i = 0; i < list.length; i++) for (let k = 0; k < d; k++) r[i * d + k] = A[list[i] * d + k]; return r; };
const points = (st, list) => ({ o: pick(st.o, list, 3), w: pick(st.w, list, 3), mir: pick(st.mir, list, 1), B: pick(st.B, list, 3), mask: pick(st.mask, list, 1), wo: pick(st.wo, list, 1), wb: pick(st.wb, list, 4), wv: pick(st.wv, list, 4) }), PER = ['o', 'w', 'mir', 'B', 'mask', 'wo', 'wb', 'wv'];
const grown = (st, x) => Object.fromEntries(PER.map(k => [k, add(st[k], x[k])]));
const add = (a, b) => { if (!a) return null; const r = new a.constructor(a.length + b.length); r.set(a); r.set(b, a.length); return r; };
/** only triangles where keep(i) is true; unused points and empty pieces go too (all: keep every point) */
export function keepTriangles(st, keep, all) {
  const T = []; for (let i = 0; i < st.tp.length; i++) if (keep(i)) T.push(i);
  const tri = pick(st.tri, T, 3), tp = pick(st.tp, T, 1), ts = pick(st.ts, T, 1), left = new Set(tp), r = { ...st, tri, tp, ts, pieces: st.pieces.filter(p => left.has(p.id)) };
  if (all) return r;
  const at = new Int32Array(st.mir.length).fill(-1), L = []; for (let i = 0; i < tri.length; i++) { const v = tri[i]; if (at[v] < 0) { at[v] = L.length; L.push(v); } tri[i] = at[v]; }
  return { ...r, ...points(st, L) };
}
const nextId = st => Math.max(-1, ...st.pieces.map(p => p.id)) + 1;
/** a free name: "Belt", "Belt 2", "Belt 3" ... */
export function freeName(st, name) { const m = name.match(/^(.*?)(?: (\d+))?$/), used = new Set(st.pieces.map(p => p.name)); if (!used.has(name)) return name; for (let k = 2; ; k++) if (!used.has(m[1] + ' ' + k)) return m[1] + ' ' + k; }
/** triangles with group[i] >= 0 leave their piece; every (piece, group) becomes a new piece. A piece that would leave whole stays */
export function split(st, group) {
  const total = new Map, gone = new Map, key = i => st.tp[i] + ':' + group[i];
  for (let i = 0; i < st.tp.length; i++) { total.set(st.tp[i], (total.get(st.tp[i]) || 0) + 1); if (group[i] >= 0) gone.set(key(i), (gone.get(key(i)) || 0) + 1); }
  const ids = new Map; let id = nextId(st), pieces = st.pieces.slice(); const fresh = [];
  for (const [k, n] of gone) { const p = st.pieces.find(q => q.id === +k.split(':')[0]); if (n === total.get(p.id)) continue; const q = { ...p, id: id++, name: freeName({ pieces }, p.name) }; ids.set(k, q.id); let i = pieces.findIndex(x => x.id === p.id) + 1; while (i < pieces.length && fresh.includes(pieces[i].id)) i++; pieces.splice(i, 0, q); fresh.push(q.id); }
  if (!fresh.length) return { st, fresh };
  const tp = st.tp.slice(), tri = st.tri.slice(), stays = new Uint8Array(st.mir.length); for (let i = 0; i < tp.length; i++) { const q = group[i] >= 0 ? ids.get(key(i)) : undefined; if (q !== undefined) tp[i] = q; }
  const first = new Int32Array(st.mir.length).fill(-1), extra = [], map = new Map;   // a point belongs to one piece only: shared ones are doubled
  for (let i = 0; i < tp.length; i++) for (let k = 0; k < 3; k++) { const v = tri[i * 3 + k]; if (first[v] < 0) first[v] = tp[i]; else if (first[v] !== tp[i]) { const m = tp[i] * 4294967296 + v; let j = map.get(m); if (j === undefined) { j = st.mir.length + extra.length; extra.push(v); map.set(m, j); } tri[i * 3 + k] = j; } }
  const x = points(st, extra); return { st: { ...st, tp, tri, pieces, ...grown(st, x) }, fresh };
}
/** copies of whole pieces; mirror: on her other side */
export function copy(st, ids, mirror, flip) {
  const T = []; for (let i = 0; i < st.tp.length; i++) if (ids.has(st.tp[i])) T.push(i);
  const at = new Map, L = [], tri = pick(st.tri, T, 3), tp = pick(st.tp, T, 1), ts = pick(st.ts, T, 1), n = st.mir.length, pieces = st.pieces.slice(), to = new Map, fresh = []; let id = nextId(st);
  for (let i = 0; i < tri.length; i++) { const v = tri[i]; let j = at.get(v); if (j === undefined) { j = n + L.length; L.push(v); at.set(v, j); } tri[i] = j; }
  for (const p of st.pieces) if (ids.has(p.id)) { const q = { ...p, id: id++, name: freeName({ pieces }, p.name) }; to.set(p.id, q.id); fresh.push(q.id); pieces.splice(pieces.findIndex(x => x.id === p.id) + 1, 0, q); }
  for (let i = 0; i < tp.length; i++) tp[i] = to.get(tp[i]);
  const x = points(st, L); if (mirror) { turn(x, tri); if (x.wo) x.wb = x.wb.map(b => flip ? flip(b) : b); }
  return { st: { ...st, pieces, tri: add(st.tri, tri), tp: add(st.tp, tp), ts: add(st.ts, ts), ...grown(st, x) }, fresh };
}
function turn(x, tri) { for (let i = 0; i < x.mir.length; i++) { x.mir[i] ^= 1; x.B[i * 3] *= -1; } for (let i = 0; i < tri.length; i += 3) { const a = tri[i + 1]; tri[i + 1] = tri[i + 2]; tri[i + 2] = a; } }
/** pieces moved to her other side */
export function mirror(st, ids, flip) {
  const wb = st.wb && st.wb.slice(), pv = pieceOfPoint(st), mir = st.mir.slice(), B = st.B.slice(), tri = st.tri.slice();
  for (let i = 0; i < mir.length; i++) if (ids.has(pv[i])) { mir[i] ^= 1; B[i * 3] *= -1; if (wb && flip) for (let k = i * 4; k < i * 4 + 4; k++) wb[k] = flip(wb[k]); }
  for (let i = 0; i < st.tp.length; i++) if (ids.has(st.tp[i])) { const a = tri[i * 3 + 1]; tri[i * 3 + 1] = tri[i * 3 + 2]; tri[i * 3 + 2] = a; }
  return { ...st, mir, B, tri, wb };
}
export function merge(st, ids) { const first = st.pieces.find(p => ids.has(p.id)), tp = st.tp.map(v => ids.has(v) ? first.id : v); return { st: { ...st, tp, pieces: st.pieces.filter(p => p === first || !ids.has(p.id)) }, id: first.id }; }
/** triangles of the untouched outfit that are missing now (hidden skin) come back */
export function bringBack(base, st, list) {
  if (!list.length) return st;
  const id = base.tp[list[0]], have = new Set, key = (a, b, c) => { const v = [a, b, c].sort((x, y) => x - y); return v.join(); };
  for (let i = 0; i < st.tp.length; i++) if (!st.mir[st.tri[i * 3]]) have.add(key(st.o[st.tri[i * 3] * 3], st.o[st.tri[i * 3 + 1] * 3], st.o[st.tri[i * 3 + 2] * 3]));
  const T = list.filter(i => !have.has(key(base.tri[i * 3], base.tri[i * 3 + 1], base.tri[i * 3 + 2]))); if (!T.length) return st;
  let pieces = st.pieces, own = pieces.find(p => p.label === base.pieces.find(q => q.id === id).label); if (!own) { own = { ...base.pieces.find(q => q.id === id), id: nextId(st) }; pieces = [own, ...pieces]; }
  const at = new Map, pv = pieceOfPoint(st); for (let v = 0; v < st.mir.length; v++) if ((pv[v] === own.id || pv[v] < 0) && !st.mir[v] && !at.has(st.o[v * 3])) at.set(st.o[v * 3], v);
  const tri = new Uint32Array(T.length * 3), extra = []; T.forEach((i, j) => { for (let k = 0; k < 3; k++) { const o = base.tri[i * 3 + k]; let v = at.get(o); if (v === undefined) { v = st.mir.length + extra.length; extra.push(o); at.set(o, v); } tri[j * 3 + k] = v; } });
  const o = new Uint32Array(extra.length * 3); extra.forEach((v, i) => o.fill(v, i * 3, i * 3 + 3)); const w = st.w && new Float32Array(extra.length * 3); if (w) for (let i = 0; i < extra.length; i++) w[i * 3] = 1;
  const m = extra.length, x = { o, w, mir: new Uint8Array(m), B: new Float32Array(m * 3), mask: new Uint8Array(m), wo: st.wo && new Uint8Array(m), wb: st.wo && new Uint16Array(m * 4), wv: st.wo && new Uint8Array(m * 4) };
  return { ...st, pieces, tri: add(st.tri, tri), tp: add(st.tp, new Uint16Array(T.length).fill(own.id)), ts: add(st.ts, Uint8Array.from(T, i => base.ts[i])), ...grown(st, x) };
}
/** a whole body behind the outfit's own points. Its triangles are hidden until bringBack() -> numbers of its triangles */
export function addBody(base, buf) {
  const len = new DataView(buf).getUint32(0, true), h = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, len))), n = h.nverts, t = h.ntris, n0 = base.n, t0 = base.tp.length; let p = 4 + len; const get = (T, c) => { const a = new T(buf, p, c); p += up4(a.byteLength); return a; };
  base.pos = add(base.pos, get(Float32Array, n * 3)); base.nor = add(base.nor, get(Int8Array, n * 4)); base.tri = add(base.tri, get(Uint32Array, t * 3)); base.tp = add(base.tp, new Uint16Array(t).fill(h.piece.id)); base.ts = add(base.ts, get(Uint8Array, t)); base.hid = add(base.hid, new Uint8Array(t).fill(1));
  get(Float32Array, n * 2); base.bi = add(base.bi, get(Uint16Array, n * 4)); base.bw = add(base.bw, get(Uint8Array, n * 4)); for (const k in base.D) base.D[k] = add(base.D[k], h.sliders.includes(k) ? get(Float32Array, n * 3) : new Float32Array(n * 3)); if (base.bare) base.bare = add(base.bare, new Float32Array(n * 3));
  base.n += n; base.pieces = [...base.pieces, h.piece]; base.bodies = [...base.bodies, h.piece.label.slice(5)]; return Array.from({ length: t }, (_, i) => t0 + i);
}

// ---- surface helpers
/** points at the same place (and in the same group) get the same number -> [number of every point, how many] */
export function weld(P, n, group, scale = 1000) {
  let size = 16; while (size < n * 2.2) size *= 2; const slot = new Int32Array(size).fill(-1), w = new Int32Array(n), K = new Int32Array(n * 3); let m = 0; const rep = new Int32Array(n);
  for (let i = 0; i < n; i++) {
    const a = K[i * 3] = Math.round(P[i * 3] * scale), b = K[i * 3 + 1] = Math.round(P[i * 3 + 1] * scale), c = K[i * 3 + 2] = Math.round(P[i * 3 + 2] * scale), g = group ? group[i] : 0;
    let h = (Math.imul(a, 73856093) ^ Math.imul(b, 19349663) ^ Math.imul(c, 83492791) ^ Math.imul(g, 2654435761)) >>> 0; h = (h ^ (h >>> 15)) & (size - 1);
    for (; ; h = (h + 1) & (size - 1)) { const j = slot[h]; if (j < 0) { slot[h] = m; rep[m] = i; w[i] = m++; break; } const r = rep[j]; if (K[r * 3] === a && K[r * 3 + 1] === b && K[r * 3 + 2] === c && (!group || group[r] === g)) { w[i] = j; break; } }
  }
  return [w, m, rep];
}
/** direction every welded point faces */
export function normals(P, tri, w, m) {
  const g = new Float32Array(m * 3);
  for (let i = 0; i < tri.length; i += 3) {
    const a = tri[i] * 3, b = tri[i + 1] * 3, c = tri[i + 2] * 3, ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2], x = uy * vz - uz * vy, y = uz * vx - ux * vz, z = ux * vy - uy * vx;
    for (let k = 0; k < 3; k++) { const j = w[tri[i + k]] * 3; g[j] += x; g[j + 1] += y; g[j + 2] += z; }
  }
  for (let j = 0; j < g.length; j += 3) { const l = Math.hypot(g[j], g[j + 1], g[j + 2]) || 1; g[j] /= l; g[j + 1] /= l; g[j + 2] /= l; }
  return g;
}

/** The open outfit with everything that follows from its state: positions, shading, which point is in which piece */
export class Model {
  constructor(buf) { const { base, st } = parse(buf); this.base = base; this.extra = {}; this.set(st); }
  /** extra: slider values that are only shown, not saved ("Wear on") */
  set(st, extra = this.extra) {
    const o = this.st, cutNow = !o || o.tri !== st.tri || o.tp !== st.tp || o.o !== st.o || o.w !== st.w || o.mir !== st.mir, move = cutNow || o.sliders !== st.sliders || o.bare !== st.bare || extra !== this.extra; this.st = st; this.extra = extra;
    if (cutNow) { this.nv = st.mir.length; this.nt = st.tp.length; this.pv = pieceOfPoint(st); this.shape = (this.shape || 0) + 1; this.N0 = this.take(this.base.nor, 4); this.ref = null; this.topos = null; }
    if (move) { this.placed = this.place({ ...st.sliders, ...extra }); this.G0 = null; }
    this.now = new Float32Array(this.placed); const B = st.B; for (let i = 0; i < B.length; i++) this.now[i] += B[i]; this.topos = null; this.shade();
  }
  /** values of the outfit as it came -> values of the edited points. The first of d is a sideways number and turns over on mirrored points, unless plain */
  /** the same bone on her other side */
  get flip() {
    if (!this._flip) {
      const N = this.base.names, at = new Map(N.map((n, i) => [n, i])), P = this.base.bones, other = { L: 'R', R: 'L', l: 'r', r: 'l' }, f = N.map((n, i) => {
        const y = n.replace(/(?<![A-Za-z])([LlRr])(?![a-z])|(?<=[a-z])([LR])(?=$|\d|_)/g, m => other[m]); if (y !== n) return at.has(y) ? at.get(y) : i; if (Math.abs(P[i * 3]) < .5) return i;
        let b = 1, r = i; for (let j = 0; j < N.length; j++) { const d = Math.hypot(P[j * 3] + P[i * 3], P[j * 3 + 1] - P[i * 3 + 1], P[j * 3 + 2] - P[i * 3 + 2]); if (d < b) { b = d; r = j; } } return r; }); this._flip = b => b < f.length ? f[b] : b;
    } return this._flip;
  }
  /** bones and shares (add up to 255) of every point. Made once per state, do not change the answer */
  weights() {
    const st = this.st, key = [st.o, st.w, st.mir, st.wo, st.wb, st.wv]; if (this._w && this._w.key.every((k, i) => k === key[i])) return this._w; const { bi, bw } = this.base, n = st.mir.length, b = new Uint16Array(n * 4), v = new Uint8Array(n * 4), f = this.flip;
    for (let i = 0; i < n; i++) {
      if (st.wo && st.wo[i]) { for (let k = i * 4; k < i * 4 + 4; k++) { b[k] = st.wb[k]; v[k] = st.wv[k]; } continue; }
      if (!st.w || st.w[i * 3] > .9999) { const a = st.o[i * 3] * 4; for (let k = 0; k < 4; k++) { b[i * 4 + k] = st.mir[i] ? f(bi[a + k]) : bi[a + k]; v[i * 4 + k] = bw[a + k]; } continue; }
      const m = new Map; for (let q = 0; q < 3; q++) { const a = st.o[i * 3 + q] * 4, s = st.w[i * 3 + q]; if (s > 0) for (let k = 0; k < 4; k++) if (bw[a + k]) { const x = st.mir[i] ? f(bi[a + k]) : bi[a + k]; m.set(x, (m.get(x) || 0) + bw[a + k] * s); } } const [B, V] = best4(m); b.set(B, i * 4); v.set(V, i * 4);
    } return this._w = { b, v, key };
  }
  take(X, d, plain) {
    const { o, w, mir } = this.st, n = mir.length, r = new X.constructor(n * d);
    for (let i = 0; i < n; i++) { const a = o[i * 3] * d; if (!w) for (let k = 0; k < d; k++) r[i * d + k] = X[a + k]; else { const b = o[i * 3 + 1] * d, c = o[i * 3 + 2] * d, x = w[i * 3], y = w[i * 3 + 1], z = w[i * 3 + 2]; for (let k = 0; k < d; k++) r[i * d + k] = X[a + k] * x + X[b + k] * y + X[c + k] * z; } if (mir[i] && !plain) r[i * d] = -r[i * d]; }
    return r;
  }
  /** points with these slider values, without the movement by hand */
  place(sl) {
    const b = this.base; let X = b.pos; const list = Object.entries(sl).filter(([k, v]) => v && b.D[k]);
    if (list.length || this.st.bare && b.bare) { X = new Float32Array(b.pos); if (this.st.bare && b.bare) for (let i = 0; i < X.length; i++) X[i] += b.bare[i]; for (const [k, v] of list) { const d = b.D[k], f = v / 100; for (let i = 0; i < X.length; i++) X[i] += d[i] * f; } }
    return this.take(X, 3);
  }
  /** the outfit as it came, with slider values: every base point, hidden ones too */
  placeBase(sl) { const b = this.base, X = new Float32Array(b.pos); if (this.st.bare && b.bare) for (let i = 0; i < X.length; i++) X[i] += b.bare[i]; for (const k in sl) if (sl[k] && b.D[k]) { const d = b.D[k], f = sl[k] / 100; for (let i = 0; i < X.length; i++) X[i] += d[i] * f; } return X; }
  /** shading follows the edits, with the same sum as the finished mod */
  shade() {
    const st = this.st, imp = this.base.source === 'import', from = imp ? this.ref || (this.ref = this.take(this.base.pos, 3)) : this.placed; let same = true;
    for (let i = 0; i < from.length && same; i++) if (from[i] !== this.now[i]) same = false;
    if (!this.W || this.Wof !== this.shape) { const at = this.take(this.base.pos, 3); [this.W, this.nw] = weld(at, this.nv, this.pv); this.Wof = this.shape; this.G0 = null; }
    this.G1 = normals(this.now, st.tri, this.W, this.nw);
    if (!this.G0) { this.G0 = normals(from, st.tri, this.W, this.nw); let s = 0; for (let i = 0; i < this.nv; i++) { const j = this.W[i] * 3; s += this.G0[j] * this.N0[i * 4] + this.G0[j + 1] * this.N0[i * 4 + 1] + this.G0[j + 2] * this.N0[i * 4 + 2]; } this.sign = s < 0 ? -1 : 1; }
    if (same) { this.nor = this.N0; return; }
    const o = new Int8Array(this.N0), s = this.sign, { G0, G1, W } = this;
    for (let i = 0; i < this.nv; i++) { const j = W[i] * 3, x = (G1[j] - G0[j]) * s, y = (G1[j + 1] - G0[j + 1]) * s, z = (G1[j + 2] - G0[j + 2]) * s; if (Math.abs(x) + Math.abs(y) + Math.abs(z) > 1e-4) { const a = o[i * 4] / 127 + x, b = o[i * 4 + 1] / 127 + y, c = o[i * 4 + 2] / 127 + z, l = 127 / (Math.hypot(a, b, c) || 1); o[i * 4] = Math.round(a * l); o[i * 4 + 1] = Math.round(b * l); o[i * 4 + 2] = Math.round(c * l); } }
    this.nor = o;
  }
  /** after B was changed in place during a stroke */
  moved(list) { const B = this.st.B, P = this.now, Q = this.placed; if (list) for (const v of list) { const a = v * 3; P[a] = Q[a] + B[a]; P[a + 1] = Q[a + 1] + B[a + 1]; P[a + 2] = Q[a + 2] + B[a + 2]; } else for (let i = 0; i < B.length; i++) P[i] = Q[i] + B[i]; this.shade(); }
  piece(id) { return this.st.pieces.find(p => p.id === id); }
  /** the pieces in ids as one surface */
  topo(ids) { const k = [...ids].sort().join(); if (!this.topos || this.topos.key !== k) { this.topos = new Topo(this, ids); this.topos.key = k; } return this.topos; }
  box(ids) { const a = [1e9, 1e9, 1e9], b = [-1e9, -1e9, -1e9]; for (let i = 0; i < this.nv; i++) if (ids.has(this.pv[i])) for (let k = 0; k < 3; k++) { const x = this.now[i * 3 + k]; if (x < a[k]) a[k] = x; if (x > b[k]) b[k] = x; } return a[0] > b[0] ? null : [a, b]; }
}

/** joined points ("nodes"), their neighbours, open edges, and the inner side of thick cloth */
export class Topo {
  constructor(M, ids) {
    this.M = M; const on = []; for (let i = 0; i < M.nv; i++) if (ids.has(M.pv[i])) on.push(i); this.on = on;
    const P = new Float32Array(on.length * 3), g = new Int32Array(on.length); on.forEach((v, i) => { for (let k = 0; k < 3; k++) P[i * 3 + k] = M.now[v * 3 + k]; g[i] = M.pv[v]; });
    const [w, n] = weld(P, on.length, g); this.n = n; this.w = new Int32Array(M.nv).fill(-1); on.forEach((v, i) => this.w[v] = w[i]);
    this.rep = new Int32Array(n).fill(-1); this.first = new Int32Array(n + 1); for (let i = 0; i < on.length; i++) { if (this.rep[w[i]] < 0) this.rep[w[i]] = on[i]; this.first[w[i] + 1]++; } for (let i = 0; i < n; i++) this.first[i + 1] += this.first[i];
    this.verts = new Int32Array(on.length); const f = this.first.slice(); for (let i = 0; i < on.length; i++) this.verts[f[w[i]]++] = on[i];
    const E = [], { tri, tp } = M.st, T = []; for (let i = 0; i < tp.length; i++) if (ids.has(tp[i])) { T.push(i); for (let k = 0; k < 3; k++) { const a = this.w[tri[i * 3 + k]], b = this.w[tri[i * 3 + (k + 1) % 3]]; if (a !== b) E.push(a < b ? a * n + b : b * n + a); } }
    this.T = T; const e = Float64Array.from(E).sort(), A = [], C = []; for (let i = 0; i < e.length;) { let j = i; while (j < e.length && e[j] === e[i]) j++; A.push(e[i]); C.push(j - i); i = j; }
    const deg = new Int32Array(n + 1), rdeg = new Int32Array(n + 1); this.edges = new Int32Array(A.length * 2); A.forEach((q, i) => { const b = q % n, a = (q - b) / n; this.edges[i * 2] = a; this.edges[i * 2 + 1] = b; deg[a + 1]++; deg[b + 1]++; if (C[i] === 1) { rdeg[a + 1]++; rdeg[b + 1]++; } });
    for (let i = 0; i < n; i++) { deg[i + 1] += deg[i]; rdeg[i + 1] += rdeg[i]; } this.nf = deg; this.rf = rdeg; this.nb = new Int32Array(deg[n]); this.rim = new Int32Array(rdeg[n]); const x = deg.slice(), y = rdeg.slice();
    for (let i = 0; i < A.length; i++) { const a = this.edges[i * 2], b = this.edges[i * 2 + 1]; this.nb[x[a]++] = b; this.nb[x[b]++] = a; if (C[i] === 1) { this.rim[y[a]++] = b; this.rim[y[b]++] = a; } }
    this.face();
  }
  at(i) { const a = this.rep[i] * 3, P = this.M.now; return [P[a], P[a + 1], P[a + 2]]; }
  dir(i) { return [this.N[i * 3], this.N[i * 3 + 1], this.N[i * 3 + 2]]; }
  /** outward direction of every node */
  face() {
    const { M, n, first, verts, rep } = this, N = this.N = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) { let x = 0, y = 0, z = 0; for (let k = first[i]; k < first[i + 1]; k++) { const j = M.W[verts[k]] * 3; x += M.G1[j]; y += M.G1[j + 1]; z += M.G1[j + 2]; } let l = Math.hypot(x, y, z) * M.sign; if (Math.abs(l) < 1e-3) { const v = rep[i] * 4; x = M.N0[v]; y = M.N0[v + 1]; z = M.N0[v + 2]; l = Math.hypot(x, y, z) || 1; } N[i * 3] = x / l; N[i * 3 + 1] = y / l; N[i * 3 + 2] = z / l; }
  }
  /** thick cloth: the point on the other side of the cloth, -1 when there is none */
  get pair() {
    if (this._pair) return this._pair;
    const C = .6, { n, N } = this, r = this._pair = new Int32Array(n).fill(-1), cell = new Map, ck = (x, y, z) => (x + 500) * 1e6 + (y + 500) * 1e3 + z + 100, c = v => Math.floor(v / C);
    for (let i = 0; i < n; i++) { const p = this.at(i), k = ck(c(p[0]), c(p[1]), c(p[2])), l = cell.get(k); l ? l.push(i) : cell.set(k, [i]); }
    for (let i = 0; i < n; i++) { const p = this.at(i), x = c(p[0]), y = c(p[1]), z = c(p[2]); let b = C * C; for (let u = -1; u < 2; u++) for (let v = -1; v < 2; v++) for (let q = -1; q < 2; q++) { const l = cell.get(ck(x + u, y + v, z + q)); if (l) for (const j of l) { if (j === i || N[i * 3] * N[j * 3] + N[i * 3 + 1] * N[j * 3 + 1] + N[i * 3 + 2] * N[j * 3 + 2] > -.3) continue; const s = this.at(j), a = s[0] - p[0], e = s[1] - p[1], f = s[2] - p[2], d = a * a + e * e + f * f; if (d < b && a * N[i * 3] + e * N[i * 3 + 1] + f * N[i * 3 + 2] <= 0) { b = d; r[i] = j; } } } }
    return r;
  }
  /** connected parts -> number of the part for every node, how many */
  parts() { const r = new Int32Array(this.n).fill(-1); let m = 0; for (let i = 0; i < this.n; i++) { if (r[i] >= 0) continue; const q = [i]; r[i] = m; while (q.length) { const a = q.pop(); for (let k = this.nf[a]; k < this.nf[a + 1]; k++) { const b = this.nb[k]; if (r[b] < 0) { r[b] = m; q.push(b); } } } m++; } return [r, m]; }
  /** values per node smoothed over the neighbours. d values each, n rounds */
  smooth(X, d, rounds) { for (let r = 0; r < rounds; r++) { const Y = new Float32Array(X.length); for (let i = 0; i < this.n; i++) { const a = this.nf[i], b = this.nf[i + 1]; for (let k = 0; k < d; k++) { let s = 0; for (let j = a; j < b; j++) s += X[this.nb[j] * d + k]; Y[i * d + k] = b > a ? X[i * d + k] * .5 + s / (b - a) * .5 : X[i * d + k]; } } X = Y; } return X; }
  /** average of a per-point value (the mask) on the nodes, and back */
  read(A) { const r = new Float32Array(this.n); for (let i = 0; i < this.n; i++) r[i] = A[this.rep[i]]; return r; }
  write(A, r) { for (let i = 0; i < this.n; i++) for (let k = this.first[i]; k < this.first[i + 1]; k++) A[this.verts[k]] = r[i]; }
}

/** Map bone -> share, any size -> 4 bones and bytes that add up to 255 */
export function best4(m, keep = -1) {
  const e = [...m].filter(x => x[1] > 0).sort((a, b) => (b[0] === keep) - (a[0] === keep) || b[1] - a[1]).slice(0, 4), s = e.reduce((t, x) => t + x[1], 0), B = [0, 0, 0, 0], V = [0, 0, 0, 0]; if (!s) return [B, [255, 0, 0, 0]]; let sum = 0, top = 0;
  e.forEach(([b, w], i) => { B[i] = b; V[i] = Math.round(w / s * 255); sum += V[i]; if (V[i] > V[top]) top = i; }); V[top] += 255 - sum; return [B, V];
}
/** undo and redo of whole states */
export class History {
  constructor() { this.past = []; this.future = []; }
  push(name, before, after) { this.past.push({ name, before, after }); this.future = []; while (this.past.length > 100 || this.past.length > 5 && this.size() > 5e8) this.past.shift(); }
  size() { const seen = new Set; let n = 0; for (const s of this.past) for (const x of [s.before, s.after]) for (const [k] of FIELDS) { const a = x[k]; if (a && !seen.has(a.buffer)) { seen.add(a.buffer); n += a.byteLength; } } return n; }
  undo() { const s = this.past.pop(); if (!s) return null; this.future.push(s); return { name: s.name, st: s.before }; }
  redo() { const s = this.future.pop(); if (!s) return null; this.past.push(s); return { name: s.name, st: s.after }; }
}
