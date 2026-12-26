// Tools that work on the model with the mouse: brushes, mask, Move, and the drag handles.
export const TOOLS = [
  { id: 'select', name: 'Select', key: 'W', keys: [] },
  { id: 'mask', name: 'Mask', key: 'M', brush: true, keys: [['Ctrl', 'Erase'], ['Shift', 'Soften'], ['L', 'Whole part']] },
  { id: 'move', name: 'Grab', key: 'Shift+G', brush: true, keys: [] },
  { id: 'inflate', name: 'Inflate', key: 'I', brush: true, keys: [['Ctrl', 'Deflate'], ['Shift', 'Smooth']] },
  { id: 'deflate', name: 'Deflate', key: 'Shift+I', brush: true, keys: [['Ctrl', 'Inflate'], ['Shift', 'Smooth']] },
  { id: 'smooth', name: 'Smooth', key: 'Shift+S', brush: true, keys: [] },
  { id: 'handles', name: 'Handles', key: 'T', keys: [['Ctrl', 'Steps']] },
  { id: 'weights', name: 'Weights', key: 'Shift+W', brush: true, line: true, keys: [['Ctrl', 'Erase'], ['Shift', 'Smooth']] },
  { id: 'chain', name: 'Chain', key: 'C', keys: [['Drag', 'Top to tip']] }];
const DEF = { size: 40, power: 25, mirror: true, joined: false };
export const START = { mask: { ...DEF, power: 100, mirror: false }, move: { ...DEF, size: 60, power: 100 }, inflate: { ...DEF }, deflate: { ...DEF }, smooth: { ...DEF, power: 40 }, handles: { mirror: false, mode: 'move' }, weights: { ...DEF, size: 60, power: 40 }, chain: { mirror: true } };

/** nodes under a round brush at place c. start: node under the mouse. Gives a list, how strong, and whose direction each one follows */
export function reach(T, c, start, r, { joined = false, all = false } = {}) {
  const n = T.n, W = new Float32Array(n), D = new Int32Array(n), L = [], P = T.M.now, N = T.N, far = i => { const a = T.rep[i] * 3; return Math.hypot(P[a] - c[0], P[a + 1] - c[1], P[a + 2] - c[2]); }, fall = d => (1 - d * d / (r * r)) ** 2, seen = new Uint8Array(n), q = [start]; seen[start] = 1;
  const put = (i, w, dir) => { if (w <= W[i]) return; if (!W[i]) L.push(i); W[i] = w; D[i] = dir; };
  while (q.length) { const i = q.pop(), d = far(i); if (d >= r && i !== start) continue; put(i, Math.max(fall(Math.min(d, r)), i === start ? .02 : 0), i); for (let k = T.nf[i]; k < T.nf[i + 1]; k++) { const j = T.nb[k]; if (!seen[j]) { seen[j] = 1; q.push(j); } } }
  const pair = T.pair; for (const i of L.slice()) if (pair[i] >= 0) put(pair[i], W[i], D[i]);   // thick cloth moves as one
  if (!joined) for (let i = 0; i < n; i++) {
    if (W[i]) continue; const d = far(i); if (d >= r) continue; const p = pair[i]; if (p >= 0 && W[p]) { put(i, W[p], D[p]); continue; }
    const a = T.rep[i] * 3; if (all || Math.abs((P[a] - c[0]) * N[start * 3] + (P[a + 1] - c[1]) * N[start * 3 + 1] + (P[a + 2] - c[2]) * N[start * 3 + 2]) < 1 && N[start * 3] * N[i * 3] + N[start * 3 + 1] * N[i * 3 + 1] + N[start * 3 + 2] * N[i * 3 + 2] > 0) put(i, fall(d), start);
  }
  return { L, W, D };
}
/** the same spot on her other side, null when there is no cloth */
export function otherSide(T, at, s, r) {
  const P = T.M.now, N = T.N, c = [-at[0], at[1], at[2]], m = [-N[s * 3], N[s * 3 + 1], N[s * 3 + 2]]; let b = Math.max(1, Math.min(r, 4)), q = -1;
  for (let i = 0; i < T.n; i++) { const a = T.rep[i] * 3, d = Math.hypot(P[a] - c[0], P[a + 1] - c[1], P[a + 2] - c[2]); if (d < b && m[0] * N[i * 3] + m[1] * N[i * 3 + 1] + m[2] * N[i * 3 + 2] > .3) { b = d; q = i; } } return q < 0 ? null : { c, s: q };
}
export function nodeAt(T, h) { const { M } = T, P = M.now; let b = 1e9, s = -1; for (let k = 0; k < 3; k++) { const j = T.w[M.st.tri[h.tri * 3 + k]]; if (j < 0) continue; const a = T.rep[j] * 3, d = Math.hypot(P[a] - h.at[0], P[a + 1] - h.at[1], P[a + 2] - h.at[2]); if (d < b) { b = d; s = j; } } return s; }

