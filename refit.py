"""Refit: move clothes from one body to another by following how the body surface under them changes (the idea behind Outfit Studio's conform, own code)."""
import numpy as np
def pairs(PA, UA, PB, UB):
    """body A points and where the same skin point is on body B, matched by unique texture position"""
    def m(P, U):
        D = {}
        for p, u in zip(np.round(P.astype(float), 4).tolist(), np.round(U.astype(float), 3).tolist()): D.setdefault(tuple(u), set()).add(tuple(p))
        return D
    A, B = m(PA, UA), m(PB, UB); k = [u for u in A if u in B and len(A[u]) == 1 and len(B[u]) == 1]
    return np.array([next(iter(A[u])) for u in k], np.float32), np.array([next(iter(B[u])) for u in k], np.float32)
def refit(X, a, b, k=24):
    """X: clothes points on body a -> same clothes on body b. a, b: matched body points"""
    d = b-a; out = np.empty_like(X, np.float32); aa = (a*a).sum(1)
    for i in range(0, len(X), 512):
        x = X[i:i+512].astype(np.float32); D = np.maximum((x*x).sum(1)[:, None]+aa-2*x@a.T, 0); n = np.argpartition(D, k, 1)[:, :k]; q = np.sqrt(np.take_along_axis(D, n, 1)); r = q.max(1, keepdims=True)+1e-6
        w = (1-(q/r)**2)**2/(q+.05); w /= w.sum(1, keepdims=True); out[i:i+512] = x+(d[n]*w[..., None]).sum(1)
    return out
