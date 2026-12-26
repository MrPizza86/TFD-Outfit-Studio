"""Dress physics for imported outfits, done with the game's own system.
The game: a model has bone chains (Bn_Sec_Skirt01..20, up to 10 joints; the shared PC_Skeleton knows them all). The model's BP_Sec file has 'AnimPhys' blocks:
the first bone of every chain, swing settings, collision shapes on her legs. Everything below the first bone swings by itself.
Here: new chains are laid through the hanging part of the new dress, added to the 067 model, and 067's belt/back string block (imports never use those) becomes a skirt block."""
import functools, struct
import numpy as np
import iostore, mesh, newfile as nf, outfit, rebuild, skel, vt, zen
TOP, FULL = 102., 92.    # above TOP the dress follows the body, below FULL it only follows the chains
STEP, WIDTH = 10.5, 10.  # cm between joints of a chain, between chains
FEEL = {'light': (.8, .8, .8, .4, 2., 90., 0), 'normal': (.8, .8, .6, .4, 2.2, 60., -1500.), 'heavy': (.8, .8, .5, .1, 2., 12., -3000.)}   # light = outfit 045, heavy = 068, normal in between
LEGS = [('Bip001-L-Thigh', 10.75, 31.5, (21.49, 2.1, 0), (89.4182, 178.881, -179.679)), ('Bip001-R-Thigh', 10.75, 31.5, (21.49, 1.8, 0), (89.4182, 178.881, -179.679)), ('Bip001-L-Calf', 8.5, 45, (10, 2, 0), (90, 0, 0)), ('Bip001-R-Calf', 8.5, 45, (10, 2, 0), (90, 0, 0))]
PELVIS = 'Bip001-Pelvis'
@functools.lru_cache(1)
def families():
    """chains the shared skeleton has: [[parent bone, first bone, next...]], longest first"""
    b = iostore.game().read(vt.F['M1/Content/Characters/PC/PC_Skeleton.uasset'], vt.dec); N, par, *_ = skel.skeleton(b); P = {n: N[p] if p >= 0 else None for n, p in zip(N, par)}; out = []
    for k in range(1, 21):
        a = 'Bn_Sec_Skirt%02d' % k; c = [a+'_Parent', a]
        if P.get(c[0]) != 'Bn_Socket_Pelvis' or P.get(a) != c[0]: continue
        while len(c) < 11 and P.get(a+str(len(c)-1)) == c[-1]: c.append(a+str(len(c)-1))
        out.append(c)
    return sorted(out, key=lambda c: (-len(c), c[0]))
# ---- where the dress hangs
def sheets(co, tri):
    """connected parts of the cloth below TOP that really hang down -> list of point numbers"""
    u, w = np.unique(np.round(co, 2), axis=0, return_inverse=True); w = w.ravel(); t = w[tri]; t = t[(u[t][:, :, 2] < TOP).all(1)]; lab = np.arange(len(u))
    while True:   # smallest number spreads over every triangle
        m = lab[t].min(1); n = lab.copy(); np.minimum.at(n, t.ravel(), np.repeat(m, 3)); n = n[n]
        if (n == lab).all(): break
        lab = n
    use = np.zeros(len(u), bool); use[t] = True; out = []
    for k in np.unique(lab[use]):
        i = np.nonzero(use & (lab == k))[0]; z = u[i][:, 2]
        if z.min() < 78 and z.max() > 90 and not leg(u[i]): out.append(np.nonzero(np.isin(w, i))[0])
    return out
def leg(P):
    """trousers, stockings, boots: cloth that also covers the inside of a leg"""
    for z in (55, 70):
        for x in (1, -1):
            q = P[(np.abs(P[:, 2]-z) < 6) & (P[:, 0]*x > -1)]; v = q[:, :2]-[x*(8.5 if z > 60 else 8.), -1]; a = np.degrees(np.arctan2(v[:, 1], -x*v[:, 0])); r = np.linalg.norm(v, axis=1)
            if len(np.unique(np.floor((a[(np.abs(a) < 60) & (r < 11)]+60)/20))) >= 5: return True
    return False
def hangs(co, tri): return bool(sheets(co, tri))
def level(z, zs, v): return np.stack([np.interp(-z, -zs, v[:, k]) for k in range(v.shape[1])], 1)
def around(P):
    """does this cloth go all the way round her"""
    q = P[P[:, 2] > 60]; a = np.degrees(np.arctan2(q[:, 0], q[:, 1]+1)); return len(np.unique(np.floor(a/20))) >= 16
