"""Sliders: every slider is a movement of the base body's skin; clothes copy the skin near them ("conform"). Linear, so the window can mix them live."""
import hashlib, functools, io, os, re, sys
import numpy as np
import holes, match, mesh, outfit, home
K = 24
SHAPE = [('chest', 'Chest'), ('waist', 'Waist'), ('hips', 'Hips'), ('butt', 'Butt'), ('thighs', 'Thighs'), ('calves', 'Calves')]
@functools.lru_cache(1)
def girls(): return sorted({a[:6] for a in outfit.files()[0] if a.endswith('_A_F_BODY_067')})
@functools.lru_cache(20)
def body(pc):
    """whole body of a girl: points, texture positions, outward direction, how much each point belongs to the arms"""
    l, k, t, sl, names = holes.body(pc+'_A_F_BODY_067'); s = l['sections'][k[0]]; r = slice(s['basevert'], s['basevert']+s['verts']); P = l['pos'][r].astype(np.float32); t = t-s['basevert']; t = t[((t >= 0) & (t < len(P))).all(1)]
    _, w = np.unique(np.round(P, 3), axis=0, return_inverse=True); w = w.ravel(); q = P[t]; f = np.cross(q[:, 1]-q[:, 0], q[:, 2]-q[:, 0]); N = np.zeros((w.max()+1, 3))
    for j in range(3): np.add.at(N, w[t[:, j]], f)
    N = N[w]; N /= np.linalg.norm(N, axis=1, keepdims=True)+1e-9
    if (N*(P-np.array([0, 0, 0]))*[1, 0, 0]).sum() < 0: N = -N
    g = outfit.bones_of(l)[r]; arm = np.array([bool(re.search('(?i)arm|hand|finger|clavicle', n)) for n in names]); return P, l['uv'][r, 0], N.astype(np.float32), (arm[g]*l['bw'][r]).sum(1).astype(np.float32)
def triangles(pc):
    l, k, t, _, _ = holes.body(pc+'_A_F_BODY_067'); s = l['sections'][k[0]]; t = t-s['basevert']; return t[((t >= 0) & (t < s['verts'])).all(1)]
SAY = [lambda t: None]   # the window shows what takes long
def mapfile(pc, o): return home.here()/('%s_%s.npy' % (pc, o))
def makemap(pc, o):
    """movement that turns pc's body into o's"""
    P, U, _, A = body(pc); Q = body(o); d, _ = match.move(P, U, A, triangles(pc), Q[0], Q[1], triangles(o)); f = io.BytesIO(); np.save(f, d.astype(np.float32)); home.put(mapfile(pc, o), f.getvalue())
