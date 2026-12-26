"""TFD Outfit Studio core: outfit <-> Blender <-> mod.
  outfit.py list [text]          outfits in the game
  outfit.py export <ASSET>       writes  Outfits\\<ASSET>\\<ASSET>.blend
  outfit.py build <ASSET> [name] turns the saved .blend into a mod and switches it on
  outfit.py mods                 shows all mods, on or off
  outfit.py on|off <name>        switches a mod (counts from the next game start)"""
import functools, shutil, sys, os, re, json, struct, subprocess, pathlib, time
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent; os.chdir(HERE); sys.path.insert(0, str(HERE))
import home, iostore, mesh, skel, pack, ooz, zen, grow
PROJECTS = home.PROJECTS
MODS = home.tfd()/'mods' if home.tfd() else PROJECTS/'no mods folder'
EXT = ('.pak', '.ucas', '.utoc')
Problem = home.Problem
class NoRoom(Problem): pass
def blender():
    p = home.blender()
    if not p: raise Problem('Blender was not found. Pick it in Settings.')
    return p
def run_blender(args, ok, tmp):
    env = dict(os.environ, TEMP=str(tmp), TMP=str(tmp), BLENDER_USER_RESOURCES=str(tmp/'bl'))
    r = subprocess.run([str(blender()), '--background', '--factory-startup', *map(str, args)], capture_output=True, text=True, encoding='utf8', errors='replace', env=env, creationflags=0x08000000)
    if ok not in r.stdout:
        t = r.stdout+r.stderr; m = re.search(r'PROBLEM: (.*)', t); raise Problem(m.group(1) if m else 'Blender failed:\n'+t[-1800:])
@functools.lru_cache(1)
def files():
    f = home.files(); return {p.rsplit('/', 1)[1][:-7]: p for p in f if re.search(r'/Characters/PC/MESH/.*/PC_\d+_[^/]*_(BODY|HEAD)_\d+[A-Z]?\.uasset$', p)}, f
def read(asset):
    A, f = files()
    if asset not in A: raise Problem('no outfit called '+asset)
    t = iostore.game(); p = A[asset]; return t, p, f[p], t.read(f[p], lambda m, x, u: ooz.decompress(x, u))
