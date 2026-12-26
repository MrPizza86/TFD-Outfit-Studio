"""Automatic fit: the body an outfit was made for is bent onto the game body, the outfit follows. Numpy only, game units (cm, x side, y front, z up)."""
import numpy as np
import shape
def normals(P, t):
    f = np.cross(P[t[:, 1]]-P[t[:, 0]], P[t[:, 2]]-P[t[:, 0]]); N = np.zeros_like(P, np.float64)
    for j in range(3): np.add.at(N, t[:, j], f)
    return N/(np.linalg.norm(N, axis=1, keepdims=True)+1e-12)
def weld(P, t):
    u, w = np.unique(np.round(P, 3), axis=0, return_inverse=True); w = w.ravel(); f = w[t]; return u.astype(np.float64), f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])], w
def outward(P, t):
    v = np.einsum('ij,ij->', P[t[:, 0]]-P.mean(0), np.cross(P[t[:, 1]]-P.mean(0), P[t[:, 2]]-P.mean(0))); return t if v > 0 else t[:, ::-1]
def edges(t, n):
    e = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0); i = np.r_[e[:, 0], e[:, 1]]; j = np.r_[e[:, 1], e[:, 0]]; return i, j, np.maximum(np.bincount(i, minlength=n), 1)[:, None]
def smooth(X, E, it, keep=0.):
    i, j, d = E; o = X
    for _ in range(it): S = np.stack([np.bincount(i, X[j, c], len(X)) for c in range(X.shape[1])], 1)/d; X = keep*o+(1-keep)*(.5*X+.5*S)
    return X
def rbf(a, b, X, reg=1.):
    """thin smooth warp through landmark pairs a -> b"""
    k = lambda A, B: np.linalg.norm(A[:, None]-B[None], axis=2); n = len(a); H = np.c_[np.ones(n), a]; M = np.zeros((n+4, n+4)); M[:n, :n] = k(a, a)-reg*np.eye(n); M[:n, n:] = H; M[n:, :n] = H.T; c = np.linalg.solve(M, np.r_[b-a, np.zeros((4, 3))]); return X+k(X, a)@c[:n]+np.c_[np.ones(len(X)), X]@c[n:]
def closest(X, NX, T, NT, k=12, front=.3):
    """nearest target point facing the same way, and how far X is in front of the surface there"""
    n, _ = shape.near(X.astype(np.float32), T.astype(np.float32), k); d = np.linalg.norm(T[n]-X[:, None], axis=2); ok = np.einsum('nkj,nj->nk', NT[n], NX) > front if NX is not None else np.ones_like(d, bool); d = np.where(ok, d, d+1e3); j = d.argmin(1); r = np.arange(len(X)); m = n[r, j]; return m, np.einsum('ij,ij->i', X-T[m], NT[m]), d[r, j]
def wrap(S, st, T, tt, steps=((60, .3), (40, .5), (25, .6), (12, .8), (6, .9), (4, 1.), (3, 1.), (2, 1.)), far=9.):
    """source body surface S bent onto target T: closest points, with the movement smoothed less and less"""
    E = edges(st, len(S)); NT = normals(T, tt); X = S.copy()
    for it, a in steps:
        for _ in range(3):
            N = normals(X, st); m, h, d = closest(X, N, T, NT); g = d < far; v = np.zeros((len(X), 4)); v[g, :3] = (T[m]-X)[g]; v[g, :3] -= .0; v[:, 3] = g; q = smooth(v, E, it); X = X+a*q[:, :3]/np.maximum(q[:, 3:], .05)*(q[:, 3:] > .05)
    m, h, d = closest(X, normals(X, st), T, NT); return X, h, d
def push(X, xt, T, tt, gap=.15, it=12):
    """clothes kept at least gap outside the body; the correction is spread so it does not make dents"""
    E = edges(xt, len(X)); NT = normals(T, tt)
    for _ in range(it):
        m, h, d = closest(X, None, T, NT); need = np.maximum(gap-h, 0)*(d < 6)
        if need.max() < .01: break
        v = NT[m]*need[:, None]; q = smooth(v, E, 4); X = X+np.where(need[:, None] > .02, v, q*1.0)
    m, h, d = closest(X, None, T, NT); return X, h
