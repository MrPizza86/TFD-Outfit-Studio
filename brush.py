"""Brush edits: how far each point was pushed by hand. Kept in the project folder, added on top of the model when the mod is made."""
import json, struct
import numpy as np
import outfit, mesh, shape
def path(a, src): return outfit.PROJECTS/a/('brush_%s.npz' % (src if src in ('blender', 'import') else 'game'))
def pieces(l, S):
    p = np.full(l['nverts'], -1)
    for k, s in enumerate(S): p[s['basevert']:s['basevert']+s['verts']] = k
    return p
def stamp(b):
    """what the window needs to send back so edits land on the same points"""
    L, _, _, _, sec = outfit.model(b); l = L[0]; S = sec(l); return dict(pos=l['pos'].copy(), piece=pieces(l, S), labels=[s['label'] for s in S])
def save(a, src, st, raw):
    f = path(a, src); n = len(st['pos']); k = len(raw)//16
    if len(raw) % 16: raise outfit.Problem('The brush edit arrived damaged. Try again.')
    if not k: f.unlink(missing_ok=True); return 0
    i = np.frombuffer(raw, '<u4', k); d = np.frombuffer(raw, '<f4', k*3, k*4).reshape(-1, 3)
    if i.max() >= n or not np.isfinite(d).all() or np.abs(d).max() > 100: raise outfit.Problem('The brush edit does not fit this outfit. Open the outfit again.')
    D = np.zeros((n, 3), np.float32); D[i] = d; f.parent.mkdir(parents=True, exist_ok=True); t = f.with_name('saving_'+f.name)
    np.savez_compressed(t, pos=st['pos'], piece=st['piece'], labels=json.dumps(st['labels']), D=D); t.replace(f); return k
def load(a, src):
    f = path(a, src)
    if not f.exists(): return None
    with np.load(f) as z: return dict(pos=z['pos'], piece=z['piece'], labels=json.loads(str(z['labels'])), D=z['D'])
def moves(r, l, S):
    """the saved edit on any detail level, or on a model whose points changed: taken from the nearest points of the same piece"""
    if len(r['pos']) == l['nverts'] and np.array_equal(r['pos'], l['pos']): return r['D']
    o = np.zeros((l['nverts'], 3), np.float32)
    for s in S:
        if s['label'] not in r['labels'] or not s['verts']: continue
        q = np.nonzero(r['piece'] == r['labels'].index(s['label']))[0]; D = r['D'][q]
        if not D.any(): continue
        a = slice(s['basevert'], s['basevert']+s['verts']); X = l['pos'][a].astype(np.float32); u, k = np.unique(r['pos'][q], axis=0, return_index=True)
        if len(u) < 6: continue
        n, w = shape.near(X, u, 4); far = np.linalg.norm(u[n]-X[:, None], axis=2).min(1); o[a] = np.einsum('nkj,nk->nj', D[k][n], w)*(far < 3)[:, None]
    return o
def geo(P, t, w, n):
    c = np.cross(P[t[:, 1]]-P[t[:, 0]], P[t[:, 2]]-P[t[:, 0]]); g = np.stack([np.bincount(w[t].ravel(), np.repeat(c[:, k], 3), n) for k in range(3)], 1); return (g/np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12))[w]
def bake(b, r, base=None):
    """edit written into every detail level, shading corrected with it. base: the model before sliders, which the edit belongs to"""
    L, _, _, _, sec = outfit.model(b); B = mesh.lods(base if base is not None else b); o = bytearray(b); num = 0; far = 0.
    for l, l0 in zip(L, B):
        S = sec(l); d = moves(r, dict(nverts=l0['nverts'], pos=l0['pos']), S); m = np.linalg.norm(d, axis=1)
        if not m.any(): continue
        P0 = l['pos'].astype(float); P1 = (l['pos']+d).astype('<f4'); outfit.put(o, l['o_pos'], P1); num += int((m > 1e-3).sum()); far = max(far, float(m.max()))
        t = np.asarray(l['idx']).reshape(-1, 3).astype(int); _, w = np.unique(np.c_[np.round(l0['pos'], 3), pieces(l, S)], axis=0, return_inverse=True); w = w.ravel(); n = w.max()+1; g0, g1 = geo(P0, t, w, n), geo(P1.astype(float), t, w, n)
        q = np.frombuffer(b, 'i1', l['nverts']*8, l['o_tan']).reshape(-1, 8).copy(); N = q[:, 4:7]/127.; sg = 1 if (g0*N).sum() >= 0 else -1; c = (g1-g0)*sg; k = np.linalg.norm(c, axis=1) > 1e-4; v = N[k]+c[k]; v /= np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9); q[k, 4:7] = np.round(v*127); outfit.put(o, l['o_tan'], q)
    return bytes(o), num, far
