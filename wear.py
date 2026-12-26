"""One girl's outfit on another girl. All girls share one skeleton with the main bones in the same places, so an outfit needs three things:
the other girl's shape (body-to-body map from shape.py), her skin, and the name of the outfit it takes the place of.
Swing physics and standing height live in a file the MODEL points to, so they come along by themselves."""
import collections, functools, hashlib, json, re, struct
import numpy as np
import home, impbuild, iostore, look, mats, mesh, newfile as nf, outfit, shape, skel, vt, zen
import girl as girlfacts
MI = re.compile(r'(?i)_m[il]\d?$'); SKINS = {}
def dress(a): return bool(re.match(r'PC_\d+_A_(F|AGT)_BODY_\d+$', a)) and a[:6] in shape.girls()
def tint(m):
    """colour picture of a material"""
    return next((q for q in look.imports(m) if re.search(r'_C$', look.name(q))), None)
def skins():
    """{girl: [her normal skin material, her skin's colour picture]}"""
    if SKINS: return SKINS
    FILE = home.here()/'skins.json'
    if FILE.exists():
        d = json.loads(FILE.read_text())
        if set(d) == set(shape.girls()) and all(m in vt.F and c in vt.F for m, c in d.values()): SKINS.update(d); return SKINS
    A = outfit.files()[0]; d = {}
    for g in shape.girls():
        c = next(tint(m) for m in look.imports(A[g+'_A_F_BODY_067']) if MI.search(look.name(m)) and re.search('(?i)body_mi$', look.name(m)) and 'Part' not in look.name(m)); n = collections.Counter()
        for a, p in A.items():
            if a[:6] == g and dress(a): n.update({m for m in look.imports(p) if MI.search(look.name(m)) and tint(m) == c})
        own = lambda m: bool(re.search(r'(?i)_F_\d{3}|AGT|_\d{3}A_', look.name(m))); d[g] = [min(n, key=lambda m: (own(m), -n[m], m)), c]
    FILE.write_text(json.dumps(d, indent=1)); SKINS.update(d); return SKINS
def skin_of(a):
    """the skin material an outfit uses, None when it shows no skin (or it cannot be told)"""
    im = [m for m in look.imports(outfit.files()[0][a]) if MI.search(look.name(m))]; c = skins()[a[:6]][1]; r = [m for m in im if tint(m) == c]
    P = {q for q in look.imports(skins()[a[:6]][0]) if look.name(q).endswith('_P')}; r = r or [m for m in im if P & set(look.imports(m))]   # own skin colour (paint, tattoo), same skin otherwise
    r = r or [m for m in im if re.search(r'(?i)(body|skin|sikn|body_000)_m[il]\d?$', look.name(m)) and not re.search('(?i)part|glass|cloth|seethrough', look.name(m))]
    if r: return r[0]
    b = outfit.read(a)[3]; l = mesh.lods(b)[0]; M = mats.of_outfit(a); h = mats.skin_pieces(a[:6], l, [s['label'] for s in outfit.model(b)[4](l)], M); return M[l['sections'][h[0]]['material']] if h else None   # a material whose name does not say what it is (Luna 022): the one on the skin itself
def private(x, im, pk, bk):
    """a mod may bring changed copies of game files (materials, height). Used on another outfit they get a name of their own, so the original outfit stays as it is"""
    out = []
    for p, c, b, e in pk:
        if vt.F.get(p, 1 << 40) >= 1 << 40: out.append((p, c, b, e)); continue   # not a file of the game: it has a name of its own already
        old = '/Game/'+p[11:-7]
        if im.count(impbuild.q8(old)) != 1: continue    # nothing in this model uses it
        new = '%s_Mod%s' % (old, hashlib.sha1(b).hexdigest()[:8]); im = im.replace(impbuild.q8(old), impbuild.q8(new)); out.append((impbuild.path(new), impbuild.q8(new)+bytes(c)[8:], package_name(b, new), e))
    ok = {p[:-7] for p, *_ in out}; return im, out, [k for k in bk if k[0][:-6] in ok]
def package_name(b, new):
    """same file under another package name; the things inside keep their names"""
    h = zen.head(b); A, end = zen.names_raw(b); i = h['name'][0]; L = [(new, nf.nameh(new)) if k == i else v for k, v in enumerate(A)]; enc = [n.encode() for n, _ in L]; o = zen.namepos(b)
    blk = struct.pack('<IIQ', len(L), sum(map(len, enc)), 0xC1640000)+b''.join(v for _, v in L)+b''.join(struct.pack('>H', len(e)) for e in enc)+b''.join(enc); d = o+len(blk)-end; r = bytearray(b[:o]+blk+b[end:]); struct.pack_into('<I', r, 4, h['hs']+d); struct.pack_into('<5i', r, 24, *[v+d for v in h['off']]); return bytes(r)
