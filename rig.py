"""Bones, swinging and standing height for every outfit, on top of swing.py (which knows how an imported dress swings by itself).
Chain (made by hand or taken over from the automatic one): dict(id, name, J=[[x, y, z] ...] top to tip, at='hips', feel='light').
In an edit its joints are bones with the numbers CODE+id*32+joint."""
import functools, re, struct
import numpy as np
import iostore, look, mesh, newfile as nf, outfit, pack, skel, swing, vt, zen
CODE = 10000
SIDE = lambda s: [x.replace('#', s) for x in ('Bn_Twist_Bip001_#_UpperArm2', 'Bn_Socket_Bn_Twist_#_UpperArm', 'Bn_Twist_Bip001_#_UpperArm1')]
# where a chain can hang: name for the user, bones of the shared skeleton that carry free chains there, main bone (for the preview)
PLACES = {'hips': ('Hips', ['Bn_Socket_Pelvis'], 'Bip001-Pelvis'), 'belly': ('Belly', ['Bn_Socket_Spine1'], 'Bip001-Spine1'), 'chest': ('Chest', ['Bn_Socket_Spine2', 'Bn_Socket_Spine3'], 'Bip001-Spine2'), 'back': ('Upper back', ['Bn_Socket_Spine3'], 'Bip001-Spine3'), 'neck': ('Neck', ['Bn_Shape_Neck', 'Bn_Socket_Bn_Twist_Neck'], 'Bip001-Neck'),
          **{k+s: (('Left ' if s == 'L' else 'Right ')+n, [b.replace('#', s) for b in B], 'Bip001-%s-%s' % (s, m)) for s in 'LR' for k, n, B, m in (
              ('shoulder', 'shoulder', ['Bn_Socket_#_Clavicle', 'Bn_Socket_Bn_Shape_Shoulder_#'], 'Clavicle'), ('arm', 'upper arm', SIDE('#'), 'UpperArm'), ('forearm', 'forearm', ['Bn_Socket_#_Forearm', 'Bn_Socket_Bn_Twist_#_Forearm1'], 'Forearm'), ('thigh', 'thigh', ['Bn_Socket_Bn_Twist_#_Thigh', 'Bn_Socket_#_Thigh'], 'Thigh'), ('calf', 'calf', ['Bn_Socket_#_Calf'], 'Calf'))}}
SECFILE = 'M1/Content/Characters/PC/AnimBP/Sec/F/BP_Sec_PC_018_A_F_BODY_067.uasset'   # 067: the file imports use; can lower her for bare feet and has 4 swing blocks that can be exchanged
BARE = -4.5
@functools.lru_cache(1)
def shared():
    """the skeleton all girls share: names, parents, children, matrices at rest"""
    b = iostore.game().read(vt.F['M1/Content/Characters/PC/PC_Skeleton.uasset'], vt.dec); N, par, Q, T, S, _ = skel.skeleton(b); kids = {}
    for i, p in enumerate(par): kids.setdefault(int(p), []).append(i)
    return list(N), [int(p) for p in par], kids, skel.globals_(par, Q, T, S), {n: i for i, n in enumerate(N)}
@functools.lru_cache(None)
def free_chains(socket):
    """[[names: standing first bone or None, swinging bones ...]] that hang from this bone, shortest first"""
    N, par, kids, _, at = shared(); out = []
    for i in kids.get(at.get(socket, -2), []):
        if not re.match(r'Bn_(Sec_|Scarf|Cape|Hood|Ribbon)', N[i]): continue
        c = [i]; base = re.sub('_Paren?t?e?t?$', '', N[i])
        while kids.get(c[-1]):
            k = [j for j in kids[c[-1]] if N[j].startswith(base)]
            if not k: break   # what hangs on under another name belongs to something else
            c.append(min(k, key=lambda j: (len(N[j]), N[j])))
        n = [N[j] for j in c]; out.append(n if '_Par' in n[0] else [None]+n)
    return sorted(out, key=lambda c: (len(c), c[0] or c[1]))
def resample(J, k):
    J = np.asarray(J, float); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(J, axis=0), axis=1))]; s = np.linspace(0, d[-1], k); return np.stack([np.interp(s, d, J[:, c]) for c in range(3)], 1)
