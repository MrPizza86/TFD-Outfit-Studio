"""Textured view of the Studio: which picture sits where on the model. Only for looking, never written into a mod."""
import functools, json, re, struct
import numpy as np
import home, iostore, outfit, pack, vt, impbuild
PICS = {}; IDS = {}
def ids():
    if not IDS:
        t = iostore.game()
        for p, i in vt.F.items():
            if p.endswith('.uasset') and '/PC/' in p: IDS[t.chunk_id(i)[:8]] = p
        IDS['toc'] = t; IDS['store'] = pack.header_entries(home.header())
    return IDS
@functools.lru_cache(20000)
def imports(p):
    I = ids(); m = bytes(I['store'](struct.unpack_from('<Q', I['toc'].chunk_id(vt.F[p]))[0])[2]); return [q for q in (I.get(m[k:k+8]) for k in range(0, len(m), 8)) if q]
name = lambda p: p.rsplit('/', 1)[1][:-7]
def picture(k):
    """colour picture (.ubulk bytes) at 1024 or smaller, None when the layout is unknown"""
    for side in (32, 16, 8, 4):
        for kind, z in (('DXT1', vt.T**2//2), ('DXT5', vt.T**2)):
            n = []; s = side
            while s >= 1: n.append(s*s); s //= 2
            if 0 <= len(k)-sum(4+c*z for c in n[:3]) < 60*z and len(k) > 4+n[0]*z:
                if len(k) >= 4+(n[0]*4)*z: continue
                off = 4; s = side; j = 0
                while s > 8: off += n[j]*z+4; j += 1; s //= 2
                return vt.level(k, off, s*s, s, kind).clip(0, 255).astype('u1')
    return None
def shown(a, src, p):
    """the picture an outfit shows for p: the user's own one when it was replaced"""
    import pics
    m = pics.changed(a, src).get(p)
    if not m: return game_picture(p)
    k = p+'?'+m
    if k not in PICS: PICS[k] = picture(pics.raw(a, src, p)[1])
    return PICS[k]
def game_picture(p):
    if p not in PICS:
        u = p[:-7]+'.ubulk'; PICS[p] = picture(iostore.game().read(vt.F[u], vt.dec)) if u in vt.F else None
        while len(PICS) > 40: PICS.pop(next(iter(PICS)))
    return PICS[p]
def materials(a):
    """last word of the material's name -> its colour picture"""
    r = {}
    for m in imports(outfit.files()[0][a]):
        if '/Material' not in m: continue
        c = next((q for q in imports(m) if re.search(r'_(C|BC|D)$', name(q))), None); k = re.sub(r'(?i)_m[il]$', '', name(m)).rsplit('_', 1)[-1].lower()
        if c: r.setdefault(k, c)
    return r
HEAD, BACK = np.array([0, -.323, 160.588]), np.array([0, .44, 120.08])   # where head models hang: most on the head bone, some (own skeleton "EX") on the upper back
def hangs_on(a): return 'back' if any(name(q) == 'PC_EX_HEAD_Skeleton' for q in imports(outfit.files()[0][a])) else 'head'
def around(a):
    """what she looks like around the open model, only for looking: her face, and her standard hair (for clothes) or standard clothes (for a head)"""
    import mesh
    A = outfit.files()[0]; f = {re.sub(r'.*/', '', p): p for p in vt.F if '/MESH/%s/' % a[3:6] in p and re.search(r'PC_\d+_A_Face_(Adv_)?000\.uasset$', p)}; g = iostore.game(); head = outfit.is_head(a); at = (BACK if hangs_on(a) == 'back' else HEAD) if head else np.zeros(3); P, N, U, I, G, pics = [], [], [], [], [], []; o = first = 0
    todo = [(p, np.zeros(3), 0) for p in sorted(f.values(), key=lambda p: '_Adv_' in p)[:1]]; other = a[:6]+('_A_VAR_BODY_000' if head else '_A_VAR_HEAD_000')
    if other in A: todo.append((A[other], np.zeros(3) if head else (BACK if hangs_on(other) == 'back' else HEAD), 1 if not head else 2))
    for p, move, lod in todo:
        b = g.read(vt.F[p], vt.dec); L, _, _, _, sec = outfit.model(b); l = L[min(lod, len(L)-1)]; ix = np.asarray(l['idx']).reshape(-1, 3).astype(np.int64); q = np.frombuffer(b, 'i1', l['nverts']*8, l['o_tan']).reshape(-1, 8)[:, 4:8]; M = [m for m in imports(p) if '/Material' in m or '_M' in name(m)]
        P.append(l['pos']+move-at); N.append(q); U.append(l['uv'][:, 0])
        for s in sec(l):
            n = s['label'].lower(); face = p in f.values()
            if face and re.search('teeth|occ|lash|brow|tear', n): continue
            t = ix[s['base']:s['base']+s['tris']]; tex = -1
            if face:
                w = 'eye' if 'eye' in n else 'face'; m = next((m for m in M if re.search(w+r'(s|ball)?(_000)?_m[il]$', name(m).lower())), None); c = next((x for x in imports(m) if re.search(r'_(C|BC|D)$', name(x))), None) if m else None; x = game_picture(c) if c else None
                if x is not None: tex = len(pics); pics.append(x[::2, ::2])
            if face and w == 'eye' and tex < 0:   # the game paints eyes with a formula, not a picture: iris and pupil by how far a spot is from the front
                c = l['pos'][t].mean(1); near = np.zeros(len(t), int)
                for sd in (1, -1):
                    k = c[:, 0]*sd > 0
                    if k.any(): e = l['pos'][np.unique(t[k])]; m = (e.min(0)+e.max(0))/2; v = c[k]-m; a = np.degrees(np.arccos(np.clip(v[:, 1]/(np.linalg.norm(v, axis=1)+1e-9), -1, 1))); near[k] = np.where(a < 13, 2, np.where(a < 29, 1, 0))
                for j, col in enumerate(([.86, .85, .84], [.33, .42, .46], [.03, .03, .04])):
                    if (near == j).any(): I.append(t[near == j]+o); G.append(dict(first=first, count=int((near == j).sum()*3), tex=-1, col=col)); first += int((near == j).sum()*3)
                continue
            I.append(t+o); G.append(dict(first=first, count=int(t.size), tex=tex, col=[.80, .74, .71] if face or re.search('skin|_body$', n) else [.30, .28, .28] if not head else [.27, .30, .35])); first += t.size
        o += l['nverts']
    h = json.dumps(dict(groups=G, nverts=o, nidx=int(first), tex=[[p.shape[1], p.shape[0]] for p in pics])).encode(); h += b' '*(-len(h) % 4); cat = lambda X, t, d: np.concatenate(X).astype(t).tobytes() if X else b''
    return struct.pack('<I', len(h))+h+cat(P, '<f4', 3)+cat(N, 'i1', 4)+cat(U, '<f4', 2)+cat(I, '<u4', 3)+b''.join(np.ascontiguousarray(p).tobytes() for p in pics)
def of(E):
    """texture positions of every base point, which picture each material shows, the pictures"""
    pics, at, use = [], {}, {}
    def add(key, x):
        if x is not None and key not in at: at[key] = len(pics); pics.append(x)
        return at.get(key, -1)
    if E['src'] == 'import':
        d = impbuild.folder(E['asset'])/'extra'; s = materials(impbuild.SRC).get('body'); use[0] = add(s, game_picture(s)) if s else -1
        for i, p in enumerate('AB', 1): f = d/('C_%s.ubulk' % p); use[i] = add(p, picture(f.read_bytes()) if f.exists() else None)
    else:
        M = materials(E['asset'])
        import mats, mesh, wear
        L0 = outfit.read(E['asset'])[3]; own = mats.of_outfit(E['asset']); num = [s['material'] for s in mesh.lods(L0)[0]['sections']]
        for i, s in enumerate(E['info']['sections']): w = re.split(r'[_ ]', re.sub(r'(?i)_cloth$', '', s['label'].replace(' (cloth)', '')))[-1].lower(); p = (mats.picture(own[num[i]]) if i < len(num) and num[i] < len(own) else None) or M.get('body' if w == 'skin' else w); use[i] = add(p, shown(E['asset'], E['src'], p)) if p else -1
    if E.get('slot'): p = mats.picture(E['slot']); use[len(use)] = add(p, game_picture(p)) if p else -1
    h = json.dumps(dict(use=[use[i] for i in range(len(use))], tex=[[p.shape[1], p.shape[0]] for p in pics])).encode(); h += b' '*(-len(h) % 4)
    return struct.pack('<I', len(h))+h+E['uv'][:, 0].astype('<f4').tobytes()+b''.join(p.tobytes() for p in pics)
