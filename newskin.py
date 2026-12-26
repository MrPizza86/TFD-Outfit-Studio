"""New outfits NEXT TO the game's own ones (offline game only): own items for body and hair, for one girl or for all of them.
Every new outfit has a folder Outfits/New outfits/<mark>: info.json, items.json, mod/newskin_<mark>.* (models, skin files, pictures).
The game reads only ONE skin table and ONE names table, so apply() puts all outfits that are switched on into mods/newskin_tables.*, made from the game's current tables.
mods/newskin_items.json tells the launcher (backend/studio_items.py) which items there are; it keeps the save in step at every start.
  newskin.py job <folder> <PC_nnn>   (used by create: one girl's body, own program so several run at once)"""
import base64, collections, functools, hashlib, json, os, pathlib, pickle, re, shutil, struct, subprocess, sys
import numpy as np
import home, outfit, iostore, pack, zen, skel, vt, vtmake, look, mesh, newfile as nf, impbuild, rig, wear, shape, edit
import girl as girlfacts, pics
D = outfit.PROJECTS/'New outfits' if home.DEV or not home.tfd() else home.tfd()/'modloader'/'New outfits';   # next to the mods, so the Studio and the mod loader share them
q8 = impbuild.q8; path = impbuild.path; last = lambda g: g.split('/')[-1]; Problem = outfit.Problem
TABLE = 'M1/Content/Data/DataCenter/M1CustomizingItemData.uasset'; TEXT = 'M1/Content/Data/DataCenter/LocalizedString/M1StringProductJson.uasset'
MODEL = '/Game/Characters/PC/MESH/%s/A/Skel/SKIN/F/%s/%s_A_F_%s_%s'; SKIN = '/Game/Data/Customizing/CharacterSkin/F/%s_F/Skin_%s_A_F_%s_%sA'; ICON = '/Game/UI/Image/Icon_Customize/%s/Icon_Skin_F_%s_%s_%sA'
model = lambda g, k, m: MODEL % (g[3:], m, g, k, m); skinfile = lambda g, k, m: SKIN % (g, g, k, m)
KIND = {'BODY': dict(category=2, tid=282189000, frame='Skin_Share_Body_98', single='Skin_Body_CMN_311', text='Key_Skin_Body_CMN_51', row='Skin_Share_Body'), 'HEAD': dict(category=1, tid=282089000, frame='Skin_Share_Head_93', single='Skin_Head_CMN_246', text='Key_Skin_Head_CMN_49', row='Skin_Share_Head')}
info = lambda m: json.loads((D/m/'info.json').read_text(encoding='utf8'))
def save(p, v): t = p.with_suffix('.tmp'); t.write_text(json.dumps(v, indent=1, ensure_ascii=False), encoding='utf8'); os.replace(t, p)
stamp = home.stamp
def raw(p):
    """file of the game; the two big tables are kept unpacked until the game changes"""
    if p not in (TABLE, TEXT): return iostore.game().read(vt.F[p], vt.dec)
    t = iostore.game(); f = home.here()/(p.rsplit('/', 1)[1][:-7]+'.bin')
    if not f.exists(): b = t.read(vt.F[p], vt.dec); g = f.with_suffix('.tmp'); g.write_bytes(b); os.replace(g, f)
    return f.read_bytes()
def rename(src, sub):
    """a file with some of its names changed (each must be there once); the ids of renamed exports follow"""
    h = zen.head(src); A, end = zen.names_raw(src); assert all(sum(x == k for x, _ in A) == 1 for k in sub), [k for k in sub if sum(x == k for x, _ in A) != 1]
    return names(src, [(sub[x], nf.nameh(sub[x])) if x in sub else (x, y) for x, y in A], sub)
def names(src, L, sub={}):
    h = zen.head(src); _, end = zen.names_raw(src); old = zen.exports(src); enc = [x.encode('ascii') for x, _ in L]; assert len(set(x for x, _ in L)) == len(L); o = zen.namepos(src)
    blk = struct.pack('<IIQ', len(L), sum(map(len, enc)), 0xC1640000)+b''.join(y for _, y in L)+b''.join(struct.pack('>H', len(e)) for e in enc)+b''.join(enc); d = o+len(blk)-end; b = bytearray(src[:o]+blk+src[end:]); struct.pack_into('<I', b, 4, h['hs']+d); struct.pack_into('<5i', b, 24, *[x+d for x in h['off']])
    for e0, e in zip(old, zen.exports(bytes(b))):
        if e['hash'] and e0['name'] in sub: assert e0['hash'] == nf.pid(e0['name']), e0; struct.pack_into('<Q', b, e['o']+56, nf.pid(e['name']))
    return bytes(b)
# ---- the two tables
def split(b, start, ok, count):
    """data table -> (position of the number of rows, [(row name, start, end)])"""
    N = skel.namemap(b); s = zen.head(b)['hs']; end = s+zen.exports(b)[0]['size']; c = next(q for q in range(s, s+140) if struct.unpack_from('<I', b, q)[0] == count) if count else None; st = [x for x in start(b, s, end) if ok(N, b, x)]
    if c is None: c = st[0]-4
    if struct.unpack_from('<I', b, c)[0] != len(st): raise outfit.Problem('The game changed its outfit list: %d rows, %d understood. The Studio needs an update first.' % (struct.unpack_from('<I', b, c)[0], len(st)))
    return c, [(skel.fname(N, b, x), x, y) for x, y in zip(st, st[1:]+[end])], end