def frames(J, back):
    """matrix per joint: x along the chain, y towards the body (like the game's own skirts)"""
    k = len(J); M = np.tile(np.eye(4), (k, 1, 1)); inw = np.array([back[0]-J[0, 0], back[1]-J[0, 1], 0.]); inw = inw if np.linalg.norm(inw) > .5 else np.array([0, 1., 0])
    for j in range(k):
        x = J[j+1]-J[j] if j+1 < k else J[j]-J[j-1]; x = x/(np.linalg.norm(x)+1e-9); y = inw-x*(x@inw); y = y if np.linalg.norm(y) > 1e-3 else np.cross(x, [1., 0, 0]); y /= np.linalg.norm(y); M[j][:3, :3] = np.stack([x, y, np.cross(x, y)], 1); M[j][:3, 3] = J[j]
    return M
def assign(chains, have):
    """a free chain of the game for every chain of the user -> [dict(id, feel, at, parent, names, M, first)]. have: bones the model has already"""
    used = set(have); out = []; N, par, kids, G, at = shared()
    for c in chains:
        J = np.asarray(c['J'], float)
        if len(J) < 2 or c['at'] not in PLACES: raise outfit.Problem('Chain "%s" needs at least two joints.' % c.get('name', ''))
        n0 = len(J); F = [(0 if re.match(r'Bn_Sec_Skirt\d\d_Parent$', f[0] or '') else 1, q, len(f)-1, f, socket) for q, socket in enumerate(PLACES[c['at']][1]) for f in free_chains(socket) if len(f) > 2 and not used & {x for x in f if x}]   # the big skirt chains first: they are proven in the game
        if not F: raise outfit.Problem('The game has no free chain left for "%s" at that place (%s). Hang it from another place or delete a chain.' % (c.get('name', ''), PLACES[c['at']][0].lower()))
        fit = [x for x in F if x[2] >= n0]
        if not fit: J = resample(J, max(x[2] for x in F)); fit = [x for x in F if x[2] >= len(J)]   # the game has none that long there: fewer joints over the same length
        _, _, _, f, socket = min(fit, key=lambda x: x[:3]+(x[3][1],)); pick = socket, f
        socket, f = pick; f = f[:len(J)+1]; used |= {x for x in f if x}; M = frames(J, G[at[PLACES[c['at']][2]]][:3, 3] if PLACES[c['at']][2] in at else [0, 0, 0]); up = M[0].copy(); up[:3, 3] = J[0]+(J[0]-J[1])/np.linalg.norm(J[0]-J[1])*2
        out.append(dict(id=c['id'], feel=c.get('feel', 'light'), at=c['at'], parent=socket, names=([f[0]] if f[0] else [])+f[1:], M=np.concatenate([[up], M]) if f[0] else M, first=f[1], joints=len(J), of=n0, J=J))
    return out
def add(b, asset, want):
    """model with more bones -> bytes, {name: number}. want: [(name, parent, matrix at rest)], parents first"""
    N, par, Q, T, S, _ = skel.skeleton(b); num = {n: i for i, n in enumerate(N)}; want = [w for w in want if w[0] not in num]
    if not want: return b, num
    k = len(N); G = {n: g for n, g in zip(N, skel.globals_(par, Q, T, S))}; D, was = swing.rebuild.take_all(b), len(b); b, ix = swing.addnames(b, [w[0] for w in want]); o = skel.skeleton(b)[5]; info, pose, amap = b'', b'', []; at = k
    for n, p, M in want:
        L = np.linalg.inv(G[p])@M; s = np.linalg.norm(L[:3, :3], axis=0); info += struct.pack('<IIi', ix[n], 0, num[p]); pose += np.array([*swing.quat(L[:3, :3]/s), *L[:3, 3], 1, 1, 1], '<f4').tobytes(); amap.append(struct.pack('<IIi', ix[n], 0, at)); G[n] = M; num[n] = at; at += 1
    i = o+4+12*k; p = i+4+40*k; m = p+4+12*k; assert struct.unpack_from('<i', b, i)[0] == struct.unpack_from('<i', b, p)[0] == k, 'bone tables'
    new = struct.pack('<i', at)+b[o+4:i]+info+struct.pack('<i', at)+b[i+4:p]+pose+struct.pack('<i', at)+b[p+4:m]+b''.join(amap); b = swing.splice(b, asset, o, m, new)
    for d in D: d['span'] = tuple(x+len(b)-was for x in d['span']); d['req'], d['act'] = [np.concatenate([d[x], np.arange(k, at)]) for x in ('req', 'act')]
    return swing.rebuild.put_all(b, D, asset), num
