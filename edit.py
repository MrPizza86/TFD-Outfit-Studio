"""What the window edits: one kind of document for game outfits, Blender edits and imported outfits.
base()   the outfit as the Studio found it: points, triangles, pieces, weights, texture positions.
state    what the user made of it. Every point is a place on the base (up to 3 base points with shares, maybe mirrored) plus the
         movement done by hand. Weights, texture positions and slider movement always come from the base, so nothing gets lost by
         cutting, copying or mirroring. Kept in Outfits/<outfit>/edit_<source>.npz."""
import hashlib, json, re, struct
import numpy as np
import brush, impbuild, mats, mesh, outfit, rig, shape, skel, swing
SOURCES = ('game', 'blender', 'import'); BASE = {}; NEAR = {}
FIELDS = dict(o='<u4', w='<f4', mir='u1', tri='<u4', tp='<u2', ts='u1', B='<f4', mask='u1', wo='u1', wb='<u2', wv='u1')   # wo, wb, wv: points with weights of their own (else those of the base). Arrays of a state, in the order they are sent
WIDE = dict(o=3, w=3, tri=3, B=3, wb=4, wv=4); OWN = ('wo', 'wb', 'wv'); META = ('pieces', 'sliders', 'bare', 'feel', 'chains', 'stand', 'whole')   # whole: added bodies are complete in here, and cut says which of their triangles clothes cover (those stay out of the game)
def path(a, src): return outfit.PROJECTS/a/('edit_%s.npz' % (src if src in SOURCES else 'game'))
def pretty(label): return re.sub(r'^\d+ (PC_\d+_[A-Z]_[A-Z]*_*(BODY_)?)?', '', label) or label
def stamp(pos, tri): return hashlib.sha1(np.ascontiguousarray(pos, '<f4').tobytes()+np.ascontiguousarray(tri, '<u4').tobytes()).hexdigest()[:16]
# ---- the outfit before any edit
def base_model(a, b):
    """from a finished model file (game, or built from the Blender file)"""
    L, names, par, bp, sec = outfit.model(b); l = L[0]; S = sec(l); q = np.frombuffer(b, 'i1', l['nverts']*8, l['o_tan']).reshape(-1, 8)/127.; tri = np.asarray(l['idx']).reshape(-1, 3).astype(np.int64); tp = np.zeros(len(tri), np.int64)
    for i, s in enumerate(S): tp[s['base']:s['base']+s['tris']] = i
    ok = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2]); lab = [s['label'] for s in S]; named = [i for i, n in enumerate(lab) if re.search('(?i)skin|_body$', n)]; host = named[:1]
    if a[:6] in shape.girls() and not outfit.is_head(a):
        try: host = mats.skin_pieces(a[:6], l, lab, mats.of_model(b, mats.imports(a)))
        except outfit.Problem: host = []
        named = host or named   # what the material shows counts, names are only a guess
    skin = lambda s: s['i'] in named
    return dict(pos=l['pos'].astype(np.float32).copy(), nor=q[:, 4:7].astype(np.float32), tan=np.c_[q[:, :3], q[:, 7]].astype(np.float32), uv=l['uv'].copy(), bi=outfit.bones_of(l).astype(np.int32), bw=l['bw'].astype(np.float32), vid=np.arange(l['nverts']), tri=tri[ok], tp=tp[ok], ts=tp[ok].copy(), hid=np.zeros(int(ok.sum()), bool),
        pieces=[dict(id=i, name=pretty(s['label']), label=s['label'], skin=skin(s), cloth=bool(s['cloth']), kind='skin' if skin(s) else '') for i, s in enumerate(S)], names=names, bones=bp, par=np.asarray(par), info=dict(asset=a, bones=names, sections=S, lods=[sec(x) for x in L[1:]]), sections=[pretty(s['label']) for s in S], bare=None, host=host, skins=named)