/** one touch with a brush that works while the button is down. kind: inflate, deflate, smooth, mask, unmask, soften */
export function dab(T, spots, kind, power, dt) {
  const { M } = T, st = M.st, P = M.now, one = { L: [], W: new Float32Array(T.n), D: new Int32Array(T.n) }; for (const s of spots) for (const i of s.L) if (s.W[i] > one.W[i]) { if (!one.W[i]) one.L.push(i); one.W[i] = s.W[i]; one.D[i] = s.D[i]; }
  const { L, W, D } = one, set = (i, v) => { for (let k = T.first[i]; k < T.first[i + 1]; k++) st.mask[T.verts[k]] = v; }, old = i => st.mask[T.rep[i]];
  if (kind === 'mask' || kind === 'unmask') { const f = power * dt * 12 * 255 * (kind === 'mask' ? 1 : -1); for (const i of L) set(i, Math.max(0, Math.min(255, Math.round(old(i) + f * Math.min(1, W[i] * 2.5))))); return 'mask'; }
  const mean = (i, get, d) => { const rim = d && T.rf[i + 1] > T.rf[i], F = rim ? T.rf : T.nf, A = rim ? T.rim : T.nb, n = F[i + 1] - F[i]; if (!n) return null; const s = new Float32Array(3); for (let k = F[i]; k < F[i + 1]; k++) get(A[k], s); return s.map(v => v / n); };
  if (kind === 'soften') { const k = Math.min(1, power * dt * 14), out = L.map(i => { const m = mean(i, (j, s) => { s[0] += old(j); }); return m ? old(i) + (m[0] - old(i)) * k * W[i] : old(i); }); L.forEach((i, j) => set(i, Math.round(out[j]))); return 'mask'; }
  const mv = [];
  if (kind === 'smooth') { const k = Math.min(.5, power * dt * 14); for (const i of L) { const m = mean(i, (j, s) => { const a = T.rep[j] * 3; s[0] += P[a]; s[1] += P[a + 1]; s[2] += P[a + 2]; }, true); if (!m) continue; const a = T.rep[i] * 3, f = k * W[i]; mv.push([i, (m[0] - P[a]) * f, (m[1] - P[a + 1]) * f, (m[2] - P[a + 2]) * f]); } }
  else { const k = (kind === 'inflate' ? 1 : -1) * power * 2.5 * dt, N = T.N; for (const i of L) { const d = D[i] * 3, f = k * W[i]; mv.push([i, N[d] * f, N[d + 1] * f, N[d + 2] * f]); } }
  shift(T, mv); return 'pos';
}
/** adds movement to nodes; masked ones resist */
export function shift(T, mv) { const { M } = T, { B, mask } = M.st, L = []; for (const [i, x, y, z] of mv) for (let k = T.first[i]; k < T.first[i + 1]; k++) { const v = T.verts[k], a = v * 3, f = 1 - mask[v] / 255; if (!f) continue; B[a] += x * f; B[a + 1] += y * f; B[a + 2] += z * f; L.push(v); } M.moved(L); T.face(); }