def with_parents(names, have):
    """[(name, parent, matrix)] from the shared skeleton for bones a model lacks, their missing parents included"""
    N, par, kids, G, at = shared(); have = set(have); out = []
    def go(n):
        if n in have or n not in at: return
        p = N[par[at[n]]]; go(p); out.append((n, p, G[at[n]])); have.add(n)
    for n in names: go(n)
    return out
def bones(b, asset, R):
    """model with the joints of assigned chains -> bytes, {code in the edit: bone number}"""
    N = skel.skeleton(b)[0]; want = with_parents([r['parent'] for r in R], N)
    for r in R:
        p = r['parent']
        for n, M in zip(r['names'], r['M']): want.append((n, p, M)); p = n
    b, num = add(b, asset, want); k = lambda r: r['names'][-r['joints']:]; return b, {CODE+r['id']*32+j: num[k(r)[round(j*(r['joints']-1)/max(r.get('of', r['joints'])-1, 1))]] for r in R for j in range(r.get('of', r['joints']))}
# ---- the physics file
def blocks(b):
    """swing blocks of a physics file: [dict(at = where its list starts, roots, end = behind its last value or None, inside = in the part of the file that can be changed)]"""
    N = skel.namemap(b); r = []; d, lo = next((e, s) for e, s in zip(zen.exports(b), zen.place(b)) if e['name'].startswith('Default__')); H = [m.start() for m in re.finditer(re.escape(swing.HEAD), b)]
    for h, nx in zip(H, H[1:]+[len(b)]):
        q = h+len(swing.HEAD)+8
        if q+4 > len(b): continue
        c, = struct.unpack_from('<i', b, q)
        if not 0 < c < 60 or q+4+10*c > len(b): continue
        L = [(b[q+4+10*j:q+6+10*j], *struct.unpack_from('<II', b, q+6+10*j)) for j in range(c)]
        if all(x == swing.ROOT and n < len(N) and z == 0 for x, n, z in L): z = b.find(swing.TAIL, q); r.append(dict(at=q, roots=[N[n] for _, n, _ in L], end=z+len(swing.TAIL) if 0 < z < min(nx, q+1200) else None, inside=lo <= q < lo+d['size']))
    return r
def content(name, roots, feel, ball, torso):
    """bytes of one block: which chains, how they swing, what they bump into"""
    f = struct.pack; damp, d2, d3, stiff, grav, angle, pull = swing.FEEL[feel]; cap = [*swing.LEGS]+([('Bip001-Spine2', 9.5, 22., (0, 1.5, 0), (90, 0, 0))] if torso else [])
    x = f('<i', len(roots))+b''.join(swing.ROOT+name(n) for n in roots)+bytes.fromhex('801b401f')+f('<7f', 1, damp, d2, d3, stiff, grav, angle)+bytes.fromhex('800f56')+f('<f', .7)+b'\x01'+f('<i', len(cap)+1)
    x += b''.join(b'\x00\x0b'+f('<2f', r, l)+swing.ROOT+name(n)+f('<6f', *o, *q) for n, r, l, o, q in cap)+b'\x80\x0b\x10'+f('<2f', ball[0], 10.)+swing.ROOT+name(swing.PELVIS)+f('<3f', *ball[1])
    return x+(bytes.fromhex('800b01')+bytes(8)+f('<f', pull) if pull else bytes.fromhex('800b03'))+bytes.fromhex('010007010000')+f('<f', .2)+swing.TAIL
