# Runs inside Blender, never saves the opened file: <model file> <out folder>. Lists every piece of the model with shape, weights, texture files.
import bpy, sys, os, re, json, numpy as np
src, out = sys.argv[sys.argv.index('--')+1:][:2]; ext = os.path.splitext(src)[1].lower()
def stop(t): print('PROBLEM: '+t); sys.exit(0)
if ext != '.blend':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try: {'.fbx': lambda: bpy.ops.import_scene.fbx(filepath=src), '.glb': lambda: bpy.ops.import_scene.gltf(filepath=src), '.gltf': lambda: bpy.ops.import_scene.gltf(filepath=src)}[ext]()
    except KeyError: stop('The Studio can open .blend, .fbx, .glb and .gltf files, not %s.' % ext)
    except Exception as e: stop('Blender could not read this file: '+str(e).strip().splitlines()[-1][:200])
arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']; use = {}
for o in bpy.data.objects:
    if o.type != 'MESH' or not o.data.polygons: continue
    a = next((m.object for m in o.modifiers if m.type == 'ARMATURE' and m.object), None) or (o.parent if o.parent and o.parent.type == 'ARMATURE' else None)
    if a: use.setdefault(a.name, []).append(o)
if not use: stop('This model has no skeleton. The Studio needs a model with bones and weights.')
rig = max(use, key=lambda a: sum(len(o.data.vertices) for o in use[a])); arm = bpy.data.objects[rig]; A = np.array(arm.matrix_world); info = dict(file=src, bones={b.name: [(A[:3, :3]@np.array(b.head_local)+A[:3, 3]).tolist(), (A[:3, :3]@np.array(b.tail_local)+A[:3, 3]).tolist(), b.parent.name if b.parent else None, b.use_deform] for b in arm.data.bones}, meshes=[], mats={}, skipped=[a for a in use if a != rig]); R = {}
# pictures of a material: what is plugged into which input, found by walking back from the shader
folder = os.path.dirname(src); near = {}; top = folder
for _ in range(2):
    up = os.path.dirname(top)
    if len(os.path.normpath(up).split(os.sep)) < 3: break
    top = up
    if any(re.search('(?i)texture|asset|maps', d) for d in os.listdir(top)): break
for base in dict.fromkeys((folder, top)):
    for d, ds, fs in os.walk(base):
        if len(near) > 20000 or d.count(os.sep)-base.count(os.sep) > 5: ds[:] = []
        for f in fs:
            if f.lower().endswith(('.tga', '.png', '.jpg', '.jpeg', '.tif', '.tiff', '.bmp', '.dds', '.exr')): near.setdefault(f.lower(), os.path.join(d, f))
def where(im):
    p = bpy.path.abspath(im.filepath, library=im.library)
    if im.packed_file:
        q = os.path.join(out, re.sub(r'[^\w.-]', '_', os.path.basename(p.replace('\\', '/')) or im.name+'.png'))
        if not os.path.exists(q): open(q, 'wb').write(im.packed_file.data)
        return q
    return os.path.normpath(p) if os.path.isfile(p) else near.get(p.replace('\\', '/').rsplit('/', 1)[-1].lower())
def walk(sock, seen, path=''):
    r = []
    for l in sock.links:
        n = l.from_node
        if (n.name, l.from_socket.name) in seen: continue
        seen.add((n.name, l.from_socket.name))
        if n.type == 'TEX_IMAGE':
            if n.image: r.append((n.image, l.from_socket.name, path))
        else:
            for i in n.inputs: r += walk(i, seen, path+n.type+'>')
    return r