// ---- mask as a whole. Work on the selected pieces, give a new mask
export const MASK = {
  invert: (T, m) => m.map(v => 1 - v), clear: (T, m) => m.fill(0), all: (T, m) => m.fill(1),
  grow: (T, m) => m.map((v, i) => { for (let k = T.nf[i]; k < T.nf[i + 1]; k++) v = Math.max(v, m[T.nb[k]]); return v; }),
  shrink: (T, m) => m.map((v, i) => { for (let k = T.nf[i]; k < T.nf[i + 1]; k++) v = Math.min(v, m[T.nb[k]]); return v; }),
  soften: (T, m) => T.smooth(m, 1, 3)
};
export function newMask(M, ids, how) { const T = M.topo(ids), m = MASK[how](T, T.read(M.st.mask).map(v => v / 255)), out = M.st.mask.slice(); T.write(out, m.map(v => Math.round(v * 255))); return out; }
/** masked triangles of the pieces: most of the triangle is masked */
export function maskedTriangles(M, ids) { const { tri, tp, mask } = M.st, r = new Int32Array(tp.length).fill(-1); let n = 0; for (let i = 0; i < tp.length; i++) if (ids.has(tp[i]) && mask[tri[i * 3]] + mask[tri[i * 3 + 1]] + mask[tri[i * 3 + 2]] > 382) { r[i] = 0; n++; } return [r, n]; }

