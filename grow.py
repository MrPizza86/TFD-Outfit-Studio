"""Edited outfit that no longer fits in the original file: every detail level is written again at its new size."""
import struct
import numpy as np
import rebuild
def tangents(nr, ta):
    T = ta[:, :3]-nr*(ta[:, :3]*nr).sum(1, keepdims=True); T /= np.linalg.norm(T, axis=1, keepdims=True)+1e-9; q = np.zeros((len(nr), 8)); q[:, :3] = T; q[:, 3] = 1; q[:, 4:7] = nr; q[:, 7] = np.sign(ta[:, 3])+(ta[:, 3] == 0); return np.round(np.clip(q, -1, 1)*127).astype('i1').view('u1')
def corners(co, cu, luv, nor, tan):
    """face corners -> unique vertices: (source vertex, first corner, corner -> vertex)"""
    key = np.concatenate([np.asarray(cu)[:, None].astype(np.float64), np.round(luv.reshape(len(cu), -1), 4), np.round(nor, 2)], 1); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); return cu[first], first, inv.ravel()
def weights(bm, g, w, Problem, label):
    """-> piece bone list (longer if needed) and 8 bytes per vertex"""
    bm = [int(x) for x in bm]; at = {b: j for j, b in enumerate(bm)}; o = np.zeros((len(g), 8), 'u1')
    for b in np.unique(g[w > 0]).tolist():
        if b not in at: at[b] = len(bm); bm.append(b)
    if len(bm) > 256: raise Problem('"%s" would use %d bones, the game allows 256 per piece. Give part of the new mesh the material of another piece.' % (label, len(bm)))
    for r in range(len(g)):
        it = sorted(((float(y), at[int(x)]) for x, y in zip(g[r], w[r]) if y > 0), reverse=True)[:4]; tot = sum(y for y, _ in it)
        if not it: raise Problem('"%s": the new geometry has vertices without bone weights. Copy weights from the body first (Data Transfer).' % label)
        v = [int(round(y/tot*255)) for y, _ in it]; v[0] += 255-sum(v)
        for j, (y, (_, q)) in enumerate(zip(v, it)): o[r, j], o[r, 4+j] = q, y
    return np.array(bm, '<u2'), o