def groups(parts):
    """cloth that hangs in the same place shares its chains (dress and lining) -> [dict(tube, dir, sel=[(part, points)])]"""
    G = []
    for k, (co, tri) in enumerate(parts):
        for i in sheets(co, tri):
            P = co[i]; tube = around(P); c = P[P[:, 2] > P[:, 2].max()-15].mean(0)[:2]+[0, 1]; d = c/(np.linalg.norm(c)+1e-6)
            g = next((g for g in G if g['tube'] == tube and (tube or g['dir']@d > .8)), None)
            if g is None: G.append(dict(tube=tube, dir=d, sel=[(k, i)]))
            else: g['sel'].append((k, i))
    return G
def across(g, P, zs, cen):
    """sideways position of points on their sheet: angle in degrees seen from a middle line that follows the sheet"""
    v = P[:, :2]-level(P[:, 2], zs, cen); d = g['dir'] if not g['tube'] else np.array([0., 1.]); s = np.array([d[1], -d[0]]); return np.degrees(np.arctan2(v@s, v@d))
def chains(parts, pelvis, free=14):
    """parts [(points, triangles)] -> chains [dict(names, M joint matrices)], groups with what weights() needs"""
    G = groups(parts); fam = list(families()); out = []
    for g in G:
        P = np.concatenate([parts[k][0][i] for k, i in g['sel']]); lo = P[:, 2].min(); zs = np.arange(TOP, lo-6, -6.); cen = np.zeros((len(zs), 2)); last = P[P[:, 2] > 88][:, :2].mean(0) if (P[:, 2] > 88).any() else P[:, :2].mean(0)
        for j, z in enumerate(zs):
            q = P[np.abs(P[:, 2]-z) < 6]
            if len(q) > 5: last = (q[:, :2].max(0)+q[:, :2].min(0))/2 if g['tube'] else q[:, :2].mean(0)
            cen[j] = last if g['tube'] else last-g['dir']*12
        a = across(g, P, zs, cen); q = P[:, 2] < 88; lo_a, hi_a = (-180., 180.) if g['tube'] else np.percentile(a[q] if q.any() else a, [1, 99]); r = np.linalg.norm(P[:, :2]-level(P[:, 2], zs, cen), axis=1); wide = np.radians(hi_a-lo_a)*np.median(r[q] if q.any() else r)
        n = int(np.clip(round(wide/WIDTH), 4 if g['tube'] else 1, 12 if g['tube'] else 5)); n = min(n, free-len(out), len(fam)); g.update(zs=zs, cen=cen, at=[], ch=[])
        if n < 1: continue
        gap = (hi_a-lo_a)/n; mid = lo_a+gap*(np.arange(n)+.5)
        for m in mid:
            d = (a-m+180) % 360-180; near = np.abs(d) < gap*.75; Q = P[near]
            if len(Q) < 5: continue
            low = Q[:, 2].min(); k = int(np.clip(np.ceil((TOP-low)/STEP), 2, 10)); zj = np.linspace(TOP, low+(TOP-low)/k*.35, k); J = []
            for z in zj:
                w = np.exp(-((Q[:, 2]-z)/4)**2)
                if w.sum() < .5: w = np.exp(-((Q[:, 2]-z)/12)**2)+1e-9
                J.append([*(w@Q[:, :2]/w.sum()), z])
            J = np.array(J); J[1:-1, :2] = (J[:-2, :2]+2*J[1:-1, :2]+J[2:, :2])/4; f = next(f for f in fam if len(f) >= k+1) if any(len(f) >= k+1 for f in fam) else fam[0]
            if len(f) < k+1: J = np.stack([np.interp(np.linspace(0, 1, len(f)-1), np.linspace(0, 1, k), J[:, c]) for c in range(3)], 1); k = len(J)
            fam.remove(f); M = np.tile(np.eye(4), (k+1, 1, 1)); inw = pelvis[:2]+[0, 0]-J[0, :2]
            for j in range(k):
                x = J[j+1]-J[j] if j+1 < k else J[j]-J[j-1]; x = x/np.linalg.norm(x); y = np.array([*inw, 0.]); y -= x*(x@y); y /= np.linalg.norm(y); M[j+1][:3, :3] = np.stack([x, y, np.cross(x, y)], 1); M[j+1][:3, 3] = J[j]
            M[0] = M[1]; M[0][:3, 3] = J[0]+[0, 0, 2]; g['at'].append(m); g['ch'].append(len(out)); out.append(dict(names=f[:k+1], M=M, z=J[:, 2]))
    return out, [g for g in G if g.get('ch')]
