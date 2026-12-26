// The Bones tab: weights, chains that swing, and poses to look at.
import { CODE, code, chainOf, ownWeights, heat, smoothWeights, fromSkin, place, otherPlace, joints, attach, detach, resample } from './bones.js';
import { Motion, POSES } from './motion.js';
import { Surface } from './fit.js';
import { drawRig } from './tools.js';
import { weld, normals } from './model.js';

/** ui: {$, el, say, work, commit, refresh, flush, get, tool, bodyOf} from main.js */
export function setup(app, ui) {
  const { $, el, say, work, commit } = ui, { view } = app, svg = $('#rig'), nice = n => n.replace('Bip001-', '').replace(/^Bn_/, '').replace(/_/g, ' ');
  app.bone = null; app.chain = null; app.code = code; app.line = null; app.motion = null; let wanted = '', every = false;
  const chains = () => app.M ? app.M.st.chains : [], byId = id => chains().find(c => c.id === id);
  const boneName = b => { if (b === null) return 'No bone'; if (b < CODE) return nice(app.M.base.names[b]); const c = byId(chainOf(b)); return c ? c.name + ', joint ' + ((b - CODE) % 32 + 1) : 'deleted chain'; };
  view.heater = () => app.tool === 'weights' && app.bone !== null && app.M ? heat(app.M, app.bone) : null;
  const open = () => !$('[data-page=bones]').hidden, active = () => open() || app.tool === 'weights' || app.tool === 'chain';
  app.paintRig = () => { app.showBones = !app.motion && app.tool === 'weights'; app.showChains = !app.motion && active(); drawRig(app, svg, app.motion && $('#mo_shapes').checked ? app.motion.m.shapesNow : null); };
  app.pickBone = b => { app.bone = b; if (b >= CODE) app.chain = chainOf(b); view.sync(app.M, 'mask'); panel(); ui.options(); };
  /** bones that move the selected pieces, most used first: [number, share of the cloth] */
  function used() { const M = app.M, { b, v } = M.weights(), m = new Map; let t = 0; for (let i = 0; i < M.nv; i++) if (app.sel.has(M.pv[i])) { t += 255; for (let k = i * 4; k < i * 4 + 4; k++) if (v[k]) m.set(b[k], (m.get(b[k]) || 0) + v[k]); } return [...m].map(([k, s]) => [k, s / t]).sort((x, y) => y[1] - x[1]); }
  function panel() {
    const M = app.M; if (!M || !open()) return; const u = used(), share = new Map(u), q = wanted.trim().toLowerCase(), list = every || q ? [...M.base.names.map((_, i) => [i, share.get(i) || 0]), ...u.filter(x => x[0] >= CODE)] : u;
    $('#b_now').textContent = boneName(app.bone); $('#b_list').replaceChildren(...list.filter(([b]) => !q || boneName(b).toLowerCase().includes(q)).slice(0, 220).map(([b, s]) => { const e = el('button', { className: 'bone' + (b === app.bone ? ' on' : ''), title: b < CODE ? M.base.names[b] : '' }, el('span', { textContent: boneName(b) }), el('small', { textContent: s ? (s * 100).toFixed(s < .095 ? 1 : 0) + ' %' : '' })); e.onclick = () => { app.pickBone(b); if (app.tool !== 'weights') ui.tool('weights'); }; return e; }));
    $('#b_all').textContent = every ? 'Used bones' : 'All bones'; const head = ui.isHead(M.base.asset); $('#ch_box').hidden = head;
    $('#ch_list').replaceChildren(...(chains().length ? chains().map(c => {
      const name = el('button', { className: 'bone' + (c.id === app.chain ? ' on' : '') }, el('span', { textContent: c.name }), el('small', { textContent: c.J.length + ' joints' })), at = el('select', {}, ...Object.entries(ui.places()).map(([k, n]) => el('option', { value: k, textContent: n }))), feel = el('select', {}, ...[['light', 'Light'], ['normal', 'Medium'], ['heavy', 'Heavy']].map(([k, n]) => el('option', { value: k, textContent: n }))), del = el('button', { className: 'b bad', textContent: 'Delete' }); at.value = c.at; feel.value = c.feel; at.setAttribute('aria-label', 'Where ' + c.name + ' hangs'); feel.setAttribute('aria-label', 'How ' + c.name + ' swings');
      name.onclick = () => { app.chain = c.id; if (app.tool === 'weights') app.pickBone(code(c, 0)); panel(); app.paintRig(); }; const change = x => commit('Chain settings', { ...app.M.st, chains: chains().map(d => d.id === c.id ? { ...d, ...x } : d) }); at.onchange = () => change({ at: at.value }); feel.onchange = () => change({ feel: feel.value }); del.onclick = () => drop(c.id); return el('div', { className: 'chain' }, name, el('div', { className: 'line' }, at, feel, del));
    }) : [el('p', { className: 'hint', textContent: 'None' })]));
    $('#ch_again').disabled = !chains().length; $('#ch_take').hidden = M.base.source !== 'import';
  }
  function drop(id) { const M = app.M; if (app.bone >= CODE && chainOf(app.bone) === id) app.bone = null; if (app.chain === id) app.chain = null; commit('Delete chain', detach(M, id)); }
  $('#b_find').oninput = () => { wanted = $('#b_find').value; panel(); }; $('#b_all').onclick = () => { every = !every; panel(); };
  $('#b_smooth').onclick = () => { const M = app.M; if (app.sel.size) commit('Smooth weights', smoothWeights(M, M.topo(app.sel), 2)); };
  $('#b_body').onclick = () => work('Copying weights…', async () => {
    const M = app.M, ids = new Set(M.st.pieces.filter(p => app.sel.has(p.id) && !p.skin).map(p => p.id)); if (!ids.size) return say('Select clothes first.', 1); const list = await ui.bodyOf(), b = M.base, X = M.placeBase({ ...M.st.sliders, ...M.extra }), pts = new Map, P = [], node = [], tri = new Uint32Array(list.length * 3);
    list.forEach((t, i) => { for (let k = 0; k < 3; k++) { const v = b.tri[t * 3 + k]; let j = pts.get(v); if (j === undefined) { j = node.length; pts.set(v, j); node.push(v); P.push(X[v * 3], X[v * 3 + 1], X[v * 3 + 2]); } tri[i * 3 + k] = j; } }); const S = new Surface(Float32Array.from(P), tri, normalsOf(P, tri)), r = fromSkin(M, M.topo(ids), S, node, { b: b.bi, v: b.bw });
    commit('Weights from her body', r.st); if (r.far) say(r.far + ' spots are too far from her body (12 cm) and kept their weights.');
  });
  const normalsOf = (P, tri) => { const [w, m] = weld(P, P.length / 3), g = normals(P, tri, w, m), N = new Float32Array(P.length); for (let i = 0; i < w.length; i++) for (let k = 0; k < 3; k++) N[i * 3 + k] = g[w[i] * 3 + k]; return N; };

  // ---- chains
  /** cloth of these chains takes their weights again */
  function reattach(st, only) { const M = app.M; M.set(st); const mine = new Set, { b } = M.weights(); for (let i = 0; i < M.nv; i++) for (let k = i * 4; k < i * 4 + 4; k++) if (b[k] >= CODE && (!only || only.has(chainOf(b[k])))) mine.add(M.pv[i]); for (const i of app.sel) if (!only || !mine.size) mine.add(i); const ids = new Set([...mine].filter(i => M.piece(i) && !M.piece(i).skin)); if (!ids.size) return st; const w = M.weights(), on = new Set; for (let i = 0; i < M.nv; i++) if (ids.has(M.pv[i])) for (let k = i * 4; k < i * 4 + 4; k++) if (w.v[k] && w.b[k] >= CODE) on.add(chainOf(w.b[k])); const C = st.chains.filter(c => on.has(c.id) || only && only.has(c.id)); return C.length ? attach(M, M.topo(ids), C) : st; }
  $('#ch_again').onclick = () => { const M = app.M, st = M.st, ids = new Set(M.st.pieces.filter(p => app.sel.has(p.id) && !p.skin).map(p => p.id)), C = app.chain !== null && byId(app.chain) ? chains() : chains(); if (!ids.size) return say('Select clothes first.', 1); commit('Attach cloth', attach(M, M.topo(ids), C)); };
  let draw = null;
  /** chain tool: press on the cloth and drag to the tip */
  app.chainStart = (e, h) => { const b = view.cv.getBoundingClientRect(); draw = { x: e.clientX, y: e.clientY, e, h }; app.line = [[e.clientX - b.left, e.clientY - b.top], [e.clientX - b.left, e.clientY - b.top]]; };
  app.chainMove = e => { if (!draw) return false; if (draw.joint) { const { c, j, J, depth } = draw, [r, u] = view.axes(), k = 1 / view.scale(depth), dx = e.clientX - draw.x, dy = e.clientY - draw.y; c.J = J.map((p, i) => i === j ? p.map((v, q) => v + (r[q] * dx - u[q] * dy) * k) : p); } else { const b = view.cv.getBoundingClientRect(); draw.e = e; app.line[1] = [e.clientX - b.left, e.clientY - b.top]; } app.paintRig(); return true; };
  app.chainEnd = () => {
    if (!draw) return false; const d = draw; draw = null; app.line = null; const M = app.M;
    if (d.joint) { const st = d.before, J = d.c.J; if (J.every((p, i) => p.every((v, k) => v === d.J[i][k]))) { app.paintRig(); return true; } M.st = st; commit('Move joint', reattach({ ...st, chains: st.chains.map(c => c.id === d.c.id ? { ...c, J } : c) }, new Set([d.c.id])), st); return true; }
    const P = [], n = 40; for (let i = 0; i <= n; i++) { const h = view.hit({ clientX: d.x + (d.e.clientX - d.x) * i / n, clientY: d.y + (d.e.clientY - d.y) * i / n }, id => app.sel.has(id)); if (h) P.push(h.at); } app.paintRig();
    let L = 0; for (let i = 1; i < P.length; i++) L += Math.hypot(...P[i].map((v, k) => v - P[i - 1][k])); if (P.length < 2 || L < 4) { say('Drag along the selected cloth.'); return true; }
    make(P); return true;
  };
  function make(P) {
    const M = app.M, J = joints(P), T = M.topo(app.sel), w = M.weights(); let b = 1e9, s = 0; for (let i = 0; i < T.n; i++) { const q = T.at(i), d = Math.hypot(...q.map((v, k) => v - J[0][k])); if (d < b) { b = d; s = T.rep[i]; } } let top = 0; for (let k = 1; k < 4; k++) if (w.v[s * 4 + k] > w.v[s * 4 + top]) top = k; const bn = w.b[s * 4 + top], at = bn < CODE ? place(M.base.names[bn], J[0], P[P.length - 1]) : (byId(chainOf(bn)) || { at: 'hips' }).at;
    let id = Math.max(-1, ...chains().map(c => c.id)) + 1, n = chains().length + 1; const name = () => { while (chains().some(c => c.name === 'Chain ' + n)) n++; return 'Chain ' + n++; }, r = v => v.map(x => +x.toFixed(3)), C = [{ id, name: name(), at, feel: 'light', J: J.map(r) }]; if (app.opt.chain.mirror && Math.min(...J.map(p => Math.abs(p[0]))) > 2.5) C.push({ id: id + 1, name: name(), at: otherPlace(at), feel: 'light', J: J.map(p => r([-p[0], p[1], p[2]])) });
    const st = { ...M.st, chains: [...chains(), ...C] }, before = M.st; app.chain = id; M.set(st); commit(C.length > 1 ? 'Add 2 chains' : 'Add chain', reattach(st, new Set(C.map(c => c.id))), before);
  }
  app.grabJoint = (e, c, j) => { if (e.button || app.tool !== 'chain') { app.chain = c.id; if (app.tool === 'weights') app.pickBone(code(c, j)); panel(); app.paintRig(); return; } view.cv.setPointerCapture(e.pointerId); const before = app.M.st, live = before.chains.map(d => ({ ...d })), mine = live.find(d => d.id === c.id); app.M.st = { ...before, chains: live }; app.chain = c.id; draw = { joint: true, c: mine, j, J: c.J, x: e.clientX, y: e.clientY, depth: view.project(c.J[j])[2], before }; app.dragging = true; };
  $('#ch_take').onclick = () => work('Loading chains…', async () => {
    await ui.flush(); const M = app.M, s = await ui.get('/swinging?stamp=' + M.base.stamp); if (!s.auto.length) return say('This outfit has no automatic chains.'); const first = Math.max(-1, ...chains().map(c => c.id)) + 1, st = ownWeights(M), own = new Set(s.pieces);
    s.verts.forEach((v, i) => { st.wo[v] = 1; for (let k = 0; k < 4; k++) { const b = s.wb[i * 4 + k]; st.wb[v * 4 + k] = b >= CODE ? b + first * 32 : b; st.wv[v * 4 + k] = s.wv[i * 4 + k]; } }); app.chain = first;
    commit('Take over chains', { ...st, chains: [...chains(), ...s.auto.map((c, k) => ({ ...c, id: first + k }))], pieces: st.pieces.map(p => own.has(p.id) ? { ...p, swing: false } : p) });
  });

  // ---- poses and moves
  $('#mo_pose').replaceChildren(...Object.entries(POSES).map(([k, p]) => el('option', { value: k, textContent: p.name })));
  let raf = 0, before = 0, seen = null;
  app.stopMotion = () => { cancelAnimationFrame(raf); raf = 0; if (!app.motion) return; app.motion = null; $('#mo_pose').value = 'rest'; view.pose(null); app.paintRig(); buttons(); };
  const buttons = () => { $('#mo_stop').disabled = !app.motion; $('#mo_note').hidden = !app.motion; };
  async function motion(name) {
    const M = app.M; if (!M) return; if (name === 'rest') return app.stopMotion(); cancelAnimationFrame(raf); raf = 0; ui.tool('select', true);
    if (!app.motion || app.motion.st !== M.st || app.motion.M !== M) {
      let s = { auto: [], verts: [], game: [] }; if (!ui.isHead(M.base.asset)) try { await ui.flush(); if (seen && seen.st === M.st && seen.M === M) s = seen.s; else { s = await ui.get('/swinging?stamp=' + M.base.stamp); seen = { st: M.st, M, s }; } } catch (e) { say(e.message, 1); } if (app.M !== M) return;
      const w = M.weights(), W = { b: w.b.slice(), v: w.v.slice() }, main = ui.mains(), C = chains().map(c => ({ J: c.J, feel: c.feel, at: main[c.at] || 'Bip001-Pelvis', codes: c.J.map((_, j) => code(c, j)) })); s.verts.forEach((v, i) => { for (let k = 0; k < 4; k++) { const b = s.wb[i * 4 + k]; W.b[v * 4 + k] = b >= CODE ? b + 1500 * 32 : b; W.v[v * 4 + k] = s.wv[i * 4 + k]; } });
      s.auto.forEach((c, i) => C.push({ J: c.J, feel: c.feel, at: main[c.at], codes: c.J.map((_, j) => CODE + (1500 + i) * 32 + j) })); const B = M.base.bones; for (const g of s.game) C.push({ J: g.map(i => [B[i * 3], B[i * 3 + 1], B[i * 3 + 2]]), feel: 'light', at: '', bone: g[0], codes: g }); app.motion = { m: new Motion(M, C, W), st: M.st, M, n: C.length };
    }
    const o = app.motion, head = o.m.at.get('Head'), amount = () => $('#mo_amount').value / 100, show = () => { const m = o.m; view.pose({ P: m.P, N: m.N, head: head === undefined ? null : [...m.R[head], m.T[head * 3], m.T[head * 3 + 1], m.T[head * 3 + 2]] }); app.paintRig(); }; o.name = name; $('#mo_pose').value = name; $('#mo_note').textContent = o.n ? '' : 'Nothing swings.'; buttons();
    if (!POSES[name].move && !+$('#mo_wind').value) { o.m.wind = 0; o.m.settle(name, amount()); show(); return; } before = 0;
    if (!o.warm) { o.m.settle(name, amount()); o.warm = true; } const loop = t => { if (app.motion !== o || !raf) return; const dt = before ? Math.min(.034, (t - before) / 1000) : 1 / 60; before = t; o.m.wind = +$('#mo_wind').value; o.m.frame(name, dt * $('#mo_speed').value / 100, amount()); show(); raf = requestAnimationFrame(loop); }; raf = requestAnimationFrame(loop);
  }
  app.play = name => motion(name); $('#mo_pose').onchange = () => motion($('#mo_pose').value); $('#mo_stop').onclick = app.stopMotion; $('#mo_amount').onchange = $('#mo_wind').onchange = () => { if (app.motion && !raf || app.motion && !POSES[app.motion.name].move) motion(app.motion.name); }; $('#mo_shapes').onchange = () => app.paintRig();
  app.toggleMotion = () => { if (app.motion) app.stopMotion(); else motion('walk'); }; buttons();
  return { panel, opened() { app.bone = null; app.chain = null; seen = null; app.stopMotion(); }, boneName };
}
