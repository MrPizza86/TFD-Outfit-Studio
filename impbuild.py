"""An imported outfit -> mod. Always starts from the clean 067 body; new names for every material and picture, so nothing of another outfit is overwritten.
Project: Outfits/<ASSET>/import/  parts.npz (fitted pieces), info.json, extra/ (pictures, materials)."""
import json, os, pathlib, re, struct, subprocess, sys
import numpy as np
import home, outfit, mesh, fit, importer, iostore, pack, zen, vt, vtmake, newfile as nf
SRC = 'PC_018_A_F_BODY_067'; TPL = 'M1/Content/Characters/PC/MESH/004/A/Skel/SKIN/F/Material/067/Texture/PC_004_A_F_BODY_067A_PartA_%s.uasset'; MAT = 'M1/Content/Characters/PC/MESH/018/A/Skel/SKIN/F/Material/067/'; K = dict(C='DXT5', N='BC5', P='DXT1', ID='DXT1')
SKINMI = MAT+'PC_018_A_F_067A_BODY_MI.uasset'
HEIGHT = 104, -4.5   # where 067's physics file keeps how far she is lowered: made for bare feet, every import is built from this model
def height(b):
    """-> changeable copy of the file, position of the height number"""
    h = zen.head(b); e = next(e for e in zen.exports(b) if e['name'] == 'AnimBlueprintGeneratedConstantData'); i = h['hs']+e['off']-h['chs']+HEIGHT[0]
    if struct.unpack_from('<f', b, i)[0] != np.float32(HEIGHT[1]): raise outfit.Problem('The game changed how it stores the standing height (update?). The Studio needs an update first.')
    return bytearray(b), i
folder = lambda a: outfit.PROJECTS/a/'import'
game = lambda p: '/Game/'+p[11:-7]; path = lambda g: 'M1/Content/'+g[6:]+'.uasset'; q8 = lambda n: struct.pack('<Q', nf.pid(n)); last = lambda g: g.rsplit('/', 1)[1]
def newname(a, x): return '/Game/Characters/PC/MESH/018/A/Skel/SKIN/F/Material/067/Texture/%s_Import%s_%s' % (a, mark(a), x)
def mark(a): return json.loads((folder(a)/'info.json').read_text()).get('mark', '')
def entries():
    t = iostore.game(); e = pack.header_entries(home.header()); return t, lambda p: list(e(struct.unpack_from('<Q', t.chunk_id(vt.F[p]))[0]))
def redirect(b, im, sub):
    """b's imports sub{old '/Game/..': new}: package ids in the store entry, object hashes in the file"""
    b = bytearray(b); h = zen.head(bytes(b))['hs']
    for old, new in sub.items():
        assert im.count(q8(old)) == 1, old; im = im.replace(q8(old), q8(new)); a = q8(last(old)); i = bytes(b[:h]).find(a); assert i > 0 and bytes(b[:h]).count(a) == 1, old; b[i:i+8] = q8(last(new))
    return bytes(b), im
# ---- pictures
def size(a, h, w):
    def ax(a, n): c = np.concatenate([np.zeros((1,)+a.shape[1:]), np.cumsum(a, 0, dtype=np.float64)]); e = np.linspace(0, len(a), n+1); i = np.minimum(e.astype(int), len(a)-1); f = (e-i).reshape((-1,)+(1,)*(a.ndim-1)); v = c[i]+(c[i+1]-c[i])*f; return (v[1:]-v[:-1])/(len(a)/n)
    return a.astype(np.float32) if a.shape[:2] == (h, w) else ax(ax(a.astype(np.float32), h).swapaxes(0, 1), w).swapaxes(0, 1).astype(np.float32)
