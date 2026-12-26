// Clothes against the body: push out whole pieces, and fix the spots where skin shows through.
/** triangles in boxes of space, for fast "what is closest" and "what is behind this" questions */
export class Surface {
  /** P: positions, tri: point numbers (3 per triangle), N: direction per point (3 per point), both optional extras kept for the answers */
  constructor(P, tri, N, cell = 1.6) {
    this.P = P; this.tri = tri; this.N = N; this.c = cell; const n = tri.length / 3, C = this.cells = new Map, f = v => Math.floor(v / cell);
    for (let i = 0; i < n; i++) { const a = [1e9, 1e9, 1e9], b = [-1e9, -1e9, -1e9]; for (let k = 0; k < 3; k++) for (let j = 0; j < 3; j++) { const x = P[tri[i * 3 + k] * 3 + j]; if (x < a[j]) a[j] = x; if (x > b[j]) b[j] = x; } for (let x = f(a[0]); x <= f(b[0]); x++) for (let y = f(a[1]); y <= f(b[1]); y++) for (let z = f(a[2]); z <= f(b[2]); z++) { const k = Surface.key(x, y, z), l = C.get(k); l ? l.push(i) : C.set(k, [i]); } }
    this.seen = new Int32Array(n).fill(-1); this.q = 0;
  }
  static key(x, y, z) { return ((x + 512) * 1024 + y + 512) * 1024 + z + 512; }
  /** nearest place within max cm: {d, at, n, h}; h = how far p is in front of the surface (negative: behind it) */
  closest(p, max = 4) {
    const { P, tri, N, c } = this, X = p.map(v => Math.floor(v / c)), q = this.q++; let best = max * max, hit = null; const top = Math.ceil(max / c);
    for (let r = 0; r <= top; r++) {
      if (r > 0 && best <= ((r - 1) * c) ** 2) break;
      for (let x = -r; x <= r; x++) for (let y = -r; y <= r; y++) for (let z = -r; z <= r; z++) {
        if (Math.max(Math.abs(x), Math.abs(y), Math.abs(z)) !== r) continue; const l = this.cells.get(Surface.key(X[0] + x, X[1] + y, X[2] + z)); if (!l) continue;
        for (const i of l) { if (this.seen[i] === q) continue; this.seen[i] = q; const w = nearest(p, P, tri[i * 3] * 3, tri[i * 3 + 1] * 3, tri[i * 3 + 2] * 3); if (w[3] < best) { best = w[3]; hit = [i, w[0], w[1], w[2]]; } }
      }
    }
    if (!hit) return null; const [i, u, v, w] = hit, A = tri[i * 3] * 3, B = tri[i * 3 + 1] * 3, C = tri[i * 3 + 2] * 3, at = [0, 1, 2].map(k => P[A + k] * u + P[B + k] * v + P[C + k] * w), n = [0, 1, 2].map(k => N[A + k] * u + N[B + k] * v + N[C + k] * w), s = Math.hypot(...n) || 1; for (let k = 0; k < 3; k++) n[k] /= s;
    return { d: Math.sqrt(best), at, n, h: (p[0] - at[0]) * n[0] + (p[1] - at[1]) * n[1] + (p[2] - at[2]) * n[2], tri: i, w: [u, v, w] };
  }
  /** first triangle from p in direction d (length 1) within max cm -> {t, tri}. Walks through every box of space the line touches */
  cast(p, d, max) {
    const { P, tri, c } = this, q = this.q++, X = p.map(v => Math.floor(v / c)), st = d.map(v => v > 0 ? 1 : -1), dt = d.map(v => Math.abs(v) < 1e-9 ? 1e9 : c / Math.abs(v)), next = d.map((v, k) => Math.abs(v) < 1e-9 ? 1e9 : ((v > 0 ? (X[k] + 1) * c : X[k] * c) - p[k]) / v); let best = max, r = null, at = 0;
    while (at <= best) { const l = this.cells.get(Surface.key(X[0], X[1], X[2])); if (l) for (const i of l) { if (this.seen[i] === q) continue; this.seen[i] = q; const t = through(p, d, P, tri[i * 3] * 3, tri[i * 3 + 1] * 3, tri[i * 3 + 2] * 3); if (t > 1e-4 && t < best) { best = t; r = { t, tri: i }; } } const k = next[0] < next[1] ? next[0] < next[2] ? 0 : 2 : next[1] < next[2] ? 1 : 2; at = next[k]; next[k] += dt[k]; X[k] += st[k]; }
    return r;
  }
}
function through([ox, oy, oz], [dx, dy, dz], P, a, b, c) {
  const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2], hx = dy * vz - dz * vy, hy = dz * vx - dx * vz, hz = dx * vy - dy * vx, q = ux * hx + uy * hy + uz * hz; if (Math.abs(q) < 1e-10) return -1;
  const f = 1 / q, sx = ox - P[a], sy = oy - P[a + 1], sz = oz - P[a + 2], u = f * (sx * hx + sy * hy + sz * hz); if (u < 0 || u > 1) return -1; const kx = sy * uz - sz * uy, ky = sz * ux - sx * uz, kz = sx * uy - sy * ux, v = f * (dx * kx + dy * ky + dz * kz); if (v < 0 || u + v > 1) return -1; return f * (vx * kx + vy * ky + vz * kz);
}
/** closest place on a triangle -> [share a, share b, share c, distance squared] (Ericson, Real-Time Collision Detection) */
function nearest(p, P, a, b, c) {
  const abx = P[b] - P[a], aby = P[b + 1] - P[a + 1], abz = P[b + 2] - P[a + 2], acx = P[c] - P[a], acy = P[c + 1] - P[a + 1], acz = P[c + 2] - P[a + 2], apx = p[0] - P[a], apy = p[1] - P[a + 1], apz = p[2] - P[a + 2], d1 = abx * apx + aby * apy + abz * apz, d2 = acx * apx + acy * apy + acz * apz;
  const bpx = p[0] - P[b], bpy = p[1] - P[b + 1], bpz = p[2] - P[b + 2], d3 = abx * bpx + aby * bpy + abz * bpz, d4 = acx * bpx + acy * bpy + acz * bpz, cpx = p[0] - P[c], cpy = p[1] - P[c + 1], cpz = p[2] - P[c + 2], d5 = abx * cpx + aby * cpy + abz * cpz, d6 = acx * cpx + acy * cpy + acz * cpz; let v, w;
  if (d1 <= 0 && d2 <= 0) v = w = 0; else if (d3 >= 0 && d4 <= d3) { v = 1; w = 0; } else if (d6 >= 0 && d5 <= d6) { v = 0; w = 1; } else {
    const vc = d1 * d4 - d3 * d2, vb = d5 * d2 - d1 * d6, va = d3 * d6 - d5 * d4;
    if (vc <= 0 && d1 >= 0 && d3 <= 0) { v = d1 / (d1 - d3); w = 0; } else if (vb <= 0 && d2 >= 0 && d6 <= 0) { v = 0; w = d2 / (d2 - d6); } else if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) { w = (d4 - d3) / (d4 - d3 + d5 - d6); v = 1 - w; } else { const s = va + vb + vc || 1; v = vb / s; w = vc / s; }
  }
  const x = apx - abx * v - acx * w, y = apy - aby * v - acy * w, z = apz - abz * v - acz * w; return [1 - v - w, v, w, x * x + y * y + z * z];
}
/** skin that nobody can see: deep under clothes that move with it -> 1 for every triangle of the skin pieces that can go. weights: M.weights() */
export function under(M, skinIds, clothIds) {
  const hide = new Uint8Array(M.nt); if (!clothIds.size || !skinIds.size) return hide; const C = surfaceOf(M, clothIds), TC = M.topo(clothIds), wc = TC.rep, T = M.topo(skinIds), { b, v } = M.weights(), far = new Float32Array(T.n).fill(1e9), q = [];
  // helper bones (twist, muscles, breasts) move with the limb they hang on: armor on the thigh covers skin on the thigh's twist bones. Skirts and other hanging things stay apart
  const N = M.base.names || [], par = M.base.par, limb = Int32Array.from(N, (_, i) => { while (/^Bn_(Shape|Twist|Breast)/i.test(N[i]) && par[i] >= 0) i = par[i]; return i; }), of = x => x < limb.length ? limb[x] : x;
  const g = new Int32Array(4), s4 = new Int32Array(4), alike = (i, j) => { let n = 0, s = 0; for (let k = i * 4; k < i * 4 + 4; k++) if (v[k]) { const x = of(b[k]); let q = 0; while (q < n && g[q] !== x) q++; if (q === n) { g[n] = x; s4[n++] = 0; } s4[q] += v[k]; } for (let l = j * 4; l < j * 4 + 4; l++) if (v[l]) { const x = of(b[l]); for (let q = 0; q < n; q++) if (g[q] === x) { const m = Math.min(s4[q], v[l]); s += m; s4[q] -= m; } } return s > 90; };
  // starts a bit inside her: skin that already pokes out through the cloth counts as covered
  let open = new Uint8Array(T.n); for (let i = 0; i < T.n; i++) { const p = T.at(i), n = T.dir(i), h = C.cast(p.map((x, k) => x - n[k] * 1.1), n, 2.3), ok = h && [0, 1, 2].some(k => alike(T.rep[i], wc[C.tri[h.tri * 3 + k]])); if (!ok) open[i] = 1; }
  for (let r = 0; r < 4; r++) { const o = open.slice(); for (let i = 0; i < T.n; i++) { let a = 0; const n = T.nf[i + 1] - T.nf[i]; for (let k = T.nf[i]; k < T.nf[i + 1]; k++) a += open[T.nb[k]]; if (open[i] && a < n * .5) o[i] = 0; } open = o; }   // a single spot in the middle of covered skin is a gap in the test, not in the clothes
  for (let i = 0; i < T.n; i++) if (open[i]) { far[i] = 0; q.push(i); }
  while (q.length) { const i = q.shift(), p = T.at(i); if (far[i] > 1.4) continue; for (let k = T.nf[i]; k < T.nf[i + 1]; k++) { const j = T.nb[k], s = T.at(j), d = far[i] + Math.hypot(s[0] - p[0], s[1] - p[1], s[2] - p[2]); if (d < far[j] - 1e-4) { far[j] = d; q.push(j); } } }
  for (const t of T.T) if ([0, 1, 2].every(k => far[T.w[M.st.tri[t * 3 + k]]] > 1.4)) hide[t] = 1; return hide;
}
/** the pieces ids as a Surface with smooth directions, plus their joined points */
export function surfaceOf(M, ids) {
  const T = M.topo(ids), P = new Float32Array(T.n * 3), tri = new Uint32Array(T.T.length * 3); for (let i = 0; i < T.n; i++) P.set(T.at(i), i * 3); T.T.forEach((t, i) => { for (let k = 0; k < 3; k++) tri[i * 3 + k] = T.w[M.st.tri[t * 3 + k]]; }); return new Surface(P, tri, T.N.slice());
}
/** which way "out" is for every node: thick cloth moves as one, both sides in the direction of its outer side */
export function outward(T, skin) {
  const D = T.N.slice(), pair = T.pair; for (let i = 0; i < T.n; i++) { const j = pair[i]; if (j < 0) continue; const s = skin && skin.closest(T.at(i), 8), p = T.at(i), n = s ? s.n : [p[0], p[1] + 1, 0]; if (T.N[i * 3] * n[0] + T.N[i * 3 + 1] * n[1] + T.N[i * 3 + 2] * n[2] < 0) for (let k = 0; k < 3; k++) D[i * 3 + k] = T.N[j * 3 + k]; }
  return D;
}
/** clothes ids pushed out until they are gap cm in front of the skin -> movement per node, and how many spots were wrong before and after.
    free: 0..1 per node (mask). Looks at the points of the cloth, and at skin that comes out between them.
    Every loose part keeps its best round: straps between toes are pushed from all sides and would only wander off. A part that has to go too far (cloth 2.5 cm, shoes 3 mm) stays */