def identity(x, e, skin, girl, slot, pk=(), bk=(), own=None, src='PC_018'):
    """finished model -> the same model with girl's skin, in the place of outfit slot. skin: '/Game/..' name of its skin material now"""
    e = list(e); new = impbuild.game(skins()[girl][0])
    if skin and skin != new: x, e[2] = impbuild.redirect(x, e[2], {skin: new})
    x = close(x, girl, own)[0] if girl != 'PC_018' or not skin or '_Import' not in skin else x; x = rejoin(x, src, girl, slot, own); _, p, i, dst = outfit.read(slot); e[2], pk, bk = private(x, e[2], list(pk), list(bk))
    if girl != src: x, e[2], pk, _ = girlfacts.fit(x, e[2], pk, src, girl, slothead(slot))
    return p, i, (x if zen.names_raw(x)[0][zen.head(x)['name'][0]] == zen.names_raw(dst)[0][zen.head(dst)['name'][0]] else zen.retarget(x, dst)), tuple(e), pk, bk
@functools.lru_cache(32)
def neck(girl):
    """points of the open edge of her skin at the neck, where her head starts"""
    b = outfit.read(girl+'_A_F_BODY_067')[3]; l = mesh.lods(b)[0]; s = max(l['sections'], key=lambda s: s['tris']); t = l['idx'][s['base']:s['base']+s['tris']*3].reshape(-1, 3).astype(int); u, f, w = np.unique(np.round(l['pos'], 2), axis=0, return_index=True, return_inverse=True); w = w.ravel()
    e = np.sort(np.concatenate([w[t[:, [0, 1]]], w[t[:, [1, 2]]], w[t[:, [2, 0]]]]), 1); q, c = np.unique(e, axis=0, return_counts=True); i = np.unique(q[c == 1]); p = l['pos'][f[i]]; return p[p[:, 2] > 135]
def close(b, girl, own=None):
    """moved skin ends exactly on her neck edge (it is off by less than 1 mm before) -> bytes, how many points"""
    E = neck(girl); _, _, _, _, sec = outfit.model(b); o = bytearray(b); n = 0
    for l in mesh.lods(b):
        P = l['pos'].copy(); i = np.nonzero(shape.skin_points(l, sec(l), own) & (P[:, 2] > 135))[0]
        if not len(i): continue
        d = np.linalg.norm(P[i][:, None]-E[None], axis=2); k = d.argmin(1); m = d[np.arange(len(i)), k] < .1; P[i[m]] = E[k[m]]; n += int(m.sum()); outfit.put(o, l['o_pos'], P.astype('<f4'))
    return bytes(o), n
HEADS = ('', 'Adv_')   # every girl has two head models (neck and top of the chest included): same shape, but they follow different bones. Older outfits fit the first, newer ones (067...) the second
@functools.lru_cache(64)
def headedge(girl, kind):
    """lower edge of her head model, where the body starts -> (points, {bone: weight} of each, parent of every bone) or None"""
    f = next((p for p in vt.F if p.endswith('/%s_A_Face_%s000.uasset' % (girl, kind))), None)
    if not f: return None
    b = iostore.game().read(vt.F[f], vt.dec); l = mesh.lods(b)[0]; s = l['sections'][0]; E = openedge(l['pos'], l['idx'][s['base']:s['base']+s['tris']*3].reshape(-1, 3).astype(int)); E = E[E[:, 2] < 152]; names, par = skel.skeleton(b)[:2]; g = outfit.bones_of(l); W = []
    for e in E:
        i = ((l['pos']-e)**2).sum(1).argmin(); w = {}
        for q, v in zip(g[i], l['bw'][i]):
            if v > 0: w[names[q]] = w.get(names[q], 0)+float(v)
        W.append(w)
    return E, W, {n: names[k] if k >= 0 else None for n, k in zip(names, par)}
def openedge(P, t):
    """points on the open edges of a surface"""
    _, f, w = np.unique(np.round(P, 2), axis=0, return_index=True, return_inverse=True); w = w.ravel(); t = w[t]; t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]; e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1); u, c = np.unique(e, axis=0, return_counts=True); return P[f[np.unique(u[c == 1])]]
def headkind(b, girl, own=None):
    """which of the two head models a body belongs to: the one that follows the same bones along the seam -> (kind, how far off, 0..2) or None when the skin does not reach the head"""
    l = mesh.lods(b)[0]; sk = np.nonzero(shape.skin_points(l, outfit.model(b)[4](l), own))[0]; g = outfit.bones_of(l); N = skel.skeleton(b)[0]; r = []
    for k in HEADS:
        h = headedge(girl, k)
        if h is None or not len(sk): continue
        D = ((h[0][:, None]-l['pos'][sk][None])**2).sum(2); i = D.argmin(1); ok = D[np.arange(len(i)), i] < .02**2; off = []
        for e in np.nonzero(ok)[0]:
            w = collections.Counter(h[1][e])
            for q, v in zip(g[sk[i[e]]], l['bw'][sk[i[e]]]): w[N[q]] -= float(v)
            off.append(sum(abs(v) for v in w.values()))
        if len(off) > 5: r.append((float(np.mean(off)), k))
    return (min(r)[1], min(r)[0]) if r else None
