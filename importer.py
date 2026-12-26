"""Import outfit: any rigged model -> pieces fitted to the base body, with bones, as a list of parts the Studio can show, edit and build."""
import io, json, pathlib, re, time
import numpy as np
import fit, iostore, home, refit, shape, outfit
FACE = 'M1/Content/Characters/PC/MESH/018/A/Skel/Face/PC_018_A_Face_Adv_000.uasset'; JUNK = r'twist|ik\b|_ik|ik_|pole|helper|ctrl|control|_fk|fk_|roll|elbow|knee|bend|stretch|end$|nub|corrective|muscle|weapon|gun|socket|offset|target'
KINDS = dict(tight='Skin-tight', shoes='Shoes', loose='Loose cloth', trim='Jewelry, straps', hard='Hard armor', head='On the head')
def basefile(k):
    """file with the base body (Ines without clothes, 067), made from the game once per game version. base: the whole model, body: her skin and face"""
    f = home.here()/(k+'.npz')
    if not f.exists():
        import mesh, skel, vt
        a = 'PC_018_A_F_BODY_067'; b = outfit.read(a)[3]; L, names, par, bp, sec = outfit.model(b); l = L[0]; pack = lambda **v: (lambda o: (np.savez_compressed(o, **v), o.getvalue())[1])(io.BytesIO())
        if k == 'base':
            q = np.frombuffer(b, 'i1', l['nverts']*8, l['o_tan']).reshape(-1, 8)/127.; more = {}
            for i, x in enumerate(L[1:], 1):   # nearest points of the same piece in the full detail level
                n = np.zeros((x['nverts'], 4), np.int32); w = np.zeros((x['nverts'], 4), np.float32)
                for s0, s in zip(l['sections'], x['sections']): r = slice(s['basevert'], s['basevert']+s['verts']); X, Y = x['pos'][r], l['pos'][s0['basevert']:s0['basevert']+s0['verts']]; j, _ = shape.near(X.astype(np.float32), Y.astype(np.float32), 4); d = 1/(np.linalg.norm(Y[j]-X[:, None], axis=2)+1e-3); n[r] = j+s0['basevert']; w[r] = d/d.sum(1, keepdims=True)
                more.update({'pos%d' % i: x['pos'], 'near%d' % i: n, 'nw%d' % i: w})
            home.put(f, pack(info=json.dumps(dict(asset=a, bones=names, sections=sec(l), lods=[sec(x) for x in L[1:]])), pos=l['pos'], nor=q[:, 4:7].astype(np.float32), uv=l['uv'], bi=outfit.bones_of(l), bw=l['bw'].astype(np.float32), idx=l['idx'], par=par, bonepos=bp.astype(np.float32), **more))
        else:
            s = l['sections'][0]; r = slice(s['basevert'], s['basevert']+s['verts']); h = iostore.game().read(vt.F[FACE], vt.dec); m = mesh.lods(h)[0]; u = m['sections'][0]
            home.put(f, pack(P=l['pos'][r], G=outfit.bones_of(l)[r], W=l['bw'][r].astype(np.float32), bp=bp, n=np.array(names), t=np.asarray(l['idx'])[s['base']:s['base']+s['tris']*3].reshape(-1, 3).astype(np.int64), face_P=m['pos'], face_t=np.asarray(m['idx'])[u['base']:u['base']+u['tris']*3].reshape(-1, 3)))
    return f
# ---- skeleton: any naming style -> clavicle, upperarm, lowerarm, hand, thigh, calf, foot, ball, finger_1..3, pelvis, neck, head
def canon(name):
    n = re.sub(r'^.*[:|]', '', name); n = re.sub(r'(?i)^(valvebiped[._])?bip\d*[ _.-]*', '', n); n = re.sub(r'(?i)^(def|org|mch|j|jbip|c)[-_](?=.{3})', '', n); n = re.sub(r'(?i)^bip_', '', n)
    if re.search('(?i)'+JUNK, n): return None
    s = re.sub(r'([a-z])([A-Z])', r'\1_\2', n).lower(); side = ''; m = re.search(r'(^|[ _.\-])(l|r|left|right)($|[ _.\-\d])', s) or re.search(r'^()(left|right)()', s)
    if m: side = m.group(2)[0]; s = s[:m.start(2)]+'_'+s[m.end(2):]
    d = re.findall(r'\d+', s); w = re.sub(r'[^a-z]', '', s); f = next((k for k, v in dict(thumb='thumb', index='index', middle='middle|midle', ring='ring', pinky='pinky|little').items() if re.search(v, w)), None)
    if f and 'toe' not in w and side:
        k = int(d[-1]) if d else dict(proximal=1, intermediate=2, distal=3).get(next((x for x in ('proximal', 'intermediate', 'distal') if x in w), ''), 0)
        return ('%s_%d' % (f, k), side) if 1 <= k <= 3 and 'meta' not in w else None
    if re.fullmatch('finger', w) and side and d: q = d[0]; return ('%s_%d' % (('thumb', 'index', 'middle', 'ring', 'pinky')[min(int(q[0]), 4)], int(q[1])+1 if len(q) > 1 else 1), side) if len(q) == 1 or int(q[1]) < 3 else None
    if side:
        for k, v in (('clavicle', 'clavicle|collar|collarbone|shoulder'), ('upperarm', 'upperarm|uparm|arm|armupper'), ('lowerarm', 'lowerarm|forearm|loarm|armlower'), ('hand', 'hand|wrist'), ('thigh', 'thigh|upleg|upperleg|legupper'), ('calf', 'calf|shin|leg|lowerleg|loleg|leglower'), ('foot', 'foot|ankle'), ('ball', 'ball|toe|toes|toebase')):
            if re.fullmatch(v, w): return k, side
        return None
    return ({'pelvis': 'pelvis', 'hips': 'pelvis', 'hip': 'pelvis', 'neck': 'neck', 'head': 'head'}.get(w), '') if w in ('pelvis', 'hips', 'hip', 'neck', 'head') else None