export function unclip(M, ids, skinIds, gap, free, shoes = -Infinity) {   // shoes: parts that reach below this height
  const S = surfaceOf(M, skinIds), T = M.topo(ids), n = T.n, P0 = new Float32Array(n * 3), tri = new Uint32Array(T.T.length * 3), pair = T.pair; for (let i = 0; i < n; i++) P0.set(T.at(i), i * 3); T.T.forEach((t, i) => { for (let k = 0; k < 3; k++) tri[i * 3 + k] = T.w[M.st.tri[t * 3 + k]]; });
  const P = P0.slice(), ns = S.P.length / 3, [part, parts] = T.parts(), first = new Float64Array(parts), least = new Float64Array(parts).fill(Infinity), best = P0.slice(); let near = null;
  for (let round = 0; round < 15; round++) {
    const wrong = new Float64Array(parts);
    const v = new Float32Array(n * 3), need = new Float32Array(n); let worst = 0;
    const want = (i, a, d) => { if (free[i] <= 0) return; if (a > need[i]) { need[i] = a; for (let k = 0; k < 3; k++) v[i * 3 + k] = d[k] * a; } };
    for (let i = 0; i < n; i++) { const c = S.closest([P[i * 3], P[i * 3 + 1], P[i * 3 + 2]], 3); if (!c || c.h >= gap - .004 || c.h < -2.6) continue; if (c.h < 0) wrong[part[i]]++; want(i, gap - c.h, c.n); }
    const cloth = new Surface(P, tri, P); if (!near) { near = []; for (let i = 0; i < ns; i++) if (cloth.closest([S.P[i * 3], S.P[i * 3 + 1], S.P[i * 3 + 2]], 2.2)) near.push(i); }
    for (const i of near) { const d = [S.N[i * 3], S.N[i * 3 + 1], S.N[i * 3 + 2]], h = cloth.cast([S.P[i * 3], S.P[i * 3 + 1], S.P[i * 3 + 2]], d.map(x => -x), 1.1); if (!h) continue; wrong[part[tri[h.tri * 3]]]++; for (let k = 0; k < 3; k++) want(tri[h.tri * 3 + k], h.t + gap * .6, d); }
    for (let i = 0; i < n; i++) if (need[i] > worst && free[i] > 0) worst = need[i];
    if (!round) first.set(wrong); const lost = new Uint8Array(parts); for (let i = 0; i < n; i++) if (Math.hypot(P[i * 3] - P0[i * 3], P[i * 3 + 1] - P0[i * 3 + 1], P[i * 3 + 2] - P0[i * 3 + 2]) > (P0[i * 3 + 2] < shoes ? .3 : 2.5)) lost[part[i]] = 1; const take = [...wrong].map((w, k) => !lost[k] && w < least[k]); wrong.forEach((w, k) => { if (take[k]) least[k] = w; }); for (let i = 0; i < n; i++) if (take[part[i]] || !lost[part[i]] && wrong[part[i]] === 0 && least[part[i]] === 0) for (let k = 0; k < 3; k++) best[i * 3 + k] = P[i * 3 + k];
    if (worst < .012 || round === 14) break;
    for (let i = 0; i < n; i++) { const j = pair[i]; if (j >= 0 && need[i] > need[j]) want(j, need[i], [v[i * 3] / need[i], v[i * 3 + 1] / need[i], v[i * 3 + 2] / need[i]]); }
    const g = T.smooth(v, 3, 5); for (let i = 0; i < n; i++) { const u = need[i] > .01 ? v : g; for (let k = 0; k < 3; k++) P[i * 3 + k] += u[i * 3 + k] * free[i]; }
  }
  for (let i = 0; i < best.length; i++) best[i] -= P0[i]; const low = new Uint8Array(parts); for (let i = 0; i < n; i++) if (P0[i * 3 + 2] < shoes) low[part[i]] = 1; const sum = a => a.reduce((x, y, k) => low[k] ? x : x + y, 0);   // skin inside shoes is not seen
  return { move: best, before: sum(first), after: sum(least), T };
}
