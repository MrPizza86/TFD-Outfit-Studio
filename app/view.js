// The 3D view: drawing, camera, and what is under the mouse. Game space: x = her left, y = front, z = up.
const VS = `#version 300 es
in vec3 p;in vec4 n;in vec2 t;in float k;uniform mat4 m;uniform mat3 r;uniform vec2 grow;out vec3 N;out vec2 X;out float K;
void main(){X=t;K=k;vec3 q=vec3(p.x,p.z,p.y);N=r*vec3(n.x,n.z,n.y);gl_Position=m*vec4(q,1.);if(grow.x>0.){vec2 g=N.xy;g=g/max(length(g),1e-4);gl_Position.xy+=g*grow*gl_Position.w;}}`;
const FS = `#version 300 es
precision highp float;in vec3 N;in vec2 X;in float K;uniform vec4 col;uniform float gloss;uniform float flat_;uniform float tx;uniform float heat;uniform sampler2D pic;out vec4 o;
void main(){if(flat_>.5){o=col;return;}vec3 base=col.rgb;if(tx>.5){vec4 q=texture(pic,X);if(tx<1.5&&q.a<.33)discard;base=q.rgb;}
if(heat>.5)base=K<.004?vec3(.10,.12,.22):K<.33?mix(vec3(.10,.16,.62),vec3(.08,.66,.70),K*3.):K<.66?mix(vec3(.08,.66,.70),vec3(.86,.82,.16),(K-.33)*3.):mix(vec3(.86,.82,.16),vec3(.88,.16,.12),(K-.66)*3.);else base=mix(base,vec3(.05,.07,.1),K*.86);vec3 n=normalize(N);n=n.z<0.?-n:n;
vec3 a=normalize(vec3(-.45,.6,.75)),b=normalize(vec3(.8,.15,.35)),h=normalize(a+vec3(0,0,1));float d=max(dot(n,a),0.)*.78+max(dot(n,b),0.)*.22+.16+.1*n.y;float s=pow(max(dot(n,h),0.),mix(14.,60.,gloss))*mix(.08,.4,gloss),f=pow(1.-max(n.z,0.),3.);
vec3 c=base*base*d+vec3(s)+vec3(.12,.24,.45)*f*.55;o=vec4(pow(c,vec3(.4545)),1);}`;
const NEAR = 4, FAR = 1500, F = 1 / Math.tan(.26);