def skeleton(bones):
    C = {}
    for b, v in bones.items():
        k = canon(b)
        if k and (k not in C or (v[3] and not bones[C[k]][3])): C[k] = b
    miss = [n+(' (left/right)' if s else '') for n, s in [(x, 'l') for x in ('upperarm', 'lowerarm', 'hand', 'thigh', 'calf', 'foot')]+[('neck', ''), ('head', '')] if (n, s) not in C or (s and (n, 'r') not in C)]
    if ('pelvis', '') not in C and ('thigh', 'l') in C: C['pelvis', ''] = bones[C['thigh', 'l']][2] or C['thigh', 'l']
    if miss: raise outfit.Problem('The Studio does not understand this skeleton. It could not find these bones: '+', '.join(miss))
    return C
class Scan:
    def __init__(s, f):
        s.z = np.load(f); s.info = json.loads(str(s.z['info'])); s.bones = s.info['bones']; s.C = skeleton(s.bones); p = lambda k: np.array(s.bones[s.C[k]][0]); up = np.array([0, 0, 1.])
        left = (p(('thigh', 'l'))-p(('thigh', 'r')))*[1, 1, 0]; left /= np.linalg.norm(left); s.M = np.stack([left, np.cross(left, up), up]); s.scale = 1.; s.o = np.zeros(3); h = s.game(p(('neck', '')))[2]-min(s.game(p(('foot', x)))[2] for x in 'lr'); base = np.load(basefile('body')); n = base['n'].tolist(); want = base['bp'][n.index('Bip001-Neck')][2]-base['bp'][n.index('Bip001-L-Foot')][2]
        s.scale = 100. if .8 < want/(100*h) < 1.25 else 1. if .8 < want/h < 1.25 else want/h; mid = (p(('thigh', 'l'))+p(('thigh', 'r')))/2; s.o = np.array([s.game(mid)[0], 0, 0]); s.own = {b: k for k, b in s.C.items()}
    def game(s, P): return np.asarray(P, float)@s.M.T*s.scale-s.o
    def head(s, k): return s.game(s.bones[s.C[k]][0])
    def owner(s, b):
        while b and b not in s.own: b = s.bones[b][2] if b in s.bones else None
        return s.own.get(b, ('pelvis', ''))
    def weights(s, m):
        W = s.z[m['key']+'_w']; D = np.zeros((m['verts'], len(m['groups'])), np.float32); g = [i for i, x in enumerate(m['groups']) if x in s.bones]; W = W[np.isin(W[:, 1], g)]; D[W[:, 0].astype(int), W[:, 1].astype(int)] = W[:, 2]; return D/np.maximum(D.sum(1, keepdims=True), 1e-9)
def guess(s):
    """which piece is the body, which are clothes, and how each should be fitted"""
    out = []; body = None; best = 0
    for m in s.info['meshes']:
        P = s.game(s.z[m['key']+'_co']); D = s.weights(m); own = [s.owner(g) for g in m['groups']]; parts = {k for k, w in zip(own, D.sum(0)) if w > 5}; tall = P[:, 2].max()-P[:, 2].min(); nm = m['name'].lower(); sc = (len(parts)*3+tall/6)*(1+.6*bool(re.search('body|skin', nm+' '.join(m['mats']).lower())))*(1+.1*bool(re.search('cloth', nm)))*(1-.7*bool(re.search('hair|dress|suit|coat', nm)))
        named = re.search(r'body|nude|\bskin', nm) and not re.search('suit|stocking|cage|collision', nm)
        if (tall > 100 and len(parts) > 12 or named and len(parts) > 3) and sc+(1000 if named else 0) > best: best, body = sc+(1000 if named else 0), m['key']
    for m in s.info['meshes']:
        nm = (m['name']+' '+' '.join(m['mats'])).lower(); D = s.weights(m); own = [s.owner(g) for g in m['groups']]; tot = D.sum()+1e-9; share = lambda f: sum(D[:, i].sum() for i, g in enumerate(m['groups']) if f(g, own[i]))/tot; P = s.game(s.z[m['key']+'_co']); extra = share(lambda g, o: g not in s.own and o[0] in ('pelvis', 'neck', 'clavicle', 'upperarm', 'thigh') and not re.search('(?i)spine|chest|twist|breast|boob|butt|glute|hip|vagina|genital|belly|elbow|knee|thigh|calf|leg|arm|waist|torso|root', g)); hd = share(lambda g, o: o[0] == 'head'); ft = share(lambda g, o: o[0] in ('foot', 'ball'))
        body_like = m['key'] == body or bool(re.search(r'body|nude|\bskin', m['name'].lower())) and len({k for k, w in zip(own, D.sum(0)) if w > 5}) > 12
        kind = 'head' if hd > .7 else 'shoes' if ft > .4 or re.search('heel|shoe|boot|sandal', nm.split(' ')[0]) else 'hard' if re.search('armou?r|pauldron|shoulder|plate|helm', nm) and extra > .2 else 'trim' if re.search(r'neckl|bracel|belt|strap|chain|jewel|ring\b|armband|choker|garter|piercing|buckle', nm) else 'loose' if extra > .1 or re.search('skirt|dress|cape|coat|robe|ribbon', nm) else 'tight'
        no = body_like or not m['uv'] or bool(re.search(r'hair|eye|teeth|tongue|lash|brow|cornea|face|cage|collision|proxy|tear', m['name'].lower())); out.append(dict(key=m['key'], name=m['name'], tris=m['tris'], kind=kind, use=not no, body=body_like))
    return dict(body=body, meshes=out)
