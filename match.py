"""Where every point of one girl's body lies on another girl's body. All girls share one skin picture layout, so a point is looked up by its place in that picture,
on the triangles of the other body (not only its corner points: few corners match on the chest, which used to flatten it). On the chest the pictures are stretched
differently per girl; there the shape itself decides: every point goes to the closest place of the other girl's surface, moving together with its neighbours."""
import numpy as np
def weld(P):
    _, f, w = np.unique(np.round(P, 3), axis=0, return_index=True, return_inverse=True); return f, w.ravel()
def texture(U, V, Q, tq, guess, cells=160):
    """place on body Q of every texture position U; nan where the picture has no skin. guess: rough place, picks the right one where the picture is used twice"""
    A, B, C = V[tq[:, 0]], V[tq[:, 1]], V[tq[:, 2]]; lo, hi = np.floor(np.minimum(np.minimum(A, B), C)*cells).astype(int), np.floor(np.maximum(np.maximum(A, B), C)*cells).astype(int); cell = {}
    for j in np.nonzero(((hi-lo) < 40).all(1))[0]:
        for x in range(lo[j, 0], hi[j, 0]+1):
            for y in range(lo[j, 1], hi[j, 1]+1): cell.setdefault((x, y), []).append(j)
    out = np.full((len(U), 3), np.nan); c = np.floor(U*cells).astype(int); _, g = np.unique(c, axis=0, return_inverse=True); od = np.argsort(g.ravel(), kind='stable')
    for i in np.split(od, np.nonzero(np.diff(g.ravel()[od]))[0]+1):
        t = cell.get(tuple(c[i[0]]))
        if t is None: continue
        t = np.array(t); e, f = B[t]-A[t], C[t]-A[t]; D = e[:, 0]*f[:, 1]-e[:, 1]*f[:, 0]; k = abs(D) > 1e-14; t, e, f, D = t[k], e[k], f[k], D[k]
        if not len(t): continue
        q = U[i][:, None]-A[t]; s = (q[..., 0]*f[:, 1]-q[..., 1]*f[:, 0])/D; r = (e[:, 0]*q[..., 1]-e[:, 1]*q[..., 0])/D; ok = (s > -1e-3) & (r > -1e-3) & (s+r < 1+1e-3)
        X = Q[tq[t, 0]]*(1-s-r)[..., None]+Q[tq[t, 1]]*s[..., None]+Q[tq[t, 2]]*r[..., None]; d = np.where(ok, np.linalg.norm(X-guess[i][:, None], axis=2), 1e9); b = d.argmin(1); h = d[np.arange(len(i)), b] < 1e8; out[i[h]] = X[np.arange(len(i)), b][h]
    return out
def closest(X, Q, tq):
    """closest place on the surface for every point"""
    A, B, C = Q[tq[:, 0]], Q[tq[:, 1]], Q[tq[:, 2]]; mid = (A+B+C)/3; out = np.empty_like(X)
    for i in range(0, len(X), 256):
        x = X[i:i+256]; d = ((x[:, None]-mid[None])**2).sum(2); n = np.argpartition(d, 40, 1)[:, :40]; a, b, c = A[n], B[n], C[n]; p = x[:, None]; best = np.full(n.shape, 1e9); place = np.zeros(n.shape+(3,))
        def use(y, ok=True):
            q = np.where(ok, ((p-y)**2).sum(2), 1e9); m = q < best; best[m] = q[m]; place[m] = y[m]
        for u, v in ((a, b), (b, c), (c, a)): e = v-u; t = np.clip(((p-u)*e).sum(2)/np.maximum((e*e).sum(2), 1e-12), 0, 1); use(u+t[..., None]*e)
        N = np.cross(b-a, c-a); l = np.maximum((N*N).sum(2), 1e-12); y = p-(((p-a)*N).sum(2)/l)[..., None]*N; s = lambda u, v: (np.cross(v-u, y-u)*N).sum(2) >= 0; use(y, s(a, b) & s(b, c) & s(c, a)); j = best.argmin(1); out[i:i+256] = place[np.arange(len(x)), j]
    return out
def smooth(d, e, n, w=None):
    """neighbours along edges e share their movement, n rounds"""
    c = np.bincount(e.ravel(), minlength=len(d))[:, None]+1.
    for _ in range(n):
        s = d.copy()
        for k in range(3): s[:, k] += np.bincount(e[:, 0], d[e[:, 1], k], len(d))+np.bincount(e[:, 1], d[e[:, 0], k], len(d))
        s /= c; d = s if w is None else d+(s-d)*w[:, None]
    return d
def move(P, U, arm, tp, Q, V, tq):
    """movement of every point of body P to its place on body Q"""
    f, w = weld(P); n = len(f); X = P[f].astype(float); t = w[tp]; e = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0); e = e[e[:, 0] != e[:, 1]]
    y = texture(U.astype(float), V.astype(float), Q.astype(float), tq, P.astype(float)); d = y-P; ok = np.isfinite(d[:, 0]) & (np.linalg.norm(np.nan_to_num(d), axis=1) < 8); c = np.bincount(w[ok], minlength=n); D = np.stack([np.bincount(w[ok], d[ok, k], n) for k in range(3)], 1)/np.maximum(c, 1)[:, None]; have = c > 0
    miss = ~have
    if miss.any():   # no place in the picture: like the neighbours
        g = np.nonzero(have)[0]
        for i in np.nonzero(miss)[0]: r = np.linalg.norm(X[g]-X[i], axis=1); j = np.argpartition(r, 8)[:8]; k = 1/(r[j]+.05); D[i] = (D[g[j]]*k[:, None]).sum(0)/k.sum()
    a = np.bincount(w, arm, n)/np.bincount(w, minlength=n); ramp = lambda v, lo, hi: np.clip((v-lo)/(hi-lo), 0, 1); m = ramp(X[:, 2], 118, 124)*ramp(-X[:, 2], -149, -143)*ramp(X[:, 1], 1, 5)*ramp(-np.abs(X[:, 0]), -17, -14)*ramp(-a, -.4, -.1); m = m*m*(3-2*m); z = np.nonzero(m > 0)[0]
    E = D*0; box = tq[((Q[tq[:, 0]][:, 2] > 112) & (Q[tq[:, 0]][:, 2] < 155) & (Q[tq[:, 0]][:, 1] > -4))]
    for rounds in (20, 12, 6, 2, 0): F = D*(1-m[:, None])+E*m[:, None]; E[z] = closest(X[z]+F[z], Q.astype(float), box)-X[z]; E = smooth(E, e, rounds, (m > 0)*1.)
    return (D*(1-m[:, None])+E*m[:, None])[w].astype(np.float32), miss.sum()