def several(jobs, at_once, say, bad):
    """runs programs [(arguments)] side by side. say(how many are done)"""
    todo, run, done = list(jobs), [], 0; say(0)
    while todo or run:
        while todo and len(run) < at_once: run.append(subprocess.Popen([sys.executable, '-X', 'utf8', *map(str, todo.pop(0))], env=dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1'), stdout=subprocess.DEVNULL, creationflags=0x08000000))
        time.sleep(.05); end = [r for r in run if r.poll() is not None]; run = [r for r in run if r not in end]
        if any(r.returncode for r in end): [r.kill() for r in run]; raise Problem(bad)
        if end: done += len(end); say(done)
NAMES = json.loads((HERE/'names.json').read_text(encoding='utf8')); nick = lambda g: NAMES.get(g[:6], g[:6])
is_head = lambda a: '_HEAD_' in a   # hair and hats are models of their own
def slots(b, N, o):
    """material slot names, stored right in front of the skeleton"""
    for k in range(1, 64):
        q = o-40*k-4
        if q > 0 and struct.unpack_from('<i', b, q)[0] == k: return [skel.fname(N, b, q+4+40*i+4) for i in range(k)]
    return []
def bones_of(L):
    g = np.zeros((L['nverts'], L['bi'].shape[1]), np.int32)
    for s in L['sections']: r = slice(s['basevert'], s['basevert']+s['verts']); g[r] = s['bonemap'][np.minimum(L['bi'][r], len(s['bonemap'])-1)]
    return g
def model(b):
    L = mesh.lods(b); names, par, Q, T, S, o = skel.skeleton(b); M = skel.globals_(par, Q, T, S)
    if not L or any('sections' not in l for l in L) or L[0]['var'] or L[0]['b16'] or L[0]['w16'] or L[0]['tan_size'] != 8: raise Problem('The Studio cannot read this model.')
    try: sl = slots(b, skel.namemap(b), o)
    except Exception: sl = []
    lab = lambda i, s: '%d %s%s' % (i, sl[s['material']] if s['material'] < len(sl) else 'piece', ' (cloth)' if any(c[0] for c in s['cloth']) else '')
    sec = lambda l: [dict(i=i, basevert=s['basevert'], verts=s['verts'], base=s['base']//3, tris=s['tris'], label=lab(i, s), cloth=any(c[0] for c in s['cloth'])) for i, s in enumerate(l['sections'])]
    return L, names, par, M[:, :3, 3], sec
def export(asset, folder=None):
    t, p, i, b = read(asset); L, names, par, bp, sec = model(b); l = L[0]; d = pathlib.Path(folder or PROJECTS/asset); (d/'data').mkdir(parents=True, exist_ok=True); out = d/(asset+'.blend')
    if out.exists(): raise Problem('%s already exists. Rename or move it first, so your work is not overwritten.' % out)
    if any([len(x['sections']) != len(l['sections']) for x in L]): raise Problem('This outfit cannot be opened in Blender.')
    q = np.frombuffer(b, 'i1', l['nverts']*8, l['o_tan']).reshape(-1, 8)/127.0
    info = dict(asset=asset, bones=names, sections=sec(l), lods=[sec(x) for x in L[1:]])
    np.savez(d/'data'/'original.npz', info=json.dumps(info), pos=l['pos'], nor=q[:, 4:7].astype(np.float32), uv=l['uv'], bi=bones_of(l), bw=l['bw'].astype(np.float32), idx=l['idx'], par=par, bonepos=bp.astype(np.float32), **{'pos%d' % k: x['pos'] for k, x in enumerate(L[1:], 1)})
    run_blender(['--python', HERE/'bl_export.py', '--', d/'data'/'original.npz', out], 'EXPORT_OK', d/'data'); return out, info
def put(b, o, a): a = np.ascontiguousarray(a).tobytes(); b[o:o+len(a)] = a
def lower(L, l, z, removed, delta, moved):
    """deletes and moves carried over to the lower detail levels -> triangles, positions"""
    T, P = [], []; live0 = np.zeros(l['nverts'], bool); live0[l['idx'].reshape(-1, 3)[~removed].ravel()] = True
    for k, x in enumerate(L[1:], 1):
        near, w = z['near%d' % k], z['nw%d' % k]; al = (live0[near]*w).sum(1); t = x['idx'].reshape(-1, 3).copy(); kill = al[t].mean(1) < .5
        for i, s in enumerate(x['sections']): r = slice(s['base']//3, s['base']//3+s['tris']); q = t[r]; whole = removed[l['sections'][i]['base']//3:l['sections'][i]['base']//3+l['sections'][i]['tris']].all(); q[kill[r] | whole] = s['basevert']; t[r] = q
        T.append(t); P.append((x['pos']+(delta[near]*w[..., None]).sum(1)).astype(np.float32) if moved else x['pos'])
    return T, P
def simplifier(z, info, d, L):
    n0 = L[0]['nidx']; ratios = [min(1, x['nidx']/n0) for x in L[1:]]
    def go(new):
        R = dict(secs=np.array(sorted(new)), ratios=np.array(ratios))
        for i, f in new.items():
            v, inv = np.unique(z['tri'][f], return_inverse=True); R.update({'co_%d' % i: z['co'][v], 'tri_%d' % i: inv.reshape(-1, 3), 'luv_%d' % i: z['luv'][f], 'bi_%d' % i: z['bi'][v], 'bw_%d' % i: z['bw'][v]})
        np.savez(d/'new.npz', **R); run_blender(['--python', HERE/'bl_lod.py', '--', d/'new.npz', d/'lods.npz'], 'LOD_OK', d); return dict(np.load(d/'lods.npz'))
    return go
def apply(src, z, info, big=None):
    """edited Blender data -> new package bytes (same size) + report"""
    L, names, par, _, sec = model(src); l = L[0]; b = bytearray(src); rep = []; n0 = l['nverts']; vid = z['vid'].astype(np.int64)-1; co = z['co']; tri = z['tri']; sc = z['sec']
    vid[(vid < 0) | (vid >= n0)] = -1; psec = np.zeros(n0, np.int64)
    for i, s in enumerate(l['sections']): psec[s['basevert']:s['basevert']+s['verts']] = i
    # a vertex keeps its identity if all its faces are still in its own piece, and it is the copy closest to the original
    bad = np.zeros(len(vid), bool); own = np.where(vid >= 0, psec[vid], -1); bad[tri[own[tri] != sc[:, None]]] = True; vid[bad] = -1
    used = np.zeros(len(vid), bool); used[tri] = True; vid[~used] = -1; k = np.nonzero(vid >= 0)[0]; dist = np.linalg.norm(co[k]-l['pos'][vid[k]], axis=1); od = k[np.lexsort((dist, vid[k]))]; dup = np.r_[False, vid[od][1:] == vid[od][:-1]] if len(od) else np.zeros(0, bool); vid[od[dup]] = -1
    cu = tri.ravel(); luv = z['luv'].reshape(len(cu), -1, 2); lnor = z['lnor'].reshape(-1, 3); ltan = z['ltan'].reshape(-1, 4); csec = np.repeat(sc, 3); cv = vid[cu]
    uvo = l['uv']; uvbad = np.zeros(len(cu), bool); h = cv >= 0; uvbad[h] = (np.abs(luv[h]-uvo[cv[h]]) > 2e-3+1e-3*np.abs(uvo[cv[h]])).any((1, 2)); ch = np.zeros(len(vid), bool); ch[cu[uvbad]] = True; vid[ch] = -1; cv = vid[cu]
    moved = np.nonzero(vid >= 0)[0]; dv = co[moved]-l['pos'][vid[moved]]; far = np.linalg.norm(dv, axis=1) > 3e-3; mv = moved[far]; delta = np.zeros((n0, 3), np.float32); delta[vid[mv]] = dv[far]
    pos = l['pos'].copy(); uv = l['uv'].copy(); tan = np.frombuffer(src, 'i1', n0*8, l['o_tan']).reshape(-1, 8).copy(); gb = bones_of(l); bi = l['bi'].copy(); bw = np.frombuffer(src, np.uint8, n0*8, l['o_w']).reshape(n0, 8)[:, 4:].copy()
    pos[vid[mv]] = co[mv]
    def tangents(nr, ta):
        T = ta[:, :3]-nr*(ta[:, :3]*nr).sum(1, keepdims=True); T /= np.linalg.norm(T, axis=1, keepdims=True)+1e-9; q = np.zeros((len(nr), 8)); q[:, :3] = T; q[:, 3] = 1; q[:, 4:7] = nr; q[:, 7] = np.sign(ta[:, 3])+(ta[:, 3] == 0); return np.round(np.clip(q, -1, 1)*127).astype('i1')
    if len(mv):
        m = np.zeros(len(vid), bool); m[mv] = True; c = np.nonzero(m[cu])[0]; NS = np.zeros((len(vid), 3)); np.add.at(NS, cu[c], lnor[c]); NS /= np.linalg.norm(NS, axis=1, keepdims=True)+1e-12; TS = np.zeros((len(vid), 4)); TS[cu[c]] = ltan[c]
        tn = tangents(NS[mv], TS[mv]); keep = tan[vid[mv], 7].copy(); tn[:, 7] = keep; tan[vid[mv]] = tn
    def weights(i, g, w):  # bone numbers -> piece-local numbers + bytes that add up to 255
        bm = {int(x): j for j, x in enumerate(l['sections'][i]['bonemap'])}; o = np.zeros((len(g), 8), np.uint8); lost = set()
        for r in range(len(g)):
            acc = {}
            for x, y in zip(g[r], w[r]):
                if y <= 0: continue
                x = int(x)
                while x not in bm and x >= 0: lost.add(names[int(x)]); x = int(par[x])
                if x >= 0: acc[bm[x]] = acc.get(bm[x], 0)+float(y)
            if not acc: return None, lost
            it = sorted(acc.items(), key=lambda q: -q[1])[:4]; tot = sum(q[1] for q in it); v = [int(round(q[1]/tot*255)) for q in it]; v[0] += 255-sum(v)
            for j, (q, y) in enumerate(zip(it, v)): o[r, j] = q[0]; o[r, 4+j] = y
        return o, lost
    lostall = set(); W8 = np.frombuffer(src, np.uint8, n0*8, l['o_w']).reshape(n0, 8).copy(); kp = np.nonzero(vid >= 0)[0]
    tw = z['bw']/np.maximum(z['bw'].sum(1, keepdims=True), 1e-9); order = lambda g, w: (np.take_along_axis(np.where(w > 4e-3, g, -1), np.argsort(np.where(w > 4e-3, g, -1), 1, kind='stable'), 1), np.take_along_axis(np.where(w > 4e-3, w, 0), np.argsort(np.where(w > 4e-3, g, -1), 1, kind='stable'), 1))
    g1, w1 = order(z['bi'][kp], tw[kp]); g2, w2 = order(gb[vid[kp]], l['bw'][vid[kp]]); wch = kp[((g1 != g2) & ((w1 > .01) | (w2 > .01))).any(1) | (np.abs(w1-w2) > .012).any(1)]
    for i in range(len(l['sections'])):
        r = wch[psec[vid[wch]] == i]
        if len(r):
            o, lost = weights(i, z['bi'][r], z['bw'][r]); lostall |= lost
            if o is None: raise Problem('Piece "%s" has vertices without any bone weight. Assign them to a bone first.' % info['sections'][i]['label'])
            W8[vid[r]] = o
    if big:
        same = lambda i: np.isin(np.sort(l['idx'][l['sections'][i]['base']:l['sections'][i]['base']+l['sections'][i]['tris']*3].reshape(-1, 3).astype(np.int64), 1)@np.array([1 << 42, 1 << 21, 1]), np.sort(vid[tri[sc == i]], 1)@np.array([1 << 42, 1 << 21, 1])); removed = np.zeros(l['nidx']//3, bool)
        for i, s in enumerate(l['sections']): removed[s['base']//3:s['base']//3+s['tris']] = ~same(i)
        lt, lp = lower(L, l, z, removed, delta, len(mv)); col = np.frombuffer(src, 'u1', n0*4, l['o_end']+32).reshape(-1, 4)
        b, rep = grow.grow(src, info['asset'], z, info, dict(vid=vid, n0=n0, pos=pos, uv=uv, tan=tan.view('u1'), w8=W8, col=col, lodidx=lt, lodpos=lp), big, Problem); X = mesh.lods(b); assert len(X) == len(L) and all('sections' in x for x in X), 'rebuilt file does not read back'
        if removed.any(): rep.insert(0, '%d original triangles removed' % removed.sum())
        return b, rep
    idx = l['idx'].copy(); newidx = {}; removed = np.zeros(l['nidx']//3, bool); added = 0; olive = np.zeros(n0, bool)
    for i, s in enumerate(l['sections']):
        f = np.nonzero(sc == i)[0]; lab = info['sections'][i]['label']; c = (f[:, None]*3+np.arange(3)).ravel(); cc = cu[c]; ids = vid[cc].copy(); new = np.nonzero(ids < 0)[0]; a, n = s['basevert'], s['verts']
        if len(new):
            if info['sections'][i]['cloth']: raise NoRoom('"%s" is a simulated cloth piece. You can delete faces from it, but not add geometry or change its UVs.' % lab)
            key = np.concatenate([cc[new, None].astype(np.float64), np.round(luv[c[new]].reshape(len(new), -1), 4), np.round(lnor[c[new]], 2)], 1); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
            live = np.zeros(n, bool); live[ids[ids >= 0]-a] = True; free = np.nonzero(~live)[0]+a
            if len(first) > len(free): raise NoRoom('"%s" needs room for %d new vertices but only %d are free. Delete more of the old piece or simplify the new mesh.' % (lab, len(first), len(free)))
            sl = free[:len(first)]; ids[new] = sl[inv]; q = c[new][first]; v = cu[q]; pos[sl] = co[v]; uv[sl] = luv[q]; tan[sl] = tangents(lnor[q], ltan[q]); o, lost = weights(i, z['bi'][v], z['bw'][v]); lostall |= lost
            if lost and (z['bw'][v].sum(1) > 0).all(): raise NoRoom('"%s" needs bones it did not have before' % lab)
            if o is None: raise Problem('"%s": the new geometry has vertices without bone weights. Copy weights from the body first (Data Transfer).' % lab)
            W8[sl] = o; added += len(first); rep.append('%s: %d new vertices' % (lab, len(first)))
        newidx[i] = ids.astype(np.uint32)
    if sum(max(len(x), 3) for x in newidx.values()) > l['nidx']: raise NoRoom('too many triangles: %d, the outfit has room for %d. Simplify the new mesh.' % (sum(len(x) for x in newidx.values())//3, l['nidx']//3))
    fits = all(len(newidx[i]) <= s['tris']*3 for i, s in enumerate(l['sections'])); cur = 0; full = idx.copy()
    for i, s in enumerate(l['sections']):
        x = newidx[i]; o0 = s['base']; n = s['tris']*3; key = lambda t: np.sort(t.reshape(-1, 3).astype(np.int64), 1)@np.array([1 << 42, 1 << 21, 1]); old = l['idx'][o0:o0+n]; kk = key(old); gone = ~np.isin(kk, key(x)); removed[o0//3:o0//3+s['tris']] = gone
        deg = old.reshape(-1, 3)[:, 0] == old.reshape(-1, 3)[:, 1]
        if (gone & ~deg).any(): rep.append('%s: %d of %d triangles removed' % (info['sections'][i]['label'], int((gone & ~deg).sum()), s['tris']))
        if fits:
            y = old.reshape(-1, 3).copy(); y[gone] = s['basevert']; extra = x.reshape(-1, 3)[~np.isin(key(x), kk)]; y[np.nonzero(gone)[0][:len(extra)]] = extra; full[o0:o0+n] = y.ravel()
        else:
            m = max(len(x), 3); full[cur:cur+m] = s['basevert']; full[cur:cur+len(x)] = x; struct.pack_into('<II', b, s['o_base'], cur, m//3); cur += m
    if not fits: full[cur:] = l['sections'][-1]['basevert']
    put(b, l['o_idx'], full.astype('<u2' if l['w'] == 2 else '<u4')); put(b, l['o_pos'], pos.astype('<f4')); put(b, l['o_tan'], tan); put(b, l['o_w'], W8)
    if not np.array_equal(uv, l['uv']): put(b, l['o_uv'], uv.astype('<f4' if l['uv_size'] == 8 else '<f2'))
    lt, lp = lower(L, l, z, removed, delta, len(mv))
    for x, t, p in zip(L[1:], lt, lp): put(b, x['o_idx'], t.ravel().astype('<u2' if x['w'] == 2 else '<u4')); put(b, x['o_pos'], p.astype('<f4'))
    if added: raise NoRoom('added geometry needs its own lower detail levels')
    if len(mv): rep.append('%d vertices moved' % len(mv))
    if len(wch): rep.append('%d vertices with changed weights' % len(wch))
    if lostall: rep.append('NOTE: bones not used by that piece were replaced by their parent: '+', '.join(sorted(lostall)[:8]))
    assert len(b) == len(src); return bytes(b), rep
def extras(d):
    """more files a project puts in its mod -> (packages, bulk). extra.json {"clean_skin": true} = Ines 067's skin bump map without strap marks; folder extra + files.json = own textures, materials..."""
    d = pathlib.Path(d); f = d/'extra.json'; k = json.loads(f.read_text()) if f.exists() else {}; pk, bk = [], []
    if k.get('clean_skin'): import cleanskin; pk, bk = cleanskin.files()
    if (d/'extra'/'files.json').exists():
        for m in json.loads((d/'extra'/'files.json').read_text()):
            c, x, s = bytes.fromhex(m['id']), (d/'extra'/m['file']).read_bytes(), m.get('store')
            if s: pk.append((m['path'], c, x, (s['ec'], s['bc'], bytes.fromhex(s['im']), bytes.fromhex(s['sh']))))
            else: bk.append((m['path'], c, x))
    return pk, bk
def build(asset, name=None, folder=None, outdir=None):
    d = pathlib.Path(folder or PROJECTS/asset); bl = d/(asset+'.blend')
    if not bl.exists(): raise Problem('No Blender file yet. Click "Edit in Blender".')
    name = re.sub(r'[^\w-]+', '_', name or 'outfit_'+asset)
    if name.upper().endswith('_P'): name += 'mod'
    t, p, i, src = read(asset); z0 = np.load(d/'data'/'original.npz'); info = json.loads(str(z0['info']))
    if not np.array_equal(z0['pos'], mesh.lods(src)[0]['pos']): raise Problem('The game changed this outfit since you exported it. Export it again and redo the edit.')
    run_blender([bl, '--python', HERE/'bl_import.py', '--', d/'data'/'original.npz', d/'data'/'edited.npz'], 'IMPORT_OK', d/'data'); z = dict(np.load(d/'data'/'edited.npz'))
    try: b, rep = apply(src, z, info)
    except NoRoom: b, rep = apply(src, z, info, simplifier(z, info, d/'data', mesh.lods(src)))
    rep = [str(w) for w in z['warn']]+rep
    c = t.chunk_id(i); e = pack.header_entries(home.header())(struct.unpack_from('<Q', c)[0]); od = pathlib.Path(outdir or d/'mod'); od.mkdir(exist_ok=True); x = extras(d); pack.write(od/name, [(p, c, b, e)]+x[0], bulk=x[1])
    m = iostore.Toc(od/name); assert m.read(m.files()[p], None) == b; return od/name, rep or ['nothing changed'], src, b
game_running = home.game_running
def targets(base): f = files()[1]; return sorted(p for p in iostore.Toc(base).files() if p in f)
def mods():
    """[(name, on, game files it replaces)]"""
    return [(p.stem, on, targets(p.with_suffix(''))) for on, d in ((True, MODS), (False, MODS/'off')) for p in sorted(d.glob('*.utoc')) if all(p.with_suffix(e).exists() for e in EXT)]
def switch(name, on):
    if game_running(): raise Problem('Close the game first.')
    a, b = (MODS/'off', MODS) if on else (MODS, MODS/'off'); b.mkdir(parents=True, exist_ok=True)
    if not all((a/(name+e)).exists() for e in EXT): raise Problem('no mod called "%s" that is %s' % (name, 'off' if on else 'on'))
    if any((b/(name+e)).exists() for e in EXT): raise Problem('A mod with this name is there twice.')
    if on:
        mine = set(targets(a/name)); hit = [n for n, o, t in mods() if o and mine & set(t)]
        if hit: raise Problem('"%s" changes the same outfit as "%s". Switch that one off first.' % (name, hit[0]))
    done = []
    try:
        for e in EXT: os.replace(a/(name+e), b/(name+e)); done.append(e)
    except OSError:
        for e in done: os.replace(b/(name+e), a/(name+e))
        raise Problem('Windows is still using the files of "%s". Nothing was changed. Close the game and try again.' % name)
def install(base):
    """put a built mod in the game's mods folder, switched on; other mods for the same outfit are switched off, not deleted"""
    if game_running(): raise Problem('Close the game first.')
    MODS.mkdir(exist_ok=True); mine = set(targets(base)); offd = [n for n, o, t in mods() if o and n != base.name and mine & set(t)]
    for n in offd: switch(n, False)
    for e in EXT: (MODS/'off'/(base.name+e)).unlink(missing_ok=True); shutil.copyfile(str(base)+e, MODS/(base.name+e))
    return offd
def swap(slot, source, name=None, outdir=None):
    """the game's outfit `source` shown in the place of outfit `slot`"""
    if slot == source: raise Problem('pick two different outfits')
    t, p, i, dst = read(slot); _, _, j, src = read(source); b = zen.retarget(src, dst); ent = pack.header_entries(home.header()); c = t.chunk_id(i)
    e = ent(struct.unpack_from('<Q', t.chunk_id(j))[0]); od = pathlib.Path(outdir or PROJECTS/'swaps'); od.mkdir(parents=True, exist_ok=True); o = od/(name or 'swap_%s_shows_%s' % (slot, source)); pack.write(o, [(p, c, b, e)]); m = iostore.Toc(o); assert m.read(m.files()[p], None) == b; return o, b
if __name__ == '__main__':
    try:
        a = sys.argv[1:] or ['']; t0 = time.time()
        if a[0] == 'list': print('\n'.join(k for k in sorted(files()[0]) if len(a) < 2 or a[1].lower() in k.lower()))
        elif a[0] == 'export': print('Blender file:', export(a[1])[0])
        elif a[0] == 'build': o, r, *_ = build(a[1], *a[2:3]); x = install(o); print('mod switched on:', o.name, *r, *['switched off, same outfit: '+n for n in x], sep='\n  ')
        elif a[0] == 'mods': [print('ON ' if o else 'off', n, '->', ', '.join(q.rsplit('/', 1)[1][:-7] for q in t)) for n, o, t in mods()]
        elif a[0] in ('on', 'off'): switch(a[1], a[0] == 'on'); print(a[1], 'is', a[0])
        else: print(__doc__)
        if a[0] in ('export', 'build'): print('%.0f s' % (time.time()-t0))
    except Problem as e: print('PROBLEM:', e); sys.exit(1)