// ---- move, turn and resize the selected pieces around a center
const rot = (ax, d) => { const a = d * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), [x, y, z] = ax, t = 1 - c; return [[t * x * x + c, t * x * y - s * z, t * x * z + s * y], [t * x * y + s * z, t * y * y + c, t * y * z - s * x], [t * x * z - s * y, t * y * z + s * x, t * z * z + c]]; };
const times = (A, v) => A.map(r => r[0] * v[0] + r[1] * v[1] + r[2] * v[2]);
/** {move:[x,y,z], turn:[axis, degrees], size:[x,y,z]} -> function for one point */
export function transform(c, { move = [0, 0, 0], turn = null, size = [1, 1, 1] }) { const R = turn && rot(...turn); return p => { let v = p.map((x, k) => (x - c[k]) * size[k]); if (R) v = times(R, v); return v.map((x, k) => x + c[k] + move[k]); }; }
/** new hand movement after f moved the points of ids. mirror: the other side of her does the same, turned over */
export function applyTo(M, ids, f, c, mirror, from = M.st.B, at = M.now) {
  const B = from.slice(), { mask } = M.st, side = Math.abs(c[0]) > .3 ? Math.sign(c[0]) : 1;
  for (let v = 0; v < M.nv; v++) { if (!ids.has(M.pv[v])) continue; const k = 1 - mask[v] / 255; if (!k) continue; const a = v * 3, p = [at[a], at[a + 1], at[a + 2]], o = mirror && p[0] * side < 0; if (o) p[0] = -p[0]; const q = f(p); for (let j = 0; j < 3; j++) B[a + j] += (q[j] - p[j]) * k * (o && !j ? -1 : 1); }
  return B;
}
const NS = 'http://www.w3.org/2000/svg', AX = [[[1, 0, 0], '#e8695f', 'x'], [[0, 1, 0], '#5fb865', 'y'], [[0, 0, 1], '#4d9bf5', 'z']];
export class Handles {
  /** app: {view, M, sel, opt, begin(), show(B), end(name)} */
  constructor(app, svg) { this.app = app; this.svg = svg; this.center = null; this.own = false; this.on = false; this.drag = null; svg.onpointermove = e => this.go(e); svg.onpointerup = svg.onpointercancel = e => this.stop(e); }
  show(on) { this.on = on; this.svg.style.display = on ? '' : 'none'; if (on) this.reset(); else this.svg.replaceChildren(); }
  /** center back to the middle of the selection */
  reset(own) { if (own !== undefined) this.own = own; if (!this.own || !this.center) { const b = this.app.M && this.app.M.box(this.app.sel); this.center = b && b[0].map((v, k) => (v + b[1][k]) / 2); } this.paint(); }
  paint() {
    const { svg, app, center: c } = this; svg.replaceChildren(); if (!this.on || !c || !app.M) return; const V = app.view, [x, y, depth] = V.project(c); if (depth < 5) return; const L = 92 / V.scale(depth), mode = app.opt.handles.mode, eye = V.axes()[2];
    const el = (n, a, h) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (h) { e.style.cursor = 'grab'; e.style.pointerEvents = 'all'; e.onpointerdown = ev => this.grab(ev, h); } svg.append(e); return e; }, busy = k => this.drag && this.drag.what !== k ? .25 : 1;
    if (mode === 'turn') for (const [ax, col, k] of AX) {
      const u = [ax[1], ax[2], ax[0]], w = [ax[2], ax[0], ax[1]], pts = []; for (let i = 0; i <= 64; i++) { const a = i / 32 * Math.PI, d = u.map((v, j) => v * Math.cos(a) + w[j] * Math.sin(a)), p = V.project(c.map((v, j) => v + d[j] * L * .85)); pts.push([p[0], p[1], d[0] * eye[0] + d[1] * eye[1] + d[2] * eye[2] > -.05]); }
      const path = f => pts.reduce((s, p, i) => i && f(pts[i - 1]) && f(p) ? s + `M${pts[i - 1][0]} ${pts[i - 1][1]}L${p[0]} ${p[1]}` : s, ''); el('path', { d: path(p => !p[2]) || 'M0 0', stroke: col, 'stroke-width': 1.5, fill: 'none', opacity: .28 * busy(k) }); el('path', { d: path(p => p[2]) || 'M0 0', stroke: col, 'stroke-width': 3, fill: 'none', opacity: busy(k), 'stroke-linecap': 'round' }); el('path', { d: path(p => p[2]) || 'M0 0', stroke: 'transparent', 'stroke-width': 16, fill: 'none' }, { what: k, ax });
    } else for (const [ax, col, k] of AX) {
      const p = V.project(c.map((v, j) => v + ax[j] * L)), l = Math.hypot(p[0] - x, p[1] - y); if (l < 14) continue; el('line', { x1: x, y1: y, x2: p[0], y2: p[1], stroke: col, 'stroke-width': 3, opacity: busy(k) });
      const a = Math.atan2(p[1] - y, p[0] - x) * 180 / Math.PI; if (mode === 'move') el('path', { d: 'M12 0L-3 7L-3 -7Z', fill: col, opacity: busy(k), transform: `translate(${p[0]} ${p[1]}) rotate(${a})` }); else el('rect', { x: -6, y: -6, width: 12, height: 12, fill: col, opacity: busy(k), transform: `translate(${p[0]} ${p[1]}) rotate(${a})` });
      el('line', { x1: x + (p[0] - x) * .2, y1: y + (p[1] - y) * .2, x2: p[0] + (p[0] - x) / l * 14, y2: p[1] + (p[1] - y) / l * 14, stroke: 'transparent', 'stroke-width': 18 }, { what: k, ax });
    }
    if (mode !== 'turn' || app.opt.handles.pivot) el(mode === 'size' && !app.opt.handles.pivot ? 'rect' : 'circle', mode === 'size' && !app.opt.handles.pivot ? { x: x - 8, y: y - 8, width: 16, height: 16, fill: '#dfe6ee', stroke: '#0b0d10', opacity: busy('all') } : { cx: x, cy: y, r: 8, fill: app.opt.handles.pivot ? '#f0b429' : '#dfe6ee', stroke: '#0b0d10', opacity: busy('all') }, { what: 'all' });
    if (this.drag && this.drag.text) { const t = el('text', { x: x + 16, y: y - 18, fill: '#fff', 'font-size': 14, 'font-family': 'Segoe UI, sans-serif', 'paint-order': 'stroke', stroke: '#0b0d10', 'stroke-width': 4 }); t.textContent = this.drag.text; }
  }
  grab(e, h) { if (e.button || !this.app.sel.size) return; e.stopPropagation(); this.svg.setPointerCapture(e.pointerId); const V = this.app.view, [x, y, depth] = V.project(this.center); this.drag = { ...h, x: e.clientX, y: e.clientY, cx: x, cy: y, depth, c: this.center.slice(), at: this.app.M.now.slice(), B: this.app.M.st.B, last: null, sum: 0, mode: this.app.opt.handles.mode, pivot: !!this.app.opt.handles.pivot }; if (!this.drag.pivot) this.app.begin(); this.svg.style.pointerEvents = 'all'; }
  go(e) {
    const d = this.drag; if (!d) return; const { app } = this, V = app.view, dx = e.clientX - d.x, dy = e.clientY - d.y, snap = (v, s) => e.ctrlKey ? Math.round(v / s) * s : v, fix = v => (v > 0 ? '+' : '') + v.toFixed(1); let t = null, f; const mode = d.pivot ? 'move' : d.mode;
    const along = () => { const a = V.project(d.c), b = V.project(d.c.map((v, k) => v + d.ax[k])), s = [b[0] - a[0], b[1] - a[1]], l = s[0] ** 2 + s[1] ** 2; return l < 1e-6 ? [0, 0] : [(dx * s[0] + dy * s[1]) / l, (dx * s[0] + dy * s[1]) / Math.sqrt(l)]; };
    if (mode === 'move') { if (d.what === 'all') { const [r, u] = V.axes(), k = 1 / V.scale(d.depth); t = r.map((v, j) => snap((v * dx - u[j] * dy) * k, 1)); d.text = t.map(fix).join('  ') + ' cm'; } else { const s = snap(along()[0], 1); t = d.ax.map(v => v * s); d.text = fix(s) + ' cm'; } f = { move: t }; }
    else if (mode === 'turn') { const b = this.svg.getBoundingClientRect(), a = Math.atan2(e.clientY - b.top - d.cy, e.clientX - b.left - d.cx); if (d.last === null) d.last = Math.atan2(d.y - b.top - d.cy, d.x - b.left - d.cx); let s = a - d.last; if (s > Math.PI) s -= 2 * Math.PI; if (s < -Math.PI) s += 2 * Math.PI; d.last = a; d.sum += s; const eye = V.axes()[2], g = Math.sign(d.ax[0] * eye[0] + d.ax[1] * eye[1] + d.ax[2] * eye[2]) || 1, q = snap(d.sum * 180 / Math.PI * g, 5); f = { turn: [d.ax, q] }; d.text = fix(q) + '°'; }
    else { const s = Math.max(.05, 1 + snap((d.what === 'all' ? dx - dy : along()[1]) / 110, .05)); f = { size: d.what === 'all' ? [s, s, s] : d.ax.map(v => v ? s : 1) }; d.text = Math.round(s * 100) + ' %'; }
    if (t) this.center = d.c.map((v, k) => v + t[k]); if (d.pivot) this.own = true; else app.show(applyTo(app.M, app.sel, transform(d.c, f), d.c, app.opt.handles.mirror, d.B, d.at)); this.paint();
  }
  stop() { const d = this.drag; if (!d) return; this.drag = null; this.svg.style.pointerEvents = 'none'; if (!d.pivot) this.app.end({ move: 'Move', turn: 'Turn', size: 'Resize' }[d.mode]); this.paint(); }
}

