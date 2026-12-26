// The window: puts model, view and tools together with the buttons and the Studio's server.
import { Model, History, pack, split, copy, mirror, merge, keepTriangles, bringBack, addBody, start } from './model.js';
import { View } from './view.js';
import { TOOLS, START, Handles, Modal, reach, otherSide, nodeAt, dab, shift, newMask, maskedTriangles, transform, applyTo } from './tools.js';
import { surfaceOf, outward, unclip, under } from './fit.js';
import { ownWeights, Paint } from './bones.js';
import { setup } from './rig.js';
import { action, listing } from './keys.js';
import { rows } from './settings.js';

const TOKEN = new URLSearchParams(location.search).get('t'), $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const el = (t, p = {}, ...k) => { const e = Object.assign(document.createElement(t), p); e.append(...k); return e; };
async function api(p, body) { const raw = body instanceof Uint8Array, r = await fetch(p, { method: body ? 'POST' : 'GET', headers: { 'X-Studio': TOKEN }, body: raw ? body : body ? JSON.stringify(body) : undefined }); if (!r.ok) { let m = 'The Studio is not answering. Close this window and start it again.'; try { m = (await r.json()).error; } catch { } throw Error(m); } return r; }
const get = async p => (await api(p)).json(), post = async (p, b) => (await api(p, b)).json();
const busy = t => { $('#busy').textContent = t || ''; $('#busy').classList.toggle('on', !!t); }, say = (t, bad) => { $('#msg span').textContent = t; $('#msg').className = t ? 'on' + (bad ? ' bad' : '') : ''; }; $('#msg button').onclick = () => say('');
const watch = () => setInterval(async () => { try { const t = (await get('/now')).text; if (t && $('#busy').classList.contains('on')) $('#busy').textContent = t; } catch { } }, 500);
/** runs f with a "busy" text; errors become a message */
async function work(text, f, live) { busy(text); const w = live && watch(); try { return await f(); } catch (e) { say(e.message, 1); if (/in Settings/.test(e.message)) settings(true); console.error(e); } finally { if (w) clearInterval(w); busy(); } }
/** heavy sums in the window: lets the text appear first */
const soon = () => new Promise(r => { requestAnimationFrame(() => setTimeout(r, 0)); setTimeout(r, 80); });   // the second one counts when the window is minimized

let PID = 0; get('/start').then(s => PID = s.pid);
let L, seq = 0, wearer = '', presets = {};
const COL = [[.36, .57, .86], [.50, .56, .64], [.24, .30, .38], [.30, .66, .76], [.72, .76, .82], [.20, .40, .66]], SKIN = [.80, .74, .71], HAIR = [.46, .35, .28];
const app = { M: null, view: new View($('#c')), H: new History, sel: new Set, hide: new Set, col: {}, tool: 'select', opt: structuredClone(START), before: null, begin() { this.before = this.M.st; }, show(B) { this.M.set({ ...this.M.st, B }); this.view.sync(this.M, 'pos'); }, end(name) { const b = this.before; this.before = null; commit(name, this.M.st, b); if (handles.on) handles.reset(); }, cancel() { const b = this.before; this.before = null; this.M.set(b); view.sync(this.M, 'pos'); if (handles.on) handles.reset(); } };
const mineOf = a => /_M\d{3}$/.test(a), item = a => chr(a.slice(0, 6)).outfits.find(o => o.id === a);
const { view, opt } = app, chr = id => L.chars.find(c => c.id === id), num = id => id.slice(9), label = a => a.replace(/^PC_\d+_A_/, '').replace(/^F_(BODY|HEAD)_/, '').replace(/_(BODY|HEAD)_/, ' '), isHead = a => /_HEAD_/.test(a); let kind = 'body';
const pieces = () => app.M ? app.M.st.pieces : [], chosen = () => pieces().filter(p => app.sel.has(p.id)), clothes = () => chosen().filter(p => !p.skin);
view.style = p => { const c = app.col[p.name]; return { hide: app.hide.has(p.id), sel: app.sel.has(p.id), skin: p.skin, col: c || (p.skin ? SKIN : /hair/i.test(p.name) && isHead(app.M.base.asset) ? HAIR : COL[(p.id + 5) % COL.length]) }; };

// ---- every edit goes through here: undo, saving, drawing
function commit(name, st, before = app.M.st, what = 'all') {
  const M = app.M; if (st === before) return; if (app.motion) app.stopMotion(); say(''); app.H.push(name, before, st); if (M.st !== st) { M.set(st); view.sync(M, what); }
  const ids = new Set(st.pieces.map(p => p.id)); for (const s of [app.sel, app.hide]) for (const i of s) if (!ids.has(i)) s.delete(i); cover.later(); changed(); refresh();
}
function jump(r) { if (!r) return; const M = app.M; if (app.motion) app.stopMotion(); M.set(r.st); view.sync(M); const ids = new Set(r.st.pieces.map(p => p.id)); for (const s of [app.sel, app.hide]) for (const i of s) if (!ids.has(i)) s.delete(i); if (!app.sel.size) choose(); cover.later(); changed(); refresh(); }
const undo = () => { if (!stroke && !app.before) jump(app.H.undo()); }, redo = () => { if (!stroke && !app.before) jump(app.H.redo()); };
let timer = 0, unsaved = false, saving = null; const note = t => $('#saved').textContent = t;
function changed() { unsaved = true; note('Saving…'); clearTimeout(timer); timer = setTimeout(() => flush().catch(e => say('Not saved: ' + e.message, 1)), 700); }
async function flush() { finish(); clearTimeout(timer); if (saving) await saving.catch(() => { }); if (!unsaved || !app.M) return; unsaved = false; const M = app.M; const cut = cover.game(); cover.game0 = cut; saving = api('/edit?stamp=' + M.base.stamp, pack(M.st, cut)); try { await saving; note('Saved'); } catch (e) { unsaved = true; note('Not saved'); throw e; } finally { saving = null; } }
addEventListener('beforeunload', e => { if (unsaved || saving) { flush().catch(() => { }); e.preventDefault(); } });
$('#undo').onclick = undo; $('#redo').onclick = redo;