def weights(parts, W, C, G, first):
    """W[k] = (bones, weights) of every part (n,4), changed copy back. first[i] = bone number of chain i's first bone (its parent bone is one lower)"""
    W = [(b.copy().astype(np.int64), w.copy().astype(np.float64)) for b, w in W]
    for g in G:
        at = np.array(g['at']); ch = g['ch']; n = len(at)
        for k, i in g['sel']:
            P = parts[k][0][i]; a = across(g, P, g['zs'], g['cen']); s = np.clip((TOP-P[:, 2])/(TOP-FULL), 0, 1); s = s*s*(3-2*s); B, V = W[k]
            if g['tube']: d = (a[:, None]-at[None]+180) % 360-180; o = np.argsort(np.where(d >= 0, d, 999), 1)[:, 0]; p = (o+1) % n; span = (at[p]-at[o]) % 360 if n > 1 else np.full(len(P), 1.); span = np.where(span == 0, 360, span); f = np.clip(d[np.arange(len(P)), o]/span, 0, 1)
            else: q = np.interp(a, at, np.arange(n)); o = np.minimum(q.astype(int), n-1); p = np.minimum(o+1, n-1); f = q-o
            nb, nw = [], []
            for c, share in ((o, 1-f), (p, f)):
                jb, jw = np.zeros((len(P), 2), np.int64), np.zeros((len(P), 2))
                for x in np.unique(c):
                    r = c == x; z = C[ch[x]]['z']; m = np.r_[(z[:-1]+z[1:])/2, z[-1]-(z[-2]-z[-1])/2]; t = np.interp(-P[r, 2], -m, np.arange(len(m))); j = np.minimum(t.astype(int), len(m)-2); e = t-j; jb[r] = np.stack([j, j+1], 1)+first[ch[x]]; jw[r] = np.stack([1-e, e], 1)
                nb.append(jb); nw.append(jw*share[:, None])
            b = np.concatenate([B[i]]+nb, 1); w = np.concatenate([V[i]*(1-s)[:, None]]+[x*s[:, None] for x in nw], 1); o = np.argsort(-w, 1)[:, :B.shape[1]]; w = np.take_along_axis(w, o, 1); B[i] = np.take_along_axis(b, o, 1); V[i] = w/w.sum(1, keepdims=True)
    return W
def hipball(skin, C, pelvis):
    """collision ball for her hips: ends at the skin of her butt and stays clear of the cloth as it hangs. A ball that reaches past the cloth pushes it out and makes a kink below the butt.
    skin = points of the finished body, pelvis = matrix of the pelvis bone -> radius, place seen from that bone"""
    q = skin[(np.abs(skin[:, 0]) < 11) & (skin[:, 2] > 92) & (skin[:, 2] < 104)]; edge = q[:, 1].min()-.4; f = np.linspace(0, 1, 6)[:, None]
    X = [(a*(1-f)+b*f) for c in C for a, b in zip(c['M'][1:-1, :3, 3], c['M'][2:, :3, 3])]; best = None
    if not X: c = np.array([0, edge+12, 98.]); return 12., tuple(float(v) for v in (np.linalg.inv(pelvis)@[*c, 1])[:3])
    X = np.concatenate(X)
    for back in np.arange(0, 6, .5):   # tight cloth: the ball moves in
        for r in np.arange(13.5, 6.9, -.25):
            c = np.array([0, edge+back+r, 98.])
            if np.linalg.norm(X-c, axis=1).min() >= r+.3: best = r, c; break
        if best: break
    r, c = best or (7., np.array([0, edge+13, 98.])); return float(r), tuple(float(v) for v in (np.linalg.inv(pelvis)@[*c, 1])[:3])
# ---- the files
def addnames(b, new):
    """package with more names in its name table -> bytes, {name: number}"""
    h = zen.head(b); A, end = zen.names_raw(b); have = {n: i for i, (n, _) in enumerate(A)}; new = [n for n in dict.fromkeys(new) if n not in have]; L = A+[(n, nf.nameh(n)) for n in new]; enc = [n.encode() for n, _ in L]; o = zen.namepos(b)
    blk = struct.pack('<IIQ', len(L), sum(map(len, enc)), 0xC1640000)+b''.join(v for _, v in L)+b''.join(struct.pack('>H', len(e)) for e in enc)+b''.join(enc); d = o+len(blk)-end
    r = bytearray(b[:o]+blk+b[end:]); struct.pack_into('<I', r, 4, h['hs']+d); struct.pack_into('<5i', r, 24, *[v+d for v in h['off']]); return bytes(r), {n: i for i, (n, _) in enumerate(L)}
def splice(b, name, a, z, new):
    """bytes a..z of export `name` replaced; sizes and positions in the header follow"""
    X = zen.exports(b); h = zen.head(b); k = next(i for i, x in enumerate(X) if x['name'] == name); m = X[k]; s = zen.place(b)[k]; assert s <= a <= z <= s+m['size'], 'outside the export'; d = len(new)-(z-a); o = bytearray(b[:a]+new+b[z:]); struct.pack_into('<Q', o, m['o']+8, m['size']+d)
    for x in X:
        if x['off'] > m['off']: struct.pack_into('<Q', o, x['o'], x['off']+d)
    return bytes(o)