def okname(N, b, x): i, k = struct.unpack_from('<II', b, x); return i < len(N) and k < 100000 and bool(re.match('[A-Z0-9]', N[i]))
def skinrows(b): return split(b, lambda b, s, e: [s+x.start()-8 for x in re.finditer(rb'\x80[\x30-\x33]', b[s:e]) if x.start() >= 8 and s+x.start()-8 > b.index(b'.json\0', s)], okname, None)
TROW = b'\0\x03\0\0\0\0\x0c\0\0\0'
def textrows(b):
    """names table. The file ends with 4 bytes of its own AFTER the last row (the skin table has them in front): new rows go before them, else the game stops with a serial size mismatch"""
    c, rows, end = split(b, lambda b, s, e: [s+x.start()-8 for x in re.finditer(re.escape(TROW), b[s:e])], okname, None); n, x, y = rows[-1]
    if textread(b, c)[1] != end-4 or b[end-4:end] != bytes(4): raise outfit.Problem('The game changed its list of names. The Studio needs an update first.')
    return c, rows[:-1]+[(n, x, y-4)], end-4
def textread(b, c):
    """reads the names table from the number of rows on like the game does, only by the lengths written in it -> number of rows, where the last one ends"""
    N = skel.namemap(b); n, = struct.unpack_from('<I', b, c); q = c+4
    for _ in range(n):
        assert okname(N, b, q) and b[q+8:q+8+len(TROW)] == TROW, ('row start', q); q += 8+len(TROW)
        for _ in range(12):
            i, k = struct.unpack_from('<II', b, q); assert N[i].startswith('EM1Locale::') and k == 0, ('language', q); h = b[q+8:q+10]; q += 10; assert h in (b'\0\x09', b'\x80\x09'), h; zero = b[q] if h[0] else 0; q += h[0] == 0x80
            for f in range(4):
                if not zero >> f & 1: m, = struct.unpack_from('<i', b, q); q += 4+(m if m >= 0 else -2*m)
    return n, q
class Names:
    """name table that can grow"""
    def __init__(s, b): s.L = list(zen.names_raw(b)[0]); s.i = {x: k for k, (x, _) in enumerate(s.L)}; s.n0 = len(s.L)
    def __call__(s, x, num=0):
        if x not in s.i: s.i[x] = len(s.L); s.L.append((x, nf.nameh(x)))
        return struct.pack('<II', s.i[x], num)
def grow(b, c, end, N, new):
    """table with more rows"""
    x = bytearray(b); struct.pack_into('<I', x, c, struct.unpack_from('<I', b, c)[0]+len(new)); add = b''.join(new); r = bytearray(names(bytes(x[:end])+add+bytes(x[end:]), N.L)); e = zen.exports(bytes(r))[0]; struct.pack_into('<Q', r, e['o']+8, e['size']+len(add)); return bytes(r)
# ---- reading the game's skin table
def fstr(b, q):
    n, = struct.unpack_from('<i', b, q); q += 4; return (b[q:q-2*n].decode('utf-16le').rstrip('\0'), q-2*n) if n < 0 else (b[q:q+n].decode('latin1').rstrip('\0'), q+n)
