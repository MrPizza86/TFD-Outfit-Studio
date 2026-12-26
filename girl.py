"""What belongs to the GIRL and not to the outfit. The developers' own outfits follow this for every girl (checked on all of them):
  bones     places of the chest, face and neck bones in the body model are hers: her head model follows the body's bones, a difference opens the seam and pulls at her face
  chest     the chest pose in the physics file (BP_Sec) is hers
  face      the face step in the physics file: every girl but Viessa has it
facts() reads all of it from the game once per game version."""
import collections, functools, hashlib, json, re, struct
import numpy as np
import home, outfit, iostore, zen, skel, vt, look, impbuild, swing, rig, newfile as nf
NODE = re.compile(r'(M1)?AnimGraphNode_'); FACE = 'M1AnimGraphNode_ApplyFacialAdditive'; q8 = impbuild.q8; game = impbuild.game; last = lambda g: g.split('/')[-1]
raw = lambda p: iostore.game().read(vt.F[p], vt.dec)
CHEST = {nf.pid(game(p)): game(p) for p in vt.F if re.search(r'PC_\d+_A_Breast_PoseAsset\.uasset$', p)}
def rest(b):
    """{bone: (parent, 10 numbers: turn, home, size)}"""
    N, par, Q, T, S, _ = skel.skeleton(b); return {n: (N[par[i]] if par[i] >= 0 else None, np.r_[Q[i], T[i], S[i]]) for i, n in enumerate(N)}
def same(a, b): s = np.sign(np.dot(a[:4], b[:4])) or 1; return np.abs(a[:4]*s-b[:4]).max() < 2e-4 and np.abs(a[4:]-b[4:]).max() < 2e-3
def steps(b):
    """steps of a physics file in the order of their numbers"""
    N = skel.namemap(b); s, e = next((s, e) for e, s in zip(zen.exports(b), zen.place(b)) if e['name'].endswith('_C') and not e['name'].startswith('Default__')); d = b[s:s+e['size']]; L = []
    if 'StructProperty' not in N: return L
    for m in re.finditer(re.escape(struct.pack('<II', N.index('StructProperty'), 0)), d):
        i, k = struct.unpack_from('<II', d, m.end())
        if i < len(N) and NODE.match(N[i]): L.append(N[i]+('_%d' % (k-1) if k else ''))
    return L
ZERO = rb'(?:\0[\x03\x07\x09\x0b\x0d\x0f\x11\x13\x15]|\x80\x11\x08)\x80\x03\x01(?=\x01|\0\0\x80\x3f)'   # pointer to step number 0: the game writes a zero in a shorter way
def links(b):
    """[(place in the file, step it reads from)] of all pointers between steps"""
    n = len(steps(b)); s, e = next((s, e) for e, s in zip(zen.exports(b), zen.place(b)) if e['name'].startswith('Default__')); z = s+e['size']; L = [(m.start()+2, struct.unpack_from('<i', b, m.start()+2)[0]) for m in re.finditer(rb'\0\x03(?=[\x01-\xff]\0\0\0(?!\0\0\0\0))', b) if s <= m.start() < z and b[m.start()+2] < n]
    if steps(b)[:1] != ['AnimGraphNode_Root']: L += [(m.end()-1, 0) for m in re.finditer(ZERO, b) if s <= m.start() < z]
    return sorted(L)
def point(b, at, to):
    """a pointer gets another step"""
    if b[at-2] == 0x80: return swing.splice(b, next(e['name'] for e in zen.exports(b) if e['name'].startswith('Default__')), at-2, at+1, b'\0\x03'+struct.pack('<i', to))
    b = bytearray(b); struct.pack_into('<i', b, at, to); return bytes(b)