def base_import(a):
    """fitted pieces on the 067 body. Points are split where shading or texture position jumps, like in the finished model"""
    I, Z = impbuild.load(a); b = impbuild.base(); info = json.loads(str(b['info'])); n = len(Z['skin']); t = b['idx'][:info['sections'][0]['tris']*3].reshape(-1, 3).astype(np.int64); N = b['nor'][:n].copy(); mv = np.linalg.norm(Z['skin']-b['pos'][:n], axis=1) > 1e-3; nuv = b['uv'].shape[1]
    if mv.any(): u, tt, w = impbuild.fit.weld(Z['skin'].astype(float), t); m = impbuild.fit.normals(u, tt)[w]; N[mv] = (m*(1 if (m[~mv]*N[~mv]).sum() > 0 else -1))[mv]
    want = I.get('swing'); G = {k: [v] for k, v in dict(pos=Z['skin'], nor=N, uv=b['uv'][:n], bi=b['bi'][:n], bw=b['bw'][:n], vid=np.arange(n), tri=t, tp=np.zeros(len(t), int), ts=np.zeros(len(t), int), hid=Z['hide'][t].all(1)).items()}; pcs = [dict(id=0, name='Skin', label='Skin', skin=True, cloth=False, kind='skin')]; o = n
    for i, p in enumerate(I['parts']):
        co, tr, nn, uv, sec = (Z['p%d_%s' % (i, k)] for k in ('co', 'tri', 'nor', 'uv', 'sec')); cu = tr.ravel(); nn = nn.reshape(-1, 3); uv = uv.reshape(-1, 2); _, f, inv = np.unique(np.c_[cu, np.round(nn*60), np.round(uv*8192), np.repeat(sec, 3)].astype(np.int64), axis=0, return_index=True, return_inverse=True)
        for k, v in dict(pos=co[cu[f]], nor=nn[f], uv=np.repeat(uv[f][:, None], nuv, 1), bi=Z['p%d_bi' % i][cu[f]], bw=Z['p%d_bw' % i][cu[f]], vid=np.full(len(f), -1), tri=inv.reshape(-1, 3)+o, tp=np.full(len(tr), i+1), ts=sec, hid=np.zeros(len(tr), bool)).items(): G[k].append(v)
        o += len(f); pcs.append(dict(id=i+1, name=p['name'], label=p['name'], skin=False, cloth=False, kind=p['kind'], swing=None if want is None else p['name'] in want))
    r = {k: np.concatenate(v) for k, v in G.items()}; k = (r['tri'][:, 0] != r['tri'][:, 1]) & (r['tri'][:, 1] != r['tri'][:, 2]) & (r['tri'][:, 0] != r['tri'][:, 2])
    for x in ('tri', 'tp', 'ts', 'hid'): r[x] = r[x][k]
    r['pos'] = (r['pos']+impbuild.morph(a, r['pos'].astype(np.float32))).astype(np.float32); r['tan'] = np.zeros((len(r['pos']), 4), np.float32); bare = None   # tangents are worked out when the mod is made
    if mv.any(): p = b['pos'][:n].astype(np.float32); bare = np.zeros_like(r['pos']); bare[:n] = p+impbuild.morph(a, p)-r['pos'][:n]
    return dict(r, nor=r['nor'].astype(np.float32), uv=r['uv'].astype(np.float32), bi=r['bi'].astype(np.int32), bw=r['bw'].astype(np.float32), pieces=pcs, names=info['bones'], bones=b['bonepos'], par=b['par'], info=info, sections=['Skin', 'Pictures A', 'Pictures B'], bare=bare, feel=I.get('feel', 'light'), shoes=[p['id'] for p in pcs if p['kind'] == 'shoes'] if I['shoes'] else [])
def base(a, src, b=None):
    """b: model file, for game and blender. The last few are remembered"""
    if src == 'import': d = impbuild.folder(a); k = a, src, (d/'parts.npz').stat().st_mtime_ns if (d/'parts.npz').exists() else 0
    else: b = b if b is not None else outfit.read(a)[3]; k = a, src, hashlib.sha1(b).hexdigest()
    if k not in BASE:
        E = base_import(a) if src == 'import' else base_model(a, b); E.update(asset=a, src=src, stamp=stamp(E['pos'], E['tri'])); [BASE.pop(x) for x in list(BASE)[:-3]]; BASE[k] = E
    return BASE[k]
