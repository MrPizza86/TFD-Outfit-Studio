# Runs inside Blender (background) on the edited .blend: <export.npz> <out.npz>. Never saves the .blend.
import bpy, sys, json, re, numpy as np
from mathutils import kdtree
src, out = sys.argv[sys.argv.index('--')+1:][:2]; d = np.load(src, allow_pickle=False); info = json.loads(str(d['info'])); bone = {n: i for i, n in enumerate(info['bones'])}
if bpy.context.mode != 'OBJECT' and bpy.context.object: bpy.ops.object.mode_set(mode='OBJECT')
assert bpy.context.scene.get('tfd_asset') == info['asset'], 'this .blend belongs to another outfit: %s' % bpy.context.scene.get('tfd_asset')
nuv = d['uv'].shape[1]; G = {k: [] for k in ('co', 'vid', 'bi', 'bw', 'tri', 'sec', 'luv', 'lnor', 'ltan')}; base = 0; warn = []; piece = {s['label']: s['i'] for s in info['sections']}
obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
skin = next((s['i'] for s in info['sections'] if re.search('(?i)skin|_body$', s['label'])), -1)
def piece_of(m, dflt):
    if m and m.get('tfd_role') == 'skin':  # body base: goes to the skin piece of whatever outfit it was put in
        if skin < 0: raise SystemExit('PROBLEM: this outfit has no skin piece, so the body base cannot be used in it. Pick another outfit.')
        return skin
    return m.get('tfd_piece', dflt) if m else dflt
for o in obs:
    for m in o.modifiers:
        if m.type == 'ARMATURE': m.show_viewport = False
        else: m.show_viewport = m.show_viewport
bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
for o in obs:
    e = o.evaluated_get(dg); me = e.to_mesh(preserve_all_data_layers=True, depsgraph=dg)
    if not me.polygons: continue
    n = len(me.vertices); mw = np.array(o.matrix_world); co = np.empty(n*3, np.float32); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)@mw[:3, :3].T+mw[:3, 3]
    vid = np.zeros(n, np.int32); at = me.attributes.get('tfd_vid')
    if at and at.domain == 'POINT' and at.data_type == 'INT': at.data.foreach_get('value', vid)
    names = [g.name for g in o.vertex_groups]; gi = [bone.get(x, -1) for x in names]; BI = np.zeros((n, 4), np.int32); BW = np.zeros((n, 4), np.float32)
    for i, v in enumerate(me.vertices):
        q = sorted(((g.weight, gi[g.group]) for g in v.groups if g.group < len(gi) and gi[g.group] >= 0 and g.weight > 0), reverse=True)[:4]
        for j, (w, b) in enumerate(q): BI[i, j], BW[i, j] = b, w
    me.calc_loop_triangles(); T = len(me.loop_triangles); tl = np.empty(T*3, np.int32); me.loop_triangles.foreach_get('loops', tl); tp = np.empty(T, np.int32); me.loop_triangles.foreach_get('polygon_index', tp)
    lv = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', lv); pm = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', pm)
    dflt = o.get('tfd_piece', -1); mp = []
    for m in (me.materials if len(me.materials) else [None]): mp.append(piece_of(m, dflt))
    sec = np.array(mp, np.int32)[np.minimum(pm[tp], len(mp)-1)]
    if (sec < 0).any(): raise SystemExit('PROBLEM: "%s" has faces without one of the outfit\'s own materials. Give it the material of the piece it should belong to.' % o.name)
    L = np.zeros((len(lv), nuv, 2), np.float32)
    for u in range(nuv):
        l = me.uv_layers.get('UV%d' % u) or (me.uv_layers[min(u, len(me.uv_layers)-1)] if len(me.uv_layers) else None)
        if l: q = np.empty(len(lv)*2, np.float32); l.data.foreach_get('uv', q); L[:, u] = q.reshape(-1, 2)
    L[:, :, 1] = 1-L[:, :, 1]; N = np.empty(len(lv)*3, np.float32); me.corner_normals.foreach_get('vector', N); N = N.reshape(-1, 3)@np.linalg.inv(mw[:3, :3]); N /= np.linalg.norm(N, axis=1, keepdims=True)+1e-12
    role = np.array([bool(m and m.get('tfd_role') == 'skin') for m in (me.materials if len(me.materials) else [None])])[np.minimum(pm[tp], len(mp)-1)]
    if role.any():  # does this outfit's skin texture use the same layout as the body base?
        s = info['sections'][skin]; a, c = s['basevert'], s['verts']; key = lambda p: map(tuple, np.round(np.asarray(p, np.float64), 2).tolist()); have = {}
        for p, u in zip(key(d['pos'][a:a+c]), d['uv'][a:a+c, 0]): have.setdefault(p, []).append(u)
        x = tl.reshape(-1, 3)[role].ravel(); hit = {}
        for p, u in zip(key(co[lv[x]]/np.array([.01, -.01, .01])), L[x, 0]):
            if p in have: hit[p] = min(hit.get(p, 9), min(float(np.abs(u-w).max()) for w in have[p]))
        good = np.mean(np.array(list(hit.values())) < .004) if len(hit) >= 50 else -1
        if good < 0: warn.append('NOTE: could not check whether the skin texture of this outfit fits the body base')
        elif good < .98: warn.append('NOTE: the skin texture of this outfit has a different layout than the body base (%d%% matches), so the skin will look wrong. Pick another outfit' % (good*100))
    TA = np.zeros((len(lv), 4), np.float32); TA[:, 0] = 1; TA[:, 3] = 1
    if len(me.uv_layers) and max(p.loop_total for p in me.polygons) <= 4:
        me.calc_tangents(uvmap=me.uv_layers[0].name); q = np.empty(len(lv)*3, np.float32); me.loops.foreach_get('tangent', q); TA[:, :3] = q.reshape(-1, 3)@mw[:3, :3].T; q = np.empty(len(lv), np.float32); me.loops.foreach_get('bitangent_sign', q); TA[:, 3] = q
    flip = np.linalg.det(mw[:3, :3]) < 0; tl = tl.reshape(-1, 3); tl = tl[:, ::-1] if flip else tl
    G['co'].append(co); G['vid'].append(vid); G['bi'].append(BI); G['bw'].append(BW); G['tri'].append(lv[tl]+base); G['sec'].append(sec); G['luv'].append(L[tl]); G['lnor'].append(N[tl]); G['ltan'].append(TA[tl]); base += n; e.to_mesh_clear()
if not G['co']: raise SystemExit('PROBLEM: there is no mesh left in the file.')
R = {k: np.concatenate(v) for k, v in G.items()}
R['co'] = (R['co']/np.array([.01, -.01, .01])).astype(np.float32); f = np.array([1, -1, 1], np.float32); R['lnor'] = (R['lnor']*f).astype(np.float32); R['ltan'][..., :3] *= f
# nearest full-detail vertices of the same piece for every vertex of the lower detail levels
trees = {}
for s in info['sections']:
    t = kdtree.KDTree(s['verts']); [t.insert(p, s['basevert']+i) for i, p in enumerate(d['pos'][s['basevert']:s['basevert']+s['verts']].tolist())]; t.balance(); trees[s['i']] = t
for k, L in enumerate(info['lods'], 1):
    P = d['pos%d' % k].tolist(); near = np.zeros((len(P), 4), np.int32); w = np.zeros((len(P), 4), np.float32)
    for s in L:
        for v in range(s['basevert'], s['basevert']+s['verts']):
            for j, (_, i, r) in enumerate(trees[s['i']].find_n(P[v], 4)): near[v, j] = i; w[v, j] = 1/(r+1e-3)
    R['near%d' % k] = near; R['nw%d' % k] = w/np.maximum(w.sum(1, keepdims=True), 1e-9)
np.savez(out, warn=np.array(warn, dtype=str), **R); print('IMPORT_OK')
