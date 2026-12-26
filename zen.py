"""Header of a cooked zen package (UE 5.2)."""
import re, struct, skel
def head(b):
    ver, hs = struct.unpack_from('<II', b, 0); nm = struct.unpack_from('<II', b, 8); fl, chs = struct.unpack_from('<II', b, 16); off = struct.unpack_from('<5i', b, 24)
    return dict(ver=ver, hs=hs, name=nm, flags=fl, chs=chs, off=off)
def exports(b):
    h = head(b); N = skel.namemap(b); o, e = h['off'][2], h['off'][3]; out = []
    for p in range(o, o+(e-o)//72*72, 72):
        so, ss = struct.unpack_from('<QQ', b, p); q = struct.unpack_from('<5Q', b, p+24); fl, = struct.unpack_from('<I', b, p+64); out.append(dict(o=p, off=so, size=ss, name=skel.fname(N, b, p+16), outer=q[0], cls=q[1], sup=q[2], tmpl=q[3], hash=q[4], flags=fl))
    return out

def namepos(b): return next(i for i in range(40, 128, 4) if struct.unpack_from('<Q', b, i+8)[0] == 0xC1640000)
def names_raw(b):
    """[(text, stored hash)] and where the name block ends"""
    o = namepos(b); n, nb = struct.unpack_from('<II', b, o); N = skel.namemap(b); return [(N[i], b[o+16+8*i:o+24+8*i]) for i in range(n)], o+16+10*n+nb
def retarget(src, dst):
    """src's content under dst's identity: package name, asset name and the id other files use to find the asset.
    The hashes of dst's names are copied from dst itself, so nothing has to be computed."""
    hs, hd = head(src), head(dst); A, end = names_raw(src); B, _ = names_raw(dst); H = dict(B); ps, pd = A[hs['name'][0]][0], B[hd['name'][0]][0]; assert hs['name'][1] == hd['name'][1] == 0
    as_, ad = ps.rsplit('/', 1)[1], pd.rsplit('/', 1)[1]; sub = {ps: pd, as_: ad}; assert all(v in H for v in sub.values())
    L = [(sub[n], H[sub[n]]) if n in sub else (n, h) for n, h in A]; assert sum(n in sub for n, _ in A) == 2 and len({n for n, _ in L}) == len(L), 'names'
    o = namepos(src); enc = []
    for n, _ in L:
        assert n.isascii(); enc.append(n.encode())
    blk = struct.pack('<IIQ', len(L), sum(map(len, enc)), 0xC1640000)+b''.join(h for _, h in L)+b''.join(struct.pack('>H', len(e)) for e in enc)+b''.join(enc); d = o+len(blk)-end
    b = bytearray(src[:o]+blk+src[end:]); struct.pack_into('<I', b, 4, hs['hs']+d); struct.pack_into('<5i', b, 24, *[x+d for x in hs['off']])
    S, D = exports(bytes(b)), exports(dst); kind = lambda n: re.sub(r'_\d+$', '', n)
    for e in S:
        if e['name'] == ad: t = next(x for x in D if x['name'] == ad); assert t['hash'] and t['cls'] == e['cls']; struct.pack_into('<Q', b, e['o']+56, t['hash'])
        elif e['hash']:
            t = [x for x in D if x['hash'] and x['cls'] == e['cls'] and x['name'] != ad]
            if len(t) == 1: struct.pack_into('<Q', b, e['o']+56, t[0]['hash'])
    return bytes(b)
def place(b):
    """where every export really starts in the file -> [start or None]. The game stores them in the order they are loaded, not in the order of the header's offsets"""
    h = head(b); X = exports(b); p = h['hs']; r = [None]*len(X)
    for k in range((h['off'][4]-h['off'][3])//8):
        i, c = struct.unpack_from('<II', b, h['off'][3]+8*k)
        if c == 1 and i < len(X): r[i] = p; p += X[i]['size']
    return r