GUEST = 60000
def with_bodies(E, girls):
    """the outfit plus whole bodies the user added. Their points come behind the outfit's own, their triangles start hidden"""
    have = E.get('bodies', [])
    for g in girls[len(have):]:
        if g not in shape.girls(): raise outfit.Problem('The Studio has no body of this descendant.')
        if E['src'] == 'import': at = 0
        elif E['host']: at = E['host'][0]
        else:   # no piece that shows her normal skin: the model gets a new material
            import wear
            if not E.get('slot'): E = dict(E, slot=wear.skins()[E['asset'][:6] if E['asset'][:6] in shape.girls() else g][0], sections=E['sections']+['Skin'])
            at = len(E['sections'])-1
        L, names, par, _, sec = outfit.model(outfit.read(g+'_A_F_BODY_067')[3]); l = L[0]; s = next(s for s in sec(l) if re.search('(?i)skin|_body$', s['label'])); r = slice(s['basevert'], s['basevert']+s['verts']); num = {n: i for i, n in enumerate(E['names'])}; lut = np.zeros(len(names), np.int32)
        for i, n in enumerate(names):   # bones this outfit does not have: the next one up
            j = i
            while names[j] not in num and par[j] >= 0: j = par[j]
            lut[i] = num.get(names[j], 0)
        b = outfit.read(g+'_A_F_BODY_067')[3]; q = np.frombuffer(b, 'i1', l['nverts']*8, l['o_tan']).reshape(-1, 8)[r]/127.; t = np.asarray(l['idx'])[s['base']*3:(s['base']+s['tris'])*3].reshape(-1, 3).astype(np.int64)-s['basevert']; t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]; n = len(E['pos']); m = len(t); k = GUEST+len(E.get('bodies', [])); nuv = E['uv'].shape[1]; uv = l['uv'][r]
        E = dict(E, pos=np.concatenate([E['pos'], l['pos'][r].astype(np.float32)]), nor=np.concatenate([E['nor'], q[:, 4:7].astype(np.float32)]), tan=np.concatenate([E['tan'], np.c_[q[:, :3], q[:, 7]].astype(np.float32)]), uv=np.concatenate([E['uv'], uv[:, :nuv] if uv.shape[1] >= nuv else np.repeat(uv[:, :1], nuv, 1)]), bi=np.concatenate([E['bi'], lut[outfit.bones_of(l)[r]]]).astype(np.int32), bw=np.concatenate([E['bw'], l['bw'][r].astype(np.float32)]), vid=np.concatenate([E['vid'], np.full(s['verts'], -1)]),
            tri=np.concatenate([E['tri'], t+n]), tp=np.concatenate([E['tp'], np.full(m, k)]), ts=np.concatenate([E['ts'], np.full(m, at)]), hid=np.concatenate([E['hid'], np.ones(m, bool)]), bare=None if E['bare'] is None else np.concatenate([E['bare'], np.zeros((s['verts'], 3), np.float32)]), pieces=E['pieces']+[dict(id=k, name='Body of '+names_of(g), label='body:'+g, skin=True, cloth=False, kind='skin')], bodies=E.get('bodies', [])+[g]); E.pop('flip', None)
    return E
def names_of(g): return json.load(open(outfit.HERE/'names.json')).get(g, g)
def skin_points(E):
    m = np.zeros(len(E['pos']), bool); m[E['tri'][np.isin(E['tp'], [p['id'] for p in E['pieces'] if p['skin']])]] = True; return m
def deltas(E): return shape.deltas(E['asset'][:6], E['pos'], skin_points(E)) if E['asset'][:6] in shape.girls() and not outfit.is_head(E['asset']) else {}
# ---- states
def start(E):
    """nothing changed yet"""
    n = len(E['pos']); k = ~E['hid']; return dict(o=np.repeat(np.arange(n, dtype=np.uint32)[:, None], 3, 1), w=None, mir=np.zeros(n, 'u1'), tri=E['tri'][k].astype(np.uint32), tp=E['tp'][k].astype(np.uint16), ts=E['ts'][k].astype('u1'), B=np.zeros((n, 3), np.float32), mask=np.zeros(n, 'u1'), pieces=[dict(p) for p in E['pieces']], sliders={}, bare=False, feel=E.get('feel', 'light'), wo=None, wb=None, wv=None, chains=[], stand='auto', whole=True)