/** Blender-style: press G, R or S and move the mouse. X, Y, Z keep it on one line, Shift+X/Y/Z keep that line out, numbers set the exact value */
export class Modal {
  constructor(app, tip) { this.app = app; this.tip = tip; this.on = null; }
  start(mode, mouse, center) { const { app } = this; if (this.on || !app.sel.size || !center || !mouse) return false; const V = app.view, [x, y, depth] = V.project(center), b = V.cv.getBoundingClientRect(); app.begin(); this.on = { mode, c: center.slice(), at: app.M.now.slice(), B: app.M.st.B, x: mouse.clientX, y: mouse.clientY, cx: b.left + x, cy: b.top + y, depth, ax: null, out: false, text: '', last: null, sum: 0, e: mouse }; this.move(mouse); return true; }
  key(e) {
    const o = this.on; if (!o) return false; const k = e.key.toLowerCase(); if (k === 'escape') this.stop(false); else if (k === 'enter' || k === ' ') this.stop(true); else if ('xyz'.includes(k) && k.length === 1) { const i = 'xyz'.indexOf(k), out = e.shiftKey && o.mode !== 'turn'; if (o.ax === i && o.out === out) o.ax = null; else { o.ax = i; o.out = out; } o.last = null; o.sum = 0; this.move(o.e); }
    else if (/^[0-9.,]$/.test(k)) { o.text += k === ',' ? '.' : k; this.move(o.e); } else if (k === '-') { o.text = o.text.startsWith('-') ? o.text.slice(1) : '-' + o.text; this.move(o.e); } else if (k === 'backspace') { o.text = o.text.slice(0, -1); this.move(o.e); } else if ('grs'.includes(k) && k.length === 1 && !e.ctrlKey) { const m = { g: 'move', r: 'turn', s: 'size' }[k]; if (m !== o.mode) { o.mode = m; o.last = null; o.sum = 0; o.x = o.e.clientX; o.y = o.e.clientY; this.move(o.e); } } return true;
  }
  move(e) {
    const o = this.on; if (!o) return; o.e = e; const { app } = this, V = app.view, slow = e.shiftKey && !o.text ? .2 : 1, snap = (v, s) => e.ctrlKey ? Math.round(v / s) * s : v, num = o.text && o.text !== '-' && o.text !== '.' ? parseFloat(o.text) : null, eye = V.axes(), dx = (e.clientX - o.x) * slow, dy = (e.clientY - o.y) * slow, unit = [0, 1, 2].map(i => i === o.ax ? 1 : 0), names = ['left/right', 'front/back', 'up/down']; let f, say;
    if (o.mode === 'move') { let t; const k = 1 / V.scale(o.depth), free = eye[0].map((v, j) => (v * dx - eye[1][j] * dy) * k); if (o.ax === null) t = num === null ? free.map(v => snap(v, 1)) : [num, 0, 0]; else if (o.out) t = free.map((v, j) => j === o.ax ? 0 : snap(v, 1)); else { const a = V.project(o.c), b = V.project(o.c.map((v, j) => v + unit[j])), s = [b[0] - a[0], b[1] - a[1]], l = s[0] ** 2 + s[1] ** 2, d = num === null ? snap(l > 1e-6 ? (dx * s[0] + dy * s[1]) / l : 0, 1) : num; t = unit.map(v => v * d); } f = { move: t }; say = 'Move ' + (o.ax !== null && !o.out ? names[o.ax] + ' ' + t[o.ax].toFixed(1) : t.map(v => v.toFixed(1)).join(', ')) + ' cm'; }
    else if (o.mode === 'turn') { const a = Math.atan2(e.clientY - o.cy, e.clientX - o.cx); if (o.last === null) o.last = Math.atan2(o.y - o.cy, o.x - o.cx); let s = a - o.last; if (s > Math.PI) s -= 2 * Math.PI; if (s < -Math.PI) s += 2 * Math.PI; o.last = a; o.sum += s * slow; const ax = o.ax === null ? eye[2] : unit, g = o.ax === null ? 1 : Math.sign(ax[0] * eye[2][0] + ax[1] * eye[2][1] + ax[2] * eye[2][2]) || 1, d = num === null ? snap(o.sum * 180 / Math.PI * g, 5) : num; f = { turn: [ax, d] }; say = 'Turn ' + d.toFixed(1) + '°' + (o.ax !== null ? ' around the ' + names[o.ax] + ' line' : ''); }
    else { const l0 = Math.max(20, Math.hypot(o.x - o.cx, o.y - o.cy)), l = Math.hypot(e.clientX - o.cx, e.clientY - o.cy), s = num === null ? Math.max(.01, snap(1 + (l / l0 - 1) * slow, .05)) : num; f = { size: o.ax === null ? [s, s, s] : unit.map(v => (v === 1) !== o.out ? s : 1) }; say = 'Resize ' + (s * 100).toFixed(0) + ' %' + (o.ax !== null ? (o.out ? ' without ' : ' ') + names[o.ax] : ''); }
    app.show(applyTo(app.M, app.sel, transform(o.c, f), o.c, app.opt.handles.mirror, o.B, o.at)); this.tip.textContent = say + (o.text ? '   [' + o.text + ']' : '') + '   ·   X Y Z: one direction   ·   type a number   ·   click: done   ·   right click: cancel'; this.tip.style.display = 'block';
  }
  stop(ok) { const o = this.on; if (!o) return; this.on = null; this.tip.style.display = 'none'; if (ok) this.app.end({ move: 'Move', turn: 'Turn', size: 'Resize' }[o.mode]); else this.app.cancel(); }
}
const dot = (svg, p, r, fill, stroke, title, down) => { const e = document.createElementNS(NS, 'circle'); for (const [k, v] of Object.entries({ cx: p[0], cy: p[1], r, fill, stroke, 'stroke-width': 1.5 })) e.setAttribute(k, v); if (down) { e.style.pointerEvents = 'all'; e.style.cursor = 'pointer'; e.onpointerdown = down; } if (title) { const t = document.createElementNS(NS, 'title'); t.textContent = title; e.append(t); } svg.append(e); return e; };
const line = (svg, a, b, col, w) => { const e = document.createElementNS(NS, 'line'); for (const [k, v] of Object.entries({ x1: a[0], y1: a[1], x2: b[0], y2: b[1], stroke: col, 'stroke-width': w, 'stroke-linecap': 'round' })) e.setAttribute(k, v); svg.append(e); return e; };
/** dots for bones and lines for chains on top of the model.
    app: {view, M, bone, chain, showBones, showChains, pickBone(number), grabJoint(event, chain, joint)}. shapes: collision shapes to draw */
