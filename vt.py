"""Virtual textures (tiles of 128 px + 4 px border, BC1/BC3/BC5/BC7...). read-only for now."""
import re, struct, numpy as np, iostore, ooz, home
F = home.files(); dec = lambda m, x, u: ooz.decompress(x, u)
def raw(p): t = iostore.game(); return t.read(F[p], dec), t.read(F[p[:-7]+'.ubulk'], dec)
def bc5(d, w, h):
    a = np.frombuffer(d, 'u1', w*h).reshape(-1, 2, 8).astype(np.int64); o = []
    for c in (0, 1):
        p, q = a[:, c, 0], a[:, c, 1]; pal = np.zeros((len(a), 8)); pal[:, 0], pal[:, 1] = p, q; g = p > q
        for i in range(1, 7): pal[:, i+1] = np.where(g, ((7-i)*p+i*q)/7, ((5-i)*p+i*q)/5 if i < 5 else (0 if i == 5 else 255))
        b = sum(a[:, c, 2+k] << (8*k) for k in range(6)); o.append(np.take_along_axis(pal, np.stack([(b >> (3*k)) & 7 for k in range(16)], 1), 1))
    return np.stack(o, -1).reshape(h//4, w//4, 4, 4, 2).transpose(0, 2, 1, 3, 4).reshape(h, w, 2)
T = 136; unmorton = lambda i: (sum(((i >> 2*k) & 1) << k for k in range(8)), sum(((i >> 2*k+1) & 1) << k for k in range(8)))
SIZES = (256, 64, 28)  # tiles per chunk of a 2048 map with 1 layer; every chunk = 4 zero bytes + tiles
def tiles(k, off, n, first=0): return [bc5(k[off+(first+i)*T*T:off+(first+i+1)*T*T], T, T) for i in range(n)]
def put(t, side):
    o = np.zeros((side*128, side*128, 2))
    for i, a in enumerate(t):
        x, y = unmorton(i)
        if x < side and y < side: o[y*128:y*128+128, x*128:x*128+128] = a[4:132, 4:132]
    return o
def seam(t, side):
    at = {unmorton(i): a for i, a in enumerate(t)}; e = [np.abs(a[4:132, 132:136]-at[x+1, y][4:132, 4:8]).mean() for (x, y), a in at.items() if (x+1, y) in at]; return float(np.mean(e))
def c565(c): return np.stack([(c >> 11)*255/31, ((c >> 5) & 63)*255/63, (c & 31)*255/31], -1)
def bcn(d, kind):
    """DXT1 / DXT5 blocks -> (n,16,4)"""
    a = np.frombuffer(d, 'u1').reshape(-1, 16 if kind == 'DXT5' else 8); c = a[:, -8:]; p = c[:, 0].astype(int) | c[:, 1].astype(int) << 8; q = c[:, 2].astype(int) | c[:, 3].astype(int) << 8; P, Q = c565(p), c565(q); four = (p > q)[:, None] | (kind == 'DXT5')
    pal = np.stack([P, Q, np.where(four, (2*P+Q)/3, (P+Q)/2), np.where(four, (P+2*Q)/3, 0)], 1); b = sum(c[:, 4+i].astype(np.int64) << 8*i for i in range(4)); i = np.stack([(b >> 2*k) & 3 for k in range(16)], 1); o = np.full((len(a), 16, 4), 255.); o[:, :, :3] = np.take_along_axis(pal, i[:, :, None], 1)
    if kind == 'DXT5':
        x, y = a[:, 0].astype(float), a[:, 1].astype(float); pl = np.zeros((len(a), 8)); pl[:, 0], pl[:, 1] = x, y; g = x > y
        for k in range(1, 7): pl[:, k+1] = np.where(g, ((7-k)*x+k*y)/7, ((5-k)*x+k*y)/5 if k < 5 else (0 if k == 5 else 255))
        b = sum(a[:, 2+k].astype(np.int64) << 8*k for k in range(6)); o[:, :, 3] = np.take_along_axis(pl, np.stack([(b >> 3*k) & 7 for k in range(16)], 1), 1)
    return o
def level(k, off, n, side, kind):
    z = T*T//(2 if kind == 'DXT1' else 1); o = np.zeros((side*128, side*128, 4))
    for i in range(n):
        x, y = unmorton(i); a = bcn(k[off+i*z:off+(i+1)*z], kind).reshape(34, 34, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(T, T, 4); o[y*128:y*128+128, x*128:x*128+128] = a[4:132, 4:132]
    return o