def quat(R):
    t = np.trace(R); q = np.array([1+R[0, 0]-R[1, 1]-R[2, 2], 1-R[0, 0]+R[1, 1]-R[2, 2], 1-R[0, 0]-R[1, 1]+R[2, 2], 1+t])/4; k = q.argmax(); a, b, c = R[2, 1]-R[1, 2], R[0, 2]-R[2, 0], R[1, 0]-R[0, 1]; d, e, f = R[1, 0]+R[0, 1], R[0, 2]+R[2, 0], R[2, 1]+R[1, 2]
    v = np.array([[4*q[0], d, e, a], [d, 4*q[1], f, b], [e, f, 4*q[2], c], [a, b, c, 4*q[3]]][k]); return v/np.linalg.norm(v)
def addbones(b, asset, C):
    """the model with every chain's bones added -> bytes, number of each chain's first swinging bone"""
    N, par, Q, T, S, _ = skel.skeleton(b); k = len(N); G = skel.globals_(par, Q, T, S); names = [n for c in C for n in c['names']]; assert not set(names) & set(N), 'bones already there'
    D, was = rebuild.take_all(b), len(b); b, ix = addnames(b, names); o = skel.skeleton(b)[5]; info, pose, amap, first = b'', b'', b'', []; at = k; root = N.index('Bn_Socket_Pelvis')
    for c in C:
        up, pi = G[root], root
        for j, n in enumerate(c['names']):
            L = np.linalg.inv(up)@c['M'][j]; R = L[:3, :3]/np.linalg.norm(L[:3, :3], axis=0); info += struct.pack('<IIi', ix[n], 0, pi); pose += np.array([*quat(R), *L[:3, 3], 1, 1, 1], '<f4').tobytes(); amap += struct.pack('<IIi', ix[n], 0, at)
            if j == 1: first.append(at)
            up, pi = c['M'][j], at; at += 1
    n = at-k; i = o+4+12*k; p = i+4+40*k; m = p+4+12*k; assert struct.unpack_from('<i', b, i)[0] == struct.unpack_from('<i', b, p)[0] == k, 'bone tables'
    new = struct.pack('<i', at)+b[o+4:i]+info+struct.pack('<i', at)+b[i+4:p]+pose+struct.pack('<i', at)+b[p+4:m]+amap; b = splice(b, asset, o, m, new); assert D[0]['span'][0] > 0
    for d in D: d['span'] = tuple(x+len(b)-was for x in d['span']); d['req'], d['act'] = [np.concatenate([d[x], np.arange(k, at)]) for x in ('req', 'act')]
    return rebuild.put_all(b, D, asset), first
HEAD = bytes.fromhex('8011080003'); TAIL = bytes.fromhex('800701')+struct.pack('<4f', 10, 1, 1, 1); ROOT = b'\x00\x03'
def physics(b, roots, ball, feel='light'):
    """067's BP_Sec with a skirt block for the chains in place of the belt/back string block. ball: from hipball()"""
    r67 = ['Bn_Sec_BackString1_Parent', 'Bn_Sec_Belt1']; b, ix = addnames(b, roots+[c[0] for c in LEGS]+[PELVIS]); name = lambda n: struct.pack('<II', ix[n], 0); f = struct.pack; own = f('<i', 2)+b''.join(ROOT+name(n) for n in r67); i = b.find(own)
    a = i-8-len(HEAD); z = b.find(TAIL, i)
    if i < 0 or b.find(own, i+1) >= 0 or b[a:a+len(HEAD)] != HEAD or z < 0 or z-i > 600: raise outfit.Problem('The game changed its physics file (update?). The Studio needs an update first.')
    damp, d2, d3, stiff, grav, angle, pull = FEEL[feel]
    x = f('<i', len(roots))+b''.join(ROOT+name(n) for n in roots)
    x += bytes.fromhex('801b401f')+f('<7f', 1, damp, d2, d3, stiff, grav, angle)     # swing settings, layout of outfit 045
    x += bytes.fromhex('800f56')+f('<f', .7)+b'\x01'+f('<i', len(LEGS)+1)
    x += b''.join(b'\x00\x0b'+f('<2f', r, l)+ROOT+name(n)+f('<6f', *o, *q) for n, r, l, o, q in LEGS)+b'\x80\x0b\x10'+f('<2f', ball[0], 10.)+ROOT+name(PELVIS)+f('<3f', *ball[1])
    x += (bytes.fromhex('800b01')+bytes(8)+f('<f', pull) if pull else bytes.fromhex('800b03'))+bytes.fromhex('010007010000')+f('<f', .2)+TAIL
    cdo = next(e['name'] for e in zen.exports(b) if e['name'].startswith('Default__')); return splice(b, cdo, i, z+len(TAIL), x)