def cut(b, step):
    """the file with one step taken out of the chain: whoever read from it reads from the step before it"""
    S = steps(b); k = S.index(step); L = links(b)
    if step == FACE:   # found by what it holds: its input, a switch, the face root bone, the pose it works against
        N = skel.namemap(b); m = re.search(rb'\0\x03([\x01-\xff]\0\0\0)\x01\0\x03'+re.escape(struct.pack('<II', N.index('Bn_Facial_Root'), 0)), b); assert m, 'face step'; at = m.start()+2
    else:
        inp = S.index('AnimGraphNode_LinkedInputPose'); assert len(L) == len(S)-1; at = L[k-(k > inp)][0]   # simple chain: one pointer per step, none for the input
    before = next((v for p, v in L if p == at), None); before = struct.unpack_from('<i', b, at)[0] if before is None else before; use = [p for p, v in L if v == k and p != at]; assert len(use) == 1, ('pointers to the step', len(use)); return point(b, use[0], before)
def runs(b, step=FACE):
    """does this step take part"""
    S = steps(b)
    if step not in S: return False
    k = S.index(step); return any(v == k for _, v in links(b))
def chain(b):
    """numbers of the steps that take part, from the result back to the input (simple chains only)"""
    S = steps(b); inp = S.index('AnimGraphNode_LinkedInputPose'); L = links(b); assert len(L) == len(S)-1; P = [v for _, v in L]; P.insert(inp, None); r = [S.index('AnimGraphNode_Root')]
    while P[r[-1]] is not None: r.append(P[r[-1]]); assert len(r) <= len(S)
    return r
