# Runs inside Blender: simplified versions of added geometry for the lower detail levels. <in.npz> <out.npz>
import bpy, sys, numpy as np
src, out = sys.argv[sys.argv.index('--')+1:][:2]; d = np.load(src); R = {}
for i in d['secs']:
    co, tri, luv, bi, bw = (d['%s_%d' % (k, i)] for k in ('co', 'tri', 'luv', 'bi', 'bw')); me = bpy.data.meshes.new('m'); me.from_pydata((co*[.01, -.01, .01]).tolist(), [], tri.tolist()); nuv = luv.shape[2]
    assert len(me.polygons) == len(tri)
    for u in range(nuv): l = me.uv_layers.new(name='UV%d' % u); l.data.foreach_set('uv', luv[:, :, u].ravel().astype(np.float32))
    me.polygons.foreach_set('use_smooth', np.ones(len(tri), bool)); o = bpy.data.objects.new('m', me); bpy.context.scene.collection.objects.link(o); used = np.unique(bi[bw > 0]); vg = {int(b): o.vertex_groups.new(name=str(b)) for b in used}
    for v in range(len(co)):
        for b, w in zip(bi[v], bw[v]):
            if w > 0: vg[int(b)].add([v], float(w), 'ADD')
    m = o.modifiers.new('d', 'DECIMATE')
    for k, ratio in enumerate(d['ratios'], 1):
        m.ratio = float(ratio); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); x = e.to_mesh(preserve_all_data_layers=True, depsgraph=dg); x.calc_loop_triangles(); n = len(x.vertices); T = len(x.loop_triangles)
        c = np.empty(n*3, np.float32); x.vertices.foreach_get('co', c); tl = np.empty(T*3, np.int32); x.loop_triangles.foreach_get('loops', tl); lv = np.empty(len(x.loops), np.int32); x.loops.foreach_get('vertex_index', lv)
        U = np.zeros((len(lv), nuv, 2), np.float32)
        for u in range(nuv): q = np.empty(len(lv)*2, np.float32); x.uv_layers[u].data.foreach_get('uv', q); U[:, u] = q.reshape(-1, 2)
        N = np.empty(len(lv)*3, np.float32); x.corner_normals.foreach_get('vector', N); x.calc_tangents(uvmap='UV0'); t = np.empty(len(lv)*3, np.float32); x.loops.foreach_get('tangent', t); s = np.empty(len(lv), np.float32); x.loops.foreach_get('bitangent_sign', s)
        BI = np.zeros((n, 4), np.int32); BW = np.zeros((n, 4), np.float32); nm = [int(g.name) for g in o.vertex_groups]
        for v in x.vertices:
            for j, (w, b) in enumerate(sorted(((g.weight, nm[g.group]) for g in v.groups), reverse=True)[:4]): BI[v.index, j], BW[v.index, j] = b, w
        f = np.array([1, -1, 1], np.float32); K = '_%d_%d' % (k, i); R['co'+K] = c.reshape(-1, 3)*[100, -100, 100]; R['cu'+K] = lv[tl]; R['luv'+K] = U[tl]; R['nor'+K] = (N.reshape(-1, 3)*f)[tl]; R['tan'+K] = np.concatenate([t.reshape(-1, 3)*f, s[:, None]], 1)[tl]; R['bi'+K], R['bw'+K] = BI, BW; e.to_mesh_clear()
np.savez(out, **R); print('LOD_OK')