def check(E, st):
    n, nv, nt = len(E['pos']), len(st['o']), len(st['tri']); bad = lambda: outfit.Problem('The edit does not fit this outfit. Open the outfit again.')
    if not nt or any(len(st[k]) != nv for k in ('mir', 'B', 'mask')) or any(len(st[k]) != nt for k in ('tp', 'ts')) or st['w'] is not None and len(st['w']) != nv: raise bad()
    if st['o'].max() >= n or st['tri'].max() >= nv or st['ts'].max() >= len(E['sections']) or not np.isin(st['tp'], [p['id'] for p in st['pieces']]).all() or not np.isfinite(st['B']).all() or np.abs(st['B']).max() > 400: raise bad()
    if st.get('wo') is not None:
        ok = {rig.CODE+c['id']*32+j for c in st['chains'] for j in range(len(c['J']))}; u = np.unique(st['wb'][(st['wo'] > 0)[:, None] & (st['wv'] > 0)])
        if any(x >= len(E['names']) and x not in ok for x in u.tolist()): raise bad()
    if st.get('cut') is not None and len(st['cut']) != nt: raise bad()
    if st['w'] is not None and (not np.isfinite(st['w']).all() or np.abs(st['w'].sum(1)-1).max() > .01): raise bad()
    return st
def pack(st):
    """state -> header (json), bytes"""
    out = b''; h = dict(nv=len(st['o']), nt=len(st['tri']), plain=st['w'] is None, own=st['wo'] is not None, **{k: st[k] for k in META})
    for k, t in FIELDS.items():
        if st[k] is not None: x = np.ascontiguousarray(st[k], t).tobytes(); out += x+bytes(-len(x) % 4)
    return h, out
def unpack(raw):
    """the same back from the window: [u32 length][json][arrays]"""
    try:
        n, = struct.unpack_from('<I', raw); h = json.loads(raw[4:4+n]); p = 4+n; st = {}
        for k, t in FIELDS.items():
            if k == 'w' and h['plain'] or k in OWN and not h.get('own'): st[k] = None; continue
            c = (h['nt'] if k in ('tri', 'tp', 'ts') else h['nv'])*WIDE.get(k, 1); x = np.frombuffer(raw, t, c, p); p += (x.nbytes+3)//4*4; st[k] = x.reshape(-1, WIDE[k]) if k in WIDE else x
        if h.get('cut'): st['cut'] = np.frombuffer(raw, 'u1', h['nt'], p)
        text = lambda v: str(v)[:120]; P = [dict(id=int(q['id']), name=text(q['name']), label=text(q.get('label', '')), skin=bool(q.get('skin')), cloth=bool(q.get('cloth')), kind=text(q.get('kind', '')), swing=None if q.get('swing') is None else bool(q['swing'])) for q in h['pieces']]
        return dict(st, pieces=P, sliders={text(k): max(-150., min(150., float(v))) for k, v in h['sliders'].items() if float(v)}, bare=bool(h['bare']), feel=text(h['feel']), stand=h.get('stand') if h.get('stand') in ('auto', 'flat', 'bare') else 'auto', whole=bool(h.get('whole')),
            chains=[dict(id=int(c['id']), name=text(c['name']), at=text(c['at']), feel=c['feel'] if c['feel'] in swing.FEEL else 'light', J=[[float(v) for v in j[:3]] for j in c['J'][:20]]) for c in h.get('chains', [])[:60] if 0 <= int(c['id']) < 1700])
    except (KeyError, ValueError, TypeError, struct.error): raise outfit.Problem('The edit arrived damaged. Try again.')
def save(E, st):
    f = path(E['asset'], E['src']); st = check(E, st); f.parent.mkdir(parents=True, exist_ok=True); t = f.with_name('saving_'+f.name); P = final(E, st)[0]
    np.savez(t, stamp=E['stamp'], meta=json.dumps(dict({k: st[k] for k in META}, bodies=E.get('bodies', []))), at=P.astype(np.float32), **{k: st[k] for k in (*FIELDS, 'cut') if st.get(k) is not None}); t.replace(f); return dict(ok=1)
def saved_bodies(a, src):
    f = path(a, src)
    if not f.exists(): return []
    with np.load(f) as z: return json.loads(str(z['meta'])).get('bodies', [])