export function drawRig(app, svg, shapes) {
  svg.replaceChildren(); const M = app.M, V = app.view; if (!M || !V.R) return;
  if (shapes) for (const s of shapes) { const a = V.project(s.a), b = V.project(s.b), l = line(svg, a, b[0] === a[0] && b[1] === a[1] ? [b[0] + .1, b[1]] : b, '#f0b429', Math.max(2, 2 * s.r * V.scale(a[2]))); l.setAttribute('opacity', .22); }
  if (app.showBones) { const P = M.base.bones, N = M.base.names, main = N.map((n, i) => /^Bip001-/.test(n) ? i : -1).filter(i => i >= 0), at = new Map(main.map(i => [i, V.project([P[i * 3], P[i * 3 + 1], P[i * 3 + 2]])])); for (const i of main) { const p = M.base.par[i]; if (at.has(p)) line(svg, at.get(p), at.get(i), '#c8d3e0', 1).setAttribute('opacity', .4); } for (const i of main) if (!/Finger/.test(N[i]) || app.bone === i) dot(svg, at.get(i), app.bone === i ? 7 : 4.5, app.bone === i ? '#3d8bfd' : '#e3e8ee', '#0b0d10', N[i].replace('Bip001-', ''), e => { e.stopPropagation(); app.pickBone(i); }); }
  if (app.showChains) for (const c of M.st.chains) { const on = app.chain === c.id, P = c.J.map(p => V.project(p)), col = on ? '#4db8ff' : '#7f93ab'; for (let i = 1; i < P.length; i++) line(svg, P[i - 1], P[i], col, on ? 3.5 : 2.5); P.forEach((p, j) => dot(svg, p, on ? (j ? 6 : 7.5) : 4.5, j ? (app.bone === app.code(c, j) ? '#3d8bfd' : '#e3e8ee') : '#f0b429', '#0b0d10', c.name + (j ? ', joint ' + (j + 1) : ', hangs here'), e => { e.stopPropagation(); app.grabJoint(e, c, j); })); }
  if (app.line) for (let i = 1; i < app.line.length; i++) line(svg, app.line[i - 1], app.line[i], '#4db8ff', 3);
}
