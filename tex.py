"""Small texture helpers: DXT5 icons -> RGB arrays, PNG writing. numpy only."""
import struct, zlib, re, numpy as np, zen
def dxt5(d, w, h):
    n = (w//4)*(h//4); a = np.frombuffer(d, 'u1', n*16).reshape(n, 16); c = a[:, 8:12].copy().view('<u2').astype(int); bits = a[:, 12:16].copy().view('<u4')[:, 0]
    rgb = lambda x: np.stack([(x >> 11)*255//31, ((x >> 5) & 63)*255//63, (x & 31)*255//31], -1).astype(float); p, q = rgb(c[:, 0]), rgb(c[:, 1]); pal = np.stack([p, q, (2*p+q)/3, (p+2*q)/3], 1)
    i = (bits[:, None] >> (2*np.arange(16, dtype=np.uint32))) & 3; o = pal[np.arange(n)[:, None], i].reshape(h//4, w//4, 4, 4, 3); return o.transpose(0, 2, 1, 3, 4).reshape(h, w, 3).astype('u1')
def icon(b):
    e = zen.exports(b)[0]; x = b[zen.head(b)['hs']:]
    for m in re.finditer(rb'PF_DXT5\0', x):
        w, h = struct.unpack_from('<II', x, m.start()-16); print(end='') 
        for s in range(m.start()-16, m.start()-40, -4):
            w, h = struct.unpack_from('<II', x, s)
            if 16 <= w <= 4096 and 16 <= h <= 4096 and w % 4 == h % 4 == 0:
                for q in range(m.end(), m.end()+120):
                    if len(x)-q >= w*h and struct.unpack_from('<III', x, q+w*h)[:2] == (w, h) if q+w*h+12 <= len(x) else False: return dxt5(x[q:q+w*h], w, h)
    raise ValueError('icon layout')
def cutout(b, back):
    """picture of a list entry on a plain colour (the game's ones have a transparent background)"""
    import vt
    s = zen.head(b)['hs']; i = b.index(b'PF_DXT5\0', s); w, h = struct.unpack_from('<II', b, i-16); q = next(q for q in range(i+8, i+140) if struct.unpack_from('<II', b, q+w*h) == (w, h)); a = vt.bcn(b[q:q+w*h], 'DXT5').reshape(h//4, w//4, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(h, w, 4); k = a[..., 3:]/255; return (a[..., :3]*k+np.array(back)*(1-k)).round().astype('u1')
def png(path, a):
    raw = b''.join(b'\0'+r.tobytes() for r in a); ch = lambda t, d: struct.pack('>I', len(d))+t+d+struct.pack('>I', zlib.crc32(t+d)); open(path, 'wb').write(b'\x89PNG\r\n\x1a\n'+ch(b'IHDR', struct.pack('>IIBBBBB', a.shape[1], a.shape[0], 8, 2, 0, 0, 0))+ch(b'IDAT', zlib.compress(raw))+ch(b'IEND', b''))