def load(E):
    """-> state, note for the user. An edit made on another version of the outfit keeps its movement, not its cuts"""
    f = path(E['asset'], E['src'])
    if f.exists():
        with np.load(f) as z: r = {k: z[k] for k in z}
        m = json.loads(str(r['meta'])); st = dict(dict(chains=[], stand='auto', whole=False), **{k: r.get(k) for k in (*FIELDS, 'cut')}, **{k: v for k, v in m.items() if k in META}); now = {p['label']: p for p in E['pieces']}; st['pieces'] = [dict(p, skin=now[p['label']]['skin'], kind=now[p['label']]['kind']) if p['label'] in now else p for p in st['pieces']]
        if str(r['stamp']) == E['stamp']: return check(E, st), None
        s = start(E); s['sliders'] = m['sliders']; s['feel'] = m['feel']; old = {p['id']: p for p in m['pieces']}; pc = np.zeros(len(r['o']), int); pc[r['tri']] = np.repeat(r['tp'][:, None], 3, 1); lab = [p['label'] for p in E['pieces']]; own = np.array([lab.index(old[i]['label']) if i in old and old[i]['label'] in lab else -1 for i in range(max(old)+1)])
        s['B'] = moves(E, dict(pos=r['at']-r['B'], piece=own[pc], labels=lab, D=r['B'])); return s, 'This outfit changed since you edited it. Your moves and sliders are kept, but deleted, split and copied pieces are back to how they came.'
    r = brush.load(E['asset'], E['src'])   # brush edits from before there was an editor
    if r:
        s = start(E); lab = [p['label'] for p in E['pieces']]; own = np.array([lab.index(x) if x in lab else -1 for x in r['labels']]+[-1]); s['B'] = moves(E, dict(pos=r['pos'], piece=own[r['piece']], labels=lab, D=r['D'])); return s, None
    return None, None
def moves(E, r):
    """movement by hand taken over to other points of the same piece"""
    n = len(E['pos']); p = np.zeros(n, int); p[E['tri']] = np.repeat(E['tp'][:, None], 3, 1); o = np.zeros((n, 3), np.float32)
    if len(r['pos']) == n and np.array_equal(r['pos'], E['pos']): return r['D'].astype(np.float32)
    for i in range(len(E['pieces'])):
        q = np.nonzero(r['piece'] == i)[0]; k = np.nonzero(p == i)[0]
        if len(q) < 6 or not r['D'][q].any() or not len(k): continue
        u, f = np.unique(r['pos'][q], axis=0, return_index=True); m, w = shape.near(E['pos'][k], u.astype(np.float32), min(4, len(u)-1)); far = np.linalg.norm(u[m]-E['pos'][k][:, None], axis=2).min(1); o[k] = np.einsum('nkj,nk->nj', r['D'][q][f][m], w)*(far < 3)[:, None]
    return o
def current(a, src, b=None): E = with_bodies(base(a, src, b), saved_bodies(a, src)); return E, load(E)[0] or start(E)
def seen(st):
    """without the skin that clothes cover: this is what goes into the game"""
    if st.get('cut') is None or not st['cut'].any(): return st
    k = st['cut'] == 0; return dict(st, tri=st['tri'][k], tp=st['tp'][k], ts=st['ts'][k], cut=None)
# ---- edited outfit as plain arrays
def flip(E):
    """bone numbers of the other side: by name, else the bone that sits there"""
    if 'flip' not in E:
        n = list(E['names']); at = {x: i for i, x in enumerate(n)}; other = lambda c: dict(L='R', R='L', l='r', r='l')[c]; f = np.arange(len(n)); P = np.asarray(E['bones'], float)
        for i, x in enumerate(n):
            y = re.sub(r'(?<![A-Za-z])([LlRr])(?![a-z])|(?<=[a-z])([LR])(?=$|\d|_)', lambda m: other(m.group(0)), x)
            if y != x and y in at: f[i] = at[y]; continue
            d = np.linalg.norm(P-P[i]*[-1, 1, 1], axis=1); j = int(d.argmin()); f[i] = j if d[j] < 1 and d[i] > 1 and y == x else i
        E['flip'] = f
    return E['flip']
def take(X, st, mirror=False):
    """values of the base points -> values of the edited points"""
    r = X[st['o'][:, 0]].copy() if st['w'] is None else np.einsum('nk...,nk->n...', X[st['o']], st['w']).astype(np.float32)
    if mirror: r[st['mir'] > 0, 0] *= -1
    return r