def fields(pc):
    """{slider: movement of every point of the base body at 100%}"""
    P, U, N, A = body(pc); F = {}; T = [o for o in girls() if o != pc]; todo = [o for o in T if not mapfile(pc, o).exists()]; n = len(todo)
    if todo: outfit.several([(outfit.HERE/'shape.py', 'map', pc, o) for o in todo], max(1, min(7, (os.cpu_count() or 4)*2//3)), lambda k: SAY[0]('Getting %s ready… %d %%' % (outfit.nick(pc), 100*k//n)), 'Her body could not be read from the game.')   # about 7 s each, once per game version
    for o in T: F['to:'+o] = np.load(mapfile(pc, o))
    x, y, z = P.T; side = np.where(x < 0, -1, 1); no = (1-np.clip(A, 0, 1)); D = {k: np.zeros_like(P) for k, _ in SHAPE}; g = lambda c, w: np.exp(-((z-c)/w)**2)*no
    def bulge(cx, cy, cz, rx, up, down, front, size):  # grows from a point inside the body; fades to nothing at the edge of the part
        dz = z-cz; e = np.hypot((np.abs(x)-cx)/rx, dz/np.where(dz > 0, up, down)); q = np.clip((e-.5)/.55, 0, 1); d = np.clip(((y-cy)*front-1)/4, 0, 1); m = (1-q*q*(3-2*q))*d*d*(3-2*d)*no*size; dx = (x-side*cx)*m; return np.stack([side*np.maximum(dx*side, -.6*np.abs(x)), (y-cy)*m, dz*m], 1)  # never across the middle
    D['chest'] = bulge(6.5, 6, 135.4, 6.8, 8.5, 7.5, 1, .45); D['butt'] = bulge(8, -4, 101, 9, 13, 8.5, -1, .4)
    for k, c, w, sx, sy in (('waist', 112, 8, .16, .12), ('hips', 95, 10, .16, .05)): m = g(c, w); D[k][:, 0] = x*sx*m; D[k][:, 1] = (y+2)*sy*m
    for k, c, w, cx, s in (('thighs', 74, 15, 8.2, .2), ('calves', 38, 13, 8.5, .22)):
        m = g(c, w)*np.clip((np.abs(x)-.3)/3, 0, 1); cy = np.interp(z, [20, 40, 60, 80, 95], [-6, -6, -4, -2, -2]); D[k][:, 0] = (x-side*cx)*s*m; D[k][:, 1] = (y-cy)*s*m
    for k in D: F[k] = D[k].astype(np.float32)
    return F
def near(X, a, k=K):
    """k nearest points of a for every X, with weights; exact, by blocks of space"""
    n = np.empty((len(X), k), np.int32); w = np.empty((len(X), k), np.float32); _, c = np.unique(np.floor(X/6).astype(int), axis=0, return_inverse=True); c = c.ravel(); od = np.argsort(c, kind='stable')
    for g in np.split(od, np.nonzero(np.diff(c[od]))[0]+1):
        x = X[g]; m = (x.min(0)+x.max(0))/2; h = np.linalg.norm(x-m, axis=1).max(); dc = np.linalg.norm(a-m, axis=1); cand = np.nonzero(dc <= np.partition(dc, k)[k]+2*h+1e-3)[0]; q = a[cand]
        for i in range(0, len(g), 2048):
            y = x[i:i+2048]; d = np.sqrt(np.maximum((y*y).sum(1)[:, None]+(q*q).sum(1)-2*y@q.T, 0)); j = np.argpartition(d, k-1, 1)[:, :k]; e = np.take_along_axis(d, j, 1); r = e.max(1, keepdims=True)+1e-6; v = (1-(e/r)**2)**2/(e+.05); v += 1e-9; n[g[i:i+2048]] = cand[j]; w[g[i:i+2048]] = v/v.sum(1, keepdims=True)
    return n, w
_f = functools.lru_cache(4)(fields)
LAST = {}
def deltas(pc, X, skin):
    """_deltas, remembering the last few models (one outfit for many girls asks for the same thing every time)"""
    k = pc, hashlib.sha1(np.ascontiguousarray(X).tobytes()+np.ascontiguousarray(skin).tobytes()).digest()
    if k not in LAST:
        while len(LAST) >= 5: LAST.pop(next(iter(LAST)), None)
        LAST[k] = _deltas(pc, X, skin)
    return dict(LAST[k])
def _deltas(pc, X, skin):
    """movement of points X (n,3) for every slider at 100%. skin: which points are skin (the push slider leaves them alone)"""
    P, _, N, _ = body(pc); u, inv = np.unique(np.round(X.astype(np.float32), 4), axis=0, return_inverse=True); inv = inv.ravel(); F = _f(pc); n, w = near(u, P); out = {}
    for s, d in F.items(): out[s] = np.einsum('nkj,nk->nj', d[n], w)[inv].astype(np.float32)
    q = (N[n]*w[..., None]).sum(1); q /= np.linalg.norm(q, axis=1, keepdims=True)+1e-6; out['push'] = (q[inv]*(~skin)[:, None]).astype(np.float32); return out
def to(pc, X, girl):
    """movement that turns points on pc's body into girl's shape"""
    P = body(pc)[0]; u, inv = np.unique(np.round(X.astype(np.float32), 4), axis=0, return_inverse=True); n, w = near(u, P); return np.einsum('nkj,nk->nj', _f(pc)['to:'+girl][n], w)[inv.ravel()].astype(np.float32)
def mix(D, sl):
    o = 0
    for k, v in sl.items():
        if v and k in D: o = o+D[k]*(float(v)/100)
    return o
def skin_points(l, sec, own=None):
    """own: numbers of the skin pieces, else a guess by name"""
    m = np.zeros(l['nverts'], bool)
    for s in sec:
        if s['i'] in own if own is not None else re.search('(?i)skin|_body$', s['label']): m[s['basevert']:s['basevert']+s['verts']] = True
    return m
def bake(b, pc, sl, own=None):
    """slider values written into every detail level of a model -> bytes, how many points moved, biggest move"""
    L, _, _, _, sec = outfit.model(b); o = bytearray(b); far = 0; n = 0
    for l in L:
        d = mix(deltas(pc, l['pos'], skin_points(l, sec(l), own)), sl)
        if np.ndim(d): outfit.put(o, l['o_pos'], (l['pos']+d).astype('<f4')); q = np.linalg.norm(d, axis=1); far = max(far, float(q.max())); n += int((q > 1e-3).sum())
    return bytes(o), n, far
if __name__ == '__main__' and sys.argv[1:2] == ['map']: makemap(*sys.argv[2:4])