def read(g):
    """facts of one girl -> {head kind: {bones: {bone: [parent, numbers]}, chest: pose or None, face: bool, outfits: how many}}"""
    import wear
    _, ent = impbuild.entries(); C = {}; R = {}
    for a in outfit.files()[0]:
        if a[:6] == g and re.match(r'PC_\d+_A_(F|AGT|VAR|CMN|MF)_BODY_\d+$', a) and SKINFILE.get('Skin_%sA' % a): C.setdefault(wear.slothead(a), []).append(a)
    for k in wear.HEADS:
        L = C.get(k, []); chest, face, seen = collections.Counter(), collections.Counter(), collections.defaultdict(list)
        for a in L:
            p = rig.own_file(a)
            if not p: continue
            im = ent(p)[2]; c = [CHEST[x] for x in struct.unpack('<%dQ' % (len(im)//8), im) if x in CHEST]; chest[c[0] if c else ''] += 1; face[FACE in skel.namemap(raw(p))] += 1
        for a in L[::max(1, len(L)//5)][:5]:
            for n, v in rest(outfit.read(a)[3]).items(): seen[n].append(v)
        h = next((p for p in vt.F if p.endswith('/%s_A_Face_%s000.uasset' % (g, k))), None); H = rest(raw(h)) if h else {}; B = {n: v[0] for n, v in seen.items() if (len(v) > 2 or len(L) < 3) and all(same(v[0][1], x[1]) and v[0][0] == x[0] for x in v)}
        for n, v in H.items():   # chest and face: always as in her head model
            if re.search('Breast|Facial|FEye', n) and (n not in seen or n in B or any(same(v[1], x[1]) for x in seen[n])): B[n] = v
        own = [(c, i) for i, c in chest.most_common() if i]; R[k] = dict(bones={n: [p, v.tolist()] for n, (p, v) in B.items()}, chest=max(own)[1] if own else None, face=face[True] >= face[False] if face else g != 'PC_003', outfits=len(L))
    return R
def file(g): return home.here()/('girl_%s.json' % g)
SAY = [lambda t: None]
@functools.lru_cache(1)
def facts():
    """{girl: read(girl)}, read once per game version, several girls at a time"""
    import os, shape
    G = shape.girls(); todo = [g for g in G if not file(g).exists()]
    if todo: outfit.several([(outfit.HERE/'girl.py', g) for g in todo], max(1, min(6, (os.cpu_count() or 4)//2)), lambda k: SAY[0]('Reading every girl from the game… %d %%' % (100*k//len(todo))), 'Her facts could not be read from the game.')
    return {g: json.loads(file(g).read_text()) for g in G}
SKINFILE = {p.rsplit('/', 1)[1][:-7]: p for p in vt.F if '/CharacterSkin/' in p}
def fact(g, kind): F = facts()[g]; x = F[kind]; return x if x['outfits'] else dict(F['Adv_' if not kind else ''], bones=x['bones'] or F['Adv_' if not kind else '']['bones'])
def bones(b, src, g, kind, want=None):
    """model made for girl src -> her bones where g has them -> bytes, how many moved. Bones of the outfit itself (strings, skirts) stay where they are"""
    import shape
    A, B = fact(src, kind)['bones'], fact(g, kind if want is None else want)['bones']; N, par, Q, T, S, o = skel.skeleton(b); q = o+4+12*len(N)+4; G = skel.globals_(par, Q, T, S); V = np.c_[Q, T, S]; hit = {}
    for i, n in enumerate(N):
        p = N[par[i]] if par[i] >= 0 else None
        hers = bool(re.search('Breast|Facial|FEye', n))   # always the girl's; other bones only where the outfit left them at the first girl's place
        if n in B and B[n][0] == p and (hers or n in A and A[n][0] == p and same(np.array(A[n][1]), V[i])) and not same(np.array(B[n][1]), V[i]): hit[i] = np.array(B[n][1])
    if not hit: return b, 0
    W = V.copy(); below = set(hit)
    for i, v in hit.items(): W[i] = v
    for i in range(len(N)):   # what hangs on a moved bone keeps its place on the body
        if i in hit or par[i] not in below: continue
        below.add(i); n = N[i]
        if re.search('Breast|Facial|FEye', n) or any(n in X and same(np.array(X[n][1]), V[i]) for X in (A, B)): continue   # part of her body: goes along
        H = skel.globals_(par[:i+1], W[:i+1, :4], W[:i+1, 4:7], W[:i+1, 7:]); M = np.linalg.inv(H[par[i]])@G[i]; s = np.linalg.norm(M[:3, :3], axis=0); W[i] = np.r_[swing.quat(M[:3, :3]/s), M[:3, 3], s]
    r = bytearray(b); assert struct.unpack_from('<i', b, q-4)[0] == len(N); r[q:q+40*len(N)] = W.astype('<f4').tobytes(); return bytes(r), len(hit)
def donor(b, g, kind, ent):
    """a physics file WITH the face step for an outfit that came without: the closest one of the game, with this outfit's swinging parts in it -> bytes, its path"""
    keep, lost = rig.copies(b); n = len(keep); best = None
    for a in sorted(outfit.files()[0]):
        p = rig.own_file(a) if re.match(r'PC_\d+_A_F_BODY_0(1|2|3|4)\d$', a) else None
        if not p: continue
        c = raw(p); S = steps(c)
        if FACE not in S or not {re.sub(r'_\d+$', '', x) for x in steps(b)} <= {re.sub(r'_\d+$', '', x) for x in S}: continue
        B = rig.blocks(c)
        try: ok = len(links(c)) == len(S)-1 and len(chain(c)) == len(S)
        except (AssertionError, ValueError): ok = False
        if ok and len(B) >= n and all(x['end'] and x['inside'] for x in B) and len(B) == sum('AnimPhys' in x for x in S) and (best is None or len(B) < best[0]): best = len(B), p, c
        if best and best[0] == n: break
    if not best or lost: raise outfit.Problem('The physics of this outfit cannot be moved to another girl.')
    _, p, c = best; names = [x for _, w in keep for x in w.values()]; c, ix = swing.addnames(c, names); cdo = next(e['name'] for e in zen.exports(c) if e['name'].startswith('Default__')); order = [x['roots'][0] for x in rig.blocks(c)]
    spare = order[n:]
    for first, (x, w) in zip(order, keep):
        x = bytearray(x)
        for i, m in w.items(): x[i:i+8] = struct.pack('<II', ix[m], 0)
        k = next(z for z in rig.blocks(c) if z['roots'][0] == first); c = swing.splice(c, cdo, k['at'], k['end'], bytes(x))
    for first in spare:   # swinging parts of the other outfit that are left over: out of the chain
        S = steps(c); L = links(c); inp = S.index('AnimGraphNode_LinkedInputPose'); at = next(z['at'] for z in rig.blocks(c) if z['roots'][0] == first); before = [i for i, (pos, _) in enumerate(L) if pos < at]; k = before[-1]; k += k >= inp; assert 'AnimPhys' in S[k], S[k]; c = cut(c, S[k])
    return c, p
def physics(b, e, src_path, g, kind, ent):
    """physics file for girl g -> (bytes, store entry, path of the game file whose class it is); None when it fits her already"""
    want = fact(g, kind); has = FACE in skel.namemap(b) and FACE in steps(b); e = list(e); was = b; p = src_path
    if want['face'] and not has: b, p = donor(b, g, kind, ent); e = list(ent(p))
    elif has and not want['face']: b = cut(b, FACE)
    im = e[2]; old = [CHEST[x] for x in struct.unpack('<%dQ' % (len(im)//8), im) if x in CHEST]
    if old and want['chest'] and old[0] != want['chest']: b, e[2] = impbuild.redirect(b, im, {old[0]: want['chest']})
    return None if b == was else (b, tuple(e), p)
BPS = {nf.pid(game(p)): p for p in vt.F if '/BP_Sec' in p and p.endswith('.uasset')}
def used(im, pk, ent):
    """physics file a model uses -> (name '/Game/..', bytes, store entry, game file it is or was made from) or None"""
    ids = set(struct.unpack('<%dQ' % (len(im)//8), im))
    for p, c, b, e in pk:
        if '/BP_Sec' in p and nf.pid(game(p)) in ids: q = re.sub(r'_Mod[0-9a-f]{8}(?=\.uasset$)', '', p); return game(p), b, e, q if q in vt.F else p
    for i in ids:
        if i in BPS: return game(BPS[i]), raw(BPS[i]), ent(BPS[i]), BPS[i]
def rig_of(b, src):
    """head kind a model was made for, by the places of its chest bones. Only kinds this girl has a head model of"""
    import wear
    R = rest(b); n = {k: sum(same(np.array(v[1]), R[x][1]) for x, v in f['bones'].items() if x in R and 'Breast' in x) for k, f in facts()[src].items() if wear.headedge(src, k)}; return max(n, key=n.get)
def fit(x, im, pk, src, g, want=None, kind=None):
    """model of an outfit made for src, already in g's shape: gets her bones and a physics file of her own -> model, imports, all packages, notes"""
    import wear
    t, ent = impbuild.entries(); kind = rig_of(x, src) if kind is None else kind; want = kind if want is None else want; want = want if wear.headedge(g, want) else 'Adv_'; x, _ = bones(x, src, g, kind, want); bp = used(im, pk, ent)
    if not bp: return x, im, pk, []
    name, b, e, p = bp
    try: r = physics(b, e, p, g, want, ent)
    except (AssertionError, outfit.Problem, StopIteration, ValueError):   # at least the chest pose
        F = facts()[g][want]; had = F['face']; F['face'] = FACE in skel.namemap(b)
        try: r = physics(b, e, p, g, want, ent)
        finally: F['face'] = had
        note = ['NOTE: her face can look off in this outfit']
    else: note = []
    if not r: return x, im, pk, note
    y, e, q = r; new = '%s_%s_%s' % (game(q), g, hashlib.sha1(y).hexdigest()[:8])
    if q != p: im = im.replace(q8(name), q8(game(p))); x, im = rig.link(x, im, game(p), new, last(game(q)))
    else: assert im.count(q8(name)) == 1; im = im.replace(q8(name), q8(new))
    return x, im, [k for k in pk if game(k[0]) != name]+[(impbuild.path(new), q8(new)+bytes(t.chunk_id(vt.F[q]))[8:], wear.package_name(y, new), tuple(e))], note
if __name__ == '__main__':
    import sys
    f = file(sys.argv[1]); t = f.with_suffix('.tmp'); t.write_text(json.dumps(read(sys.argv[1]))); t.replace(f)