def uvbytes(d, uv): return np.ascontiguousarray(uv.astype('<f4' if d['uvsize'] == 8 else '<f2')).view('u1').reshape(len(uv), uv.shape[1]*d['uvsize'])
def assemble(d, chunks, drop):
    """chunks[i] = dict(pos,tan,uv,w8,col,idx (local),bonemap,touched)"""
    order = np.argsort([q['basevert'] for q in d['secs']], kind='stable'); bv = 0; base = 0; old = {}
    for i in order: old[d['secs'][i]['basevert']] = bv; chunks[i]['bv'] = bv; bv += len(chunks[i]['pos'])
    for k in ('pos', 'tan', 'uv', 'w8', 'col'): d[k] = np.concatenate([chunks[i][k] for i in order])
    ix = []; used = set()
    for i, q in enumerate(d['secs']):
        c = chunks[i]; x = c['idx'] if len(c['idx']) else np.zeros(3, np.int64); q.update(base=base, tris=len(x)//3, basevert=c['bv'], bonemap=c['bonemap']); used.update(int(v) for v in c['bonemap']); base += len(x); ix.append(x+c['bv'])
        if c['touched']: q['verts'] = len(c['pos']); q['maxinf'] = max(q['maxinf'], 4); q['dup'] = struct.pack('<iIi', 1, 0, q['verts'])+bytes(8*q['verts'])
        if i in drop: q['cloth'] = struct.pack('<i', 0); q['tail'] = next((z['tail'] for z in d['secs'] if z['tail'][:2] == b'\xff\xff'), b'\xff\xff'+bytes(20))
        assert q['verts'] == len(c['pos'])
    d['idx'] = np.concatenate(ix).astype(np.uint32)
    for k in ('req', 'act'): d[k] = np.array(sorted(set(d[k].tolist()) | used), '<u2')
    cl = [i for i, q in enumerate(d['secs']) if q['cloth'][:4] != b'\0\0\0\0']; n = len(d['secs'])
    if len(d['rest']) > 12:
        if not cl: d['rest'] = d['rest'][-12:]
        else:
            r = bytearray(d['rest']); o = len(r)-12-12*n; assert struct.unpack_from('<i', r, o-4)[0] == n, 'cloth table'
            for i, q in enumerate(d['secs']):
                a, _, st = struct.unpack_from('<3I', r, o+12*i)
                if i in cl: assert a in old, 'cloth base'; struct.pack_into('<I', r, o+12*i, q['basevert'])
                else: r[o+12*i:o+12*i+12] = bytes(12)
            d['rest'] = bytes(r)
def common(col):
    u, c = np.unique(col.reshape(-1, 4), axis=0, return_counts=True); return u[c.argmax()] if len(u) else np.full(4, 255, 'u1')
def grow(src, asset, z, info, S, make_lods, Problem):
    """S: what outfit.apply already worked out (vid = kept original vertex or -1, edited pos/tan/uv/W8, killed faces of the lower levels ...)"""
    D = rebuild.take_all(src); d = D[0]; vid, tri, sc = S['vid'], z['tri'], z['sec']; cu = tri.ravel(); luv = z['luv'].reshape(len(cu), -1, 2); nor = z['lnor'].reshape(-1, 3); tan = z['ltan'].reshape(-1, 4); chunks = {}; drop = set(); newtri = {}; rep = []
    tw = z['bw']
    for i, q in enumerate(d['secs']):
        lab = info['sections'][i]['label']; f = np.nonzero(sc == i)[0]; c = (f[:, None]*3+np.arange(3)).ravel(); cc = cu[c]; ids = vid[cc].copy(); nw = np.nonzero(ids < 0)[0]; a, n = q['basevert'], q['verts']; cloth = q['cloth'][:4] != b'\0\0\0\0'
        if cloth and len(nw): drop.add(i); rep.append('NOTE: "%s" was simulated cloth. With new geometry in it, it follows the bones instead of swinging by itself' % lab)
        keep = np.arange(a, a+n) if not len(nw) else np.unique(ids[ids >= 0]); lut = np.full(S['n0'], -1, np.int64); lut[keep] = np.arange(len(keep)); loc = np.where(ids >= 0, lut[ids], 0); ch = {k: S[k][keep] for k in ('pos', 'tan', 'w8', 'col')}; ch['uv'] = uvbytes(d, S['uv'][keep]); ch.update(bonemap=q['bonemap'], touched=bool(len(nw)))
        if len(nw):
            v, first, inv = corners(z['co'], cc[nw], luv[c[nw]], nor[c[nw]], tan[c[nw]]); g = c[nw][first]; bm, w8 = weights(q['bonemap'], z['bi'][v], tw[v], Problem, lab); loc[nw] = len(keep)+inv
            ch.update(pos=np.concatenate([ch['pos'], z['co'][v]]), tan=np.concatenate([ch['tan'], tangents(nor[g], tan[g])]), uv=np.concatenate([ch['uv'], uvbytes(d, luv[g])]), w8=np.concatenate([ch['w8'], w8]), col=np.concatenate([ch['col'], np.tile(common(S['col'][a:a+n]), (len(v), 1))]), bonemap=bm)
            added = f[(vid[tri[f]] < 0).any(1)]; newtri[i] = added; rep.append('%s: %d new triangles, %d new vertices' % (lab, len(added), len(v)))
        ch['idx'] = loc; chunks[i] = ch
    assemble(d, chunks, drop); lod = make_lods(newtri) if newtri else {}
    for k, d in enumerate(D[1:], 1):
        t = S['lodidx'][k-1]; chunks = {}
        for i, q in enumerate(d['secs']):
            a, n = q['basevert'], q['verts']; r = slice(a, a+n); x = t[q['base']//3:q['base']//3+q['tris']].astype(np.int64)-a; x = x[(x[:, 0] != x[:, 1]) & (x[:, 1] != x[:, 2]) & (x[:, 0] != x[:, 2])].ravel(); ch = dict(pos=S['lodpos'][k-1][r], tan=d['tan'][r], uv=d['uv'][r], w8=d['w8'][r], col=d['col'][r], idx=x, bonemap=q['bonemap'], touched=False); K = '_%d_%d' % (k, i)
            if 'cu'+K in lod and len(lod['cu'+K]):
                keep = np.unique(x); lut = np.zeros(n, np.int64); lut[keep] = np.arange(len(keep)); v, first, inv = corners(lod['co'+K], lod['cu'+K], lod['luv'+K], lod['nor'+K], lod['tan'+K]); bm, w8 = weights(q['bonemap'], lod['bi'+K][v], lod['bw'+K][v], Problem, info['sections'][i]['label']); col = common(ch['col'])
                ch.update(pos=np.concatenate([ch['pos'][keep], lod['co'+K][v]]), tan=np.concatenate([ch['tan'][keep], tangents(lod['nor'+K][first], lod['tan'+K][first])]), uv=np.concatenate([ch['uv'][keep], uvbytes(d, lod['luv'+K][first])]), w8=np.concatenate([ch['w8'][keep], w8]), col=np.concatenate([ch['col'][keep], np.tile(col, (len(v), 1))]), idx=np.concatenate([lut[x], len(keep)+inv]), bonemap=bm, touched=True)
            elif i in drop: ch['touched'] = True
            chunks[i] = ch
        assemble(d, chunks, drop)
    b = rebuild.put_all(src, D, asset); rep.append('detail levels: '+', '.join('%d' % (len(d['idx'])//3) for d in D)+' triangles'); return b, rep