def seam(b, src, girl, kind, want=None, own=None, R=5.):
    """body made for src's head, already in girl's shape -> the same body joined to girl's head: along the seam the skin gets the place and the bone weights of her head model,
    fading out over R cm (clothes too, so nothing starts to clip). Without this the seam opens as soon as she moves. kind: head model the body was made for, want: the one she will wear"""
    A, B = headedge(src, kind), headedge(girl, kind if want is None else want) or headedge(girl, 'Adv_'); assert A and B
    X = A[0]+(shape.to(src, A[0], girl) if girl != src else 0); D = np.linalg.norm(X[:, None]-B[0][None], axis=2); m = D.argmin(1); assert len(set(m)) == len(m) == len(B[0]) and D.min(1).max() < .3, 'the two head models do not match'
    o = bytearray(b); N = skel.skeleton(b)[0]; ix = {n: i for i, n in enumerate(N)}; par = {**A[2], **B[2]}; T = np.zeros((len(m), len(N))); S = T.copy()
    def near(n):
        while n not in ix: n = par[n]   # a helper bone this body does not have goes where its parent goes
        return ix[n]
    for i, j in enumerate(m):
        for n, v in A[1][i].items(): S[i, near(n)] += v
        for n, v in B[1][j].items(): T[i, near(n)] += v
    E = B[0][m]; joined = lost = 0; sec = outfit.model(b)[4]
    for l in mesh.lods(b):
        assert not l['b16'] and not l['w16'] and not l['var']; k = l['maxinf']; P = l['pos'].copy(); sk = shape.skin_points(l, sec(l), own); g = outfit.bones_of(l); raw = np.frombuffer(bytes(o), 'u1', l['nverts']*2*k, l['o_w']).reshape(-1, 2*k).copy()
        cand = np.nonzero((np.abs(P-E.mean(0)) < np.ptp(E, 0)/2+R).all(1))[0]; d = np.linalg.norm(P[cand][:, None]-E[None], axis=2); c = d.min(1) < R; cand, d = cand[c], d[c]; secof = np.zeros(l['nverts'], int)
        for i, s in enumerate(l['sections']): secof[s['basevert']:s['basevert']+s['verts']] = i
        maps = [{int(q): i for i, q in enumerate(s['bonemap'])} for s in l['sections']]
        for v, q in zip(cand, d):
            x = np.linalg.norm(X-l['pos'][v], axis=1); e = x.argmin() if x.min() < .05 else q.argmin(); full = np.zeros(len(N)); np.add.at(full, g[v], l['bw'][v]); at = sk[v] and (x.min() < .05 and q[e] < 1 or q[e] < .25)   # on the seam: it came from the first girl's seam, or lies on it now
            if at: full = T[e].copy(); P[v] = E[e]; joined += 1
            else: f = (1-q[e]/R)**2; f *= 1+2*q[e]/R; z = 1/(q+.05)**4; full = np.maximum(full+f*((T-S)*(z/z.sum())[:, None]).sum(0), 0)
            M = maps[secof[v]]; t = [i for i in np.argsort(-full)[:12] if full[i] > .002]; use = [i for i in t if i in M][:k]; lost += at and len(use) < len(t[:k])
            if not use: continue
            w = full[use]/full[use].sum()*255; y = np.floor(w).astype(int); y[np.argsort(-(w-y))[:255-y.sum()]] += 1; raw[v] = 0; raw[v, :len(use)] = [M[i] for i in use]; raw[v, k:k+len(use)] = y
        outfit.put(o, l['o_w'], raw); outfit.put(o, l['o_pos'], P.astype('<f4'))
    if lost: return None, 0   # the skin has no room for a bone of the head
    return bytes(o), joined
def slothead(slot):
    """which head model she wears with this outfit slot (its skin file says so)"""
    f = next((p for p in vt.F if p.endswith('/Skin_%sA.uasset' % slot)), None); return 'Adv_' if f and any('_Face_Adv_' in n for n in skel.namemap(iostore.game().read(vt.F[f], vt.dec))) else ''
def rejoin(x, src, girl, slot, own=None):
    """moved body joined to the head model that belongs to the slot"""
    k = headkind(x, girl, own)
    if not k or not headedge(src, k[0]) or not headedge(girl, k[0]) and not headedge(girl, 'Adv_'): return x
    for w in dict.fromkeys((slothead(slot), k[0])):   # second choice: joined to the head model the body was made for (see mismatch)
        if girl == src and w == k[0]: return x
        y = seam(x, src, girl, k[0], w, own)[0]
        if y: return y
    return x
def mismatch(x, girl, slot, own=None):
    """note for the user when the slot shows a head model that does not go with this body"""
    k = headkind(x, girl, own); w = slothead(slot); h = headedge(girl, w); return k and h and k[0] != w and k[1] < .2 and 'NOTE: a thin line can show on her chest. Replacing outfit %s avoids it' % ('067' if k[0] else '022')
def slots(girl):
    """outfits of a girl that can be replaced"""
    return sorted(a for a in outfit.files()[0] if a[:6] == girl and dress(a))
