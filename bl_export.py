# Runs inside Blender (background): <in.npz> <out.blend>
import bpy, sys, json, numpy as np
from mathutils import Vector
src, out = sys.argv[sys.argv.index('--')+1:][:2]; d = np.load(src, allow_pickle=False); info = json.loads(str(d['info']))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.unit_settings.system = 'METRIC'
F = np.array([0.01, -0.01, 0.01], np.float32)                       # game cm, left handed -> Blender metres
col = bpy.data.collections.new('Outfit'); sc.collection.children.link(col)
names = info['bones']; par = d['par']; head = d['bonepos']*F
arm = bpy.data.armatures.new('Skeleton'); rig = bpy.data.objects.new('Skeleton', arm); col.objects.link(rig); arm.display_type = 'STICK'; rig.show_in_front = True
bpy.context.view_layer.objects.active = rig; bpy.ops.object.mode_set(mode='EDIT'); kids = {}
for i, p in enumerate(par): kids.setdefault(int(p), []).append(i)
eb = []
for i, n in enumerate(names):
    e = arm.edit_bones.new(n); h = Vector(head[i].tolist()); k = [Vector(head[c].tolist()) for c in kids.get(i, []) if np.linalg.norm(head[c]-head[i]) > 0.005]
    e.head = h; e.tail = k[0] if len(k) == 1 else h+Vector((0, 0, 0.02)); eb.append(e)
    if par[i] >= 0: e.parent = eb[par[i]]
bpy.ops.object.mode_set(mode='OBJECT')
C = [(.75,.75,.78),(.16,.38,.85),(.45,.5,.58),(.1,.6,.75),(.85,.55,.2),(.3,.7,.4),(.8,.3,.3),(.9,.85,.4)]
pos, nor, uv, bi, bw = d['pos']*F, d['nor']*np.array([1, -1, 1], np.float32), d['uv'], d['bi'], d['bw']
for s in info['sections']:
    a, n = s['basevert'], s['verts']; t = d['idx'][s['base']*3:(s['base']+s['tris'])*3].reshape(-1, 3)-a
    t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]
    me = bpy.data.meshes.new(s['label']); me.vertices.add(n); me.vertices.foreach_set('co', pos[a:a+n].ravel())
    me.loops.add(len(t)*3); me.loops.foreach_set('vertex_index', t.ravel().astype(np.int32)); me.polygons.add(len(t)); me.polygons.foreach_set('loop_start', np.arange(len(t), dtype=np.int32)*3)
    for u in range(uv.shape[1]):
        l = me.uv_layers.new(name='UV%d' % u); q = uv[a:a+n, u][t.ravel()].copy(); q[:, 1] = 1-q[:, 1]; l.data.foreach_set('uv', q.ravel())
    at = me.attributes.new('tfd_vid', 'INT', 'POINT'); at.data.foreach_set('value', np.arange(a+1, a+n+1, dtype=np.int32))
    m = bpy.data.materials.new(s['label']); m.diffuse_color = (*C[s['i'] % len(C)], 1); m['tfd_piece'] = s['i']; m.use_nodes = True
    b = m.node_tree.nodes.get('Principled BSDF'); b.inputs['Base Color'].default_value = m.diffuse_color; b.inputs['Roughness'].default_value = .6
    me.materials.append(m); me.update(calc_edges=True); me.normals_split_custom_set_from_vertices(nor[a:a+n].tolist())
    o = bpy.data.objects.new(s['label'], me); col.objects.link(o); o['tfd_piece'] = s['i']; vg = [o.vertex_groups.new(name=x) for x in names]
    B, W = bi[a:a+n], bw[a:a+n]; v, k = np.nonzero(W > 0); key = B[v, k].astype(np.int64)*1000003+np.round(W[v, k]*255).astype(np.int64); od = np.argsort(key, kind='stable'); v, k, key = v[od], k[od], key[od]
    for g in np.split(np.arange(len(key)), np.nonzero(np.diff(key))[0]+1):
        if len(g): vg[int(B[v[g[0]], k[g[0]]])].add(v[g].tolist(), float(W[v[g[0]], k[g[0]]]), 'ADD')
    o.parent = rig; o.modifiers.new('Skeleton', 'ARMATURE').object = rig
sc['tfd_asset'] = info['asset']; bpy.ops.object.select_all(action='DESELECT')
for w in bpy.data.screens:
    for ar in w.areas:
        if ar.type == 'VIEW_3D': ar.spaces[0].shading.color_type = 'MATERIAL'; ar.spaces[0].clip_start = .001
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True); print('EXPORT_OK')