def final(E, st, sl=None):
    """-> positions with hand movement, without it. sl: slider values that count now"""
    X = E['pos'] if not (st['bare'] and E['bare'] is not None) else E['pos']+E['bare']
    if sl:
        d = shape.mix(deltas(E), sl)
        if np.ndim(d): X = X+d
    p = take(X.astype(np.float32), st, True); return p+st['B'], p
def geo(P, t, w, n):
    c = np.cross(P[t[:, 1]]-P[t[:, 0]], P[t[:, 2]]-P[t[:, 0]]); g = np.stack([np.bincount(w[t].ravel(), np.repeat(c[:, k], 3), n) for k in range(3)], 1); return (g/np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12))[w]
def reshade(N, P0, P1, t, pc):
    """shading follows a changed surface: P0 -> P1"""
    _, w = np.unique(np.c_[np.round(P0, 3), pc], axis=0, return_inverse=True); w = w.ravel(); n = w.max()+1; g0, g1 = geo(P0.astype(float), t, w, n), geo(P1.astype(float), t, w, n); s = 1 if (g0*N).sum() >= 0 else -1; c = (g1-g0)*s; k = np.linalg.norm(c, axis=1) > 1e-4; N = N.copy(); v = N[k]+c[k]; N[k] = v/np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9); return N
def weights(E, st):
    """bones and shares of every edited point, best 4"""
    f = flip(E); k = E['bi'].shape[1]
    if st['w'] is None: g, v = E['bi'][st['o'][:, 0]].astype(np.int64), E['bw'][st['o'][:, 0]].astype(float)
    else: g, v = E['bi'][st['o']].reshape(-1, 3*k).astype(np.int64), (E['bw'][st['o']]*st['w'][..., None]).reshape(-1, 3*k).astype(float)
    m = st['mir'] > 0; g[m] = f[g[m]]
    if g.shape[1] > 4 or m.any():
        nb = len(E['names']); row = np.repeat(np.arange(len(g)), g.shape[1]); key = row*nb+g.ravel(); u, inv = np.unique(key, return_inverse=True); s = np.bincount(inv.ravel(), v.ravel()); r, b = u//nb, u % nb; o = np.lexsort((-s, r)); r, b, s = r[o], b[o], s[o]; first = np.searchsorted(r, r); j = np.arange(len(r))-first; q = j < 4; G = np.zeros((len(g), 4), np.int64); V = np.zeros((len(g), 4)); G[r[q], j[q]] = b[q]; V[r[q], j[q]] = s[q]; g, v = G, V
    g, v = g.astype(np.int32), (v/np.maximum(v.sum(1, keepdims=True), 1e-9)).astype(np.float32)
    if st.get('wo') is not None:
        m = st['wo'] > 0; g, v = g[:, :4].copy(), v[:, :4].copy(); g[m] = st['wb'][m]; v[m] = st['wv'][m]/np.maximum(st['wv'][m].sum(1, keepdims=True), 1).astype(np.float32)
    return g, v
def expand(E, st, sl=None):
    """everything the builders need. Points that were only separated by splitting a piece are joined again"""
    own = np.zeros((len(st['o']), 9), int) if st.get('wo') is None else np.c_[st['wo'], st['wb']*(st['wo'] > 0)[:, None], st['wv']*(st['wo'] > 0)[:, None]]; key = np.c_[own, st['o'].astype(np.int64), np.zeros((len(st['o']), 3), int) if st['w'] is None else np.round(st['w']*1e5), st['mir'], np.round(st['B']*1e4)].astype(np.int64); pc = np.zeros(len(st['o']), int); pc[st['tri']] = np.repeat(st['tp'].astype(int)[:, None], 3, 1)
    P1, P0 = final(E, st, sl); N0 = take(E['nor'], st, True); N0 /= np.maximum(np.linalg.norm(N0, axis=1, keepdims=True), 1e-9); t = st['tri'].astype(np.int64); N = reshade(N0, final(E, dict(st, bare=False))[1], P1, t, pc) if E['src'] == 'import' else reshade(N0, P0, P1, t, pc); T = take(E['tan'], st, True); T[st['mir'] > 0, 3] *= -1; g, v = weights(E, st)
    plain = st['mir'] == 0
    if st['w'] is not None: plain &= st['w'].max(1) > .9999
    top = st['o'][:, 0] if st['w'] is None else np.take_along_axis(st['o'], st['w'].argmax(1)[:, None], 1)[:, 0]; vid = np.where(plain, E['vid'][top], -1); _, f, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); used = np.unique(inv[t]); f = f[used]; lut = np.full(inv.max()+1, -1); lut[used] = np.arange(len(used))
    return dict(co=P1[f], at=P0[f], nor=N[f], tan=T[f], uv=take(E['uv'], st)[f], bi=g[f], bw=v[f], vid=vid[f], tri=lut[inv[t]], sec=st['ts'].astype(np.int64), tp=st['tp'].astype(int), own=(st['wo'][f] > 0) if st.get('wo') is not None else np.zeros(len(f), bool))