# ---- pose: bones of the model put on the bones of the base
def between(u, v):
    u, v = u/np.linalg.norm(u), v/np.linalg.norm(v); c = np.cross(u, v); K = np.array([[0, -c[2], c[1]], [c[2], 0, -c[0]], [-c[1], c[0], 0]]); return np.eye(3)+K+K@K/(1+max(u@v, -.99))
def kabsch(a, b):
    ca, cb = a.mean(0), b.mean(0); U, _, V = np.linalg.svd((a-ca).T@(b-cb)); D = np.diag([1, 1, np.sign(np.linalg.det(V.T@U.T))]); R = V.T@D@U.T; return R, cb-R@ca
class Fit:
    def __init__(s, sc, body, log=print, tight=()):
        s.tight = [m for m in sc.info['meshes'] if m['key'] in tight and m['key'] != body]
        s.s = sc; s.log = log; q = np.load(basefile('body')); s.q = {k: q[k] for k in q}; s.n = q['n'].tolist(); TP, TT, _ = fit.weld(q['P'], q['t']); TT = fit.outward(TP, TT)
        FP = q['face_P'].astype(float); ft = q['face_t']; s.face = FP[np.unique(ft)]; ft = ft[(FP[ft][:, :, 2] < 158).all(1)]; k = np.unique(ft); r = np.full(len(FP), -1); r[k] = np.arange(len(k)); NP, NF, _ = fit.weld(FP[k], r[ft]); nn = fit.normals(NP, NF); ax = NP-np.array([0, -3., 0]); ax[:, 2] = 0; NF = NF if np.einsum('ij,ij->i', nn, ax).mean() > 0 else NF[:, ::-1]
        s.TT = np.concatenate([TT, NF+len(TP)]); s.TP = np.concatenate([TP, NP]); s.NT = fit.normals(s.TP, s.TT); s.half = {}; ms = [m for m in sc.info['meshes'] if m['key'] in list(tight)+[body]]; s.ground = max(-6, min([sc.game(sc.z[m['key']+'_co'])[:, 2].min() for m in ms]+[6.])) if ms else 0.; s.pose_setup()
        m = next((m for m in sc.info['meshes'] if m['key'] == body), None); s.src = None
        if m: s.body(m)
        else: log('This file has no body in it, so the fit is rougher'); s.warp = lambda P: P
    def B(s, b): return s.q['bp'][s.n.index('Bip001-'+b)].astype(float)
    def T(s, k):
        n, x = k; u = {'l': 'L-', 'r': 'R-', '': ''}[x]; f = re.fullmatch(r'(thumb|index|middle|ring|pinky)_(\d)', n)
        return s.B(u+'Finger%d%s' % (('thumb', 'index', 'middle', 'ring', 'pinky').index(f[1]), ('', '1', '2')[int(f[2])-1]) if f else u+dict(clavicle='Clavicle', upperarm='UpperArm', lowerarm='Forearm', hand='Hand', thigh='Thigh', calf='Calf', foot='Foot', ball='Toe0', neck='Neck', head='Head', pelvis='Pelvis')[n])
    def pose_setup(s):
        H, T, C = s.s.head, s.T, s.s.C; X = s.X = {}
        def seg(a, b): a0, a1, b0, b1 = H(a), H(b), T(a), T(b); u = (a1-a0)/np.linalg.norm(a1-a0); k = np.linalg.norm(b1-b0)/np.linalg.norm(a1-a0); A = between(a1-a0, b1-b0)@(np.eye(3)+(k-1)*np.outer(u, u)); X[a] = (A, b0-A@a0)
        hip = (H(('thigh', 'l'))+H(('thigh', 'r')))/2; hb = (T(('thigh', 'l'))+T(('thigh', 'r')))/2; nk, nb = H(('neck', '')), T(('neck', '')); pz = (nb[2]-hb[2])/(nk[2]-hip[2]); X['pelvis', ''] = (np.diag([1, 1, pz]), np.array([0, (hb-hip)[1]*.5+(nb-nk)[1]*.5, hb[2]-pz*hip[2]])); X['neck', ''] = (np.eye(3), nb-nk); X['head', ''] = (np.eye(3), T(('head', ''))-H(('head', '')))
        for x in 'lr':
            for a, b in (('clavicle', 'upperarm'), ('upperarm', 'lowerarm'), ('lowerarm', 'hand'), ('thigh', 'calf'), ('calf', 'foot')):
                if (a, x) in C: seg((a, x), (b, x))
            k = [(f+'_1', x) for f in ('index', 'middle', 'ring', 'pinky', 'thumb') if (f+'_1', x) in C]
            if len(k) >= 3: k = [('hand', x)]+k; X['hand', x] = kabsch(np.array([H(j) for j in k]), np.array([T(j) for j in k]))
            else: R = X['lowerarm', x][0]; R = between(H(('hand', x))-H(('lowerarm', x)), T(('hand', x))-T(('lowerarm', x))); X['hand', x] = (R, T(('hand', x))-R@H(('hand', x)))
            for f in ('thumb', 'index', 'middle', 'ring', 'pinky'):
                if all((f+'_%d' % j, x) in C for j in (1, 2, 3)): seg((f+'_1', x), (f+'_2', x)); seg((f+'_2', x), (f+'_3', x)); R = X[f+'_2', x][0]; X[f+'_3', x] = (R, T((f+'_3', x))-R@H((f+'_3', x)))
            a, b = H(('foot', x)), T(('foot', x)); k = b[2]/max(a[2]-s.ground, 3); X['foot', x] = X['ball', x] = (np.diag([1, 1, k]), np.array([b[0]-a[0], b[1]-a[1], -s.ground*k]))
    def own(s, b):
        while b and s.s.own.get(b) not in s.X: b = s.s.bones[b][2] if b in s.s.bones else None
        return s.s.own.get(b, ('pelvis', ''))
    def pose(s, m):
        P = s.s.game(s.s.z[m['key']+'_co']); D = s.s.weights(m); o = np.zeros_like(P)
        for k, g in enumerate(m['groups']):
            i = np.nonzero(D[:, k])[0]
            if len(i): A, t = s.X[s.own(g)]; o[i] += D[i, k:k+1]*(P[i]@A.T+t)
        lost = D.sum(1) < .5; A, t = s.X['pelvis', '']; o[lost] = P[lost]@A.T+t; return P, o, D
    def body(s, m):
        # head first: the model's face put on hers
        P, _, D = s.pose(m); own = [s.own(g) for g in m['groups']]; hd = D[:, [k for k, o in enumerate(own) if o == ('head', '')]].sum(1) > .9
        if hd.sum() > 200:
            box = lambda Q, z0: (lambda q: np.array([np.ptp(q[:, 0]), q[:, 1].max(), q[:, 1].min(), Q[:, 2].max()]))(Q[Q[:, 2] > z0]); h = P[hd]; f = s.face; a, b = box(h, h[:, 2].max()-11), box(f, f[:, 2].max()-11); k = np.clip([b[0]/a[0], (b[1]-b[2])/(a[1]-a[2]), 1], .85, 1.2); k[2] = (k[0]+k[1])/2; mid = np.array([0, (a[1]+a[2])/2, a[3]]); s.X['head', ''] = (np.diag(k), np.array([0, (b[1]+b[2])/2, b[3]])-k*mid); s.log('head: size x%.2f, moved %s' % (k[2], np.round(s.X['head', ''][1]+(k-1)*mid, 1).tolist()))
        P, Sp, D = s.pose(m); tr = s.s.z[m['key']+'_tri']; z = Sp[tr].mean(1); full = np.mean([((z[:, 2] > a) & (z[:, 2] < a+6) & (np.abs(z[:, 0]) < 20)).sum() > 40 for a in range(20, 140, 6)])
        if full < .8:   # parts under the clothes were deleted by the maker: the skin-tight clothes stand in for them
            s.log('the body is cut away under the clothes (%d%% left), using the skin-tight pieces as well' % (full*100))
            for x in s.tight: p, q, _ = s.pose(x); tr = np.concatenate([tr, s.s.z[x['key']+'_tri']+len(P)]); P, Sp = np.concatenate([P, p]), np.concatenate([Sp, q])
        S, st, w = fit.weld(Sp, tr); st = fit.outward(S, st); TP, TT, NT = s.TP, s.TT, s.NT; B = s.B
        tip = lambda P, g, lo, hi, f: (lambda Q: Q[f(Q[:, 1])] if len(Q) else None)(P[(P[:, 0]*g > 3) & (P[:, 0]*g < 13) & (P[:, 2] > lo) & (P[:, 2] < hi)]); la = [B(x) for x in ('Neck', 'L-UpperArm', 'R-UpperArm', 'L-Forearm', 'R-Forearm', 'L-Calf', 'R-Calf', 'L-Thigh', 'R-Thigh', 'L-Hand', 'R-Hand', 'L-Foot', 'R-Foot')]+[np.array([x*6.1, y, 0.]) for x in (1, -1) for y in (8, -9)]; lb = list(la)
        for g in (1, -1):
            for lo, hi, l2, h2, f in ((118, 142, 124, 142, np.argmax), (88, 112, 94, 108, np.argmin)):
                a = tip(S, g, lo, hi, f)
                if a is not None: la.append(a); lb.append(tip(TP, g, l2, h2, f))
        s.warp = lambda P: fit.rbf(np.array(la), np.array(lb), P); S1 = s.warp(S); s.whole = (S1, st); use = (S1[:, 2] < 157) & (S1[:, 2] > 13.5); ix = np.full(len(S), -1); ix[use] = np.arange(use.sum()); s2 = ix[st]; s2 = s2[(s2 >= 0).all(1)]; S1 = S1[use]; Y, h, d = fit.wrap(S1, s2, TP, TT, far=6.); ok = d < 900; raw = np.zeros_like(S); raw[w] = P; s.src = (raw[use], fit.normals(raw[use], s2)); s.S1, s.Y = S1.astype(np.float32), Y.astype(np.float32); s.log('body: off by %.2f cm after the pose, %.2f after the fit (worst 1%%: %.2f)' % (np.linalg.norm(S1-Y, axis=1).mean(), d[ok].mean(), np.percentile(d[ok], 99)))
        if np.einsum('ij,ij->i', s.src[1], fit.normals(S1, s2)).mean() < 0: s.src = (s.src[0], -s.src[1])
    def feet(s, shoes):
        """open shoes (sandals): her bare feet take the shape of the feet the shoes were made for -> new skin points, or None when the shoes are closed"""
        if s.src is None or not shoes: return None
        S, st = s.whole; k = (S[:, 2] < 13) & (np.abs(S[:, 0]) < 25); r = np.zeros(len(S), bool); NS = fit.normals(S, st)
        for p in shoes: r |= cover(S.astype(np.float32), NS, p)
        f = r[k].mean(); s.log('shoes cover %d%% of the foot' % (f*100))
        if f > .7: return None
        P = s.q['P'].astype(float); O = P.copy(); u, t, w = fit.weld(P, s.q['t']); t = fit.outward(u, t); X = u.copy()
        for g, x in ((1, 'l'), (-1, 'r')):
            i = (u[:, 0]*g > .3) & (u[:, 2] < 24); q = np.full(len(u), -1); q[i] = np.arange(i.sum()); ti = q[t]; ti = ti[(ti >= 0).all(1)]; A = u[i]; j = (S[:, 0]*g > .3) & (S[:, 2] < 28); q = np.full(len(S), -1); q[j] = np.arange(j.sum()); tj = q[st]; tj = tj[(tj >= 0).all(1)]; C = S[j]
            def marks(V):
                L = V[V[:, 2] < 14]; toe = L[L[:, 1].argmax()]; back = L[(L[:, 1] < np.percentile(L[:, 1], 25))]; heel = back[back[:, 2].argmin()]; b = V[np.abs(V[:, 1]-(toe[1]-5.5)) < 1.2]; b = b[b[:, 2] < 14]; return [toe, heel, L[L[:, 1].argmin()], b[(b[:, 0]*g).argmin()], b[(b[:, 0]*g).argmax()], b[b[:, 2].argmin()], b[b[:, 2].argmax()]]
            a = [s.B(('L-' if g > 0 else 'R-')+'Foot')]+[np.array([s.B(('L-' if g > 0 else 'R-')+'Foot')[0]+3.5*np.cos(v), s.B(('L-' if g > 0 else 'R-')+'Foot')[1]+3.5*np.sin(v), z]) for v in np.arange(0, 6.2, 1.05) for z in (17, 23)]; B0 = fit.rbf(np.array(a+marks(A)), np.array(a+marks(C)), A, .1); fade = np.clip((21-A[:, 2])/6, 0, 1)[:, None]; B1 = A*(1-fade)+B0*fade; Y, h, d = fit.wrap(B1, ti, C, tj, steps=((40, .5), (20, .7), (12, .7)), far=2.5); fade = np.clip((17-A[:, 2])/5, 0, 1)[:, None]; X[i] = B1*(1-fade)+Y*fade; s.log('   foot bent into the shoe, off by %.2f' % d[(d < 900) & (A[:, 2] < 11)].mean())
        return X[w].astype(np.float32)
    def side(s, sd):
        if sd not in s.half:
            if sd == 0: s.half[sd] = (s.TP, s.TT, s.NT)
            else: k = (s.TP[:, 0]*sd > .02) & (s.TP[:, 2] < 115); r = np.full(len(s.TP), -1); r[k] = np.arange(k.sum()); q = r[s.TT]; s.half[sd] = (s.TP[k], q[(q >= 0).all(1)], s.NT[k])
        return s.half[sd]
    def near(s, X, lw):
        """how far each point is in front of the skin; legs only look at their own leg"""
        h, d, N = np.zeros(len(X)), np.full(len(X), 1e3), np.zeros_like(X)
        for sd in (0, 1, -1):
            i = lw == sd
            if i.any(): Tq, _, Nq = s.side(sd); k, h[i], d[i] = fit.closest(X[i], None, Tq, Nq); N[i] = Nq[k]
        return h, d, N
    def piece(s, m, kind):
        t0 = time.time(); z = s.s.z; tri = z[m['key']+'_tri'].copy(); uv = z[m['key']+'_uv'].copy(); mat = z[m['key']+'_mat'].copy(); nor = z[m['key']+'_nor']@s.s.M.T; P, Q, D = s.pose(m); own = [s.own(g) for g in m['groups']]; col = lambda f: D[:, [k for k, g in enumerate(m['groups']) if f(g, own[k])]].sum(1)
        leg = lambda x: col(lambda g, o: o[1] == x and o[0] in ('thigh', 'calf', 'foot', 'ball')); lw = np.where(leg('l') > .5, 1, np.where(leg('r') > .5, -1, 0)); free = np.zeros(len(P))
        if kind == 'loose': free = col(lambda g, o: g not in s.s.own and o == ('pelvis', '') and not re.search('(?i)butt|glute|hip|vagina|genital|spine|belly|waist|root', g))*np.clip((97-Q[:, 2])/12, 0, 1); lw = np.where(free > .3, 0, lw)
        u, t, w = fit.weld(P, tri); first = np.zeros(len(u), int); first[w] = np.arange(len(w)); E = fit.edges(t, len(u)); c = Q[first]; L = lw[first]; fr = free[first][:, None]
        if kind != 'head':
            c = s.warp(c)
            if s.src is not None:
                f = refit.refit(c.astype(np.float32), s.S1, s.Y, 16).astype(float)
                for sd in (1, -1):
                    i, h = L == sd, s.S1[:, 0]*sd > 0
                    if i.any(): f[i] = refit.refit(c[i].astype(np.float32), s.S1[h], s.Y[h], 16)
                a = np.clip((c[:, 2]-12)/6, 0, 1)[:, None]
                if kind == 'loose': v = f-c; v = v*(1-fr)+fit.smooth(v, E, 40)*fr; v = fit.smooth(v, E, 4); f = c+v
                elif kind == 'trim': f = c+fit.smooth(f-c, E, 3)
                c = c*(1-a)+f*a
        lab = islands(t, len(u))
        if kind == 'hard':
            for k in range(lab.max()+1):
                i = lab == k
                if i.sum() > 3: A, b = kabsch(u[i], c[i]); c[i] = u[i]@A.T+b
        # keep it off the skin
        rep = ''
        if kind in ('tight', 'shoes', 'loose', 'trim'):
            hi = np.clip((c[:, 2]-14)/3, 0, 1) if kind in ('tight', 'shoes') else np.clip((c[:, 2]-(14 if s.src is None else 3))/3, 0, 1)
            if kind in ('tight', 'shoes'): gap = np.full(len(u), .1)
            elif s.src is not None: k, h0, d0 = fit.closest(u, None, s.src[0], s.src[1]); gap = np.where(d0 < 4, np.clip(h0, -.35, .15 if kind == 'trim' else .2), .1)
            else: gap = np.full(len(u), .1)
            for r in range(14):
                h, d, N = s.near(c, L); need = np.maximum(gap-h, 0)*(d < 5)*hi
                if need.max() < .015: break
                v = N*need[:, None]; g = fit.smooth(v, E, 6 if kind == 'trim' else 4); c = c+(np.where(np.linalg.norm(g, axis=1)[:, None] > need[:, None], g, v) if kind == 'trim' else np.where(need[:, None] > .02, v, g))
            if kind in ('tight', 'shoes'): c = s.middles(c, t, L)
            x = (L != 0) & (c[:, 0]*L < .12) & (c[:, 2] > 17); c[x, 0] = .12*L[x]; h, d, _ = s.near(c, L); near = (d < 3) & (hi > .9); rep = 'distance to skin 1/50/99%%: %s' % np.percentile(h[near], [1, 50, 99]).round(2).tolist() if near.any() else 'touches nothing'
            if kind == 'tight': bad = ((h < -1) & (hi > .9))[w][tri].any(1); tri, uv, mat, nor = tri[~bad], uv[~bad], mat[~bad], nor[~bad]; rep += ', %d buried triangles dropped' % bad.sum() if bad.any() else ''
        e = lambda p: np.linalg.norm(p[t[:, 0]]-p[t[:, 1]], axis=1); k = e(u) > .02; st = np.percentile(e(c)[k]/e(u)[k], [1, 50, 99]).round(2).tolist() if k.any() else []
        # shading turns with the surface
        g0, g1 = fit.normals(u, t)[w], fit.normals(c, t)[w]; nn = nor.reshape(-1, 3); a, b = g0[tri.ravel()], g1[tri.ravel()]; ax = np.cross(a, b); cs = np.clip((a*b).sum(1), -.9, 1)[:, None]; ok = (np.linalg.norm(a, axis=1) > .5) & (np.linalg.norm(b, axis=1) > .5) & ((a*b).sum(1) > -.5); r = nn+np.cross(ax, nn)+np.cross(ax, np.cross(ax, nn))/(1+cs); r = np.where(ok[:, None], r, nn); r /= np.linalg.norm(r, axis=1, keepdims=True)+1e-9
        X = c[w]; bi, bw = s.bones(m, X, tri, kind, D, own, lw, free, w, t, lab)
        if kind in ('loose', 'tight', 'trim'): X, bi, bw = s.layers(X, r.reshape(-1, 3), tri, bi, bw, lw)
        s.log('%-26s %-6s %s, stretch %s, z %.1f to %.1f, %.1f s' % (m['name'], kind, rep, st, X[:, 2].min(), X[:, 2].max(), time.time()-t0)); return dict(name=m['name'], kind=kind, co=X.astype(np.float32), tri=tri.astype(np.int32), uv=uv, mat=mat, nor=r.reshape(-1, 3, 3).astype(np.float32), bi=bi.astype(np.int32), bw=bw.astype(np.float32), mats=m['mats'])
    def layers(s, X, r, tri, bi, bw, lw, want=.12):
        """cloth with a lining a hair behind it: makes room between the two and lets both move exactly the same, or the lining shows through in motion"""
        U, a, w = np.unique(np.round(X, 3), axis=0, return_index=True, return_inverse=True); w = w.ravel(); n = len(U); f = tri.ravel()
        if n < 40: return X, bi, bw
        N = np.stack([np.bincount(w[f], r[:, k], n) for k in range(3)], 1); N /= np.linalg.norm(N, axis=1, keepdims=True)+1e-9; i, _ = shape.near(U.astype(np.float32), U.astype(np.float32), 7); v = U[i]-U[:, None]; d = np.linalg.norm(v, axis=2); ok = (d < want) & (i != np.arange(n)[:, None]) & (np.einsum('nkj,nj->nk', N[i], N) < -.5) & (np.einsum('nkj,nj->nk', v, N) <= 1e-3); d = np.where(ok, d, 9.); k = d.argmin(1); p = np.nonzero(d[np.arange(n), k] < want)[0]
        if not len(p): return X, bi, bw
        q = i[p, k[p]]; h, _, _ = s.near(U, lw[a]); out = (h[p] > h[q]) | (h[p] == h[q]) & (p > q); m = np.zeros_like(U, float); m[p[out]] = N[p[out]]*(want-d[p[out], k[p[out]]])[:, None]; g = np.arange(n)
        for _ in range(50):
            o = g.copy(); e = np.minimum(g[p], g[q]); np.minimum.at(g, p, e); np.minimum.at(g, q, e)
            if (o == g).all(): break
        nb = int(bi.max())+1; V = np.zeros((n, nb)); np.add.at(V, (np.arange(n)[:, None], bi[a]), bw[a]); S = np.zeros_like(V); np.add.at(S, g, V); S = S[g]/np.bincount(g, minlength=n)[g][:, None]; z = np.zeros(n, bool); z[p] = z[q] = True; o = np.argsort(-S, 1)[:, :4]; y = np.take_along_axis(S, o, 1); y /= y.sum(1, keepdims=True); bi, bw = bi.copy(), bw.copy(); x = z[w]; bi[x], bw[x] = o[w[x]], y[w[x]]; return X+m[w], bi, bw
    def middles(s, c, t, L):
        """middles of big triangles too: skin may not poke through between the corners"""
        BC = [(i/4, j/4, 1-(i+j)/4) for i in range(5) for j in range(5-i)]; big = t[(np.linalg.norm(c[t]-c[t[:, [1, 2, 0]]], axis=2).max(1) > .8) & (c[t][:, :, 2].min(1) > 17) & (c[t][:, :, 2].max(1) < 140)]
        for _ in range(8 if len(big) else 0):
            XX = np.concatenate([(c[big]*np.array(b)[None, :, None]).sum(1) for b in BC]); h, d, N = s.near(XX, np.tile(L[big[:, 0]], len(BC))); need = np.where((h > -.6) & (d < 2), np.maximum(.07-h, 0), 0).reshape(len(BC), -1)
            if need.max() < .01: break
            v = np.zeros_like(c); m = need.max(0); D = N.reshape(len(BC), -1, 3)[need.argmax(0), np.arange(len(big))]; top = np.zeros(len(c))
            for q in range(3): np.maximum.at(top, big[:, q], m); np.add.at(v, big[:, q], D*m[:, None])
            c = c+v/(np.linalg.norm(v, axis=1, keepdims=True)+1e-9)*top[:, None]
        return c
    def bones(s, m, X, tri, kind, D, own, lw, free, w, t, lab):
        P, G, W, n = s.q['P'], s.q['G'], s.q['W'], s.n; b = lambda x: n.index('Bip001-'+x); N = np.zeros((len(X), len(n)), np.float32)
        if kind == 'head': N[:, b('Head')] = 1
        else:
            i, q = shape.near(X.astype(np.float32), P, 12)
            for sd in (1, -1):
                k = lw == sd; h = np.nonzero(P[:, 0]*sd > .02)[0]
                if k.any(): a, y = shape.near(X[k].astype(np.float32), P[h], 12); i[k], q[k] = h[a], y
            for j in range(12):
                for k in range(4): np.add.at(N, (np.arange(len(X)), G[i[:, j], k]), q[:, j]*W[i[:, j], k])
            N /= N.sum(1, keepdims=True)
            if kind == 'loose' and free.max() > .01:   # hanging cloth: hips, plus a share of both thighs that changes smoothly from side to side
                a = np.clip(X[:, 0]/7, -1, 1)*.5; a = .5+a*(1.5-2*a*a); k = .55*np.clip((97-X[:, 2])/30, 0, 1); H = np.zeros_like(N); H[:, b('Pelvis')] = 1-k; H[:, b('L-Thigh')] = k*a; H[:, b('R-Thigh')] = k*(1-a); f = np.clip(free*1.3, 0, 1)[:, None]; N = N*(1-f)+H*f
            if kind == 'loose':
                E = fit.edges(t, w.max()+1); first = np.zeros(w.max()+1, int); first[w] = np.arange(len(w)); act = np.nonzero(N.max(0) > 0)[0]; N[:, act] = fit.smooth(N[first][:, act].astype(float), E, 8)[w]
            if kind in ('tight', 'shoes'):
                fix = np.zeros_like(N)
                for k, o in enumerate(own):
                    if o[0] in ('foot', 'ball'): fix[:, b(dict(l='L-', r='R-')[o[1]]+('Foot' if o[0] == 'foot' else 'Toe0'))] += D[:, k]
                a = fix.sum(1, keepdims=True); lo = np.clip((20-X[:, 2:])/8, 0, 1); N = N*(1-lo)+(fix/np.maximum(a, 1e-6)*(a > .02)+N*(a <= .02))*lo
            k = D[:, [k for k, o in enumerate(own) if o[0] in ('neck', 'head')]].sum(1, keepdims=True)*np.clip((X[:, 2:]-144)/4, 0, 1); N *= 1-k; N[:, b('Neck')] += k[:, 0]
            if kind in ('loose', 'trim') and len(X) > 40:   # points close together move together: lining with its outside, links of a chain
                U, u, r = np.unique(np.round(X, 2), axis=0, return_index=True, return_inverse=True); r = r.ravel(); act = np.nonzero(N.max(0) > 0)[0]; V = N[u][:, act].astype(float); k = min(24 if kind == 'loose' else 16, len(U)-1)
                if k > 3:
                    i, _ = shape.near(U.astype(np.float32), U.astype(np.float32), k); O = V
                    for _ in range(4): V = V[i].mean(1)
                    h = np.clip((104-U[:, 2:])/12, .35, 1) if kind == 'loose' else 1.; V = O*(1-h)+V*h; N[:, act] = V[r]
            if kind == 'hard':
                for k in range(lab.max()+1): i = lab[w] == k; N[i] = N[i].mean(0)
        o = np.argsort(-N, 1)[:, :4]; v = np.take_along_axis(N, o, 1); return o, v/v.sum(1, keepdims=True)
