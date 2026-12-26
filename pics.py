"""Pictures of an outfit: look at them, save them as PNG, replace them. A replaced picture only changes this outfit: the picture and the material that uses it get names of their own in the mod.
Game, Blender: Outfits/<name>/textures/<picture>.uasset/.ubulk (finished) next to the game's one. Import: the pictures in import/extra are replaced, the first ones wait in extra/first."""
import hashlib, io, json, pathlib, re, struct, zlib
import numpy as np
import home, impbuild, iostore, look, mats, newfile as nf, outfit, vt, vtmake
T = vt.T; KINDS = {'C': 'Color', 'BC': 'Color', 'D': 'Color', 'N': 'Normal', 'P': 'ORM', 'ID': 'Dye zones'}
def layout(n):
    """length of a picture file -> [(position, tiles per side)] of every size, format size per tile, pixels, sizes of the parts; None when it is stored differently"""
    for size, c in ((2048, 3), (1024, 2), (512, 1), (256, 1)):
        L = []; s = size
        while s: L.append(max(s//128, 1)); s //= 2
        for z in (T*T//2, T*T):
            if 4*c+sum(k*k for k in L)*z == n:
                q = [k*k*z for k in L]; cut = q[:c-1]+[sum(q[c-1:])]; at, o = [], 0
                for i, k in enumerate(L): o += 4 if i < c else 0; at.append((o, k)); o += q[i]
                return at, z, size, [x//z for x in cut]
def kind(u, z): return 'DXT1' if z == T*T//2 else 'BC5' if re.search(rb'PF_BC5\0', u) else 'DXT5'
def level(k, l, i, f):
    o, side = l[0][i]; z = l[1]; px = l[2] >> i
    if f != 'BC5': a = vt.level(k, o, side*side, side, f)
    else:
        a = np.full((side*128, side*128, 4), 255.); a[..., :2] = vt.put([vt.bc5(k[o+j*z:o+(j+1)*z], T, T) for j in range(side*side)], side); x = a[..., :2]/127.5-1; a[..., 2] = (np.sqrt(np.maximum(1-(x**2).sum(-1), 0))+1)*127.5
    return np.rint(a[:px, :px]).clip(0, 255).astype('u1')
def png(a, fast=6):
    """(h, w, 3 or 4) -> PNG file"""
    h, w, c = a.shape; raw = np.zeros((h, 1+w*c), 'u1'); raw[:, 1:] = a.reshape(h, -1); raw[1:, 1:] -= a[:-1].reshape(h-1, -1); raw[1:, 0] = 2; ch = lambda t, d: struct.pack('>I', len(d))+t+d+struct.pack('>I', zlib.crc32(t+d))
    return b'\x89PNG\r\n\x1a\n'+ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2 if c == 3 else 6, 0, 0, 0))+ch(b'IDAT', zlib.compress(raw.tobytes(), fast))+ch(b'IEND', b'')
# ---- which pictures there are
folder = lambda a: outfit.PROJECTS/a/'textures'
extra = lambda a: impbuild.folder(a)/'extra'
def changed(a, src):
    """{path in the game: number that belongs to the content} of replaced pictures"""
    f = folder(a)/'list.json'
    try: d = json.loads(f.read_text(encoding='utf8')) if src != 'import' and f.exists() else {}
    except ValueError: d = {}
    return {p: m for p, m in d.items() if p in vt.F and (folder(a)/(look.name(p)+'.ubulk')).exists()}
def save(a, d): f = folder(a)/'list.json'; f.parent.mkdir(parents=True, exist_ok=True); home.put(f, json.dumps(d, indent=1).encode())
def of(a, src):
    """{id: (material, picture file)}. Skin first, then the pieces"""
    if src == 'import': return {'%s_%s' % (x, p): ('Part '+p, '%s_%s' % (x, p)) for p in 'AB' for x in ('C', 'N', 'P', 'ID') if (extra(a)/('%s_%s.ubulk' % (x, p))).exists()}
    r = {}
    for m in dict.fromkeys(m for m in mats.of_outfit(a) if m):
        w = re.sub(r'(?i)_m[il]\d?$', '', re.sub('_Mod[0-9a-f]{8}(?=_)', '', look.name(m))); w = re.sub(r'(?i)^PC_\d+_[A-Z]_', '', w); w = re.sub(r'(?i)^[A-Z]+_(body_|head_|part_)?\d{3}[A-Z]?_(?=.)', '', w); w = re.sub(r'(?i)^part_?([A-Z])$', r'Part \1', w); order = lambda q: (['C', 'BC', 'D', 'N', 'P', 'ID'].index(suffix(q)) if suffix(q) in KINDS else 9, look.name(q))
        for q in sorted(look.imports(m), key=order):
            if q[:-7]+'.ubulk' in vt.F and q not in r: r[q] = (w, q)
    return r
def suffix(q): x = look.name(q).rsplit('_', 1)[-1] if '/' in q else q.split('_')[0]; return x.upper() if x.upper() in KINDS else x
def raw(a, src, i, first=False):
    if src == 'import': d = extra(a); d = d/'first' if first and (d/'first'/(i+'.ubulk')).exists() else d; return (d/(i+'.uasset')).read_bytes(), (d/(i+'.ubulk')).read_bytes()
    if not first and i in changed(a, src): return tuple((folder(a)/(look.name(i)+e)).read_bytes() for e in ('.uasset', '.ubulk'))
    return vt.raw(i)
def one(a, src, i):
    if i not in of(a, src): raise outfit.Problem('This picture is gone. Open the outfit again.')
    u, k = raw(a, src, i); l = layout(len(k))
    if not l: raise outfit.Problem('This picture is stored in a way the Studio cannot read.')
    return u, k, l, kind(u, l[1])
def listing(a, src):
    import shape, wear
    C = changed(a, src); r = []; t = iostore.game(); skin = wear.skins()[a[:6]][1] if a[:6] in shape.girls() else None; O = of(a, src); S = {m for q, (m, _) in O.items() if q == skin}
    for i, (m, q) in O.items():
        own = src == 'import'; n = (extra(a)/(i+'.ubulk')).stat().st_size if own else t.raw_blocks(vt.F[q[:-7]+'.ubulk'])[1] if vt.F[q[:-7]+'.ubulk'] < 1 << 40 else len(vt.raw(q)[1]); l = layout(n)
        if l: r.append(dict(id=i, group='Skin' if m in S else m, name=KINDS.get(suffix(q), suffix(q)), file=i if own else look.name(q), size=l[2], changed=(extra(a)/'first'/(i+'.ubulk')).exists() if own else i in C, stamp=str((extra(a)/(i+'.ubulk')).stat().st_mtime_ns) if own else C.get(i, '')))
    return r
def small(a, src, i):
    u, k, l, f = one(a, src, i); n = next(j for j in range(9) if l[2] >> j <= 128); return png(level(k, l, n, f)[..., :3])
def out(a, src, i):
    """as PNG in the outfit's folder -> path"""
    u, k, l, f = one(a, src, i); x = level(k, l, 0, f); d = folder(a); d.mkdir(parents=True, exist_ok=True); p = d/((i if src == 'import' else look.name(i))+'.png'); home.put(p, png(x if f == 'DXT5' else x[..., :3], 3)); return p
def put(a, src, i, w, h, rgba):
    """another picture, any size"""
    if len(rgba) != w*h*4 or not w*h: raise outfit.Problem('The picture arrived damaged. Try again.')
    if i not in of(a, src): raise outfit.Problem('This picture is gone. Open the outfit again.')
    u, k = raw(a, src, i, True); l = layout(len(k)); f = kind(u, l[1]); x = np.frombuffer(rgba, 'u1').reshape(h, w, 4)
    if f == 'DXT5' and x[..., 3].min() == 255: x = impbuild.size(x, l[2], l[2]); x[..., 3] = level(k, l, 0, f)[..., 3]   # a picture without a see-through part keeps the old one
    c = dict(DXT1=3, DXT5=4, BC5=2)[f]; u2, k2 = vtmake.fill(u, k, impbuild.size(x[..., :c], l[2], l[2]).clip(0, 255), f, l[3])
    if src == 'import':
        d = extra(a); (d/'first').mkdir(exist_ok=True)
        for e in ('.uasset', '.ubulk'):
            if not (d/'first'/(i+e)).exists(): (d/'first'/(i+e)).write_bytes((d/(i+e)).read_bytes())
        home.put(d/(i+'.uasset'), u2); home.put(d/(i+'.ubulk'), k2); return
    d = folder(a); d.mkdir(parents=True, exist_ok=True); home.put(d/(look.name(i)+'.uasset'), u2); home.put(d/(look.name(i)+'.ubulk'), k2); save(a, {**changed(a, src), i: hashlib.sha1(k2).hexdigest()[:8]})
def back(a, src, i):
    if src == 'import':
        d = extra(a)
        for e in ('.uasset', '.ubulk'):
            if (d/'first'/(i+e)).exists(): (d/'first'/(i+e)).replace(d/(i+e))
        return
    C = changed(a, src); C.pop(i, None); save(a, C); [(folder(a)/(look.name(i)+e)).unlink(missing_ok=True) for e in ('.uasset', '.ubulk')]
# ---- into the mod
def named(g, mark, k):
    """new name with the mark before the last k words, so the end still says what it is (.._PartA_MI, .._C)"""
    d, n = g.rsplit('/', 1); w = n.split('_'); k = min(k, len(w)-1); return '%s/%s' % (d, '_'.join([*w[:len(w)-k], 'Mod'+mark, *w[len(w)-k:]]))
def dress(a, src, b, im, pk=(), bk=(), skip=()):
    """finished model of outfit a -> the same model with the replaced pictures: model, imports, packages, bulk files. skip: materials ('/Game/..') that stay as they are"""
    C = changed(a, src); pk, bk = list(pk), list(bk)
    if not C or src == 'import': return b, im, pk, bk
    t, ent = impbuild.entries(); g = impbuild.game; q8 = impbuild.q8; path = impbuild.path; done = {p for p, *_ in pk}
    for m in dict.fromkeys(m for m in mats.of_model(b, im) if m and m in vt.F):
        hit = [q for q in look.imports(m) if q in C]
        if not hit or g(m) in skip or im.count(q8(g(m))) != 1: continue
        new = {q: named(g(q), C[q], 1) for q in hit}; e = ent(m); x, e[2] = impbuild.redirect(t.read(vt.F[m], vt.dec), e[2], {g(q): n for q, n in new.items()}); mi = named(g(m), hashlib.sha1(''.join(sorted(new.values())).encode()).hexdigest()[:8], 2)
        pk.append((path(mi), q8(mi)+bytes(t.chunk_id(vt.F[m]))[8:], nf.rename(x, mi), tuple(e))); b, im = impbuild.redirect(b, im, {g(m): mi})
        for q, n in new.items():
            if path(n) in done: continue
            done.add(path(n)); u, k = raw(a, src, q); pk.append((path(n), q8(n)+bytes(t.chunk_id(vt.F[q]))[8:], nf.rename(u, n), tuple(ent(q)))); bk.append((path(n)[:-7]+'.ubulk', q8(n)+bytes(t.chunk_id(vt.F[q[:-7]+'.ubulk']))[8:], k))
    return b, im, pk, bk