def join(z):
    """new points that only differ in shading or texture position become one again (corners keep their own), or simplifying would tear the seams open"""
    n = z['vid'] <= 0; k = np.nonzero(n)[0]
    if not len(k): return z
    _, f, inv = np.unique(np.c_[np.round(z['co'][k]*1e3), z['bi'][k], np.round(z['bw'][k]*200)].astype(np.int64), axis=0, return_index=True, return_inverse=True); keep = np.nonzero(~n)[0]; lut = np.zeros(len(n), np.int64); lut[keep] = np.arange(len(keep)); lut[k] = len(keep)+inv.ravel(); s = np.r_[keep, k[f]]
    return dict(z, tri=lut[z['tri']].astype(z['tri'].dtype), **{x: z[x][s] for x in ('co', 'vid', 'bi', 'bw')})
def fold(E, st):
    """hand movement per base point when that is all the user changed, None when triangles are gone, copied, torn apart or on another material, or she has to stand barefoot (new physics file)"""
    if st.get('stand') == 'bare' or st['w'] is not None or st['mir'].any() or len(st['tri']) != (~E['hid']).sum() or st.get('wo') is not None and st['wo'].any(): return None
    k = lambda t, s: np.sort(np.sort(t.astype(np.int64), 1)@np.array([1 << 42, 1 << 21, 1])*16+s); h = ~E['hid']; o = st['o'][:, 0].astype(np.int64)
    if not np.array_equal(k(o[st['tri']], st['ts'].astype(np.int64)), k(E['tri'][h], E['ts'][h])): return None
    D = np.zeros((len(E['pos']), 3), np.float32); D[o] = st['B']; return D if np.abs(D[o]-st['B']).max() < 1e-4 else None
# ---- finished models
def nearest(E, L):
    """for every point of the lower detail levels: 4 points of the same material on the full model"""
    me = E['stamp'], len(L[0]['sections'])
    if me not in NEAR:
        r = {}
        for k, x in enumerate(L[1:], 1):
            n, w = np.zeros((x['nverts'], 4), np.int64), np.zeros((x['nverts'], 4), np.float32)
            for s, s0 in zip(x['sections'], L[0]['sections']):
                a, b = slice(s['basevert'], s['basevert']+s['verts']), slice(s0['basevert'], s0['basevert']+s0['verts']); P, Q = x['pos'][a], L[0]['pos'][b]
                if len(Q) < 5: n[a] = s0['basevert']; w[a] = .25; continue
                m, _ = shape.near(P.astype(np.float32), Q.astype(np.float32), 4); d = 1/(np.linalg.norm(Q[m]-P[:, None], axis=2)+1e-3); n[a] = m+s0['basevert']; w[a] = d/d.sum(1, keepdims=True)
            r.update({'near%d' % k: n, 'nw%d' % k: w})
        while len(NEAR) > 2: NEAR.pop(next(iter(NEAR)))
        NEAR[me] = r
    return NEAR[me]
def rigged(st): return bool(st['chains'])
def barefoot(E, st, P, tri):
    """does she have to stand lower than the outfit does by itself? Only when shoes were taken off"""
    if st['stand'] != 'auto': return st['stand'] == 'bare'
    return rig.stands(P, tri) and not rig.stands(E['pos'], E['tri'][~E['hid']])