def groups(R):
    """chains that swing the same way share a block: [(feel, upper body?, [first bones])]"""
    G = {}
    for r in R: G.setdefault((r['feel'], r['at'] not in ('hips', 'thighL', 'thighR', 'calfL', 'calfR')), []).append(r['first'])
    return [(f, t, x) for (f, t), x in G.items()]
def physics(b, G, ball, keep=()):
    """067's file with the blocks for groups G (and copies `keep` = [(raw bytes, {place: bone name})] of another outfit's blocks) in place of its own, which only move little strings of 067"""
    order = ['Bn_Sec_BackString1_Parent', 'Bn_Sec_ForearmString1_L1_Parent', 'Bn_Sec_Necklace11', 'Bn_Sec_Shape_Tw_L_Acc4']; todo = [('new', g) for g in G]+[('copy', k) for k in keep]
    while len(todo) > len(order):   # more kinds of swinging than places: the two smallest of the user's go together
        n = [i for i, t in enumerate(todo) if t[0] == 'new']
        if len(n) < 2: raise outfit.Problem('Too many different ways of swinging in one outfit.')
        a, c = sorted(n, key=lambda i: len(todo[i][1][2]))[:2]; f, t, x = todo[c][1]; todo[c] = ('new', (f, t or todo[a][1][1], x+todo[a][1][2])); todo.pop(a)
    names = [n for f, t, x in G for n in x]+[c[0] for c in swing.LEGS]+(['Bip001-Spine2'] if any(t for _, t, _ in G) else [])+[swing.PELVIS]+[n for _, w in keep for n in w.values()]; b, ix = swing.addnames(b, names); name = lambda n: struct.pack('<II', ix[n], 0); cdo = next(e['name'] for e in zen.exports(b) if e['name'].startswith('Default__'))
    for first, (kind, v) in zip(order, todo):
        q = next((q for q in blocks(b) if q['roots'][0] == first), None)
        if not q or not q['end']: raise outfit.Problem('The game changed its physics file (update?). The Studio needs an update first.')
        if kind == 'new': x = content(name, v[2], v[0], ball, v[1])
        else:
            x = bytearray(v[0])
            for p, n in v[1].items(): x[p:p+8] = name(n)
            x = bytes(x)
        b = swing.splice(b, cdo, q['at'], q['end'], x)
    return b
def copies(b):
    """blocks of an outfit's own physics file, ready to move into another file -> [(raw bytes, {place: bone name})], first bones that could not come along"""
    N = skel.namemap(b); out, lost = [], []
    for q in blocks(b):
        if not q['end']: lost += q['roots']; continue
        x = b[q['at']:q['end']]; at = {4+10*j+2: n for j, n in enumerate(q['roots'])}
        for m in re.finditer(re.escape(swing.ROOT), x):
            p = m.end()
            if p+8 > len(x) or p in at: continue
            n, z = struct.unpack_from('<II', x, p)
            if z == 0 and n < len(N) and re.match(r'(Bn_|Bip001|Pt_)', N[n]): at[p] = N[n]
        out.append((x, at))
    return out, lost
def more_roots(b, G):
    """chains join the outfit's own block that fits best, so everything that swung before still does"""
    B = [q for q in blocks(b) if q['inside']]; names = [n for _, _, x in G for n in x]; low = any(not t for _, t, _ in G); best = max(range(len(B)), key=lambda i: (sum('Skirt' in r for r in B[i]['roots']) if low else sum(bool(re.search('Cape|Scarf|String|Sleeve|Ribbon|Shirts', r)) for r in B[i]['roots']), len(B[i]['roots']))); first = B[best]['roots'][0]
    b, ix = swing.addnames(b, names); q = next(q for q in blocks(b) if q['roots'][0] == first); c = len(q['roots']); x = struct.pack('<i', c+len(names))+b[q['at']+4:q['at']+4+10*c]+b''.join(swing.ROOT+struct.pack('<II', ix[n], 0) for n in names); cdo = next(e['name'] for e in zen.exports(b) if e['name'].startswith('Default__')); return swing.splice(b, cdo, q['at'], q['at']+4+10*c, x)