def material(m):
    d = dict(maps={}, color=[.8, .8, .8], rough=.6, metal=0.); t = m.node_tree if m.use_nodes else None; b = next((n for n in t.nodes if n.type == 'BSDF_PRINCIPLED'), None) if t else None
    if not b: d['color'] = list(m.diffuse_color)[:3]; return d
    I = lambda *k: next((b.inputs[x] for x in k if x in b.inputs), None); kind = lambda p: next((k for k, r in (('N', r'normal|nrm|_nor?\b|_n\b'), ('AO', r'ao\b|occlusion'), ('R', r'rough'), ('M', r'metal'), ('A', r'opacity|alpha|mask'), ('C', r'base_?colou?r|albedo|diff|_d\b|_c\b|_col\b')) if re.search('(?i)'+r, os.path.splitext(os.path.basename(p.replace('\\', '/')))[0])), None); D = d['maps']; al = None
    for k, s in (('C', I('Base Color')), ('N', I('Normal')), ('R', I('Roughness')), ('M', I('Metallic')), ('A', I('Alpha'))):
        if s is None: continue
        L = walk(s, set())
        if k == 'A': al = L[:1]; continue
        for im, so, path in L:
            q = where(im); g = kind(im.filepath or im.name)
            if not q: continue
            if k == 'C' and g in ('AO', 'N', 'R', 'M'): D.setdefault(g, q)
            elif k == 'C' and g is None and 'C' in D: continue
            else: D.setdefault(k, q)
        if not s.is_linked and k in 'CRM': v = s.default_value; d[dict(C='color', R='rough', M='metal')[k]] = list(v)[:3] if k == 'C' else float(v)
    # maps the file lost on the way (common in .fbx): same name, other ending
    stems = {re.sub(r'(?i)[_ .-]*(rough(ness)?|metal(lic|ness)?|normal|base_?colou?r|albedo|diffuse|ao|opacity)$', '', os.path.splitext(os.path.basename(p))[0]).lower() for p in D.values()}
    if not D: n = re.sub(r'\.\d{3}$', '', m.name).lower(); stems = {n, re.sub(r'^(mi?|mat|mtl)_', '', n), re.sub(r'_(mi?|mat|mtl|material)$', '', n)}; stems = {next((x for x in sorted(stems, key=len, reverse=True) if any(f.startswith(x+'_') or f.startswith(x+'.') for f in near)), n)}   # nothing plugged in: pictures named after the material
    if len(stems) == 1:
        s = stems.pop()
        for k, E in dict(C=('basecolor', 'base_color', 'albedo', 'diffuse', 'color', 'd', 'col'), N=('normal', 'nrm', 'n'), R=('roughness', 'rough'), M=('metallic', 'metalness', 'metal'), AO=('ao', 'occlusion', 'ambientocclusion'), A=('opacity', 'alpha')).items():
            if k in D: continue
            for e in E:
                q = next((near[s+x+e+t] for x in ('_', '', '-', ' ') for t in ('.tga', '.png', '.jpg', '.tif') if s+x+e+t in near), None)
                if q: D[k] = q; break
    if src.lower().endswith('.fbx') and 'M' not in D: d['metal'] = 0.   # Blender reads a wrong value from this kind of file
    if al:
        q = where(al[0][0])
        if q and q == D.get('C'): d['cut'] = True
        elif q: D['A'] = q; d['cut'] = al[0][1] == 'Alpha' and 'own' or True
    elif 'A' in D: d['cut'] = True
    return d
for i, o in enumerate(use[rig]):
    me = o.data; n = len(me.vertices); mw = np.array(o.matrix_world); co = np.empty(n*3, np.float64); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    if arm.matrix_world.to_scale()[0] < .05 and np.abs(co@mw[:3, :3].T+mw[:3, 3]).max() > 20: mw = A@np.array(o.matrix_basis)  # child of a scaled skeleton that lost its scale
    co = co@mw[:3, :3].T+mw[:3, 3]; me.calc_loop_triangles(); T = len(me.loop_triangles); tl, tv, tm = np.empty(T*3, np.int32), np.empty(T*3, np.int32), np.empty(T, np.int32); me.loop_triangles.foreach_get('loops', tl); me.loop_triangles.foreach_get('vertices', tv); me.loop_triangles.foreach_get('material_index', tm)
    uv = np.zeros(len(me.loops)*2, np.float32); lay = next((u for u in me.uv_layers if u.active_render), None) if me.uv_layers else None
    if lay: lay.data.foreach_get('uv', uv)
    nr = np.empty(len(me.loops)*3, np.float32); me.corner_normals.foreach_get('vector', nr); W = np.array([(v.index, g.group, g.weight) for v in me.vertices for g in v.groups if g.weight > 1e-4], np.float64).reshape(-1, 3); nn = nr.reshape(-1, 3)[tl]@np.linalg.inv(mw[:3, :3])
    k = 'm%d' % i; R.update({k+'_co': co, k+'_tri': tv.reshape(-1, 3), k+'_mat': np.minimum(tm, max(len(me.materials)-1, 0)), k+'_uv': uv.reshape(-1, 2)[tl].reshape(-1, 3, 2), k+'_nor': (nn/(np.linalg.norm(nn, axis=1, keepdims=True)+1e-9)).reshape(-1, 3, 3).astype(np.float32), k+'_w': W})
    info['meshes'].append(dict(key=k, name=o.name, verts=n, tris=T, uv=bool(lay), groups=[g.name for g in o.vertex_groups], mats=[m.name if m else '' for m in me.materials] or [''])); [info['mats'].setdefault(m.name, material(m)) for m in me.materials if m]
np.savez(os.path.join(out, 'scan.npz'), info=json.dumps(info), **R); print('SCAN_OK')