def layout(n):
    """cells (x, y, w, h) of a square for n pictures, biggest first"""
    if n <= 1: return [(0, 0, 1, 1)]
    if n == 2: return [(0, 0, 1, .5), (0, .5, 1, .5)]
    if n == 3: return [(0, 0, 1, .5), (0, .5, .5, .5), (.5, .5, .5, .5)]
    k = int(np.ceil(np.sqrt(n))); return [((i % k)/k, (i//k)/k, 1/k, 1/k) for i in range(n)]
def plan(parts, mats):
    """which pictures go on which of the two materials, and where"""
    sets, area, uvs = {}, {}, {}
    for p in parts:
        for k, m in enumerate(p['mats']):
            f = p['mat'] == k
            if not f.any(): continue
            v = mats.get(m, {}); key = json.dumps([sorted(v.get('maps', {}).items()), v.get('color') if 'C' not in v.get('maps', {}) else 0]); sets.setdefault(key, m); X = p['co'][p['tri'][f]].astype(float); area[key] = area.get(key, 0)+np.linalg.norm(np.cross(X[:, 1]-X[:, 0], X[:, 2]-X[:, 0]), axis=1).sum()/2; u = p['uv'][f]; u = u-np.floor(u.mean(1, keepdims=True)+1e-6); uvs.setdefault(key, []).append(u.reshape(-1, 2)); p.setdefault('set', {})[k] = key
    ks = sorted(sets, key=lambda k: -area[k]); A, B = [ks[0]], ks[1:] or [ks[0]]
    while len(B) > 4 and len(A) < len(B)-1: A.append(B.pop(1))
    if len(B) > 1 and len(ks) == 2: pass
    out = {}
    for piece, L in ((1, A), (2, B)):
        for k, c in zip(L, layout(len(L))):
            u = np.concatenate(uvs[k]); lo, hi = np.floor(np.percentile(u, .2, 0)+.02), np.ceil(np.percentile(u, 99.8, 0)-.02); rep = np.clip(hi-lo, 1, 4).astype(int); out.setdefault(k, (piece, c, lo.tolist(), rep.tolist(), sets[k]))
    return out, [A, B]
PAD = 6/2048
def place(p, P):
    """texture positions of a piece on the new pictures, and which material each triangle uses (1 or 2)"""
    uv = p['uv'].astype(np.float64).copy(); uv -= np.floor(uv.mean(1, keepdims=True)+1e-6); uv[..., 1] = 1-uv[..., 1]; sec = np.ones(len(uv), int)
    for k, key in p['set'].items():
        f = p['mat'] == k; s, (x, y, w, h), lo, rep, _ = P[key]; lo = np.array([lo[0], 1-lo[1]-rep[1]]); u = np.clip((uv[f]-lo)/rep, 0, 1); one = w == h == 1; pad = 0 if one else PAD; uv[f] = np.array([x+pad, y+pad])+u*np.array([w-2*pad, h-2*pad]); sec[f] = s
    return uv.astype(np.float32), sec
def green_up(n):
    """True when a normal map is OpenGL style (green points up); the game wants green down"""
    a = n[::2, ::2, :2].astype(np.float32)/127.5-1; z = np.sqrt(np.maximum(1-(a**2).sum(-1), .05)); p, q = a[..., 0]/z, a[..., 1]/z; dp = np.diff(p, axis=0)[:, :-1]; dq = np.diff(q, axis=1)[:-1]; return float(np.abs(dp+dq).mean()) < float(np.abs(dp-dq).mean())*.98
def job(j):
    d, part, x, cells = j; d = pathlib.Path(d); outfit.PROJECTS = d.parents[1]; s = 1024 if x == 'ID' else 2048; ch = dict(C=4, N=2, P=3, ID=3)[x]; out = np.zeros((s, s, ch), np.float32); out[...] = dict(C=[128, 128, 128, 255], N=[127.5, 127.5], P=[255, 160, 0], ID=[255, 0, 0])[x]; note = ''
    for m, (cx, cy, w, h), rep in cells:
        load = lambda k: np.load(d/m['npy'][k]) if k in m['npy'] else None; X, Y, W, H = round(cx*s), round(cy*s), round(w*s), round(h*s); pad = 0 if w == h == 1 else round(PAD*s); hh, ww = H-2*pad, W-2*pad
        def get(a, c): a = a[..., :c] if a.shape[-1] >= c else np.repeat(a[..., :1], c, -1); a = np.tile(a, (rep[1], rep[0], 1)) if max(rep) > 1 else a; return size(a, hh, ww)
        one = lambda k, v: get(load(k), 1) if load(k) is not None else np.full((hh, ww, 1), v, np.float32); rgb = get(load('C'), 3) if load('C') is not None else np.broadcast_to(np.array([255*max(v, 0)**(1/2.2) for v in m['color']], np.float32), (hh, ww, 3))
        if x == 'C':
            al = np.full((hh, ww, 1), 255, np.float32)
            if m.get('cut'):
                if 'A' in m['npy']: a = load('A'); al = get(a[..., 3:4] if m['cut'] == 'own' and a.shape[-1] == 4 else a[..., :1], 1)
                elif load('C') is not None and load('C').shape[-1] == 4: al = get(load('C')[..., 3:4], 1)
            c = np.concatenate([rgb, al], 2)
        elif x == 'N':
            a = load('N')
            if a is None: c = np.full((hh, ww, 2), 127.5, np.float32)
            else:
                up = green_up(a[..., :3]); c = get(a[..., :3], 2).copy(); note = 'normal map: green '+('up, turned over' if up else 'down, fits')
                if up: c[..., 1] = 255-c[..., 1]
        elif x == 'P': c = np.concatenate([one('AO', 255), one('R', 255*m['rough']), one('M', 255*m['metal'] if not m['npy'] else 0)], 2)
        else: me = one('M', 0)[..., 0] > 110; r = rgb; red = (r[..., 0] > r[..., 1]*1.7) & ~me; dark = (r.max(-1) < 75) & ~red & ~me; c = np.stack([255.*(~me & ~red & ~dark), 255.*(me | dark), 255.*(red | dark)], 2)
        out[Y:Y+H, X:X+W] = np.pad(c, ((pad, pad), (pad, pad), (0, 0)), 'edge')
    a = json.load(open(d/'info.json'))['asset']; u, k = vt.raw(TPL % x); u, k = vtmake.fill(u, k, out, K[x]); (d/'extra'/('%s_%s.uasset' % (x, part))).write_bytes(nf.rename(u, newname(a, part+'_'+x))); (d/'extra'/('%s_%s.ubulk' % (x, part))).write_bytes(k)
    return part, x, note
def pictures(d):
    """run as its own program: import folder -> extra/ with 8 pictures and 3 materials"""
    from concurrent.futures import ProcessPoolExecutor
    d = pathlib.Path(d); outfit.PROJECTS = d.parents[1]; I = json.load(open(d/'info.json')); a = I['asset']; (d/'extra').mkdir(exist_ok=True); files = sorted({f for v in I['sets'].values() for f in v['maps'].values()}); npy = {f: 'pic%d.npy' % i for i, f in enumerate(files)}
    if files: (d/'pics.json').write_text(json.dumps([(f, str(d/n)) for f, n in npy.items()])); outfit.run_blender(['--python', outfit.HERE/'bl_pics.py', '--', d/'pics.json'], 'PICS_OK', d)
    jobs = [(str(d), 'AB'[i], x, [(dict(I['sets'][k], npy={q: npy[f] for q, f in I['sets'][k]['maps'].items()}), c, I['plan'][k][3] if k in I['plan'] else [1, 1]) for k, c in zip(L, layout(len(L)))]) for i, L in enumerate(I['order']) for x in K]
    with ProcessPoolExecutor(4) as e: [print('  picture', *r) for r in e.map(job, jobs)]
    t, ent = entries(); S = lambda e: dict(ec=e[0], bc=e[1], im=e[2].hex(), sh=e[3].hex()); cid = lambda p: t.chunk_id(vt.F[p]); man = []
    def add(tpl, new, u, k, e, name):
        c = q8(new); (d/'extra'/(name+'.uasset')).write_bytes(u); man.append(dict(path=path(new), id=(c+cid(tpl)[8:]).hex(), file=name+'.uasset', store=S(e)))
        if k is not None: (d/'extra'/(name+'.ubulk')).write_bytes(k); man.append(dict(path=path(new)[:-7]+'.ubulk', id=(c+cid(tpl[:-7]+'.ubulk')[8:]).hex(), file=name+'.ubulk'))
    for p in 'AB':
        for x in K: r = lambda e: (d/'extra'/('%s_%s.%s' % (x, p, e))).read_bytes(); add(TPL % x, newname(a, p+'_'+x), r('uasset'), r('ubulk'), ent(TPL % x), '%s_%s' % (x, p))
        o = MAT+SRC+'A_Part%s_MI.uasset' % p; e = ent(o); b, e[2] = redirect(t.read(vt.F[o], vt.dec), e[2], {game((TPL % x).replace('PartA', 'Part'+p)): newname(a, p+'_'+x) for x in K}); add(o, newname(a, p+'_MI'), nf.rename(b, newname(a, p+'_MI')), None, e, 'MI_'+p)
    import cleanskin
    (pk,), (bk,) = cleanskin.files(); sn = newname(a, 'Skin_N'); add(pk[0], sn, nf.rename(pk[2], sn), bk[2], list(pk[3]), 'Skin_N'); o = SKINMI; e = ent(o); b, e[2] = redirect(t.read(vt.F[o], vt.dec), e[2], {game(pk[0]): sn}); add(o, newname(a, 'Skin_MI'), nf.rename(b, newname(a, 'Skin_MI')), None, e, 'MI_Skin')
    if I['shoes']:   # wear.private gives this file its own name when the import is not on 067
        o = 'M1/Content/Characters/PC/AnimBP/Sec/F/BP_Sec_%s.uasset' % SRC; b, i = height(t.read(vt.F[o], vt.dec)); struct.pack_into('<f', b, i, 0.); (d/'extra'/'feet.uasset').write_bytes(bytes(b)); man.append(dict(path=o, id=cid(o).hex(), file='feet.uasset', store=S(ent(o))))
    json.dump(man, open(d/'extra'/'files.json', 'w'), indent=1)
    for n in list(npy.values())+['pics.json']: (d/n).unlink(missing_ok=True)
    print('PICTURES_OK', len(man), 'files')
# ---- project
def scan(file, d):
    d = pathlib.Path(d); d.mkdir(parents=True, exist_ok=True); f = pathlib.Path(file)
    if not f.is_file(): raise outfit.Problem('This file does not exist: %s' % file)
    outfit.run_blender(['--disable-autoexec']+([f] if f.suffix.lower() == '.blend' else [])+['--python', outfit.HERE/'bl_scan.py', '--', f, d], 'SCAN_OK', d); s = importer.Scan(d/'scan.npz'); return s, importer.guess(s)
def make(asset, s, body, kinds, say=lambda t: None):
    """kinds {mesh key: how to fit}: fits everything and writes the project"""
    import wear
    if not wear.dress(asset): raise outfit.Problem('Pick an outfit of one of the 15 girls the Studio knows first.')
    log = []; put = lambda t: (log.append(t), say(t)); M = {m['key']: m for m in s.info['meshes']}; F = importer.Fit(s, body, put, [k for k, v in kinds.items() if v in ('tight', 'shoes')]); parts = []
    for k, v in kinds.items(): say('Fitting %s…' % M[k]['name']); parts.append(F.piece(M[k], v))
    shoes = [p for p in parts if p['kind'] in ('tight', 'shoes') and p['co'][:, 2].min() < 3]; skin = F.feet(shoes) if shoes else None; P = F.q['P'] if skin is None else skin; hide = importer.hidden(F.q, parts, P)
    if shoes and skin is None: hide |= P[:, 2] < 15
    pl, order = plan(parts, s.info['mats']); d = folder(asset); d.mkdir(parents=True, exist_ok=True); R = dict(skin=P, hide=hide); sets = {k: dict(s.info['mats'].get(v[4], {}), name=v[4]) for k, v in pl.items()}
    for v in sets.values(): v.setdefault('maps', {}); v.setdefault('color', [.8]*3); v.setdefault('rough', .6); v.setdefault('metal', 0.)
    tight = []
    for i, p in enumerate(parts):
        uv, sec = place(p, pl)
        for k in ('co', 'tri', 'nor', 'bi', 'bw'): R['p%d_%s' % (i, k)] = p[k]
        R['p%d_uv' % i] = uv; R['p%d_sec' % i] = sec
    t = d/'saving.npz'; np.savez_compressed(t, **R); t.replace(d/'parts.npz'); (d/'info.json').write_text(json.dumps(dict(asset=asset, mark=os.urandom(3).hex(), file=s.info['file'], parts=[dict(name=p['name'], kind=p['kind']) for p in parts], shoes=bool(shoes), sets=sets, plan=pl, order=order, log=log), indent=1)); return log
def make_pictures(asset):
    r = subprocess.run([sys.executable, '-X', 'utf8', str(outfit.HERE/'impbuild.py'), str(folder(asset))], capture_output=True, text=True, encoding='utf8', errors='replace', creationflags=0x08000000)
    if 'PICTURES_OK' not in r.stdout: raise outfit.Problem('The textures could not be made: '+(re.findall(r'PROBLEM: (.*)', r.stdout) or [(r.stderr or r.stdout)[-400:]])[0])
    return r.stdout
def load(asset):
    d = folder(asset)
    if not (d/'parts.npz').exists(): raise outfit.Problem('Nothing was imported into this outfit yet. Click "Import outfit" first.')
    with np.load(d/'parts.npz') as z: Z = {k: z[k] for k in z}
    I = json.loads((d/'info.json').read_text()); return I, Z
def base(): return dict(np.load(importer.basefile('base')))
def morph(asset, pos):
    import shape
    return shape.to('PC_018', pos, asset[:6]) if asset[:6] != 'PC_018' else np.zeros_like(pos)
def covered(E, keep):
    """which triangles of the skin stay hidden when only the pieces in keep are left (numbers of the original pieces)"""
    I, Z = load(E['asset']); al = {i+1 for i in range(len(I['parts']))}
    if keep >= al: return E['hid']
    P = Z['skin'] if any(I['parts'][i-1]['kind'] == 'shoes' for i in keep & al) or not I['shoes'] else base()['pos'][:len(Z['skin'])]; q = np.load(importer.basefile('body')); parts = [dict(kind=I['parts'][i-1]['kind'], co=Z['p%d_co' % (i-1)], tri=Z['p%d_tri' % (i-1)]) for i in sorted(keep & al)]
    h = importer.hidden(q, parts, P) if parts else np.zeros(len(P), bool); h &= Z['hide']
    if any(x['kind'] == 'shoes' for x in parts) and np.array_equal(P, q['P']): h |= Z['hide'] & (P[:, 2] < 15)   # closed shoes
    r = E['hid'].copy(); s = E['tp'] == 0; r[s] &= h[E['tri'][s]].all(1); return r
def hanging(E, st, co, tri, tp):
    """pieces that get dress physics: loose cloth that hangs below the hips, unless the user switched it off -> [(piece, its points, its triangles)]"""
    import swing
    out = []
    for p in st['pieces']:
        if p['kind'] != 'loose': continue
        t = tri[tp == p['id']]
        if not len(t): continue
        v, i = np.unique(t, return_inverse=True); i = i.reshape(-1, 3)
        if swing.hangs(co[v], i): out.append((p, v, i))
    return out
def feet(pk, G, ball):
    """067's physics file (with the height for shoes, when the import has them) + the blocks for the chains"""
    import rig
    o = rig.SECFILE; t, ent = entries(); mk = lambda b: rig.physics(b, G, ball); out = [(p, c, mk(b) if p == o else b, e) for p, c, b, e in pk]
    return out if any(p == o for p, *_ in out) else out+[(o, t.chunk_id(vt.F[o]), mk(t.read(vt.F[o], vt.dec)), tuple(ent(o)))]
def automatic(E, st, co, tri, tp, bi, bw):
    """the chains the Studio lays through hanging cloth by itself -> [dict like rig.assign()], changed weights. New bones get numbers rig.CODE+(1800+chain)*32+joint"""
    import rig, swing
    S = [x for x in hanging(E, st, co, tri, tp) if x[0].get('swing') is not False]; R = []
    if S:
        P = [(co[v], i) for _, v, i in S]; C, G = swing.chains(P, np.array([0., 0., 0.])); bi, bw = bi.astype(np.int64), bw.copy()
        R = [dict(id=1800+k, feel=st['feel'], at='hips', parent='Bn_Socket_Pelvis', names=c['names'], M=c['M'], first=c['names'][1], joints=len(c['names'])-1) for k, c in enumerate(C)]
        if C:
            for (_, v, _), (q, w) in zip(S, swing.weights(P, [(bi[v], bw[v]) for _, v, _ in S], C, G, [rig.CODE+r['id']*32 for r in R])): bi[v], bw[v] = q, w
    return R, bi, bw, [p['id'] for p, _, _ in S]
def build(asset, sl=None, say=lambda t: None, slot=None, out=None):
    """sl: slider values. Everything else comes from the saved edit -> name of the finished mod, notes, model"""
    import edit, wear
    d = folder(asset); b = base(); info = json.loads(str(b['info'])); t, ent = entries(); src = t.read(vt.F[MESH()], vt.dec); L = mesh.lods(src); E, st = edit.current(asset, 'import'); st = edit.seen(st)
    if not np.array_equal(L[0]['pos'], b['pos']): raise outfit.Problem('The game changed the body the Studio builds on (update?). The Studio needs an update first.')
    import rig, skel, swing
    X = edit.expand(E, st, sl); co, tri = X['co'], X['tri']; say('Making the dress swing…'); R, bi, bw, _ = automatic(E, st, co, tri, X['tp'], X['bi'], X['bw']); N, par, q, w, x, _ = skel.skeleton(src)
    own = [c for c in st['chains'] if (X['bi'][X['own']]//1 >= rig.CODE+c['id']*32).any() and ((X['bi'][X['own']]-rig.CODE)//32 == c['id']).any()]; R = R+rig.assign(own, list(N)+[n for r in R for n in r['names']])
    if R:   # new bone chains through the hanging cloth
        whole = edit.final(E, edit.start(E), sl)[0][np.unique(E['tri'][E['tp'] == 0])]; ball = swing.hipball(whole.astype(float), R, skel.globals_(par, q, w, x)[N.index(swing.PELVIS)]); src, num = rig.bones(src, SRC, R); L = mesh.lods(src); m = bi >= rig.CODE; bi = bi.astype(np.int64); bi[m] = [num[int(x)] for x in bi[m]]
    z = dict(co=co.astype(np.float32), vid=(X['vid']+1).astype(np.int32), bi=bi.astype(np.int32), bw=bw.astype(np.float32), tri=tri.astype(np.int32), sec=X['sec'].astype(np.int32), luv=X['uv'][tri].astype(np.float32), lnor=X['nor'][tri].astype(np.float32), **{k: b[k] for k in b if k.startswith(('near', 'nw'))}); z = edit.join(z); z['ltan'] = tangents(z)
    say('Making the lower detail levels…'); x, rep = outfit.apply(src, z, info, outfit.simplifier(z, info, d, L)); e = ent(MESH()); x, e[2] = redirect(x, e[2], {game(MAT+SRC+'A_PartA_MI.uasset'): newname(asset, 'A_MI'), game(MAT+SRC+'A_PartB_MI.uasset'): newname(asset, 'B_MI'), game(SKINMI): newname(asset, 'Skin_MI')}); slot = slot or asset; pk, bk = outfit.extras(d); own = newname(asset, 'Skin_MI')
    if st['stand'] == 'bare' or st['stand'] == 'auto' and rig.stands(co, tri): pk = [p for p in pk if '/BP_Sec_' not in p[0]]   # barefoot: the game's own standing height
    elif not any('/BP_Sec_' in p[0] for p in pk): o = rig.SECFILE; pk = pk+[(o, t.chunk_id(vt.F[o]), rig.lowered(t.read(vt.F[o], vt.dec), False), tuple(ent(o)))]
    pk = feet(pk, rig.groups(R), ball) if R else pk
    if slot[:6] == 'PC_018' and slot == SRC: _, p, i, _ = outfit.read(slot)
    elif slot[:6] == 'PC_018': p, i, x, e, pk, bk = wear.identity(x, e, None, 'PC_018', slot, pk, bk)
    else: p, i, x, e, pk, bk = wear.identity(x, e, own, slot[:6], slot, pk, bk)
    X = mesh.lods(x); assert len(X) == len(L); say('Writing the mod…'); od = outfit.PROJECTS/asset/'mod'; od.mkdir(parents=True, exist_ok=True); o = out or od/('import_'+asset if slot == asset else 'wear_%s_from_%s_import' % (slot, asset)); pack.write(o, [(p, t.chunk_id(i), x, tuple(e))]+pk, bulk=bk); m = iostore.Toc(o); assert m.read(m.files()[p], None) == x
    for k in ('new.npz', 'lods.npz'): (d/k).unlink(missing_ok=True)
    return o, ['%d triangles, detail levels %s' % (len(z['tri']), ', '.join(str(l['nidx']//3) for l in X))]+[r for r in rep if r.startswith('NOTE')], x
MESH = lambda: outfit.files()[0][SRC]
def tangents(z):
    """direction of the texture on every corner, shared between corners with the same point and texture position (Blender's rules)"""
    f = np.array([1, -1, 1.]); X = z['co'].astype(float)[z['tri']]*f; u = z['luv'][:, :, 0].astype(float)*[1, -1]; N = z['lnor'].astype(float)*f; a, b = X[:, 1]-X[:, 0], X[:, 2]-X[:, 0]; p, q = u[:, 1]-u[:, 0], u[:, 2]-u[:, 0]; det = p[:, 0]*q[:, 1]-p[:, 1]*q[:, 0]; s = np.where(det < 0, -1., 1.); t = (a*q[:, 1:]-b*p[:, 1:])*s[:, None]; t /= np.linalg.norm(t, axis=1, keepdims=True)+1e-12; c = np.repeat(t[:, None], 3, 1); c -= N*(c*N).sum(2, keepdims=True)
    key = np.c_[z['tri'].ravel(), np.round(z['luv'][:, :, 0].reshape(-1, 2)*4096), np.repeat(s, 3), np.round(N.reshape(-1, 3)*4)].astype(int); _, i = np.unique(key, axis=0, return_inverse=True); i = i.ravel(); S = np.stack([np.bincount(i, c.reshape(-1, 3)[:, k]) for k in range(3)], 1)[i]; S -= N.reshape(-1, 3)*(S*N.reshape(-1, 3)).sum(1, keepdims=True); l = np.linalg.norm(S, axis=1, keepdims=True); S = np.where(l > 1e-6, S/np.maximum(l, 1e-9), [1, 0, 0]); return np.concatenate([S*f, np.repeat(s, 3)[:, None]], 1).reshape(-1, 3, 4).astype(np.float32)
if __name__ == '__main__':
    try: pictures(sys.argv[1])
    except outfit.Problem as e: print('PROBLEM:', e)