def lowered(b, bare):
    """067's file for bare feet (as it is) or for shoes"""
    import impbuild
    b, i = impbuild.height(b); struct.pack_into('<f', b, i, BARE if bare else 0.); return bytes(b)
def own_file(a): return next((p for p in look.imports(outfit.files()[0][a]) if '/BP_Sec_' in p), None)
def stands(P, tri):
    """does the lowest visible point belong to bare feet (they end 4 cm above the ground, the game lowers her for them)"""
    z = P[np.unique(tri)][:, 2].min(); return 3 < z < 8
def link(x, im, old, new, cls):
    """model x uses physics file `new` ('/Game/..', things inside named cls) instead of `old` -> bytes, store entry"""
    import impbuild
    plain = lambda n: re.sub(r'(_PC_\d+_[0-9a-f]{8}|_Mod[0-9a-f]{8})+$', '', n); q8 = impbuild.q8; o, cls = plain(impbuild.last(old)), plain(cls); assert im.count(q8(old)) == 1; im = im.replace(q8(old), q8(new)); x = bytearray(x); h = zen.head(bytes(x))['hs']
    for a, c in ((o+'_C', cls+'_C'), ('Default__'+o+'_C', 'Default__'+cls+'_C')):
        if a != c: assert bytes(x[:h]).count(q8(a)) == 1, a; i = bytes(x[:h]).find(q8(a)); x[i:i+8] = q8(c)
    return bytes(x), im
def outfit_file(a, x, im, G, ball, bare):
    """a game outfit gets chains and/or bare feet -> model, store entry, more packages for the mod, notes. G: groups()"""
    import impbuild, wear
    g = iostore.game(); t, ent = impbuild.entries(); own = own_file(a); note = []; b = g.read(vt.F[own], vt.dec); mine = [q for q in blocks(b) if q['inside']]
    if G and mine and not bare:   # its own file, with the new chains in it
        y = more_roots(b, G); src, cls = own, impbuild.last(impbuild.game(own)); note.append('NOTE: new chains swing like the rest of this outfit, not Light/Medium/Heavy')
    else:
        keep, lost = copies(b); N0 = set(skel.skeleton(x)[0]); first = lambda k: [n for p, n in k[1].items() if p < 4+10*struct.unpack_from('<i', k[0])[0]]; keep = sorted([k for k in keep if all(n in N0 for n in first(k))], key=lambda k: -len(first(k))); lost = [n for n in lost if n in N0]; src, cls = SECFILE, impbuild.last(impbuild.game(SECFILE))
        def rest():   # parts of the outfit whose settings cannot be copied: they swing with the Studio's settings
            low = [n for n in lost if re.search('Skirt|Thigh|Belt|Tail|Pelvis|Calf|Foot|Pants|Knee|Shirts|Glute', n)]; return [('normal', False, low)]*bool(low)+[('normal', True, [n for n in lost if n not in low])]*(len(low) < len(lost))
        while keep and len(keep)+min(len(G)+len(rest()), 4) > 4: lost += first(keep.pop())
        y = lowered(physics(g.read(vt.F[SECFILE], vt.dec), G+rest(), ball, keep), bare)
        if lost: note.append('NOTE: %d swinging part%s of this outfit use%s the Studio\'s settings now, so they can swing a bit differently' % (len(lost), 's' if len(lost) > 1 else '', '' if len(lost) > 1 else 's'))
        # little strings of 067 that the file still moves have to exist
        N, par, *_ = skel.skeleton(outfit.read('PC_018_A_F_BODY_067')[3]); still = {n for q in blocks(y) for n in q['roots']}
        for i, n in enumerate(N):
            if par[i] >= 0 and N[par[i]] in still: still.add(n)
        x, _ = add(x, a, with_parents(sorted(still), skel.skeleton(x)[0]))
    new = '%s_Mod%s' % (impbuild.game(src), __import__('hashlib').sha1(y).hexdigest()[:8]); e = ent(src); x, im = link(x, im, impbuild.game(own), new, cls); return x, im, [(impbuild.path(new), impbuild.q8(new)+bytes(t.chunk_id(vt.F[src]))[8:], wear.package_name(y, new), tuple(e))], note