export class View {
  constructor(canvas) {
    this.cv = canvas; const gl = this.gl = canvas.getContext('webgl2', { antialias: true, stencil: true, alpha: true, premultipliedAlpha: false, preserveDrawingBuffer: true });
    if (!gl) throw Error('3D is not available: this window has no WebGL2.');
    const sh = (t, s) => { const o = gl.createShader(t); gl.shaderSource(o, s); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw Error(gl.getShaderInfoLog(o)); return o; };
    const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS)); ['p', 'n', 't', 'k'].forEach((a, i) => gl.bindAttribLocation(pr, i, a)); gl.linkProgram(pr); gl.useProgram(pr);
    this.u = {}; for (const k of ['m', 'r', 'col', 'gloss', 'grow', 'flat_', 'tx', 'heat']) this.u[k] = gl.getUniformLocation(pr, k);
    this.buf = {}; for (const k of ['pos', 'nor', 'uv', 'mask', 'ix', 'wire', 'floor', 'cpos', 'cnor', 'cuv', 'cix']) this.buf[k] = gl.createBuffer();
    gl.enable(gl.DEPTH_TEST); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    const L = []; for (let i = -6; i <= 6; i++) L.push(i * 10, -60, 0, i * 10, 60, 0, -60, i * 10, 0, 60, i * 10, 0); gl.bindBuffer(gl.ARRAY_BUFFER, this.buf.floor); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(L), gl.STATIC_DRAW); this.nfloor = L.length / 3;
    this.cam = { a: .35, e: .05, d: 330, T: [0, 80, 0] }; this.M = null; this.pics = null; this.textured = false; this.wire = false; this.floor = false; this.ground = 0; this.ctx = null; this.showAround = true; this.heat = null; this.posed = null; this.cut = null; this.covers = () => null; this.after = () => { }; this.dirty = true;
    this.style = () => ({ hide: false, sel: false, col: [.5, .5, .5], skin: false });
    const loop = () => { requestAnimationFrame(loop); this.frame(); }; loop();
  }
  draw() { this.dirty = true; }
  /** what: 'all' after cutting or opening, 'pos' after moving, 'mask' */
  sync(M, what = 'all') {
    const gl = this.gl, put = (b, a, use = gl.DYNAMIC_DRAW, t = gl.ARRAY_BUFFER) => { gl.bindBuffer(t, this.buf[b]); gl.bufferData(t, a, use); }; this.M = M;
    if (!M) { this.draw(); return; }
    if (what === 'all') { this.index(); if (this.uv) put('uv', M.take(this.uv, 2, true), gl.STATIC_DRAW); }
    if (what !== 'mask') { put('pos', M.now); put('nor', M.nor); }
    if (what !== 'pos') { this.heat = this.heater ? this.heater() : null; let any = !!this.heat; if (!any) for (const v of M.st.mask) if (v) { any = true; break; } this.masked = any; put('mask', this.heat || M.st.mask); }
    this.draw();
  }
  /** which triangles are drawn, piece by piece. covers(): 1 for the skin that clothes cover */
  index() {
    const gl = this.gl, M = this.M, { tri, tp, ts } = M.st, cut = this.cut = this.covers(), key = new Float64Array(tp.length); let n = 0; for (let i = 0; i < tp.length; i++) if (!cut || !cut[i]) key[n++] = (tp[i] * 256 + ts[i]) * 16777216 + i; key.subarray(0, n).sort();
    const ix = new Uint32Array(n * 3); this.groups = []; let g = null; for (let j = 0; j < n; j++) { const i = key[j] % 16777216; ix.set(tri.subarray(i * 3, i * 3 + 3), j * 3); if (!g || g.id !== tp[i] || g.sec !== ts[i]) this.groups.push(g = { id: tp[i], sec: ts[i], first: j * 3, count: 0 }); g.count += 3; }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.buf.ix); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, ix, gl.STATIC_DRAW); this.wiring = null; this.draw();
  }
  /** a pose instead of the model as it is: {P, N, head: [9 turn numbers, 3 move]}, null = back */
  pose(p) { const gl = this.gl, M = this.M; this.posed = p; if (!M) return; gl.bindBuffer(gl.ARRAY_BUFFER, this.buf.pos); gl.bufferData(gl.ARRAY_BUFFER, p ? p.P : M.now, gl.DYNAMIC_DRAW); gl.bindBuffer(gl.ARRAY_BUFFER, this.buf.nor); gl.bufferData(gl.ARRAY_BUFFER, p ? p.N : M.nor, gl.DYNAMIC_DRAW); this.draw(); }
  /** pictures for the textured view */
  pictures(d) {
    const gl = this.gl; (this.pics || []).forEach(t => gl.deleteTexture(t)); this.pics = null; this.uv = null; if (!d) return;
    this.uv = d.uv; this.use = d.use; this.pics = d.tex.map(([w, h], i) => this.texture(w, h, d.data[i]));
    if (this.M) { gl.bindBuffer(gl.ARRAY_BUFFER, this.buf.uv); gl.bufferData(gl.ARRAY_BUFFER, this.M.take(this.uv, 2, true), gl.STATIC_DRAW); } this.draw();
  }
  /** what is around the open model (her face, hair, body): drawn, but never touched. d: buffer from the server, or null */
  around(d) {
    const gl = this.gl; if (this.ctx) this.ctx.pics.forEach(t => gl.deleteTexture(t)); this.ctx = null; this.draw(); if (!d) return; const n = new DataView(d).getUint32(0, true), h = JSON.parse(new TextDecoder().decode(new Uint8Array(d, 4, n))); if (!h.nidx) return; let o = 4 + n;
    for (const [b, bytes] of [['cpos', h.nverts * 12], ['cnor', h.nverts * 4], ['cuv', h.nverts * 8]]) { gl.bindBuffer(gl.ARRAY_BUFFER, this.buf[b]); gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(d, o, bytes), gl.STATIC_DRAW); o += bytes; }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.buf.cix); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint8Array(d, o, h.nidx * 4), gl.STATIC_DRAW); o += h.nidx * 4;
    this.ctx = { groups: h.groups, pics: h.tex.map(([w, q]) => { const t = this.texture(w, q, new Uint8Array(d, o, w * q * 4)); o += w * q * 4; return t; }) };
  }
  texture(w, h, data) { const gl = this.gl, t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, data); gl.generateMipmap(gl.TEXTURE_2D); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); return t; }
  matrices() {
    const { a, e, d, T } = this.cam, ca = Math.cos(a), sa = Math.sin(a), ce = Math.cos(e), se = Math.sin(e), R = [[ca, 0, -sa], [-se * sa, ce, -se * ca], [ce * sa, se, ce * ca]], t = R.map(r => -(r[0] * T[0] + r[1] * T[1] + r[2] * T[2])); t[2] -= d; this.R = R; this.t = t; return { R, t };
  }
  frame() {
    const { gl, cv, M, u, buf } = this, w = Math.round(cv.clientWidth * devicePixelRatio), h = Math.round(cv.clientHeight * devicePixelRatio); if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; this.dirty = true; }
    if (!this.dirty || !w || !h) return; this.dirty = false; const { R, t } = this.matrices(); gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clearStencil(0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT | gl.STENCIL_BUFFER_BIT);
    if (!M) { this.after(); return; }
    const A = h / w, m = []; for (let j = 0; j < 4; j++) { const q = j < 3 ? [R[0][j], R[1][j], R[2][j]] : t, k = j < 3 ? 0 : 1; m.push(F * A * q[0], F * q[1], (NEAR + FAR) / (NEAR - FAR) * q[2] + k * 2 * NEAR * FAR / (NEAR - FAR), -q[2]); }
    gl.uniformMatrix4fv(u.m, false, m); gl.uniformMatrix3fv(u.r, false, [0, 1, 2].flatMap(j => [R[0][j], R[1][j], R[2][j]])); gl.uniform2f(u.grow, 0, 0);
    const attr = (i, b, n, type, norm) => { gl.bindBuffer(gl.ARRAY_BUFFER, buf[b]); gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, n, type, norm, 0, 0); };
    attr(0, 'pos', 3, gl.FLOAT, false); attr(1, 'nor', 4, gl.BYTE, true); if (this.masked) attr(3, 'mask', 1, gl.UNSIGNED_BYTE, true); else { gl.disableVertexAttribArray(3); gl.vertexAttrib1f(3, 0); }
    const tex = this.textured && this.pics; if (tex) attr(2, 'uv', 2, gl.FLOAT, false); else gl.disableVertexAttribArray(2);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buf.ix); const S = new Map(M.st.pieces.map(p => [p.id, this.style(p)])), tris = g => gl.drawElements(gl.TRIANGLES, g.count, gl.UNSIGNED_INT, g.first * 4); gl.uniform1f(u.flat_, 0); gl.enable(gl.POLYGON_OFFSET_FILL); gl.polygonOffset(1, 1);
    for (const g of this.groups) { const s = S.get(g.id); if (!s || s.hide) continue; const k = tex ? this.use[g.sec] : -1; gl.uniform1f(u.tx, k >= 0 ? 1 : 0); if (k >= 0) gl.bindTexture(gl.TEXTURE_2D, this.pics[k]); gl.uniform4f(u.col, ...s.col, 1); gl.uniform1f(u.gloss, s.skin ? .1 : tex ? .4 : .75); gl.uniform1f(u.heat, this.heat && s.sel ? 1 : 0); if (this.heat && !s.sel) { gl.disableVertexAttribArray(3); gl.vertexAttrib1f(3, 0); } else if (this.masked) gl.enableVertexAttribArray(3); tris(g); } gl.uniform1f(u.heat, 0);
    gl.disable(gl.POLYGON_OFFSET_FILL); gl.uniform1f(u.tx, 0); gl.uniform1f(u.flat_, 1);
    if (this.wire) { this.wires(S); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buf.wire); gl.enable(gl.BLEND); gl.depthFunc(gl.LEQUAL); gl.uniform4f(u.col, .02, .05, .1, .42); gl.drawElements(gl.LINES, this.wiring.n, gl.UNSIGNED_INT, 0); gl.disable(gl.BLEND); gl.depthFunc(gl.LESS); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buf.ix); }
    const sel = this.groups.filter(g => { const s = S.get(g.id); return s && s.sel && !s.hide; }), seen = this.groups.filter(g => S.get(g.id) && !S.get(g.id).hide);
    if (sel.length && sel.length < seen.length && !this.posed && !this.heat) {
      gl.disable(gl.DEPTH_TEST); gl.enable(gl.STENCIL_TEST); gl.uniform4f(u.col, .36, .68, 1, 1); gl.colorMask(false, false, false, false); gl.stencilFunc(gl.ALWAYS, 1, 255); gl.stencilOp(gl.KEEP, gl.KEEP, gl.REPLACE); sel.forEach(tris);
      gl.colorMask(true, true, true, true); gl.stencilFunc(gl.NOTEQUAL, 1, 255); gl.stencilOp(gl.KEEP, gl.KEEP, gl.KEEP); const px = 2.2 * devicePixelRatio; gl.uniform2f(u.grow, 2 * px / w, 2 * px / h); sel.forEach(tris); gl.uniform2f(u.grow, 0, 0); gl.disable(gl.STENCIL_TEST); gl.enable(gl.DEPTH_TEST);
    }
    if (this.ctx && this.showAround) {   // tx 2: pictures without cut-out holes
      gl.uniform1f(u.flat_, 0); gl.disableVertexAttribArray(3); gl.vertexAttrib1f(3, 0); attr(0, 'cpos', 3, gl.FLOAT, false); attr(1, 'cnor', 4, gl.BYTE, true); attr(2, 'cuv', 2, gl.FLOAT, false); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, buf.cix); gl.uniform1f(u.gloss, .1); const T = this.posed && this.posed.head;
      if (T) { const s = [0, 2, 1], A = s.map(i => s.map(j => T[i * 3 + j])), v = s.map(i => T[9 + i]), k = new Array(16); for (let r = 0; r < 4; r++) { for (let c = 0; c < 3; c++) k[c * 4 + r] = m[r] * A[0][c] + m[4 + r] * A[1][c] + m[8 + r] * A[2][c]; k[12 + r] = m[r] * v[0] + m[4 + r] * v[1] + m[8 + r] * v[2] + m[12 + r]; } gl.uniformMatrix4fv(u.m, false, k); }
      for (const g of this.ctx.groups) { gl.uniform1f(u.tx, g.tex >= 0 ? 2 : 0); if (g.tex >= 0) gl.bindTexture(gl.TEXTURE_2D, this.ctx.pics[g.tex]); gl.uniform4f(u.col, ...g.col, 1); tris(g); } gl.uniform1f(u.tx, 0); gl.uniform1f(u.flat_, 1); gl.disableVertexAttribArray(2); if (T) gl.uniformMatrix4fv(u.m, false, m);
    }
    if (this.floor) { gl.disableVertexAttribArray(1); gl.disableVertexAttribArray(3); attr(0, 'floor', 3, gl.FLOAT, false); gl.enable(gl.BLEND); gl.uniform4f(u.col, .5, .62, .78, .75); const g = m.slice(); for (let j = 0; j < 4; j++) g[12 + j] += m[4 + j] * this.ground; gl.uniformMatrix4fv(u.m, false, g); gl.drawArrays(gl.LINES, 0, this.nfloor); gl.disable(gl.BLEND); }
    this.after();
  }
  wires(S) {
    const key = [...S].filter(([, s]) => !s.hide).map(([k]) => k).join() + '|' + this.M.shape; if (this.wiring && this.wiring.key === key) return;
    const { tri, tp } = this.M.st, n = this.M.nv, E = new Float64Array(tp.length * 3); let c = 0; for (let i = 0; i < tp.length; i++) { const s = S.get(tp[i]); if (!s || s.hide || this.cut && this.cut[i]) continue; for (let k = 0; k < 3; k++) { const a = tri[i * 3 + k], b = tri[i * 3 + (k + 1) % 3]; E[c++] = a < b ? a * n + b : b * n + a; } }
    const e = E.subarray(0, c).sort(), L = new Uint32Array(c * 2); let m = 0; for (let i = 0; i < c; i++) if (!i || e[i] !== e[i - 1]) { L[m++] = Math.floor(e[i] / n); L[m++] = e[i] % n; }
    const gl = this.gl; gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.buf.wire); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, L.subarray(0, m), gl.STATIC_DRAW); this.wiring = { key, n: m };
  }
  // ---- mouse <-> model
  /** line from the eye through the mouse, in game space */
  ray(e) { const b = this.cv.getBoundingClientRect(), { R, t } = this.matrices(), X = (e.clientX - b.left) / b.width * 2 - 1, Y = 1 - (e.clientY - b.top) / b.height * 2, back = v => { const q = [0, 1, 2].map(j => R[0][j] * v[0] + R[1][j] * v[1] + R[2][j] * v[2]); return [q[0], q[2], q[1]]; }; return { o: back(t.map(v => -v)), d: back([X * b.width / b.height / F, Y / F, -1]) }; }
  /** game point -> [x, y] in css pixels inside the canvas, distance */
  project(p) { const { R, t } = this, q = [p[0], p[2], p[1]], v = [0, 1, 2].map(i => R[i][0] * q[0] + R[i][1] * q[1] + R[i][2] * q[2] + t[i]), w = this.cv.clientWidth, h = this.cv.clientHeight, z = -v[2]; return [w / 2 + v[0] * F * h / 2 / z, h / 2 - v[1] * F * h / 2 / z, z]; }
  /** css pixels per cm at this distance */
  scale(depth) { return F * this.cv.clientHeight / 2 / depth; }
  /** screen directions in game space: right, up, towards the eye */
  axes() { const { R } = this.matrices(); return R.map(r => [r[0], r[2], r[1]]); }
  /** first triangle under the mouse. ok(piece id): which pieces count */
  hit(e, ok) {
    const M = this.M; if (!M) return null; const { o: [ox, oy, oz], d: [dx, dy, dz] } = this.ray(e), P = M.now, { tri: I, tp } = M.st, yes = new Map(M.st.pieces.map(p => [p.id, !this.style(p).hide && ok(p.id)])); let best = 1e9, r = null;
    for (let j = 0; j < tp.length; j++) { if (!yes.get(tp[j]) || this.cut && this.cut[j]) continue; const i = j * 3, a = I[i] * 3, b = I[i + 1] * 3, c = I[i + 2] * 3, ax = P[a], ay = P[a + 1], az = P[a + 2], ux = P[b] - ax, uy = P[b + 1] - ay, uz = P[b + 2] - az, vx = P[c] - ax, vy = P[c + 1] - ay, vz = P[c + 2] - az, hx = dy * vz - dz * vy, hy = dz * vx - dx * vz, hz = dx * vy - dy * vx, q = ux * hx + uy * hy + uz * hz; if (q > -1e-9 && q < 1e-9) continue; const f = 1 / q, sx = ox - ax, sy = oy - ay, sz = oz - az, u = f * (sx * hx + sy * hy + sz * hz); if (u < 0 || u > 1) continue; const kx = sy * uz - sz * uy, ky = sz * ux - sx * uz, kz = sx * uy - sy * ux, v = f * (dx * kx + dy * ky + dz * kz); if (v < 0 || u + v > 1) continue; const t = f * (vx * kx + vy * ky + vz * kz); if (t > NEAR && t < best) { best = t; r = { id: tp[j], depth: t, tri: j }; } }
    if (r) r.at = [ox + dx * best, oy + dy * best, oz + dz * best]; return r;
  }
  turn(x, y) { const c = this.cam; c.a -= x * .008; c.e = Math.max(-1.45, Math.min(1.45, c.e + y * .006)); this.draw(); }
  pan(x, y) { const { R } = this.matrices(), c = this.cam, k = c.d / F / (this.cv.clientHeight / 2); for (let j = 0; j < 3; j++) c.T[j] += -R[0][j] * x * k + R[1][j] * y * k; this.draw(); }
  zoom(f) { this.cam.d = Math.max(14, Math.min(700, this.cam.d * f)); this.draw(); }
  look(a, e = .03) { this.cam.a = a; this.cam.e = e; this.draw(); }
  /** a box [[x,y,z],[x,y,z]] fills the view */
  frameBox(b) { const s = Math.hypot(...[0, 1, 2].map(k => b[1][k] - b[0][k])); this.cam.T = [(b[0][0] + b[1][0]) / 2, (b[0][2] + b[1][2]) / 2, (b[0][1] + b[1][1]) / 2]; this.cam.d = Math.max(20, Math.min(700, s * F * .6 + 6)); this.draw(); }
}