def finish(a, src, b0, sl, say=lambda t: None):
    """game or Blender outfit with sliders and every edit -> model file, notes, state, how to change its store entry (None or function: imports -> imports, more packages)"""
    E, st = current(a, src, b0); st = seen(st); given = b0; info = E['info']; rep = []; head = outfit.is_head(a); after = None; im1 = None
    if E.get('slot') and (st['ts'] == len(E['sections'])-1).any():
        say('Adding a skin material…'); im0 = mats.imports(a); b0, im1, _ = mats.add(a, b0, im0, E['slot']); L, *_, sec = outfit.model(b0); info = dict(info, sections=sec(L[0]), lods=[sec(x) for x in L[1:]])
    b = b0
    if sl:
        if a[:6] not in shape.girls() or head: raise outfit.Problem('Sliders do not work for this character yet.')
        b, n, far = shape.bake(b, a[:6], sl, E['skins']); rep.append('sliders moved %d points, up to %.1f cm' % (n, far))
    D = fold(E, st); chains = [c for c in st['chains'] if st['wo'] is not None and np.isin(st['wb'][st['wo'] > 0], [rig.CODE+c['id']*32+j for j in range(len(c['J']))]).any()]
    if chains and head: raise outfit.Problem('Chains made by hand do not work on hair and hats yet.')
    if D is None:
        say('Cutting and joining the pieces…'); X = expand(E, st, sl); t = X['tri']; vid = X['vid'].copy()
        if chains:
            say('Adding the chains…'); R = rig.assign(chains, skel.skeleton(b)[0]); b, num = rig.bones(b, a, R); m = X['bi'] >= rig.CODE; X['bi'][m] = [num[int(x)] for x in X['bi'][m]]
        L = mesh.lods(b)
        if X['own'].any():   # weights on bones a material does not use yet need new points
            pt = np.zeros(len(X['co']), int); pt[t] = np.repeat(X['sec'][:, None], 3, 1)
            for i, s in enumerate(L[0]['sections']): k = X['own'] & (pt == i); k[k] = ((X['bw'][k] > 0) & ~np.isin(X['bi'][k], s['bonemap'])).any(1); vid[k] = -1
        z = dict(co=X['co'], vid=(vid+1).astype(np.int64), bi=X['bi'], bw=X['bw'], tri=t, sec=X['sec'], luv=X['uv'][t], lnor=X['nor'][t], ltan=X['tan'][t], **nearest(E, mesh.lods(b0))); z = join(z); d = outfit.PROJECTS/a/'data'; d.mkdir(parents=True, exist_ok=True)
        try: b, r = outfit.apply(b, z, info)
        except outfit.NoRoom: say('Making the lower detail levels…'); b, r = outfit.apply(b, z, info, outfit.simplifier(z, info, d, L))
        for n in ('new.npz', 'lods.npz'): (d/n).unlink(missing_ok=True)
        rep += r; bare = not head and rig.own_file(a) is not None and barefoot(E, st, X['co'], t)
        if chains or bare:
            G = rig.groups(R) if chains else []; whole = with_bodies(base(a, src, given), [a[:6]] if not E.get('bodies') and a[:6] in shape.girls() else E.get('bodies', [])); body = final(whole, start(whole), sl)[0][np.unique(whole['tri'][whole['tp'] >= GUEST])] if whole.get('bodies') else final(E, start(E), sl)[0]
            N, par, q, w, y, _ = skel.skeleton(b); ball = swing.hipball(body.astype(float), R if chains else [], skel.globals_(par, q, w, y)[N.index(swing.PELVIS)]); state = b
            def after(im): return rig.outfit_file(a, state, im if im1 is None else im1, G, ball, bare)
            if bare: rep.append('She stands barefoot now, 4.5 cm lower than with shoes.')
    elif D.any():
        r = dict(pos=E['pos'], piece=brush.pieces(dict(nverts=len(E['pos'])), E['info']['sections']), labels=[s['label'] for s in E['info']['sections']], D=D); b, n, far = brush.bake(b, r, b0); rep.append('your edits moved %d points, up to %.1f cm' % (n, far))
    if b is not b0 and any(s['cloth'] for s in E['info']['sections']) and not any('was simulated cloth' in r for r in rep): rep.append('NOTE: swinging cloth can keep its old shape')
    if im1 is not None and not after:
        done = b
        def after(im): return done, im1, [], []
    return b, rep, st, after
