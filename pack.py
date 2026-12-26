"""Write a small IoStore mod container (.utoc/.ucas + companion .pak): unsigned, unencrypted, uncompressed."""
import struct, hashlib, pathlib
M64 = 0xffffffffffffffff
def fnv(b, seed=0):
    v = seed or 0xcbf29ce484222325
    for x in b: v = ((v*0x100000001b3) & M64) ^ x
    return v
def fstr(s): b = s.encode('ascii')+b'\0'; return struct.pack('<i', len(b))+b
EXTRA = {}   # store entries of files laid over the game's (mine.py)
def header_entries(b):
    """package id -> (export count, bundle count, imported ids, shader hashes) from the game's container header (version 2)"""
    assert struct.unpack_from('<II', b, 0) == (0x496f436e, 2); n, = struct.unpack_from('<I', b, 16); ids = 20; sz = ids+8*n
    size, = struct.unpack_from('<I', b, sz); E = sz+4
    def get(pid):
        if pid in EXTRA: return EXTRA[pid]
        i = b.find(struct.pack('<Q', pid), ids, ids+8*n)
        while i >= 0 and (i-ids) % 8: i = b.find(struct.pack('<Q', pid), i+1, ids+8*n)
        assert i >= 0, 'package not in header'; o = E+24*((i-ids)//8); ec, bc = struct.unpack_from('<II', b, o)
        c, d = struct.unpack_from('<II', b, o+8); im = b[o+8+d:o+8+d+8*c] if c else b''
        c2, d2 = struct.unpack_from('<II', b, o+16); sh = b[o+16+d2:o+16+d2+20*c2] if c2 else b''
        return ec, bc, im, sh
    get.size, get.n = size, n; return get
def container_header(cid, pk):
    pk = sorted(pk, key=lambda p: p[0]); head, tail = b'', b''; base = 24*len(pk)
    for k, (pid, (ec, bc, im, sh)) in enumerate(pk):
        o = 24*k; a = base+len(tail); tail += im; s = base+len(tail); tail += sh
        head += struct.pack('<IIIIII', ec, bc, len(im)//8, a-(o+8) if im else 0, len(sh)//20, s-(o+16) if sh else 0)
    e = head+tail; e += b'\0'*(-len(e) % 8)
    return (struct.pack('<IIQI', 0x496f436e, 2, cid, len(pk))+b''.join(struct.pack('<Q', p[0]) for p in pk)+struct.pack('<I', len(e))+e
            + struct.pack('<II', 0, 0)          # optional segment packages, entries
            + struct.pack('<I', 0)              # name batch: empty
            + struct.pack('<II', 0, 0))         # localized packages, redirects
def perfect_hash(ids):
    """Every id alone in its bucket (the game then uses the slot stored directly), by growing the bucket count until that is true."""
    n = len(ids); h = [fnv(c) for c in ids]; assert len(set(h)) == n
    ns = next(k for k in range(max(1, n), 64*n*n+64) if len({x % k for x in h}) == n)
    seeds = [0]*ns
    for i, x in enumerate(h): seeds[x % ns] = -i-1
    return list(ids), seeds
def directory(files):
    """files: [(path without mount, toc index)]"""
    N = 0xffffffff; S, sx = [], {}; D = [[N, N, N, N]]; F = []; kids = {}
    def st(x):
        if x not in sx: sx[x] = len(S); S.append(x)
        return sx[x]
    for path, idx in files:
        *ds, name = path.split('/'); cur = 0
        for d in ds:
            k = (cur, d)
            if k not in kids: kids[k] = len(D); D.append([st(d), N, D[cur][1], N]); D[cur][1] = kids[k]
            cur = kids[k]
        F.append((st(name), D[cur][3], idx)); D[cur][3] = len(F)-1
    return (fstr('../../../')+struct.pack('<I', len(D))+b''.join(struct.pack('<4I', *d) for d in D)+struct.pack('<I', len(F))
            + b''.join(struct.pack('<3I', *f) for f in F)+struct.pack('<I', len(S))+b''.join(fstr(s) for s in S))
def pak(path, note):
    data = note.encode(); rec = struct.pack('<qqqI', 0, len(data), len(data), 0)+hashlib.sha1(data).digest()+struct.pack('<BI', 0, 0)
    body = rec+data; name = 'studio_mod.txt'; seed = 0x5F0D
    h = (0xcbf29ce484222325+seed) & M64
    for x in name.encode('utf-16le'): h = ((h ^ x)*0x100000001b3) & M64
    dirs = struct.pack('<I', 1)+fstr('/')+struct.pack('<I', 1)+fstr(name)+struct.pack('<i', 0)
    phi = struct.pack('<IQi', 1, h, 0)+dirs; ent = struct.pack('<III', 0xE0000000, 0, len(data)); sha = lambda b: hashlib.sha1(b).digest()
    def index(o1, o2):
        return (fstr('../../../')+struct.pack('<iQ', 1, seed)+struct.pack('<Iqq', 1, o1, len(phi))+sha(phi)+struct.pack('<Iqq', 1, o2, len(dirs))+sha(dirs)
                + struct.pack('<i', len(ent))+ent+struct.pack('<i', 0))
    off = len(body); L = len(index(0, 0)); ix = index(off+L, off+L+len(phi))
    trailer = b'\0'*16+b'\0'+struct.pack('<IIqq', 0x5A6F12E1, 11, off, L)+sha(ix)+b'\0'*160; assert len(trailer) == 221
    pathlib.Path(path).write_bytes(body+ix+phi+dirs+trailer)
# Nothing is compressed. The game sends containers that are neither encrypted nor signed and have at most 2 methods (None + 1) down a fast
# read path (RVA 0x6e12080) that TFD never sets up -> null write at 0x6de966d. Listing two methods makes it use the normal path.
METHODS = (b'Oodle', b'Zlib')
def write(base, packages, note='TFD Outfit Studio', bulk=()):
    """packages: [(path without mount, 12-byte chunk id, data, store entry)]; bulk: [(path, chunk id, data)] for .ubulk files"""
    base = str(base); cid = fnv(pathlib.Path(base).name.lower().encode()); BS = 65536
    ch = {struct.pack('<Q', cid)+b'\0\0\0\x06': container_header(cid, [(struct.unpack_from('<Q', c)[0], e) for _, c, _, e in packages])}
    ch.update({c: d for _, c, d, _ in packages}); ch.update({c: d for _, c, d in bulk}); order, seeds = perfect_hash(list(ch)); ol, blk, meta, phys, lo = b'', b'', b'', 0, 0
    with open(base+'.ucas', 'wb') as f:
        for c in order:
            d = ch[c]; ol += (lo).to_bytes(5, 'big')+len(d).to_bytes(5, 'big')
            for i in range(0, len(d), BS):
                x = d[i:i+BS]; blk += phys.to_bytes(5, 'little')+len(x).to_bytes(3, 'little')*2+b'\0'; f.write(x+b'\0'*(-len(x) % 16)); phys += (len(x)+15) & ~15
            lo += (len(d)+BS-1)//BS*BS; meta += hashlib.sha1(d).digest()+b'\0'*12+b'\0'
    dr = directory([(p, order.index(c)) for p, c, _, _ in packages]+[(p, order.index(c)) for p, c, _ in bulk]); n = len(order)
    h = b'-==--==--==--==-'+struct.pack('<BBHIIIIIIIIIQ', 5, 0, 0, 144, n, len(blk)//12, 12, len(METHODS), 32, BS, len(dr), 1, cid)+b'\0'*16+struct.pack('<BBHIQII', 8, 0, 0, len(seeds), M64, 0, 0)+b'\0'*40
    assert len(h) == 144, len(h)
    pathlib.Path(base+'.utoc').write_bytes(h+b''.join(order)+ol+struct.pack('<%di' % len(seeds), *seeds)+blk+b''.join(m.ljust(32, b'\0') for m in METHODS)+dr+meta); pak(base+'.pak', note)
