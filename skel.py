"""Bone names, parents and rest pose of a cooked skeletal mesh package (UE 5.2 zen package)."""
import struct, re
import numpy as np
def namemap(b):
    for o in range(40, 128, 4):
        n, nb = struct.unpack_from('<II', b, o); alg, = struct.unpack_from('<Q', b, o+8)
        if alg == 0xC1640000:
            p = o+16+8*n; q = p+2*n; out = []
            for i in range(n):
                l, = struct.unpack_from('>H', b, p+2*i); k = l & 0x7fff
                if l & 0x8000: q += q & 1; out.append(b[q:q+2*k].decode('utf-16le')); q += 2*k
                else: out.append(b[q:q+k].decode('latin1')); q += k
            return out
    raise ValueError('no name map')
def fname(N, b, o):
    i, k = struct.unpack_from('<II', b, o); return N[i & 0x3fffffff]+('_%d' % (k-1) if k else '')
def skeleton(b):
    """-> (names, parents, quats xyzw, translations cm, scales, offset)"""
    N = namemap(b)
    for m in re.finditer(rb'\xff\xff\xff\xff', b):
        o = m.start()-12
        if o < 0: continue
        n, = struct.unpack_from('<i', b, o)
        if not 2 <= n < 20000 or o+8+52*n > len(b): continue
        a = np.frombuffer(b, '<i4', 3*n, o+4).reshape(-1, 3); par = a[:, 2]
        if par[0] != -1 or (par[1:] < 0).any() or (par[1:] >= np.arange(1, n)).any() or a[:, 0].min() < 0 or a[:, 0].max() >= len(N): continue
        q = o+4+12*n
        if struct.unpack_from('<i', b, q)[0] != n: continue
        T = np.frombuffer(b, '<f4', 10*n, q+4).reshape(n, 10).astype(float)
        if np.isfinite(T).all() and np.abs(T).max() < 1e5 and np.allclose((T[:, :4]**2).sum(1), 1, atol=1e-2):
            return [fname(N, b, o+4+12*i) for i in range(n)], par.copy(), T[:, :4], T[:, 4:7], T[:, 7:], o
    raise ValueError('skeleton not found')
def globals_(par, Q, T, S):
    x, y, z, w = Q.T; R = np.stack([1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w), 2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w), 2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)], 1).reshape(-1, 3, 3)
    M = np.tile(np.eye(4), (len(par), 1, 1)); M[:, :3, :3] = R*S[:, None, :]; M[:, :3, 3] = T
    for i, p in enumerate(par):
        if p >= 0: M[i] = M[p] @ M[i]
    return M