def islands(t, n):
    p = np.arange(n)
    while 1:
        o = p.copy()
        for a, b in ((0, 1), (1, 2), (2, 0)): np.minimum.at(p, t[:, a], p[t[:, b]]); np.minimum.at(p, t[:, b], p[t[:, a]])
        p = p[p]
        if (o == p).all(): return np.unique(p, return_inverse=True)[1].ravel()
def cover(P, N, p):
    """skin points with cloth right in front of them"""
    u, t, _ = fit.weld(p['co'].astype(float), p['tri']); lab = islands(t, len(u)); t = t[np.bincount(lab, minlength=1)[lab[t[:, 0]]] > 8]
    if not len(t): return np.zeros(len(P), bool)
    e = np.linalg.norm(u[t]-u[t[:, [1, 2, 0]]], axis=2).max(1); A = [u[np.unique(t)]]
    for lo, hi, n in ((.4, 1.2, 3), (1.2, 3, 7), (3, 1e9, 14)): B = [(i/n, j/n, 1-(i+j)/n) for i in range(n+1) for j in range(n+1-i)]; big = t[(e > lo) & (e <= hi)]; A += [(u[big]*np.array(b)[None, :, None]).sum(1) for b in B]
    A = np.concatenate(A); A = A[np.unique(np.floor(A/.2).astype(int), axis=0, return_index=True)[1]].astype(np.float32); o = np.zeros(len(P), bool); lo, hi = A.min(0)-2, A.max(0)+2; k = np.nonzero(((P > lo) & (P < hi)).all(1))[0]
    if len(k) and len(A) > 24: i, _ = shape.near(P[k], A, 12); v = A[i]-P[k][:, None]; h = np.einsum('nkj,nj->nk', v, N[k]); side = np.linalg.norm(v-h[..., None]*N[k][:, None], axis=2); o[k] = ((h > 0) & (h < 1.4) & (side < .45)).any(1)
    return o
def hidden(q, parts, P=None):
    """skin deep under skin-tight pieces: it cannot be seen, and hidden it cannot poke through"""
    P = q['P'] if P is None else P; N = fit.normals(P.astype(float), fit.outward(P.astype(float), q['t'])); u, inv = np.unique(np.round(P, 3), axis=0, return_inverse=True); M = np.zeros((len(u), 3)); np.add.at(M, inv.ravel(), N); N = M[inv.ravel()]; N /= np.linalg.norm(N, axis=1, keepdims=True)+1e-9; c = np.zeros(len(P), bool)
    for p in parts:
        if p['kind'] in ('tight', 'shoes'): c |= cover(P, N, p)
    if not c.any(): return c
    U = P[~c].astype(np.float32); hide = np.zeros(len(P), bool); k = np.nonzero(c)[0]
    if len(U) > 8: i, _ = shape.near(P[k], U, 2); hide[k] = np.linalg.norm(U[i]-P[k][:, None], axis=2).min(1) > 1.2
    else: hide[k] = True
    return hide