// ---- pieces
let naming = null;
function choose() { app.sel.clear(); const p = pieces().find(p => !p.skin) || pieces()[0]; if (p) app.sel.add(p.id); }
function pick(id, more) { if (stroke) return; if (app.motion && more === undefined) more = false; if (more) { if (!app.sel.has(id)) app.sel.add(id); else if (app.sel.size > 1) app.sel.delete(id); } else { app.sel.clear(); app.sel.add(id); } if (app.sel.has(id) && app.hide.delete(id)) shown(); handles.reset(false); refresh(); if (view.heat) view.sync(app.M, 'mask'); view.draw(); }
function refresh() {
  const M = app.M; if (!M) return; const count = new Map; for (const v of M.st.tp) count.set(v, (count.get(v) || 0) + 1);
  $('#pieces').replaceChildren(...M.st.pieces.map(p => {
    const s = view.style(p), i = el('input', { type: 'checkbox', checked: !s.hide }), c = el('input', { type: 'color', value: '#' + s.col.map(v => Math.round(v * 255).toString(16).padStart(2, '0')).join(''), title: 'Color' }), row = el('div', { className: 'row' + (s.sel ? ' on' : '') }); i.setAttribute('aria-label', 'Show ' + p.name); c.setAttribute('aria-label', 'Color of ' + p.name);
    i.onchange = () => { i.checked ? app.hide.delete(p.id) : app.hide.add(p.id); shown(); }; c.oninput = () => { app.col[p.name] = [1, 3, 5].map(k => parseInt(c.value.slice(k, k + 2), 16) / 255); view.draw(); colors(); };
    if (naming === p.id) { const n = el('input', { type: 'text', value: p.name, maxLength: 60 }), done = ok => { if (naming !== p.id) return; naming = null; const v = n.value.trim(); if (ok && v && v !== p.name) { if (app.col[p.name]) { app.col[v] = app.col[p.name]; colors(); } commit('Rename', { ...M.st, pieces: M.st.pieces.map(q => q.id === p.id ? { ...q, name: v } : q) }); } else refresh(); }; n.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') done(true); if (e.key === 'Escape') done(false); }; n.onblur = () => done(true); row.append(i, c, n); setTimeout(() => { n.focus(); n.select(); }); return row; }
    const b = el('button', { title: p.name }, el('span', { textContent: p.name }), el('small', { textContent: p.cloth ? 'physics' : (count.get(p.id) || 0).toLocaleString() })); b.setAttribute('aria-pressed', s.sel); b.onclick = e => pick(p.id, e.ctrlKey || e.shiftKey); b.ondblclick = () => { naming = p.id; refresh(); }; row.append(i, c, b); return row;
  }));
  $('#solo').textContent = pieces().some(p => app.hide.has(p.id)) && pieces().every(p => app.hide.has(p.id) === !app.sel.has(p.id)) ? 'Show all' : 'Only selected';
  const n = app.sel.size, H = app.H; $('#undo').disabled = !H.past.length; $('#redo').disabled = !H.future.length; $('#undo').title = H.past.length ? 'Undo: ' + H.past.at(-1).name + ' (Ctrl+Z)' : 'Ctrl+Z'; $('#redo').title = H.future.length ? 'Redo: ' + H.future.at(-1).name + ' (Ctrl+Y)' : 'Ctrl+Y';
  $('#p_name').disabled = n !== 1; $('#p_merge').disabled = n < 2; for (const i of ['copy', 'mcopy', 'flip', 'parts', 'del']) $('#p_' + i).disabled = !n; $('#p_skin').hidden = !hiddenSkin().length; $('#p_del').textContent = 'Delete'; { const l = lowest(), s = M.st.stand; view.ground = s === 'bare' || s === 'auto' && l > 3 && l < 8 ? 4.2 : 0; $('#stand').value = s; $('#standbox').hidden = isHead(M.base.asset); } bodies(); $('#sub').textContent = (mineOf(M.base.asset) ? 'mod · ' : (item(M.base.asset) || {}).title ? label(M.base.asset) + ' · ' : '') + Math.round(M.nt / 1000) + 'k triangles' + ({ blender: ' · Blender', import: ' · import' }[M.base.source] || '');
  $('#f_inf').disabled = $('#f_fix').disabled = !clothes().length; sync(); if (app.tool === 'handles') handles.paint(); if (app.paintRig) { rig.panel(); app.paintRig(); }
}
let ctimer = 0; function colors() { clearTimeout(ctimer); const b = app.M.base, c = { ...app.col }; ctimer = setTimeout(() => api('/colors', { asset: b.asset, source: b.source, colors: c }).catch(e => say(e.message, 1)), 250); }
$('#nocol').onclick = () => { if (!app.M) return; app.col = {}; colors(); refresh(); view.draw(); };
$('#solo').onclick = () => { const all = $('#solo').textContent === 'Show all'; app.hide = new Set(all ? [] : pieces().filter(p => !app.sel.has(p.id)).map(p => p.id)); shown(); };
const select = ids => { app.sel = new Set(ids); handles.reset(false); };
$('#p_name').onclick = () => { if (app.sel.size === 1) { naming = [...app.sel][0]; refresh(); } };
const duplicate = m => { if (!app.sel.size) return; const r = copy(app.M.st, app.sel, m, app.M.flip); commit(m ? 'Mirror copy' : 'Duplicate', r.st); select(r.fresh); refresh(); };
$('#p_copy').onclick = () => { duplicate(false); tool('handles'); }; $('#p_mcopy').onclick = () => duplicate(true); $('#p_flip').onclick = () => { if (app.sel.size) commit('Flip side', mirror(app.M.st, app.sel, app.M.flip)); handles.reset(false); };
$('#p_merge').onclick = () => { if (app.sel.size < 2) return; if (chosen().some(p => p.skin) && !chosen().every(p => p.skin)) return say('Skin and clothes cannot be merged.', 1); const r = merge(app.M.st, app.sel); commit('Merge', r.st); select([r.id]); refresh(); };
$('#p_parts').onclick = () => {
  const M = app.M, T = M.topo(app.sel), [part, m] = T.parts(), size = new Int32Array(m), { tri, tp } = M.st, own = new Map; for (const i of T.T) { const k = part[T.w[tri[i * 3]]]; size[k]++; own.set(k, tp[i]); }
  const order = [...size.keys()].sort((a, b) => size[b] - size[a]), rank = new Int32Array(m), biggest = new Map; order.forEach(k => { if (!biggest.has(own.get(k))) biggest.set(own.get(k), k); }); order.forEach((k, i) => rank[k] = biggest.get(own.get(k)) === k ? -1 : Math.min(i, 30));   // the biggest part keeps the name, tiny ones stay together
  const g = new Int32Array(tp.length).fill(-1); for (const i of T.T) g[i] = rank[part[T.w[tri[i * 3]]]]; const r = split(M.st, g); if (!r.fresh.length) return say('No loose parts.'); commit('Split loose parts', r.st); select([...app.sel, ...r.fresh]); refresh();
};
async function remove(name, st) {
  const M = app.M, b = M.base, left = new Set(st.pieces.map(p => p.label)), lost = M.st.pieces.filter(p => !left.has(p.label) && !p.skin), was = M.st;
  if (!st.tp.length) return say('One piece has to stay, or the game crashes.', 1);
  if (b.source === 'import' && lost.some(p => p.kind === 'tight' || p.kind === 'shoes')) await work('Bringing her skin back…', async () => { const r = await post('/skin', { stamp: b.stamp, keep: b.pieces.filter(p => !p.skin && left.has(p.label)).map(p => p.id) }); st = bringBack(b, st, r.show); if (b.bare && lost.some(p => p.kind === 'shoes') && !st.pieces.some(p => p.kind === 'shoes')) st = { ...st, bare: true }; });
  if (app.M !== M || M.st !== was) return; commit(name, st); if (!app.sel.size) choose(); handles.reset(false); refresh();
  if (b.source !== 'import' && lost.length && !isHead(b.asset)) { if (!st.pieces.some(p => p.label.startsWith('body:'))) say('Hole in the skin? Use "Add full body".'); }
}
$('#p_del').onclick = () => { if (app.sel.size) { const S = new Set(app.sel), t = app.M.st.tp; remove('Delete', keepTriangles(app.M.st, i => !S.has(t[i]))); } };
const lowest = () => { const M = app.M; let z = 1e9; for (let i = 0; i < M.nv; i++) if (M.pv[i] >= 0 && M.now[i * 3 + 2] < z) z = M.now[i * 3 + 2]; return z; };
/** skin of the selected skin pieces that is hidden or was cut away, and can come back */
function hiddenSkin() { const b = app.M.base, L = new Set(chosen().filter(p => p.skin).map(p => p.label)); if (!L.size) return []; const ids = new Set(b.pieces.filter(p => L.has(p.label)).map(p => p.id)), l = []; b.hid.forEach((v, i) => { if (v && ids.has(b.tp[i])) l.push(i); }); return l; }

// ---- a whole body under any outfit
const other = st => { const m = Object.create(Model.prototype); m.base = app.M.base; m.extra = app.M.extra; m.set(st); return m; }, clothOf = st => new Set(st.pieces.filter(p => !p.skin).map(p => p.id));
const partOf = b => { const m = new Map; b.pieces.forEach(p => { if (p.label.startsWith('body:')) m.set(p.id, p.label); }); const l = []; for (let i = 0; i < b.tp.length; i++) if (m.has(b.tp[i])) l.push(i); return [m, l]; };
/** An added body stays whole in the edit. Its skin that clothes cover is only left out of the picture and out of the game, so it cannot poke through.
    now(): for the picture, clothes that are switched off do not cover. all(): for the game */
const cover = { at: null, now: null, key: '', all: null, whole: null, timer: 0,
  body: st => new Set(st.pieces.filter(p => p.label.startsWith('body:')).map(p => p.id)),
  find(off) { const M = app.M, st = M.st, B = this.body(st); return B.size ? under(M, B, new Set(st.pieces.filter(p => !p.skin && !off.has(p.id)).map(p => p.id))) : null; },
  see() { const M = app.M, st = M && M.st; if (!st) return null; const key = [...app.hide].sort().join(); if (this.at !== st.tri || this.pt !== st.tp || this.key !== key) { this.at = st.tri; this.pt = st.tp; this.key = key; this.now = this.find(app.hide); } return this.now; },
  game() { const st = app.M.st, off = pieces().some(p => !p.skin && app.hide.has(p.id)); if (!off) return this.see(); if (this.whole !== st.tri || this.wt !== st.tp) { this.whole = st.tri; this.wt = st.tp; this.all = this.find(new Set); } return this.all; },
  /** clothes or skin were moved: look again as soon as the hand rests */
  later() { this.stale = true; clearTimeout(this.timer); this.timer = setTimeout(() => { if (!app.M) return; if (stroke || app.before || modal.on || app.motion) return this.later(); this.fresh(); }, 1500); },
  fresh() { clearTimeout(this.timer); if (!this.stale || !app.M) return; this.stale = false; const was = this.game0; this.at = this.whole = null; this.see(); const g = this.game(); if (!g) return; view.index(); if (!was || was.length !== g.length || was.some((v, i) => v !== g[i])) changed(); } };
view.covers = () => cover.see();
/** pieces were switched on or off */
const shown = () => { refresh(); if (app.M && cover.body(app.M.st).size) view.index(); else view.draw(); };
/** edits from before bodies stayed whole: their covered skin was deleted. It comes back, what the user cut away stays away */
function heal(M) {
  const old = M.st, [names, all] = partOf(M.base), have = new Set(old.pieces.map(p => p.label)); if (old.whole || !all.length) return; let st = old; for (const [id, l] of names) if (have.has(l)) st = bringBack(M.base, st, all.filter(i => M.base.tp[i] === id)); if (st === old) { M.st.whole = true; return; }
  const m = other(st), h = under(m, cover.body(st), clothOf(st)), n = old.tp.length; M.set({ ...keepTriangles(st, i => i < n || h[i]), whole: true }); changed();
}
/** base triangles of a full skin of this girl, loaded when needed */
async function bodyOf(girl) {
  const M = app.M, b = M.base, want = girl || (chr(b.asset.slice(0, 6)).sliders ? b.asset.slice(0, 6) : 'PC_018'), find = () => { const p = b.pieces.find(p => p.label === 'body:' + want), l = []; if (p) for (let i = 0; i < b.tp.length; i++) if (b.tp[i] === p.id) l.push(i); return l; }; let l = find(); if (l.length) return l;
  if (b.source === 'import' && !girl) { for (let i = 0; i < b.tp.length; i++) if (b.tp[i] === 0) l.push(i); return l; } const d = await (await api('/body', { stamp: b.stamp, girl: want })).arrayBuffer(); l = addBody(b, d); M._flip = null; if (view.pics) { view.pictures(null); texture(); } return l;
}
$('#body_add').onclick = () => work('Getting her body…', async () => {
  const M = app.M, girl = $('#body_of').value, list = await bodyOf(girl); if (M !== app.M) return; await soon(); let st = M.st; const l = 'body:' + girl, had = st.pieces.some(p => p.label === l), old = new Set(st.pieces.filter(p => p.skin).map(p => p.id)); if (!had) { if (st.pieces.some(p => !p.skin)) st = keepTriangles(st, i => !old.has(st.tp[i])); }
  st = bringBack(M.base, st, list); if (st !== M.st) st = { ...st, whole: true }; const fresh = st.pieces.find(p => p.label === 'body:' + girl), l0 = lowest(); if (st === M.st) return say('Her full body is already in.'); commit('Add full body', st); if (fresh) select([fresh.id]); refresh(); const l1 = lowest(); if (l1 < l0 - 5) whole();
});
function bodies() { const M = app.M, me = M.base.asset.slice(0, 6), s = $('#body_of'); $('#bodybox').hidden = isHead(M.base.asset) || !chr(me).sliders && !M.base.pieces.some(p => p.skin); if (s.dataset.of === me) return; s.dataset.of = me; s.replaceChildren(...L.chars.filter(c => c.sliders).sort((a, b) => (b.id === me) - (a.id === me) || a.name.localeCompare(b.name)).map(c => el('option', { value: c.id, textContent: c.name }))); }
$('#stand').onchange = () => commit('Standing height', { ...app.M.st, stand: $('#stand').value });
$('#p_skin').onclick = () => { const b = app.M.base, l = hiddenSkin(); const st = bringBack(b, app.M.st, l); if (st === app.M.st) say('Nothing hidden.'); else commit('Show hidden skin', st); };

// ---- mask
function masking(how) { const M = app.M; if (!M || !app.sel.size) return; commit('Mask: ' + how, { ...M.st, mask: newMask(M, app.sel, how) }, M.st, 'mask'); }
$$('[data-mask]').forEach(b => b.onclick = () => masking(b.dataset.mask)); const nomask = 'Nothing is masked.';
$('#m_split').onclick = () => { const M = app.M, [g, n] = maskedTriangles(M, app.sel); if (!n) return say(nomask, 1); const r = split(M.st, g); if (!r.fresh.length) return say('The whole piece is masked.', 1); const st = r.st, pv = new Set(r.fresh), mask = st.mask.slice(); for (let i = 0; i < st.tp.length; i++) if (pv.has(st.tp[i])) for (let k = 0; k < 3; k++) mask[st.tri[i * 3 + k]] = 0; commit('Split off', { ...st, mask }); select(r.fresh); refresh(); };
$('#m_del').onclick = () => { const M = app.M, [g, n] = maskedTriangles(M, app.sel); if (!n) return say(nomask, 1); remove('Delete masked part', keepTriangles(M.st, i => g[i] < 0)); };

// ---- toolbar and its options
const ICON = { select: '<path d="M5 3l13 8-6 1.5L9 19z"/>', mask: '<circle cx="11" cy="11" r="7.5"/><path d="M11 3.5a7.5 7.5 0 010 15z" fill="currentColor"/>', move: '<path d="M11 2.5v17M2.5 11h17M8.5 5L11 2.5 13.500 5M8.500 17l2.500 2.500 2.500-2.500M5 8.500L2.500 11 5 13.500M17 8.500l2.500 2.500-2.500 2.500"/>', inflate: '<circle cx="11" cy="11" r="4"/><path d="M11 5V1.500M11 20.500V17M5 11H1.500M20.500 11H17M6.700 6.700L4.300 4.300M17.700 17.700l-2.400-2.400M15.300 6.700l2.400-2.400M4.300 17.700l2.400-2.400"/>', deflate: '<circle cx="11" cy="11" r="8.500"/><path d="M11 5v3.500M11 17v-3.500M5 11h3.500M17 11h-3.500"/>', weights: '<circle cx="6" cy="6" r="2.800"/><circle cx="16" cy="16" r="2.800"/><path d="M8 8l6 6"/><path d="M14 3.500c2.500 0 4.500 2 4.500 4.500" opacity=".6"/>', chain: '<circle cx="6" cy="4" r="2.200"/><circle cx="9" cy="11" r="2.200"/><circle cx="14" cy="18" r="2.200"/><path d="M6.800 6l1.400 3M10.300 12.800l2.400 3.500"/>', smooth: '<path d="M2 14c3-9 6-9 9-3s6 6 9-3"/><path d="M2 18.500h18" opacity=".5"/>', handles: '<path d="M7 15V3.500M4.500 6L7 3.500 9.500 6M7 15h11.500M16 12.500l2.500 2.500-2.500 2.500M7 15l-4 4"/>' };
$('#tools').replaceChildren(...TOOLS.map(t => { const b = el('button', { title: t.key, innerHTML: '<svg viewBox="0 0 22 22" aria-hidden="true">' + ICON[t.id] + '</svg>' + t.name + '<i>' + t.key.replace('Shift+', '⇧') + '</i>' }); b.dataset.tool = t.id; b.onclick = () => tool(t.id); return b; }));
const handles = new Handles(app, $('#handles')), modal = new Modal(app, $('#tip')); view.after = () => { if (handles.on) handles.paint(); if (app.paintRig && (app.tool === 'weights' || app.tool === 'chain' || !$('[data-page=bones]').hidden)) app.paintRig(); ring(); };
function tool(id, quiet) { finish(); if (modal.on) modal.stop(false); if (app.motion && !quiet) app.stopMotion(); const was = app.tool; app.tool = id; if (app.M && (was === 'weights' || id === 'weights')) { if (id === 'weights' && app.bone === null) firstBone(); view.sync(app.M, 'mask'); } if (id === 'weights' || id === 'chain') tab('bones'); const t = TOOLS.find(t => t.id === id); $$('[data-tool]').forEach(b => { b.classList.toggle('on', b.dataset.tool === id); b.setAttribute('aria-pressed', b.dataset.tool === id); }); $('main').classList.toggle('brush', !!t.brush); handles.show(id === 'handles'); $('#numbers').hidden = id !== 'handles'; options(); ring(); if (app.paintRig) { rig.panel(); app.paintRig(); } }
function firstBone() { const { b, v } = app.M.weights(), m = new Map; for (let i = 0; i < app.M.nv; i++) if (app.sel.has(app.M.pv[i])) for (let k = i * 4; k < i * 4 + 4; k++) m.set(b[k], (m.get(b[k]) || 0) + v[k]); const t = [...m].sort((x, y) => y[1] - x[1])[0]; if (t) app.bone = t[0]; }
const cm = v => (v / 10).toFixed(1) + ' cm';
function options() {
  const t = TOOLS.find(t => t.id === app.tool), o = opt[app.tool], box = $('#opts'), check = (k, text, f) => { const i = el('input', { type: 'checkbox', checked: !!o[k] }); i.onchange = () => { o[k] = i.checked; f && f(); }; return el('label', {}, i, text); };
  if (t.id === 'select') { box.replaceChildren(); return; }
  const keys = t.keys.length ? [el('small', {}, ...t.keys.map(([k, n]) => el('span', {}, el('kbd', { textContent: k }), n)))] : [];
  if (t.id === 'chain') { box.replaceChildren(check('mirror', 'Both sides'), ...keys); return; }
  if (t.id === 'handles') { const seg = el('div', { className: 'pair' }, ...[['move', 'Move'], ['turn', 'Turn'], ['size', 'Resize']].map(([k, n]) => { const b = el('button', { className: 'b' + (o.mode === k ? ' on' : ''), textContent: n }); b.onclick = () => { o.mode = k; options(); handles.paint(); }; return b; })); box.replaceChildren(seg, check('mirror', 'Both sides'), check('pivot', 'Center only', () => handles.paint()), ...keys); return; }
  const slide = (k, n, a, b, show) => { const i = el('input', { type: 'range', min: a, max: b, value: o[k] }), q = el('output', { textContent: show(o[k]) }); i.dataset.opt = k; i.setAttribute('aria-label', n); i.oninput = () => { o[k] = +i.value; q.textContent = show(o[k]); ring(); }; return el('label', {}, n, i, q); };
  box.replaceChildren(slide('size', 'Size', 5, 300, cm), slide('power', 'Strength', 1, 100, v => v), check('mirror', 'Both sides'), check('joined', 'Connected only'), ...(t.id === 'weights' && app.M ? [el('span', { textContent: rig.boneName(app.bone) })] : []), ...keys);
}
$('#nums').replaceChildren(el('div', { className: 'n head' }, el('span'), el('span', { textContent: 'left/right' }), el('span', { textContent: 'front/back' }), el('span', { textContent: 'up/down' })), ...[['move', 'Move', 0, .1], ['turn', 'Turn °', 0, 1], ['size', 'Size %', 100, 1]].map(([k, n, v, s]) => el('div', { className: 'n' }, el('span', { textContent: n }), ...'xyz'.split('').map(a => { const i = el('input', { type: 'number', value: v, step: s }); i.dataset.num = k + a; i.setAttribute('aria-label', n + ' ' + a); return i; }))));
$('#n_go').onclick = () => { const M = app.M, c = handles.center, v = k => ['x', 'y', 'z'].map(a => +$('[data-num=' + k + a + ']').value || 0), mv = v('move'), r = v('turn'), s = v('size').map(x => Math.max(1, x) / 100); if (!c) return; let B = applyTo(M, app.sel, p => { p = transform(c, { size: s })(p); [[1, 0, 0], [0, 1, 0], [0, 0, 1]].forEach((ax, k) => { if (r[k]) p = transform(c, { turn: [ax, r[k]] })(p); }); return p.map((x, k) => x + mv[k]); }, c, opt.handles.mirror); commit('Exact values', { ...M.st, B }, M.st, 'pos'); $$('[data-num]').forEach(i => i.value = i.dataset.num.startsWith('size') ? 100 : 0); handles.reset(false); };
$('#n_center').onclick = () => handles.reset(false);

// ---- brushes
let stroke = null, mouse = null, drag = null; const isSel = id => app.sel.has(id), brush = () => TOOLS.find(t => t.id === app.tool).brush, radius = () => opt[app.tool].size / 10;
function ring() { const g = $('#ring'), h = mouse && brush() && app.M && !drag && !(stroke && stroke.move) && view.hit(mouse, isSel); if (!h) { if (!(stroke && stroke.move)) g.style.display = 'none'; return; } const b = $('#c').getBoundingClientRect(), d = radius() * 2 * view.scale(h.depth); g.style.cssText = 'display:block;left:' + (mouse.clientX - b.left) + 'px;top:' + (mouse.clientY - b.top) + 'px;width:' + d + 'px;height:' + d + 'px'; }
function spots(T, h, o, all) { const s = nodeAt(T, h); if (s < 0) return []; const r = [reach(T, h.at, s, radius(), { joined: o.joined, all })]; if (o.mirror) { const m = otherSide(T, h.at, s, radius()); if (m) r.push(reach(T, m.c, m.s, radius(), { joined: o.joined, all })); } return r; }
function press(e, h) {
  if (app.motion) app.stopMotion(); const M = app.M, st = M.st, o = opt[app.tool]; stroke = { before: st, e, t: performance.now(), name: { mask: 'Mask', weights: 'Paint weights', move: 'Grab brush', inflate: 'Inflate', deflate: 'Deflate', smooth: 'Smooth' }[app.tool], T: M.topo(app.sel) }; M.st = { ...st, B: app.tool === 'mask' ? st.B : st.B.slice(), mask: app.tool === 'mask' ? st.mask.slice() : st.mask }; if (app.tool === 'weights') { if (app.bone === null) firstBone(); stroke.paint = new Paint(M, stroke.T); M.st = { ...ownWeights(M), B: st.B }; }
  if (app.tool === 'move') { const T = stroke.T, [a, b] = spots(T, h, o, true); stroke.move = { a, b, depth: h.depth, x: e.clientX, y: e.clientY, B: st.B }; return; } touch(.03); requestAnimationFrame(paint);
}
function touch(dt) {   // a fast stroke has no gaps: also works on the places between the last two mouse positions
  const { e, T, last } = stroke, o = opt[app.tool], id = app.tool, kind = id === 'mask' ? (e.shiftKey ? 'soften' : e.ctrlKey ? 'unmask' : 'mask') : e.shiftKey ? 'smooth' : e.ctrlKey && id !== 'smooth' ? (id === 'inflate' ? 'deflate' : 'inflate') : id, from = last || e, dx = e.clientX - from.clientX, dy = e.clientY - from.clientY, h0 = view.hit(e, isSel); stroke.last = { clientX: e.clientX, clientY: e.clientY };
  const step = Math.max(3, radius() * view.scale(h0 ? h0.depth : view.cam.d) * .4), n = Math.min(id === 'mask' ? 14 : 6, Math.max(1, Math.ceil(Math.hypot(dx, dy) / step))); let done = null;
  for (let k = 1; k <= n; k++) { const h = k === n ? h0 : view.hit({ clientX: from.clientX + dx * k / n, clientY: from.clientY + dy * k / n }, isSel); if (h && stroke.paint) { const s = spots(T, h, o), par = app.M.base.par; stroke.paint.touch(s.map((x, i) => [x, i ? app.M.flip(app.bone) : app.bone]), app.bone, e.shiftKey ? 'smooth' : e.ctrlKey ? 'less' : 'add', o.power / 100, dt / n, b => b < par.length && par[b] >= 0 ? par[b] : 1); app.M._w = null; done = 'mask'; } else if (h) done = dab(T, spots(T, h, o), kind, o.power / 100, id === 'mask' ? Math.max(.03, dt / n) : dt / n); } if (done) view.sync(app.M, done);
}
function paint(t) { if (!stroke || stroke.move) return; touch(Math.min(.05, Math.max(.004, (t - stroke.t) / 1000))); stroke.t = t; requestAnimationFrame(paint); }
function pull(e) {
  const { move: m, T } = stroke, [r, u] = view.axes(), k = opt.move.power / 100 / view.scale(m.depth), dx = e.clientX - m.x, dy = e.clientY - m.y, d = r.map((v, j) => (v * dx - u[j] * dy) * k), B = app.M.st.B; B.set(m.B); const D = new Map; for (const [s, f] of [[m.a, 1], [m.b, -1]]) if (s) for (const i of s.L) { const v = D.get(i) || [0, 0, 0, 0]; const w = s.W[i]; if (w >= v[3]) D.set(i, [d[0] * f * w, d[1] * w, d[2] * w, w]); }
  if (m.b) for (const [i, v] of D) { if (m.a.W[i] && m.b.W[i]) { const w = m.a.W[i] + m.b.W[i], p = Math.min(1, w); v[0] = d[0] * (m.a.W[i] - m.b.W[i]) / w * p; v[1] = d[1] * p; v[2] = d[2] * p; } }   // both hands on the middle: no tearing
  const st = app.M.st; for (const [i, v] of D) for (let j = T.first[i]; j < T.first[i + 1]; j++) { const x = T.verts[j], f = 1 - st.mask[x] / 255, a = x * 3; B[a] += v[0] * f; B[a + 1] += v[1] * f; B[a + 2] += v[2] * f; } app.M.moved(); view.sync(app.M, 'pos');
}
function finish() { if (!stroke) return; const s = stroke; stroke = null; app.M.topos = null; const a = s.before, b = app.M.st, k = s.paint ? 'wv' : app.tool === 'mask' ? 'mask' : 'B'; if (!a[k] || a[k].some((v, i) => v !== b[k][i]) || s.paint && a.wb.some((v, i) => v !== b.wb[i])) commit(s.name, b, a); else app.M.st = a; if (handles.on) handles.reset(); ring(); }
const cv = $('#c');
cv.onpointerdown = e => { if (stroke || drag || !app.M) return; if (sizing) { sizing = null; options(); ring(); return; } if (modal.on) { e.preventDefault(); modal.stop(e.button === 0); return; } mouse = e; document.activeElement && document.activeElement.blur && document.activeElement.blur(); cv.setPointerCapture(e.pointerId); if (app.tool === 'chain' && e.button === 0 && !e.altKey) { const q = view.hit(e, isSel); if (q) { app.chainStart(e, q); return; } } const h = brush() && e.button === 0 && !e.altKey && view.hit(e, isSel); if (h) { press(e, h); return; } drag = { x: e.clientX, y: e.clientY, pan: e.button === 2 || e.shiftKey && (e.button === 1 || !brush()), zoom: e.button === 1 && e.ctrlKey, go: 0, b: e.button }; if (e.button === 1) e.preventDefault(); ring(); };
cv.onpointerup = e => { if (app.chainEnd()) return; if (stroke) { finish(); return; } const d = drag; drag = null; if (d && d.b === 0 && d.go < 5 && !brush()) { const h = view.hit(e, () => true); if (h) pick(h.id, e.ctrlKey || e.shiftKey); } ring(); };
cv.onpointercancel = cv.onlostpointercapture = () => { app.chainEnd(); finish(); drag = null; }; cv.onpointerleave = () => { mouse = null; ring(); }; cv.oncontextmenu = e => e.preventDefault();
cv.ondblclick = e => { if (app.tool === 'mask') linked(e, e.ctrlKey); };
function linked(e, less) { const h = app.M && e && view.hit(e, isSel); if (!h) return; const M = app.M, T = M.topo(app.sel), [part] = T.parts(), k = part[nodeAt(T, h)], m = T.read(M.st.mask).map((v, i) => part[i] === k ? (less ? 0 : 255) : v), mask = M.st.mask.slice(); T.write(mask, m); commit('Mask part', { ...M.st, mask }, M.st, 'mask'); }
cv.onpointermove = e => { mouse = e; if (sizing) { const o = opt[app.tool], d = e.clientX - sizing.x; o[sizing.k] = sizing.k === 'size' ? Math.max(5, Math.min(300, Math.round(sizing.v + d * 10 / sizing.scale))) : Math.max(1, Math.min(100, Math.round(sizing.v + d / 3))); options(); mouse = sizing.e; ring(); return; } if (modal.on) { modal.move(e); return; } if (app.chainMove(e)) return; if (stroke) { stroke.e = e; if (stroke.move) pull(e); else ring(); return; } if (!drag) { ring(); return; } const x = e.clientX - drag.x, y = e.clientY - drag.y; drag.go += Math.abs(x) + Math.abs(y); if (drag.go < 5 && drag.b === 0) return; drag.x = e.clientX; drag.y = e.clientY; drag.zoom ? view.zoom(Math.exp(y * .006)) : drag.pan ? view.pan(x, y) : view.turn(x, y); };
let sizing = null; const resize = k => { const o = opt[app.tool]; if (!brush() || !mouse || !o) return; const h = view.hit(mouse, isSel); sizing = { k, x: mouse.clientX, v: o[k], e: mouse, scale: view.scale(h ? h.depth : view.cam.d) }; };
cv.addEventListener('wheel', e => { e.preventDefault(); view.zoom(Math.exp(e.deltaY * .001)); }, { passive: false });

// ---- view buttons and keys
$$('[data-v]').forEach(b => b.onclick = () => view.look(+b.dataset.v)); const whole = () => { const b = app.M && app.M.box(new Set(pieces().map(p => p.id))); if (b && view.showAround && !isHead(app.M.base.asset)) b[1][2] = Math.max(b[1][2], 182); if (b) view.frameBox(b); }; $('#whole').onclick = () => { whole(); view.look(.35, .05); };
const focus = () => { const b = app.M && app.M.box(app.sel); if (b) view.frameBox(b); }; $('#focus').onclick = focus;
$('#around').onclick = () => { view.showAround = !view.showAround; $('#around').classList.toggle('on', view.showAround); view.draw(); };
const flip = (k, b) => { view[k] = !view[k]; $(b).classList.toggle('on', view[k]); view.draw(); }; $('#wire').onclick = () => flip('wire', '#wire'); $('#floor').onclick = () => flip('floor', '#floor');
$$('[data-mode]').forEach(b => b.onclick = () => { view.textured = b.dataset.mode === 'tex'; $$('[data-mode]').forEach(q => q.classList.toggle('on', q === b)); view.draw(); texture(); });
async function texture(always) {
  const M = app.M; if (!always && !view.textured || !M || view.pics) return;
  await work('Loading textures…', async () => { const b = await (await api('/look?stamp=' + M.base.stamp)).arrayBuffer(); if (M !== app.M) return; const n = new DataView(b).getUint32(0, true), h = JSON.parse(new TextDecoder().decode(new Uint8Array(b, 4, n))); let o = 4 + n; h.uv = new Float32Array(b, o, M.base.n * 2); o += M.base.n * 8; h.data = h.tex.map(([w, q]) => { const a = new Uint8Array(b, o, w * q * 4); o += w * q * 4; return a; }); view.pictures(h); });
}
function tab(id) { $$('#tabs button').forEach(q => { q.classList.toggle('on', q.dataset.tab === id); q.setAttribute('aria-selected', q.dataset.tab === id); }); $$('[data-page]').forEach(p => p.hidden = p.dataset.page !== id); if (id === 'bones') { hanging(); rig.panel(); } if (id === 'pics') textures(); if (app.paintRig) app.paintRig(); }
$$('#tabs button').forEach(b => b.onclick = () => tab(b.dataset.tab));
const move = mode => { handles.reset(); modal.start(mode, mouse || { clientX: innerWidth / 2, clientY: innerHeight / 2 }, handles.center); };
const DO = {
  grab: () => move('move'), turn: () => move('turn'), size: () => move('size'), brushSize: () => resize('size'), brushPower: () => resize('power'), brushStep: e => { const o = opt[app.tool], up = e.key === ']'; if (o && o.size) { o.size = Math.max(5, Math.min(300, Math.round(o.size * (up ? 1.15 : .87) + (up ? 1 : -1)))); options(); ring(); } },
  all: e => { app.sel = new Set(e.altKey ? [] : pieces().filter(p => !app.hide.has(p.id)).map(p => p.id)); handles.reset(false); refresh(); view.sync(app.M, 'mask'); }, del: () => $('#p_del').click(), copy: () => { if (app.sel.size) { duplicate(false); move('move'); } }, join: () => $('#p_merge').click(), flip: () => $('#p_flip').click(), separate: () => $('#m_split').click(), rename: () => $('#p_name').click(),
  hide: e => { if (e.altKey) app.hide.clear(); else { for (const i of app.sel) app.hide.add(i); } shown(); }, only: () => $('#solo').click(), linked: e => linked(mouse, e.shiftKey), maskInvert: () => masking('invert'), maskClear: () => masking('clear'), maskGrow: e => masking(/-|subtract/i.test(e.key + e.code) ? 'shrink' : 'grow'),
  view1: e => view.look(e.ctrlKey ? Math.PI : 0), view3: e => view.look(e.ctrlKey ? Math.PI / 2 : -Math.PI / 2), view7: () => view.look(0, 1.45), focus, whole, textured: () => $(view.textured ? '[data-mode=plain]' : '[data-mode=tex]').click(), wire: () => $('#wire').click(), panel: () => document.body.classList.toggle('wide'), play: () => app.toggleMotion(),
  history: e => e.shiftKey || e.key.toLowerCase() === 'y' ? redo() : undo(), save: () => flush().catch(x => say(x.message, 1)), help: () => keylist(true)
};
const keylist = on => $('#keylist').classList.toggle('on', on); $('#keyrows').replaceChildren(...listing(el)); $('#keys').onclick = $('#keys2').onclick = () => keylist(true); $('#keys_x').onclick = () => keylist(false); $('#keylist').onclick = e => { if (e.target === $('#keylist')) keylist(false); };
addEventListener('keydown', e => {
  if (e.key === 'Escape' && $('#picker').classList.contains('on')) return $('#picker').classList.remove('on'); if (e.key === 'Escape' && $('#keylist').classList.contains('on')) return keylist(false); if (e.key === 'Escape' && $('#setup').classList.contains('on')) return settings(false); if (e.target.matches('input:not([type=range]):not([type=checkbox]):not([type=color]),select,textarea') || $('#imp').classList.contains('on') || $('#busy').classList.contains('on') || $('#keylist').classList.contains('on') || $('#setup').classList.contains('on') || $('#picker').classList.contains('on')) return;
  if (modal.on) { if (['Shift', 'Control', 'Alt'].includes(e.key)) return; e.preventDefault(); modal.key(e); return; } if (sizing) { if (e.key === 'Escape') { opt[app.tool][sizing.k] = sizing.v; } sizing = null; options(); ring(); e.preventDefault(); return; } if (e.key === 'Escape') { if (app.motion) app.stopMotion(); else if (app.M && app.tool !== 'select') tool('select'); return; }
  const a = action(e); if (!a || !app.M && a !== 'help' || stroke || e.target.matches('button') && (e.key === ' ' || e.key === 'Enter')) return; e.preventDefault(); if (a.startsWith('tool:')) tool(a.slice(5)); else DO[a](e);
});

// ---- sliders: shape, other girls, presets
let live = null;
function slide(st) { if (!live) live = app.M.st; app.M.set(st); view.sync(app.M, 'pos'); } function settle(name) { if (live) { const b = live; live = null; commit(name, app.M.st, b, 'pos'); if (handles.on) handles.reset(); } }
function slider(k, text, lo) { const i = el('input', { type: 'range', min: lo, max: 100, value: 0 }), o = el('output', { textContent: 0 }); i.dataset.k = k; i.setAttribute('aria-label', text); i.oninput = () => { const V = { ...app.M.st.sliders, [k]: +i.value }; if (k.startsWith('to:') && V[k]) { const rest = 100 - V[k]; let s = 0; for (const q in V) if (q.startsWith('to:') && q !== k) s += V[q]; if (s > rest) for (const q in V) if (q.startsWith('to:') && q !== k) V[q] = Math.round(V[q] * rest / s); } for (const q in V) if (!V[q]) delete V[q]; slide({ ...app.M.st, sliders: V }); sync(); }; i.onchange = () => settle('Slider ' + text); return el('label', { className: 's' }, text, i, o); }
const sync = () => $$('.s input[data-k]').forEach(i => { const v = app.M && app.M.st.sliders[i.dataset.k] || 0; i.value = v; i.nextSibling.textContent = v; });
function sliders() { const c = chr(app.M.base.asset.slice(0, 6)), hd = isHead(app.M.base.asset), on = c.sliders && !hd; $('#noslide p').textContent = hd ? 'No sliders for hair.' : 'No sliders for this descendant.'; for (const i of ['#girlbox', '#shapebox', '#presetbox']) $(i).hidden = !on; $('#noslide').hidden = on; $('#girls').replaceChildren(...(on ? L.chars.filter(x => x.sliders && x !== c).map(x => slider('to:' + x.id, x.name, 0)) : [])); $('#shape').replaceChildren(...(on ? [...L.shape.map(([k, n]) => slider(k, n, -100)), slider('push', 'Off skin', 0)] : [])); sync(); }
$$('[data-reset]').forEach(b => b.onclick = () => { const st = app.M.st, to = b.dataset.reset === 'to', V = Object.fromEntries(Object.entries(st.sliders).filter(([k]) => k.startsWith('to:') !== to)); if (Object.keys(V).length !== Object.keys(st.sliders).length) commit('Reset sliders', { ...st, sliders: V }, st, 'pos'); });
function showPresets(d) { presets = d; const s = $('#preset'), n = Object.keys(d).sort((a, b) => a.localeCompare(b)); s.replaceChildren(el('option', { value: '', textContent: n.length ? 'Presets' : 'None' }), ...n.map(k => el('option', { value: k, textContent: k }))); s.disabled = !n.length; $('#pre_del').disabled = true; }
$('#preset').onchange = () => { const k = $('#preset').value; $('#pre_del').disabled = !k; if (k && app.M) { const st = app.M.st, own = 'to:' + app.M.base.asset.slice(0, 6); commit('Preset ' + k, { ...st, sliders: Object.fromEntries(Object.entries(presets[k]).filter(([q]) => q !== own)) }, st, 'pos'); } };
$('#pre_save').onclick = async () => { const n = $('#pre_name').value.trim(), V = app.M.st.sliders; if (!n) { $('#pre_name').focus(); return; } if (!Object.keys(V).length) return say('All sliders are at 0.', 1); try { showPresets(await post('/presets', { save: { name: n, sliders: V } })); $('#preset').value = n; $('#pre_del').disabled = false; $('#pre_name').value = ''; } catch (e) { say(e.message, 1); } };
$('#pre_name').onkeydown = e => { if (e.key === 'Enter') $('#pre_save').click(); }; $('#pre_del').onclick = async () => { const k = $('#preset').value; if (k) try { showPresets(await post('/presets', { delete: k })); } catch (e) { say(e.message, 1); } };

// ---- fit to the body
const free = T => { const m = T.read(app.M.st.mask); return m.map(v => 1 - v / 255); }, skins = () => new Set(pieces().filter(p => p.skin).map(p => p.id)); let puff = null;
function puffing() { const M = app.M, ids = new Set(clothes().map(p => p.id)), k = skins(); return { ids, before: M.st, T: M.topo(ids), D: null, skin: k.size ? surfaceOf(M, k) : null }; }
$('#f_inf').oninput = () => { const v = +$('#f_inf').value / 10; $('#f_inf').nextSibling.textContent = v ? (v > 0 ? '+' : '') + v.toFixed(1) : '0'; if (!puff) { const p = puffing(); p.T = app.M.topo(p.ids); p.D = outward(p.T, p.skin); p.free = free(p.T); puff = p; } const { T, D, before, free: f } = puff, B = before.B.slice(); for (let i = 0; i < T.n; i++) for (let k = T.first[i]; k < T.first[i + 1]; k++) for (let j = 0; j < 3; j++) B[T.verts[k] * 3 + j] += D[i * 3 + j] * v * f[i]; app.show(B); };
$('#f_inf').onchange = () => { if (puff) { const p = puff; puff = null; commit('Inflate piece', app.M.st, p.before, 'pos'); } $('#f_inf').value = 0; $('#f_inf').nextSibling.textContent = '0'; };
const gap = () => +$('#f_gap').value / 100; $('#f_gap').oninput = () => $('#f_gap').nextSibling.textContent = gap().toFixed(2) + ' cm'; $('#f_gap').oninput();
$('#f_fix').onclick = () => work('Fixing clipping…', async () => { await soon(); const M = app.M, ids = new Set(clothes().map(p => p.id)), k = skins(); if (!k.size) throw Error('This outfit has no skin piece.'); const T0 = M.topo(ids), r = unclip(M, ids, k, gap(), free(T0), isHead(M.base.asset) ? undefined : 14), T = r.T, B = M.st.B.slice(); let far = 0; for (let i = 0; i < T.n; i++) { far = Math.max(far, Math.hypot(r.move[i * 3], r.move[i * 3 + 1], r.move[i * 3 + 2])); for (let q = T.first[i]; q < T.first[i + 1]; q++) for (let j = 0; j < 3; j++) B[T.verts[q] * 3 + j] += r.move[i * 3 + j]; } if (far < .01) return say(r.after ? r.after + ' spots could not be fixed. Use the Inflate brush.' : 'No clipping.'); commit('Fix clipping', { ...M.st, B }, M.st, 'pos'); say(r.after ? r.after + ' of ' + r.before + ' spots still clip. Try a bigger gap.' : 'Fixed.'); });

// ---- dress physics of an import
async function hanging() {
  const M = app.M; $('#swbox').hidden = true; if (!M || M.base.source !== 'import') return; try { await flush(); const { can } = await get('/hanging?stamp=' + M.base.stamp); if (M !== app.M || !can.length) return; $('#swbox').hidden = false;
    $('#swlist').replaceChildren(...can.map(id => { const p = M.piece(id); if (!p) return ''; const i = el('input', { type: 'checkbox', checked: p.swing !== false }); i.onchange = () => { commit('Dress physics', { ...M.st, pieces: M.st.pieces.map(q => q.id === id ? { ...q, swing: i.checked } : q) }); }; return el('label', { className: 'p' }, i, el('span', { textContent: p.name })); })); $('#swfeel').value = M.st.feel; $('#swfeel').onchange = () => commit('Dress physics', { ...M.st, feel: $('#swfeel').value }); } catch (e) { say(e.message, 1); }
}

// ---- another girl wears it
function wears() { const cur = app.M.base.asset, own = mineOf(cur); for (const i of ['#how', '#srcbox', '#blend']) $(i).hidden = own; $('#srcname').textContent = own ? 'Edits' : 'Source'; if (own) { wearer = ''; $('#wearbox').hidden = $('#newbox').hidden = true; $('#put').textContent = 'Update'; return; } $('#newbox').hidden = !fresh; $('#put').textContent = fresh ? 'Add' : 'Install'; if (isHead(cur)) return headWears(); $('#wgirl').onchange = bodyWear; $('#wslot').onchange = null; const me = chr(cur.slice(0, 6)), o = me.outfits.find(o => o.id === cur), ok = o && o.wear; $('#wearbox').hidden = !ok || fresh; if (!ok || wearer === me.id) wearer = ''; const G = L.chars.filter(c => c.sliders && c !== me); $('#wgirl').replaceChildren(el('option', { value: '', textContent: me.name }), el('option', { value: 'all', textContent: 'All other girls' }), ...G.map(c => el('option', { value: c.id, textContent: c.name }))); $('#wgirl').value = wearer; wslots(); }
let homes = null;
async function headWears() {   // hair and hats can go in the place of any other one of the same kind
  const cur = app.M.base.asset, g = $('#wgirl'), s = $('#wslot'); wearer = ''; $('#wearbox').hidden = fresh; g.replaceChildren(el('option', { value: cur.slice(0, 6), textContent: chr(cur.slice(0, 6)).name })); s.replaceChildren(el('option', { value: cur, textContent: label(cur) }));
  try { if (!homes || homes.of !== cur) homes = { of: cur, list: (await get('/places?asset=' + cur)).places }; } catch (e) { return console.error(e); } if (app.M.base.asset !== cur) return;
  const have = new Set(homes.list.map(x => x.slice(0, 6))); g.replaceChildren(...L.chars.filter(c => have.has(c.id)).sort((a, b) => b.sliders - a.sliders || a.name.localeCompare(b.name)).map(c => el('option', { value: c.id, textContent: c.name }))); g.value = cur.slice(0, 6);
  const fill = () => { const l = homes.list.filter(x => x.slice(0, 6) === g.value); s.replaceChildren(...l.map(x => el('option', { value: x, textContent: label(x) }))); s.value = l.includes(cur) ? cur : l.find(x => num(x) === num(cur)) || l[0]; };
  g.onchange = fill; s.onchange = null; fill();
}
function wslots() {
  const cur = app.M.base.asset, me = chr(cur.slice(0, 6)), G = wearer === 'all' ? L.chars.filter(c => c.sliders && c !== me) : wearer ? [chr(wearer)] : [], s = $('#wslot'), old = s.value, N = G.length ? G[0].outfits.filter(o => o.wear).map(o => num(o.id)).filter(n => G.every(c => c.outfits.some(o => num(o.id) === n))) : []; s.disabled = !G.length; s.replaceChildren(...(G.length ? N : [num(cur)]).map(n => el('option', { value: n, textContent: label('PC_000_A_' + n) }))); s.value = !G.length ? num(cur) : N.includes(old) ? old : N.includes(num(cur)) ? num(cur) : N.includes('F_BODY_067') ? 'F_BODY_067' : N[0] || '';
}
const bodyWear = () => { wearer = $('#wgirl').value; wslots(); app.M.set(app.M.st, wearing()); view.sync(app.M, 'pos'); }; const wearing = () => { if (!wearer || wearer === 'all') return {}; const r = { ['to:' + wearer]: 100 }; for (const c of L.chars) if (c.id !== wearer) r['to:' + c.id] = 0; return r; };

// ---- outfits, opening, making the mod
function grid() { const c = chr($('#char').value), q = $('#find').value.trim().toLowerCase(), cur = app.M && app.M.base.asset; $$('[data-kind]').forEach(b => b.classList.toggle('on', b.dataset.kind === kind)); $('#grid').replaceChildren(...c.outfits.filter(o => o.head === (kind === 'head') && (!q || (o.id + ' ' + (o.title || '')).toLowerCase().includes(q))).sort((a, b) => !!b.mark - !!a.mark || b.icon - a.icon).map(o => { const b = el('button', { className: 'card' + (o.id === cur ? ' on' : ''), title: label(o.id) }); if (o.icon) b.append(el('img', { loading: 'lazy', alt: '', src: '/icon?asset=' + o.id + '&t=' + encodeURIComponent(TOKEN) })); const s = el('span', { textContent: o.title || label(o.id) }); if (o.title && !o.mark) s.append(' ', el('small', { textContent: label(o.id) })); if (o.mark) { b.classList.add('mine'); s.append(el('i', { textContent: o.edit ? 'mod · edited' : 'mod' })); } else if (o.imp) s.append(el('i', { textContent: 'import' })); else if (o.edit || o.blend) s.append(el('i', { textContent: 'edited' })); b.append(s); b.onclick = () => { if (o.id !== (app.M && app.M.base.asset)) open(o.id, o.imp ? 'import' : 'game'); }; return b; })); }
/** only what is there can be picked */
function sources(src) { const o = app.M && item(app.M.base.asset) || {}; $$('[data-src]').forEach(b => { b.classList.toggle('on', b.dataset.src === src); b.disabled = b.dataset.src !== src && (b.dataset.src === 'blender' && !o.blend || b.dataset.src === 'import' && !o.imp); }); }
async function open(a, src) {
  try { await flush(); } catch (e) { say(e.message, 1); return; } const me = ++seq; busy(src === 'blender' ? 'Reading your Blender file…' : 'Loading outfit…'); const live = watch(); say(''); if (app.motion) app.stopMotion(); if (modal.on) modal.stop(false);
  try {
    const b = await (await api('/model?asset=' + a + '&source=' + src)).arrayBuffer(); if (me !== seq) return; await soon(); const M = new Model(b), same = app.M && app.M.base.asset === a; app.M = M; app.hide.clear(); cover.at = cover.whole = null; cover.game0 = null; cover.stale = false; heal(M); document.body.classList.remove('empty'); rig.opened(); api('/last', { asset: a }).catch(() => { }); app.H = new History; app.hide.clear(); app.col = { ...M.base.colors }; choose(); view.pictures(null); view.sync(M); if (!same) whole(); $('#name').textContent = full(a); $('#around').textContent = isHead(a) ? 'Body' : 'Head'; if (!same) { view.around(null); api('/around?asset=' + a).then(r => r.arrayBuffer()).then(d => { if (me === seq) view.around(d); }).catch(e => console.error(e)); } note(''); sources(src);
    sliders(); wears(); newOutfit(); texAt = ''; if (!$('[data-page=pics]').hidden) textures(); if (wearer) { M.set(M.st, wearing()); view.sync(M, 'pos'); } grid(); refresh(); handles.reset(false); hanging(); const N = M.base.notes.map(n => n.replace(/^NOTE: /, '')).filter(n => !/triangles, detail levels|moved \d+ points/.test(n)); if (N.length) say(N.join('\n')); await texture();
  } catch (e) { if (me === seq) say(e.message, 1); console.error(e); } finally { clearInterval(live); if (me === seq) busy(); }
}
$$('[data-src]').forEach(b => b.onclick = () => app.M && open(app.M.base.asset, b.dataset.src)); $('#char').onchange = $('#find').oninput = grid; $$('[data-kind]').forEach(b => b.onclick = () => { kind = b.dataset.kind; $('#find').value = ''; grid(); });
$('#fresh').onclick = () => { if (!app.M) return; commit('Start over', start(app.M.base)); choose(); handles.reset(false); refresh(); };
$('#blend').onclick = () => work('Opening Blender…', async () => { say((await post('/blender', { asset: app.M.base.asset })).text); L = await get('/list'); grid(); sources(app.M.base.source); });
const plainNotes = l => l.filter(n => n.startsWith('NOTE: ')).map(n => n[6].toUpperCase() + n.slice(7)), done = (notes, more = []) => say(['Done. Restart the game to see it.', ...plainNotes(notes), ...more].join('\n'));
const relist = async () => { L = await get('/list'); grid(); };
const update = () => work('Building the mod…', async () => { cover.fresh(); await flush(); const { asset } = app.M.base, r = await post('/update', { asset, sliders: app.M.st.sliders }); done(r.notes); await relist(); }, true);
$('#put').onclick = () => app.M && mineOf(app.M.base.asset) ? update() : fresh ? addNew() : work('Building the mod…', async () => { cover.fresh(); await flush(); const { asset, source } = app.M.base, S = app.M.st.sliders, moved = isHead(asset) && $('#wslot').value !== asset, r = moved ? await post('/wear', { asset, source, slot: $('#wslot').value }) : await post(wearer ? '/wear' : '/put', wearer ? { asset, source, sliders: S, girl: wearer, number: $('#wslot').value } : { asset, source, sliders: S }); done(r.notes, r.off.map(n => 'Switched off: ' + nice(n))); mods(); }, true);
let S = null;
$('#bring').onclick = async () => { if (!app.M) return say('Pick an outfit first.'); if (!chr(app.M.base.asset.slice(0, 6)).outfits.find(o => o.id === app.M.base.asset).wear) return say('Pick a numbered outfit of one of the girls first.', 1); const f = await work('Waiting for a file…', async () => (await post('/pick', {})).file); if (f) await scanFile(f); };
const scanFile = f => work('Opening the model…', async () => {
  S = await post('/scan', { file: f }); const n = f.split(/[\\/]/).pop(); $('#ifile').textContent = n + ' → ' + $('#name').textContent; const b = el('select', { id: 'ibody' }, el('option', { value: '', textContent: 'None' }), ...S.meshes.map(m => el('option', { value: m.key, textContent: m.name }))); b.value = S.body || '';
  $('#ilist').replaceChildren(...S.meshes.map(m => { const i = el('input', { type: 'checkbox', checked: m.use }), s = el('select', {}, ...Object.entries(S.kinds).map(([k, t]) => el('option', { value: k, textContent: t }))); s.value = m.kind; i.onchange = () => m.use = i.checked; s.onchange = () => m.kind = s.value; s.setAttribute('aria-label', 'How ' + m.name + ' fits'); return el('label', { className: 'i', title: m.name }, i, el('span', { textContent: m.name }), el('small', { textContent: m.tris.toLocaleString() }), s); }), el('label', { className: 'f body' }, 'Made for', b)); $('#imp').classList.add('on');
}, true);
$('#icancel').onclick = () => $('#imp').classList.remove('on'); $('#igo').onclick = () => { const kinds = {}; S.meshes.forEach(m => { if (m.use) kinds[m.key] = m.kind; }); $('#imp').classList.remove('on'); const a = app.M.base.asset; work('Fitting…', async () => { await flush(); await post('/import', { asset: a, file: S.file, body: $('#ibody').value || null, kinds }); L = await get('/list'); await open(a, 'import');  }, true); };
const full = a => { const c = chr(a.slice(0, 6)), o = item(a); return (c ? c.name : a.slice(0, 6)) + (isHead(a) ? ' hair' : '') + ' · ' + (o && o.title || label(a)); }, nice = n => { const R = '(PC_\\d+_[A-Z]_[A-Z]+_(?:BODY|HEAD)_\\d+)'; let m; if (m = n.match(RegExp('^wear_' + R + '_from_' + R + '(.*)$'))) return full(m[1]) + ' shows ' + full(m[2]) + (m[3] === '_import' ? ' (imported)' : m[3] === '_edit' ? ' (Blender edit)' : ''); if (m = n.match(RegExp('^swap_' + R + '_shows_' + R + '$'))) return full(m[1]) + ' shows ' + full(m[2]); if (m = n.match(RegExp('^(import|outfit|shape)_' + R + '$'))) return full(m[2]) + ({ import: ' (imported)', outfit: ' (Blender edit)', shape: ' (edited)' })[m[1]]; return n; };
/** × that asks once more */
function sure(f) { const d = el('button', { className: 'x', textContent: '×', title: 'Delete' }); d.onclick = e => { e.preventDefault(); if (d.classList.contains('sure')) return f(); d.classList.add('sure'); d.textContent = 'Delete'; setTimeout(() => { d.classList.remove('sure'); d.textContent = '×'; }, 3000); }; return d; }
function showMods(m) { $('#mods').replaceChildren(...(m.length ? m.map(x => { const i = el('input', { type: 'checkbox', checked: x.on }); i.onchange = async () => { try { showMods(await post('/switch', { name: x.name, on: i.checked })); } catch (e) { i.checked = !i.checked; say(e.message, 1); } }; const d = sure(async () => { try { showMods(await post('/drop', { name: x.name })); } catch (e) { say(e.message, 1); } }); return el('label', { className: 'p', title: x.name }, i, el('span', { textContent: nice(x.name) }), d); }) : [el('p', { className: 'hint', textContent: 'None' })])); }
// ---- textures: save one as a picture, put another one in its place
let texAt = '', texFor = null;
const thisOne = () => ({ asset: app.M.base.asset, source: app.M.base.source });
async function textures(list) {
  const M = app.M; if (!M) { $('#texs').replaceChildren(); return; } const b = M.base, at = b.asset + b.source; if (!list && texAt === at) return; texAt = at;
  try { list = list || await get('/textures?asset=' + b.asset + '&source=' + b.source); } catch (e) { texAt = ''; return say(e.message, 1); } if (M !== app.M) return;
  const G = new Map; for (const t of list) G.set(t.group, [...(G.get(t.group) || []), t]);
  $('#texs').replaceChildren(...(list.length ? [...G].map(([g, L]) => el('section', {}, el('h2', { textContent: g }), ...L.map(t => {
    const save = el('button', { className: 'b', textContent: 'Save' }), put = el('button', { className: 'b', textContent: 'Replace' }), row = el('div', { className: 'tex' + (t.changed ? ' mine' : '') }, el('img', { alt: '', loading: 'lazy', src: '/texture?asset=' + b.asset + '&source=' + b.source + '&id=' + encodeURIComponent(t.id) + '&s=' + t.stamp + '&t=' + encodeURIComponent(TOKEN) }), el('div', {}, el('span', { textContent: t.name, title: t.file }), el('small', { textContent: t.changed ? 'replaced' : t.size })), save, put);
    save.onclick = () => work('Saving…', async () => { say('Saved as ' + (await post('/texture_out', { ...thisOne(), id: t.id })).file); }); put.onclick = () => { texFor = t; $('#t_file').value = ''; $('#t_file').click(); };
    if (t.changed) { const x = el('button', { className: 'x', textContent: '×', title: 'Original' }); x.onclick = () => work('Changing back…', async () => swapped(await post('/texture_back', { ...thisOne(), id: t.id }))); row.append(x); }
    row.ondragover = e => { e.preventDefault(); row.classList.add('over'); }; row.ondragleave = () => row.classList.remove('over'); row.ondrop = e => { e.preventDefault(); row.classList.remove('over'); const f = e.dataTransfer.files[0]; if (f) replace(t, f); }; return row;
  }))) : [el('section', {}, el('p', { className: 'hint', textContent: 'None' }))]));
}
async function swapped(list) { await textures(list); await relist(); view.pictures(null); await texture(); if (fresh) newOutfit(); }
/** the picture's own numbers, colors under see-through spots included (a 2D canvas would lose them) */
async function pixels(f) {
  let p; try { p = await createImageBitmap(f, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }); } catch { throw Error('Only PNG, JPG and WebP pictures work here.'); } if (Math.max(p.width, p.height) > 8192) throw Error('This picture is too big. 8192 is the limit.');
  const g = document.createElement('canvas').getContext('webgl2'), w = p.width, h = p.height, out = new Uint8Array(w * h * 4); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false); g.pixelStorei(g.UNPACK_COLORSPACE_CONVERSION_WEBGL, g.NONE); g.bindTexture(g.TEXTURE_2D, g.createTexture()); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA8, g.RGBA, g.UNSIGNED_BYTE, p); g.bindFramebuffer(g.FRAMEBUFFER, g.createFramebuffer()); g.framebufferTexture2D(g.FRAMEBUFFER, g.COLOR_ATTACHMENT0, g.TEXTURE_2D, g.getParameter(g.TEXTURE_BINDING_2D), 0); g.readPixels(0, 0, w, h, g.RGBA, g.UNSIGNED_BYTE, out); g.getExtension('WEBGL_lose_context').loseContext(); p.close(); return [w, h, out];
}
const replace = (t, f) => work('Making the texture…', async () => { const [w, h, d] = await pixels(f), o = thisOne(); swapped(await (await api('/texture?asset=' + o.asset + '&source=' + o.source + '&id=' + encodeURIComponent(t.id) + '&w=' + w + '&h=' + h, d)).json()); });
$('#t_file').onchange = () => { const f = $('#t_file').files[0]; if (f && texFor) replace(texFor, f); };
for (const k of ['dragover', 'drop']) addEventListener(k, e => e.preventDefault());
// ---- settings
const settings = async on => { if (!on) return $('#setup').classList.remove('on'); const bad = t => $('#set_bad').textContent = t || ''; bad(); try { const s = await get('/settings'); $('#ver').textContent = 'Version ' + s.version; rows($('#set'), s, { post, say: bad, changed: n => { if (n.restart) reopen(); } }); $('#setup').classList.add('on'); } catch (e) { say(e.message, 1); } };
async function reopen() { try { await flush(); } catch { } unsaved = false; settings(false); busy('Starting again…'); await post('/restart', {}); for (let i = 0; i < 240; i++) { await new Promise(r => setTimeout(r, 500)); try { if ((await get('/start')).pid !== PID) break; } catch { } } location.reload(); }
$('#settings').onclick = () => settings(true); $('#set_x').onclick = () => settings(false); $('#setup').onclick = e => { if (e.target === $('#setup')) settings(false); };
// ---- choosing an outfit by its picture. The <select> behind it keeps the value
const thumb = a => { const o = a && item(a); return o && o.icon ? el('img', { alt: '', loading: 'lazy', src: '/icon?asset=' + a + '&t=' + encodeURIComponent(TOKEN) }) : el('b'); };
function picker(id, asset) {
  const s = $(id), b = $(id + '_b'), name = v => { const a = asset(v), o = a && item(a); return a ? o && o.title || label(a) : 'None'; }, show = () => { b.replaceChildren(thumb(asset(s.value)), el('span', { textContent: name(s.value) })); b.disabled = s.disabled || s.options.length < 2; };
  const take = v => { $('#picker').classList.remove('on'); s.value = v; s.dispatchEvent(new Event('change')); show(); }, list = () => { const q = $('#pk_find').value.trim().toLowerCase(); $('#pk_grid').replaceChildren(...[...s.options].map(o => o.value).filter(v => !q || (name(v) + ' ' + v).toLowerCase().includes(q)).map(v => { const a = asset(v), c = el('button', { className: 'card' + (v === s.value ? ' on' : '') }, thumb(a), el('span', { textContent: name(v) }, ...(a && (item(a) || {}).title ? [' ', el('small', { textContent: label(a) })] : []))); c.onclick = () => take(v); return c; })); };
  b.onclick = () => { $('#pk_find').value = ''; $('#pk_find').oninput = list; $('#pk_find').onkeydown = e => { if (e.key === 'Enter') { const c = $('#pk_grid button'); if (c) c.click(); } }; list(); $('#picker').classList.add('on'); $('#pk_find').focus(); const on = $('#pk_grid .on'); if (on) on.scrollIntoView({ block: 'center' }); };
  new MutationObserver(show).observe(s, { childList: true, attributes: true }); s.addEventListener('change', show);
}
picker('#wslot', v => { const cur = app.M && app.M.base.asset; return !cur || !v ? '' : isHead(cur) ? v : (wearer === 'all' ? L.chars.find(c => c.sliders && c.id !== cur.slice(0, 6)).id : wearer || cur.slice(0, 6)) + '_A_' + v; }); picker('#new_hair', v => v);
$('#pk_x').onclick = () => $('#picker').classList.remove('on'); $('#picker').onclick = e => { if (e.target === $('#picker')) $('#picker').classList.remove('on'); };
// ---- new outfits: next to the game's own ones instead of in their place
let fresh = false, facts = null, pic = null;
const edited = () => app.M.base.source !== 'game' || app.H.past.length > 0 || (o => o && o.edit)(chr(app.M.base.asset.slice(0, 6)).outfits.find(o => o.id === app.M.base.asset));
const SIZES = { body: { Default: [296, 176, 129, 50], Big: [512, 512, 101, 98] }, head: { Default: [296, 176, 162, 52], Big: [400, 400, 162, 52] } };
/** picture for the game's list, cut out like its own ones. own: from where the user looks now */
async function photo(own) {
  await texture(true); const M = app.M, hd = isHead(M.base.asset), up = !hd ? 0 : M.now.length && M.box(new Set(pieces().map(p => p.id)))[1][2] < 90 ? -160.6 : 0, keep = { cam: { ...view.cam, T: [...view.cam.T] }, wire: view.wire, floor: view.floor, textured: view.textured, heat: view.heat, showAround: view.showAround }, sel = app.sel, out = {}; app.sel = new Set; Object.assign(view, { wire: false, floor: false, textured: true, heat: null, showAround: true });
  for (const [k, [w, h, z, tall]] of Object.entries(SIZES[hd ? 'head' : 'body'])) {
    if (!own) { const far = 1.5; view.cam = { a: .3, e: .02, T: [0, z + up, 0], d: tall * far * view.scale(1) / view.cv.clientHeight }; } view.dirty = true; view.frame();
    const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d', { willReadFrequently: true }), W = view.cv.width, H = view.cv.height, q = own ? Math.min(H, W * h / w) : H / 1.5, p = q * w / h; g.imageSmoothingQuality = 'high'; g.drawImage(view.cv, (W - p) / 2, (H - q) / 2, p, q, 0, 0, w, h); out[k] = { url: c.toDataURL(), data: g.getImageData(0, 0, w, h).data };
  }
  app.sel = sel; Object.assign(view, keep); view.draw(); return out;
}
const b64 = a => { let s = ''; for (let i = 0; i < a.length; i += 32768) s += String.fromCharCode(...a.subarray(i, i + 32768)); return btoa(s); };
async function showPic() { const M = app.M, a = M.base.asset; if (!fresh) return; try { if (!pic && edited()) { const p = await photo(false); if (M !== app.M) return; $('#new_pic img').src = p.Default.url; } else $('#new_pic img').src = pic ? pic.Default.url : '/icon?asset=' + a + '&t=' + encodeURIComponent(TOKEN); } catch (e) { say(e.message, 1); } }
async function newOutfit() {   // fills the form for the open outfit
  const M = app.M; if (!M) return; pic = null; facts = null; if (!fresh || mineOf(M.base.asset)) return; const a = M.base.asset, me = chr(a.slice(0, 6)); try { facts = await get('/about?asset=' + a); } catch (e) { return say(e.message, 1); } if (M !== app.M) return;
  $('#new_name').value = facts.title && M.base.source !== 'import' ? facts.title : ''; $('#new_who').replaceChildren(...(facts.all ? [el('option', { value: 'all', textContent: 'All girls' })] : []), el('option', { value: 'one', textContent: me.name })); $('#new_who').disabled = !facts.all;
  $('#new_hairbox').hidden = isHead(a) || !facts.hair.length; $('#new_hair').replaceChildren(el('option', { value: '', textContent: 'None' }), ...facts.hair.map(h => el('option', { value: h.id, textContent: label(h.id) + (h.title ? ' ' + h.title : '') }))); $('#new_hair').value = M.base.source !== 'import' && facts.same || ''; showPic();
}
$$('[data-how]').forEach(b => b.onclick = () => { fresh = b.dataset.how === 'new'; $$('[data-how]').forEach(q => q.classList.toggle('on', q === b)); $('#newbox').hidden = !fresh; $('#put').textContent = fresh ? 'Add' : 'Install'; if (!app.M) return; if (fresh && wearer) { wearer = ''; app.M.set(app.M.st, {}); view.sync(app.M, 'pos'); } wears(); newOutfit(); });
$('#new_pic').onclick = () => work('Loading textures…', async () => { pic = await photo(true); showPic(); });
$('#new_name').onkeydown = e => { if (e.key === 'Enter') $('#put').click(); };
const newForm = async () => { const { asset, source } = app.M.base, p = pic || (edited() ? await photo(false) : null); return { asset, source, sliders: app.M.st.sliders, title: $('#new_name').value, all: $('#new_who').value === 'all', hair: isHead(asset) ? null : $('#new_hair').value || null, icon: p && Object.fromEntries(Object.entries(p).map(([k, v]) => [k, b64(v.data)])) }; };
const addNew = () => { if (!$('#new_name').value.trim()) return $('#new_name').focus(); return work('Building…', async () => {
  cover.fresh(); await flush(); const form = await newForm(); busy('Building…'); const r = await post('/new', form); done(r.notes); showNews(r.list); await relist(); tab('game');
}, true); };
$('#export').onclick = () => {
  if (!app.M) return; const { asset, source } = app.M.base, own = mineOf(asset), S = app.M.st.sliders; if (!own && fresh && !$('#new_name').value.trim()) return $('#new_name').focus();
  return work('Building…', async () => { cover.fresh(); await flush(); const moved = isHead(asset) && $('#wslot').value !== asset, girl = isHead(asset) ? '' : wearer, to = moved ? full($('#wslot').value) + ' ' + label($('#wslot').value) : girl === 'all' ? 'all girls ' + label('PC_000_A_' + $('#wslot').value) : girl ? full(girl + '_A_' + $('#wslot').value) + ' ' + label('PC_000_A_' + $('#wslot').value) : ''; const form = own ? { asset, source, sliders: S } : fresh ? { ...await newForm(), how: 'new' } : { asset, source, sliders: S, title: (to ? to + ' shows ' : '') + full(asset) + ' ' + label(asset), ...(moved ? { slot: $('#wslot').value } : girl ? { girl, number: $('#wslot').value } : {}) }; busy('Building…'); const r = await post('/export', form); say(['Exported to ' + r.folder, ...plainNotes(r.notes)].join('\n')); if (own) await relist(); }, true);
};
let renaming = null;
function showNews(l) {
  $('#newsbox').hidden = !l.length; $('#news').replaceChildren(...l.map(x => {
    const i = el('input', { type: 'checkbox', checked: x.on }), set = (t, d) => work(t, async () => { if (d.delete && app.M && app.M.base.asset.endsWith('_' + x.mark)) { unsaved = false; clearTimeout(timer); } showNews(await post('/newset', { mark: x.mark, ...d })); await relist(); if (d.delete && app.M && app.M.base.asset.endsWith('_' + x.mark)) location.reload(); if (d.title && app.M) $('#name').textContent = full(app.M.base.asset); }), row = el('div', { className: 'row' }); i.setAttribute('aria-label', x.title); i.onchange = () => set('Updating…', { on: i.checked }).then(() => { if ($('#msg').classList.contains('bad')) news(); });
    if (renaming === x.mark) { const n = el('input', { type: 'text', value: x.title, maxLength: 60 }), end = ok => { if (renaming !== x.mark) return; renaming = null; const v = n.value.trim(); if (ok && v && v !== x.title) set('Updating…', { title: v }); else showNews(l); }; n.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') end(true); if (e.key === 'Escape') end(false); }; n.onblur = () => end(true); row.append(i, n); setTimeout(() => { n.focus(); n.select(); }); return row; }
    const b = el('button', { title: x.title }, el('span', { textContent: x.title }), el('small', { textContent: (x.girls === 15 ? 'All' : typeof x.girls === 'number' ? x.girls : chr(x.girls).name) + (x.kinds.includes('body') ? '' : ' · hair') })), d = sure(() => set('Deleting…', { delete: true })); b.ondblclick = () => { renaming = x.mark; showNews(l); };
    row.append(i, b, d); return row;
  }));
}
const news = async () => { try { showNews(await get('/new')); } catch (e) { say(e.message, 1); } };
const mods = async () => { try { showMods(await get('/mods')); } catch (e) { say(e.message, 1); } }; $('#again').onclick = async () => { mods(); await news(); relist(); };
const rig = setup(app, { $, el, say, work, commit, refresh, flush, get, tool, options, bodyOf: () => bodyOf(), isHead, places: () => L.places, mains: () => L.mains });
for (const [id, f] of [['mo_amount', v => v + ' %'], ['mo_speed', v => v + ' %'], ['mo_wind', v => v]]) { const i = $('#' + id), show = () => i.nextSibling.textContent = f(i.value); i.addEventListener('input', show); show(); }
window.studio = app;   // for looking inside while testing
(async () => { document.body.classList.add('empty'); busy('Reading the game files…'); try { L = await get('/list'); $('#char').replaceChildren(...[...L.chars].sort((a, b) => b.sliders - a.sliders || a.name.localeCompare(b.name)).map(c => el('option', { value: c.id, textContent: c.name }))); const last = (await get('/last')).girl; if (last && chr(last)) $('#char').value = last; showPresets(await get('/presets')); mods(); news(); tool('select'); grid(); } catch (e) { say(e.message, 1); } busy(); })();