def ustr(s): return pack.fstr(s) if s.isascii() else struct.pack('<i', -(len(s.encode('utf-16le'))//2+1))+s.encode('utf-16le')+b'\0\0'
REW = b'\x01\0\0\0\x80\x07\x06\x80\x07\x04'   # what follows the last girl of an item without stages
def girls(r, N):
    """the entries of an item -> [dict(stage, who, icon (small, big), files, paints)]; None when this item is built differently"""
    for m in re.finditer(rb'([\x01-\x40]\0\0\0)\x80\x17', r):
        try:
            q = m.end()-2; out = []
            for _ in range(m.group(1)[0]):
                assert r[q:q+2] == b'\x80\x17'; z, = struct.unpack_from('<H', r, q+2); q += 4; F = [0]*11
                def soft():
                    nonlocal q
                    a, k, c, l, n = struct.unpack_from('<5i', r, q); assert n == 0 and 0 <= a < len(N) and 0 <= c < len(N); q += 20; nm = lambda i, k: N[i]+('_%d' % (k-1) if k else ''); return nm(a, k), nm(c, l)
                for f in range(11):
                    if z >> f & 1: F[f] = [] if f in (1, 3) else 0; continue
                    if f == 1:
                        n, = struct.unpack_from('<I', r, q); q += 4; assert n < 40; F[1] = []
                        for _ in range(n): s, q = fstr(r, q); F[1].append(s)
                    elif f == 2:
                        h = r[q:q+2]; q += 2; assert h in (b'\0\x09', b'\x80\x09'); y = r[q] if h[0] else 0; q += h[0] == 0x80; F[2] = [None if y >> i & 1 else soft() for i in range(4)]
                    elif f == 3: n, = struct.unpack_from('<I', r, q); q += 4; assert n < 40; F[3] = [soft() for _ in range(n)]
                    else: F[f], = struct.unpack_from('<i', r, q); q += 4
                out.append(dict(stage=F[0], who=F[1], icon=[x[0] if x else 'None' for x in F[2][:2]], files=[x[0] for x in F[3]], paints=F[4:]))
            return out
        except (AssertionError, struct.error, IndexError, UnicodeDecodeError): continue
@functools.lru_cache(1)
def catalog():
    """{skin file: its entry in the skin table}, {skin file: key of the outfit's name}"""
    f = home.here()/'catalog.json'
    if not f.exists():
        b = raw(TABLE); N = skel.namemap(b); C, K = {}, {}
        for n, x, y in skinrows(b)[1]:
            r = b[x:y]
            for g in girls(r, N) or []:
                for p in g['files']:
                    if '/CharacterSkin/' in p and (last(p) not in C or not g['stage'] and C[last(p)]['stage']): C[last(p)] = g; K[last(p)] = skel.fname(N, b, y-8)
        T = raw(TEXT); TN = skel.namemap(T); want = set(K.values()); names = {n: english(T[x:y], TN) for n, x, y in textrows(T)[1] if n in want}; save(f, dict(entry=C, title={k: names.get(v, '') for k, v in K.items()}))
    d = json.loads(f.read_text(encoding='utf8')); return d['entry'], d['title']
def english(r, N):
    q = 8+len(TROW)
    for _ in range(12):
        i, = struct.unpack_from('<I', r, q); h = r[q+8:q+10]; q += 10; z = r[q] if h[0] else 0; q += h[0] == 0x80; T = ['']*4
        for f in range(4):
            if not z >> f & 1: T[f], q = fstr(r, q)
        if N[i] == 'EM1Locale::EN': return T[0]
    return ''
SK = lambda a: 'Skin_%sA' % a   # skin file of one of the game's outfits
def about(a):
    """for the window: name of the open outfit and the hair of the same girl"""
    E, T = catalog(); H = [x for x in sorted(outfit.files()[0]) if x[:6] == a[:6] and outfit.is_head(x) and SK(x) in E]; same = a.replace('_BODY_', '_HEAD_'); t = lambda x: T.get(SK(x), '')
    return dict(title=t(a), known=SK(a) in E, hair=[] if outfit.is_head(a) else [dict(id=x, title=t(x)) for x in H], same=same if same in H else None, all=a[:6] in shape.girls() and (outfit.is_head(a) or wear.dress(a)))
# ---- the models
def base(a, src, b0, sl, say, everyone=True):
    """the open outfit as a finished model on its own girl -> what job() needs"""
    if src == 'import':
        d = impbuild.folder(a); slot = 'PC_018_A_F_BODY_068'; assert wear.slothead(slot) == 'Adv_'; o, rep, _ = impbuild.build(a, sl, say, slot, out=d/'new_outfit'); t = iostore.Toc(o); F = t.files(); p0 = outfit.files()[0][slot]; H = pack.header_entries(next(t.read(i, None) for i in range(t.n) if t.chunk_id(i)[11] == 6))
        ent = lambda i: H(struct.unpack_from('<Q', t.chunk_id(i))[0]); pk = [(p, t.chunk_id(i), t.read(i, None), ent(i)) for p, i in F.items() if p != p0 and p.endswith('.uasset')]; bk = [(p, t.chunk_id(i), t.read(i, None)) for p, i in F.items() if not p.endswith('.uasset')]; x = t.read(F[p0], None); e = ent(F[p0]); del t
        for q in outfit.EXT: pathlib.Path(str(o)+q).unlink(missing_ok=True)
        return dict(pc='PC_018', b=x, e=e, pk=pk, bk=bk, own=[0], skin=impbuild.newname(a, 'Skin_MI'), bare=not any('/BP_Sec_' in p for p, *_ in pk), notes=[r for r in rep if 'NOTE' in r])
    _, ent = impbuild.entries(); e = list(ent(outfit.files()[0][a])); body = not outfit.is_head(a); girl = a[:6] in shape.girls() and body; x = outfit.extras(outfit.PROJECTS/a) if src == 'blender' else ([], [])
    b, r, _, after = edit.finish(a, src, b0, sl, say); notes = [q for q in r if 'NOTE' in q]; bare = any('barefoot' in q for q in r); own, skin = [], None; hers = wear.skin_of(a) if girl else None
    if after: b, e[2], more, r = after(bytes(e[2])); x = (list(x[0])+more, x[1]); notes += [q for q in r if 'NOTE' in q]
    if girl:
        E = edit.base(a, src, b0); own = list(E['skins']); s = wear.skin_of(a) if E['host'] else None; skin = impbuild.game(s) if s else None; added = impbuild.game(wear.skins()[a[:6]][0])
        if not skin and q8(added) in [bytes(e[2])[j:j+8] for j in range(0, len(e[2]), 8)]: skin = added; own.append(len(E['info']['sections']))
    b, e[2], pk, bk = pics.dress(a, src, b, e[2], *x, skip=[impbuild.game(hers)] if hers and everyone else [])
    if skin and q8(skin) not in [bytes(e[2])[j:j+8] for j in range(0, len(e[2]), 8)]: skin = None
    e[2], pk, bk = wear.private(b, e[2], pk, bk)
    if after and girl: b, e[2], pk, more = girlfacts.fit(b, e[2], pk, a[:6], a[:6]); notes += more   # a new physics file starts with Ines's chest pose
    return dict(pc=a[:6], b=b, e=tuple(e), pk=pk, bk=bk, own=own, skin=skin, bare=bare, notes=notes)
def one(B, g, kind, name):
    """the base model on girl g, under its new name -> model, store entry, files it needs, notes"""
    b, e, pc, own, pk, note = B['b'], list(B['e']), B['pc'], B['own'], B['pk'], []
    if g != pc:
        b = shape.bake(b, pc, {'to:'+g: 100.}, own)[0]; new = impbuild.game(wear.skins()[g][0])
        if B['skin'] and B['skin'] != new: b, e[2] = impbuild.redirect(b, e[2], {B['skin']: new})
        b = wear.close(b, g, own)[0]
        if kind is not None: b = wear.seam(b, pc, g, kind, own=own)[0] or b
        b, e[2], pk, note = girlfacts.fit(b, e[2], pk, pc, g, kind=kind)
    ps = zen.names_raw(b)[0][zen.head(b)['name'][0]][0]; return rename(b, {ps: name, last(ps): last(name)}), tuple(e), pk, note
def job(d, g):
    B = pickle.loads((d/'base.pkl').read_bytes()); t = d/(g+'.tmp'); t.write_bytes(pickle.dumps(one(B, g, B['kind'], B['name'] % (g[3:], g)))); os.replace(t, d/(g+'.pkl'))
def many(d, G, say, at_once=3):
    """one program per girl, a few at a time"""
    todo, run, done = list(G), {}, 0; env = dict(os.environ, OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2'); names = json.loads((outfit.HERE/'names.json').read_text())
    try:
        while todo or run:
            while todo and len(run) < at_once: g = todo.pop(0); run[g] = subprocess.Popen([sys.executable, '-X', 'utf8', str(outfit.HERE/'newskin.py'), 'job', str(d), g], stdout=subprocess.DEVNULL, stderr=open(d/(g+'.log'), 'wb'), env=env, creationflags=0x08000000)
            say('Fitting %s… %d of %d' % (', '.join(names.get(g, g) for g in run), done, len(G)))
            for g, p in list(run.items()):
                try: p.wait(.2)
                except subprocess.TimeoutExpired: continue
                del run[g]; done += 1
                if p.returncode or not (d/(g+'.pkl')).exists(): raise Problem('It could not be made for %s: %s' % (names.get(g, g), ((d/(g+'.log')).read_text(errors='replace').strip().splitlines() or ['no reason given'])[-1][:200]))
    finally:
        for p in run.values(): p.kill()
# ---- skin files and pictures
def skin_bytes(k, a, src, g, m, mdl, bare):
    """small file that says which model an item shows, which head model goes with it and how her steps sound"""
    t = '%s_A_F_BODY_067' % g if src == 'import' else a; p = next((p for p in vt.F if p.endswith('/%s.uasset' % SK(t))), None)
    if not p: raise Problem('The game has no skin file for this outfit.')
    b = raw(p); S = [x for x, _ in zen.names_raw(b)[0]]; me = next(x for x in S if x.lower() == impbuild.game(p).lower()); old = next(x for x in S if x.startswith('/Game/Characters/') and last(x) == t); sub = {old: mdl, last(old): last(mdl), me: skinfile(g, k, m), last(me): last(skinfile(g, k, m))}
    for x in S:
        f = re.search(r'PC_\d+_A_Face_', x)
        if f and g != t[:6]: sub[x] = re.sub(r'PC_\d+_A_Face_', g+'_A_Face_', re.sub(r'/MESH/\d+/', '/MESH/%s/' % g[3:], x))
        f = re.search(r'CR_PC_Motion_(Barefoot|Heels)_', x)
        if f and (src == 'import' or bare): sub[x] = x.replace('_%s_' % f.group(1), '_Barefoot_' if bare else '_Heels_')
    return p, rename(b, {k: v for k, v in sub.items() if k != v})
def picture(p, name, a):
    """copy of one of the game's outfit pictures with other content (RGBA)"""
    b = raw(p); s = zen.head(b)['hs']; i = b.index(b'PF_DXT5\0', s); w, h = struct.unpack_from('<II', b, i-16); q = next(q for q in range(i+8, i+140) if struct.unpack_from('<II', b, q+w*h) == (w, h)); assert a.shape == (h, w, 4), (a.shape, w, h); ps = zen.names_raw(b)[0][zen.head(b)['name'][0]][0]
    return rename(b[:q]+vtmake.encode(a.astype(np.float32), 'DXT5')+b[q+w*h:], {ps: name, last(ps): last(name)})
# ---- making and switching
def marks(): return sorted(p.parent.name for p in D.glob('M*/items.json'))
def listing(): return [dict(mark=m, title=I['title'], on=I['on'], girls=len(I['girls']) if len(I['girls']) > 1 else I['girls'][0], kinds=I['kinds']) for m in marks() for I in [info(m)]]
def create(a, src, b0, sl, title, everyone, hair=None, icon=None, say=lambda t: None, live=True):
    """builds the open outfit (and a hair to go with it) as new items, switches it on -> notes. live=False: only built, for an export"""
    if live and outfit.game_running(): raise Problem('Close the game first.')
    title = ' '.join(str(title).split())[:60]; head = outfit.is_head(a); E, _ = catalog(); G = shape.girls() if everyone else [a[:6]]
    if not title: raise Problem('Give it a name.')
    if everyone and not about(a)['all']: raise Problem('This outfit only fits its own descendant.')
    if hair and (head or hair not in {h['id'] for h in about(a)['hair']}): raise Problem('Pick another hair.')
    D.mkdir(parents=True, exist_ok=True); c = D/'next.json'; n = max([int(m[1:]) for m in marks()]+[json.loads(c.read_text())['last'] if c.exists() else 0])+1; m = 'M%03d' % n; save(c, dict(last=n))
    if n > 999: raise Problem('There is no room for more new outfits.')
    d = D/('making_'+m); shutil.rmtree(d, ignore_errors=True); d.mkdir(); pk, bk, items, notes = {}, {}, [], []; t, ent = impbuild.entries(); like = lambda p, name: q8(name)+bytes(t.chunk_id(vt.F[p]))[8:]
    def put(p, name, b, e): pk[path(name)] = (path(name), like(p, name), b, tuple(e))
    try:
        for k, x, s in ([('HEAD', a, src)] if head else [('BODY', a, src)]+([('HEAD', hair, 'game')] if hair else [])):
            say('Building the %s…' % ('hair' if k == 'HEAD' else 'body')); like_e = E.get(SK(x)) or E[SK(x[:6]+'_A_F_%s_067' % k)]; f0 = outfit.files()[0][x]
            if k == 'HEAD':
                B = base(x, s, b0 if x == a else outfit.read(x)[3], {}, say); mdl = {g: model(x[:6], k, m) for g in G}; b, e, *_ = one(B, B['pc'], None, mdl[G[0]]); put(f0, mdl[G[0]], b, e); files = B['pk']
            else:
                own = x[:6]; plain = {q: v for q, v in sl.items() if not q.startswith('to:')}; mdl = {g: model(g, k, m) for g in G}; B = base(x, s, b0, sl if s != 'import' or not everyone else plain, say, everyone); part = {}
                if s != 'import': part[own] = one(B, own, None, mdl[own])
                elif own == B['pc'] and plain == sl: part[own] = one(B, own, None, mdl[own])
                if len(part) < len(G):
                    if s != 'import' and plain != sl: B = base(x, s, b0, plain, say, everyone)
                    h = wear.headkind(B['b'], B['pc'], B['own']); B.update(kind=h[0] if h else None, name=MODEL % ('%s', m, '%s', k, m)); (d/'base.pkl').write_bytes(pickle.dumps(B)); rest = [g for g in G if g not in part]; many(d, rest, say)
                    for g in rest: part[g] = pickle.loads((d/(g+'.pkl')).read_bytes())
                for g in G: put(f0, mdl[g], *part[g][:2]); notes += [q for q in part[g][3] if q not in notes]
                files = [p for g in G for p in part[g][2]]
            for p in files: pk[p[0]] = p
            for p in B['bk']: bk[p[0]] = p
            notes += [q for q in B['notes'] if q not in notes]; pics = like_e['icon']; paints = E[SK('PC_018_A_F_BODY_067')]['paints'] if s == 'import' else like_e['paints']
            if icon and x == a:
                pics = []
                for size in ('Default', 'Big'):
                    p = path(ICON % (size, k.title(), '022', '018')); z = np.frombuffer(base64.b64decode(icon[size]), 'u1'); w = {('BODY', 'Default'): (176, 296), ('BODY', 'Big'): (512, 512), ('HEAD', 'Default'): (176, 296), ('HEAD', 'Big'): (400, 400)}[k, size]
                    if len(z) != w[0]*w[1]*4: raise Problem('The picture arrived damaged. Try again.')
                    name = ICON % (size, k.title(), m, x[3:6]); put(p, name, picture(p, name, z.reshape(*w, 4)), ent(p)); pics.append(name)
            for g in G: p, b = skin_bytes(k, x, s, g, m, mdl[g], B['bare'] and k == 'BODY'); put(p, skinfile(g, k, m), b, ent(p))
            who = {g: like_e['who'] for g in G} if not everyone else wearers()
            items.append(dict(category=KIND[k]['category'], tid=KIND[k]['tid']+n, row='%s_%d' % (KIND[k]['row'], 9000+n), key='Key_Mod_%s_%s' % (k.title(), m), mod='newskin_'+m, girls=[dict(who=who[g], skin=skinfile(g, k, m), icon=pics, paints=paints) for g in G]))
        say('Writing the mod…'); (d/'mod').mkdir(); clash = [p for p in pk if vt.F.get(p, 1 << 40) < 1 << 40]; assert not clash, clash; pack.write(d/'mod'/('newskin_'+m), list(pk.values()), note='TFD Outfit Studio: '+m, bulk=list(bk.values())); check(d/'mod'/('newskin_'+m), items)
        for p in d.iterdir():
            if p.is_file(): p.unlink()
        save(d/'info.json', dict(title=title, on=live, girls=G, kinds=[('body' if i['category'] == 2 else 'hair') for i in items], asset=a, source=src, hair=hair)); save(d/'items.json', items); os.replace(d, D/m)
    except BaseException: shutil.rmtree(d, ignore_errors=True); raise
    try: live and apply(say)
    except BaseException: shutil.rmtree(D/m, ignore_errors=True); raise
    return dict(mark=m, notes=notes)
@functools.lru_cache(1)
def wearers():
    """{PC_nnn: names the game uses for her} from one of the game's universal outfits"""
    b = raw(TABLE); N = skel.namemap(b); r = next(b[x:y] for n, x, y in skinrows(b)[1] if n == KIND['BODY']['frame']); return {re.search(r'PC_\d+', last(g['files'][0])).group(): g['who'] for g in girls(r, N)}
def check(o, items):
    """reads a finished mod back: every file under its own name, every link leads somewhere"""
    t = iostore.Toc(o); F = t.files(); T = iostore.game(); game = np.frombuffer(T.d, 'u1', 12*T.n, T.o_ids).reshape(-1, 12); game = set(game[:, :8].copy().view('<u8')[:, 0].tolist()); mine = {nf.pid(impbuild.game(p)) for p in F if p.endswith('.uasset')}; ok = lambda g: nf.pid(g) in mine or nf.pid(g) in game
    H = pack.header_entries(next(t.read(i, None) for i in range(t.n) if t.chunk_id(i)[11] == 6))
    for p, i in F.items():
        if not p.endswith('.uasset'): continue
        b = t.read(i, None); A = zen.names_raw(b)[0]; assert A[zen.head(b)['name'][0]][0].lower() == impbuild.game(p).lower(), p; im = H(nf.pid(impbuild.game(p)))[2]; bad = [x for x in struct.unpack('<%dQ' % (len(im)//8), im) if x not in game and x not in mine]; assert not bad, (p, bad)
        if '/CharacterSkin/' in p: bad = [n for n, _ in A if n.startswith('/Game/') and not ok(n)]; assert not bad, (p, bad)
    bad = [x for i in items for g in i['girls'] for x in [g['skin'], *g['icon']] if x != 'None' and not ok(x)]; assert not bad, bad
def set_on(m, on):
    I = info(m); I['on'] = bool(on); was = info(m); save(D/m/'info.json', I)
    try: apply()
    except BaseException: save(D/m/'info.json', was); raise
def set_title(m, title):
    title = ' '.join(str(title).split())[:60]
    if not title: raise Problem('Give it a name.')
    was = info(m); save(D/m/'info.json', dict(was, title=title))
    try: apply()
    except BaseException: save(D/m/'info.json', was); raise
def delete(m):
    if outfit.game_running(): raise Problem('Close the game first.')
    if info(m)['on']: set_on(m, False)
    shutil.rmtree(D/m)
# ---- packing for others, and taking in what was dropped into the mods folder
OUT = outfit.PROJECTS/'Exports'; SIGN = 'tfd_studio_outfit'
def filename(title): n = re.sub('[^A-Za-z0-9]+', '_', title)[:110].strip('_') or 'Outfit'; return n+'x' if n.upper().endswith('_P') or n.lower().startswith('newskin') else n
def folder(title):
    """empty folder for an export; an older export with the same name goes away"""
    d = OUT/filename(title)
    if d.exists():
        if any(p.is_dir() or p.suffix not in ('.pak', '.ucas', '.utoc', '.json') for p in d.iterdir()): raise Problem('There is something else in %s.' % d)
        shutil.rmtree(d)
    d.mkdir(parents=True); return d
def export(m):
    """a new outfit as files to drop into a mods folder: the mod and a small list entry"""
    I = info(m); d = folder(I['title']); n = d.name
    for e in outfit.EXT: shutil.copyfile(D/m/'mod'/('newskin_'+m+e), d/(n+e))
    save(d/(n+'.json'), {SIGN: 1, 'mark': m, 'info': dict(I, on=True), 'items': json.loads((D/m/'items.json').read_text(encoding='utf8'))}); return d
def digest(p):
    h = hashlib.sha1()
    with open(p, 'rb') as f:
        while x := f.read(1 << 24): h.update(x)
    return h.hexdigest()
def tidy():
    """a whole folder was dropped into the mods folder: its files belong one level up"""
    for d in [d for d in outfit.MODS.iterdir() if d.is_dir() and d.name != 'off' and any(d.glob('*.utoc'))] if outfit.MODS.exists() else []:
        for p in list(d.iterdir()):
            if p.is_file() and not (outfit.MODS/p.name).exists(): os.replace(p, outfit.MODS/p.name)
        if not any(d.iterdir()): d.rmdir()
def dropped():
    """[(list entry file, its content)] of new outfits lying in the mods folder"""
    r = []
    for j in outfit.MODS.glob('*.json'):
        if j.name == 'newskin_items.json' or not all(j.with_suffix(e).is_file() for e in outfit.EXT): continue
        try: d = json.loads(j.read_text(encoding='utf8'))
        except (OSError, ValueError): continue
        if isinstance(d, dict) and SIGN in d and re.fullmatch(r'M\d{3}', str(d.get('mark'))): r.append((j, d))
    return r
def thrown():
    """outfits whose files were deleted from the mods folder by hand stay away: off in the Studio, gone when there is only the mod loader"""
    try: had = {i['mod'] for i in json.loads((outfit.MODS/'newskin_items.json').read_text(encoding='utf8'))['items']}
    except (OSError, ValueError, KeyError): return
    for m in marks():
        if 'newskin_'+m in had and info(m)['on'] and not (outfit.MODS/('newskin_%s.utoc' % m)).exists():
            if (outfit.HERE/'app.py').exists(): save(D/m/'info.json', dict(info(m), on=False))
            else: shutil.rmtree(D/m)
def adopt(say=lambda t: None):
    """dropped new outfits join the list. The same outfit again: it is only switched on. Another one with a number that is taken gets a free number"""
    tidy(); thrown(); L = dropped()
    if not L: return 0
    if outfit.game_running(): raise Problem('Close the game first.')
    import mine
    for j, d in L:
        say('Adding %s…' % d['info']['title']); old = d['mark']; twin = next((m for m in marks() if digest(D/m/'mod'/('newskin_%s.ucas' % m)) == digest(j.with_suffix('.ucas'))), None)
        if twin: save(D/twin/'info.json', dict(info(twin), on=True))
        else:
            c = D/'next.json'; D.mkdir(parents=True, exist_ok=True); n = max([int(m[1:]) for m in marks()]+[json.loads(c.read_text())['last'] if c.exists() else 0]); m = old if not (D/old).exists() and int(old[1:]) > n else 'M%03d' % (n+1)
            if int(m[1:]) > 999: raise Problem('There is no room for more new outfits.')
            t = D/('making_'+m); shutil.rmtree(t, ignore_errors=True); (t/'mod').mkdir(parents=True)
            try:
                pk, bk = mine.load_file(j.with_suffix('')); turn = lambda s: re.sub(r'(?<=[_/])%s(?=[/_A]|$)' % old, m, s); new = {}
                for p, c0, b, e in pk.values():
                    A = [x for x, _ in zen.names_raw(b)[0]]; sub = {x: turn(x) for x in A if turn(x) != x}; q = turn(p[:-7])+'.uasset'; new[q] = (q, q8(impbuild.game(q))+bytes(c0)[8:], rename(b, sub) if sub else b, e)
                items = [dict(i, tid=KIND['BODY' if i['category'] == 2 else 'HEAD']['tid']+int(m[1:]), row='%s_%d' % (i['row'].rsplit('_', 1)[0], 9000+int(m[1:])), key=turn(i['key']), mod='newskin_'+m, girls=[dict(g, skin=turn(g['skin']), icon=[turn(x) for x in g['icon']]) for g in i['girls']]) for i in d['items']]
                assert not any(p in vt.F and vt.F[p] < 1 << 40 for p in new), 'files of the game'; pack.write(t/'mod'/('newskin_'+m), list(new.values()), note='TFD Outfit Studio: '+m, bulk=list(bk.values())); check(t/'mod'/('newskin_'+m), items); save(t/'info.json', dict(d['info'], on=True)); save(t/'items.json', items); os.replace(t, D/m); save(c, dict(last=max(n, int(m[1:]))))
            except (AssertionError, KeyError, ValueError, struct.error): shutil.rmtree(t, ignore_errors=True); raise Problem('%s is damaged and was not added.' % j.stem)
        for e in (*outfit.EXT, '.json'): j.with_suffix(e).unlink()
    apply(say); return len(L)
def client():
    """sha256 of the game program, the launcher compares it"""
    p = home.game_folder()/home.EXE; s = p.stat(); f = home.here()/'client.json'; k = [str(p), s.st_size, s.st_mtime_ns]
    if f.exists():
        d = json.loads(f.read_text())
        if d['file'] == k: return d['sha']
    h = hashlib.sha256()
    with open(p, 'rb') as q:
        while x := q.read(1 << 24): h.update(x)
    f.write_text(json.dumps(dict(file=k, sha=h.hexdigest()))); return h.hexdigest()
def stale():
    """switched on outfits, but the tables are missing or belong to another game version"""
    f = outfit.MODS/'newskin_items.json'
    if not any(info(m)['on'] for m in marks()): return False
    try: return json.loads(f.read_text(encoding='utf8')).get('game') != stamp()
    except (OSError, ValueError): return True
def entry(g, N):
    """one girl of an item, in the game's own format"""
    z = 1 | sum(1 << 4+i for i, v in enumerate(g['paints']) if not v); soft = lambda p: N(p)+N(last(p))+bytes(4)
    return b'\x80\x17'+struct.pack('<HI', z, len(g['who']))+b''.join(pack.fstr(w) for w in g['who'])+b'\0\x09'+soft(g['icon'][0])+soft(g['icon'][1])+soft('None')*2+struct.pack('<I', 1)+soft(g['skin'])+b''.join(struct.pack('<i', v) for v in g['paints'] if v)
def item_row(R, i, N):
    k = KIND['BODY' if i['category'] == 2 else 'HEAD']; many = len(i['girls']) > 1; F = R[k['frame'] if many else k['single']]; at = 24 if many else 23; n, = struct.unpack_from('<I', F, at); assert F[at+4:at+6] == b'\x80\x17' and (n == 15 if many else n == 1), 'skin table'; z = F.rfind(REW); assert z > 0; base, num = i['row'].rsplit('_', 1)
    return N(base, int(num)+1)+F[8:at]+struct.pack('<I', len(i['girls']))+b''.join(entry(g, N) for g in i['girls'])+F[z:-12]+struct.pack('<I', i['tid'])+N(i['key'])
def text_row(r, N, old, key, title):
    """a name row: the same name in every language"""
    q = 8+len(TROW); out = N(key)+r[8:q]
    for _ in range(12):
        i, k = struct.unpack_from('<II', r, q); assert old[i].startswith('EM1Locale::') and r[q+8:q+10] == b'\0\x09'; out += r[q:q+10]+ustr(title)+pack.fstr('Mod')*3; q += 10
        for _ in range(4): _, q = fstr(r, q)
    assert q == len(r); return out
def tables(o, on):
    """skin table and names table with all items that are on"""
    t, ent = impbuild.entries(); b = raw(TABLE); c, rows, end = skinrows(b); N = Names(b); R = {n: b[x:y] for n, x, y in rows}; T = raw(TEXT); tc, trows, tend = textrows(T); TN = Names(T); old = skel.namemap(T); TR = {n: T[x:y] for n, x, y in trows}; ids = {struct.unpack_from('<I', b, y-12)[0] for _, x, y in rows}; new, tnew = [], []
    for title, i in on: assert i['tid'] not in ids and i['row'] not in R and i['key'] not in TR, 'number in use'; new.append(item_row(R, i, N)); tnew.append(text_row(TR[KIND['BODY' if i['category'] == 2 else 'HEAD']['text']], TN, old, i['key'], title))
    nb, nt = grow(b, c, end, N, new), grow(T, tc, tend, TN, tnew)
    # read both back like the game does
    c2, r2, e2 = skinrows(nb); n2 = skel.namemap(nb); assert len(r2) == len(rows)+len(new) and all(nb[x:y] == R[n] for n, x, y in r2 if n in R) and nb[e2:] == b[end:]; got = {n: girls(nb[x:y], n2) for n, x, y in r2 if n not in R}
    for _, i in on: assert [(g['who'], g['files'], g['icon'], g['paints']) for g in got[i['row']]] == [(g['who'], [g['skin']], list(g['icon']), list(g['paints'])) for g in i['girls']], i['row']
    c3, r3, e3 = textrows(nt); assert textread(nt, c3) == (len(trows)+len(tnew), e3) and all(nt[x:y] == TR[n] for n, x, y in r3 if n in TR)
    pack.write(o, [(TABLE, t.chunk_id(vt.F[TABLE]), nb, tuple(ent(TABLE))), (TEXT, t.chunk_id(vt.F[TEXT]), nt, tuple(ent(TEXT)))], note='TFD Outfit Studio: tables')
def apply(say=lambda t: None):
    """the mods folder gets exactly the new outfits that are switched on. The list for the launcher comes last (first when things go away): at every moment it only names what is there"""
    if outfit.game_running(): raise Problem('Close the game first.')
    say('Updating the outfit list…'); outfit.MODS.mkdir(exist_ok=True); L = outfit.MODS/'newskin_items.json'; use = [m for m in marks() if info(m)['on']]; on = [(info(m)['title'], i) for m in use for i in json.loads((D/m/'items.json').read_text(encoding='utf8'))]; want = {'newskin_'+m: D/m/'mod'/('newskin_'+m) for m in use}
    if use: o = D/'tables'/'newskin_tables'; o.parent.mkdir(parents=True, exist_ok=True); tables(o, on); want['newskin_tables'] = o
    L.unlink(missing_ok=True)
    try:
        for p in list(outfit.MODS.glob('newskin_*'))+list((outfit.MODS/'off').glob('newskin_*')):
            if p.stem not in want or p.parent != outfit.MODS: p.unlink()
        for n, o in want.items():
            for e in outfit.EXT:
                s, d = pathlib.Path(str(o)+e), outfit.MODS/(n+e)
                if n == 'newskin_tables' or not d.exists() or (d.stat().st_size, d.stat().st_mtime_ns) != (s.stat().st_size, s.stat().st_mtime_ns): shutil.copy2(s, d.with_suffix('.tmp')); os.replace(d.with_suffix('.tmp'), d)
    except OSError: raise Problem('Windows is still using a mod file. Close the game and try again.')
    names = outfit.MODS/'New outfits.txt'
    if use: save(L, dict(client_sha256=client(), game=stamp(), items=[i for _, i in on])); names.write_text(''.join('newskin_%s = %s\n' % (m, info(m)['title']) for m in use), encoding='utf8')
    else: names.unlink(missing_ok=True)
if __name__ == '__main__' and sys.argv[1:2] == ['job']: job(pathlib.Path(sys.argv[2]), sys.argv[3])
if __name__ == '__main__' and sys.argv[1:2] == ['adopt']:   # called by the launcher right before the game starts
    try: n = adopt(); n or (stale() and apply()); print(n)
    except Problem as e: sys.exit(str(e))
