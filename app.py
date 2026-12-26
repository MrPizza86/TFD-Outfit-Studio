"""TFD Outfit Studio: everything the window asks for. start.py opens the window and hands its questions to H."""
import http.server, json, os, pathlib, re, secrets, shutil, struct, subprocess, sys, threading, time, traceback, urllib.parse, urllib.request
HERE = pathlib.Path(__file__).resolve().parent; os.chdir(HERE); sys.path.insert(0, str(HERE)); import home; CACHE = home.CACHE; CACHE.mkdir(exist_ok=True)
os.environ.update(TEMP=str(CACHE), TMP=str(CACHE))
import numpy as np
import outfit, mesh, shape, tex, zen, iostore, ooz, pack, brush, edit, impbuild, importer, look, rig, wear, newskin, mine, girl, pics, dialogs, loader
shape.SAY[0] = girl.SAY[0] = lambda t: tell(t)
TOKEN = os.environ.get('STUDIO_TOKEN') or secrets.token_urlsafe(18); LOCK = threading.RLock(); NAMES = json.load(open('names.json')); BLEND = {}; MODEL = {}; SCAN = {}; NOW = {'text': ''}
A, F = outfit.files(); GIRLS = set(shape.girls()); dec = lambda m, x, u: ooz.decompress(x, u)
def icon_path(a):
    if mine.split(a): return mine.picture(a)
    return next((p for p in ('M1/Content/UI/Image/Icon_Customize/Default/%s.uasset' % x for x in icon_name(a)) if p in F), None)
def icon_name(a):
    m = re.fullmatch(r'PC_(\d+)_A_(F|M|MF|AGT|VAR)_HEAD_(\d+)', a)
    if m: c, k, n = m.groups(); return ['Icon_Skin_AGT_%s_%s_Head_%sA' % (g, n, c) for g in 'FM'] if k == 'AGT' else ['Icon_Skin_Head_%sA_%s' % (c, n)] if k == 'VAR' else ['Icon_Skin_%s_Head_%s_%sA' % (k, n, c)]
    m = re.fullmatch(r'PC_(\d+)_A_(F|M|MF|AGT)_BODY_(\d+)', a)
    if m: c, k, n = m.groups(); return ['Icon_Skin_AGT_%s_%s_Body_%sA' % (g, n, c) for g in 'FM'] if k == 'AGT' else ['Icon_Skin_%s_Body_%s_%sA' % (k, n, c)]
    return []
def last(a=None):
    """girl whose outfits the window lists first: the one used last"""
    f = CACHE/'last.json'
    if a: f.write_text(json.dumps(dict(girl=a[:6]))); return {'ok': 1}
    return json.loads(f.read_text()) if f.exists() else {'girl': None}
def listing():
    mine.refresh(); c = {}; T = newskin.catalog()[1]
    for a in sorted(A):
        if not mine.split(a): c.setdefault(a[:6], []).append(dict(id=a, title=T.get(newskin.SK(a), ''), icon=bool(icon_path(a)), blend=(outfit.PROJECTS/a/(a+'.blend')).exists(), head=outfit.is_head(a), imp=(outfit.PROJECTS/a/'import'/'parts.npz').exists(), edit=edit.path(a, 'game').exists() or bool(pics.changed(a, 'game')), wear=wear.dress(a)))
    for q in mine.listing(): c[q['girl']].append(dict(q, icon=True, blend=False, imp=False, wear=False))
    return dict(places={k: v[0] for k, v in rig.PLACES.items()}, code=rig.CODE, mains={k: v[2] for k, v in rig.PLACES.items()}, chars=[dict(id=k, name=NAMES.get(k, k), sliders=k in GIRLS, outfits=v) for k, v in c.items()], shape=shape.SHAPE)
def icon(a):
    f = home.here()/'pictures'/(a+'.png')
    if not f.exists(): f.parent.mkdir(exist_ok=True); t = f.with_suffix('.tmp'); tex.png(str(t), tex.cutout(iostore.game().read(F[icon_path(a)], dec), (26, 32, 39))); os.replace(t, f)
    return f.read_bytes()
def source(a, src):
    """model bytes: from the game, or from the user's Blender file"""
    if src != 'blender': return outfit.read(a)[3], []
    f = outfit.PROJECTS/a/(a+'.blend')
    if not f.exists(): raise outfit.Problem('No Blender file yet. Click "Edit in Blender".')
    k = (a, f.stat().st_mtime_ns)
    if k not in BLEND: _, rep, _, b = outfit.build(a); BLEND.clear(); BLEND[k] = (b, rep)
    return BLEND[k]
def tell(t): NOW['text'] = t
def pick(): return dict(file=dialogs.file('Pick the model to import', 'Models', '*.blend;*.fbx;*.glb;*.gltf') or '')
def scan(f):
    tell('Opening the model in Blender…'); d = CACHE/'scan'; SCAN.clear(); s, g = impbuild.scan(f, d); SCAN.update(file=f, scan=s); return dict(g, file=f, kinds=importer.KINDS)
def do_import(a, f, body, kinds):
    if SCAN.get('file') != f: raise outfit.Problem('Pick the file again.')
    M = {m['key'] for m in SCAN['scan'].info['meshes']}; kinds = {k: v for k, v in kinds.items() if k in M and v in importer.KINDS and k != body}
    if not kinds: raise outfit.Problem('Pick at least one piece.')
    d = impbuild.folder(a); f = edit.path(a, 'import'); old = json.loads((d/'info.json').read_text()).get('file') if (d/'info.json').exists() else None; log = impbuild.make(a, SCAN['scan'], body if body in M else None, kinds, tell)
    if old and old != SCAN['scan'].info['file']:   # edits belong to the outfit that was here before
        for x in (f, brush.path(a, 'import')):
            if x.exists(): x.replace(x.with_name(x.stem+'_old.npz'))
    tell('Making the game textures…'); impbuild.make_pictures(a); return dict(log=log)
def looks(q):
    if q.get('stamp') not in MODEL: raise outfit.Problem('Open the outfit again.')
    return look.of(MODEL[q['stamp']])
def colors(a=None, src=None, new=None):
    """the colours picked for the plain view"""
    f = outfit.PROJECTS/'colors.json'; d = json.loads(f.read_text(encoding='utf8')) if f.exists() else {}
    if new is None: return d.get('%s|%s' % (a, src), {})
    d['%s|%s' % (a, src)] = {str(k)[:200]: [max(0., min(1., float(x))) for x in v[:3]] for k, v in list(new.items())[:200] if len(v) == 3}; t = f.with_name('saving_colors.json'); t.write_text(json.dumps(d), encoding='utf8'); t.replace(f); return {'ok': 1}
def clean(sl): return {k: max(-150., min(150., float(v))) for k, v in sl.items() if float(v)}
PACK = None   # list while an export is made: finished mods land here and not in the game
def closed():
    if PACK is not None: return
    if not home.tfd(): raise outfit.Problem('Pick your TFD Offline folder in Settings.')
    if loader.state(home.tfd()) not in ('installed', 'old'): raise outfit.Problem('Install the mod loader in Settings first.')
    if outfit.game_running(): raise outfit.Problem('Close the game first.')
def place(o):
    if PACK is None: return outfit.install(o)
    PACK.append(o); return []
def export(a, d):
    """the open outfit as a folder with files for a mods folder -> its path"""
    global PACK
    src, sl = str(d.get('source')), d.get('sliders') or {}; m = mine.split(a); notes = []
    if m:
        try: notes = mine.update(a, clean(sl), tell, live=not outfit.game_running())
        except outfit.Problem as e:
            if 'Nothing' not in str(e): raise
        f = newskin.export(m[2])
    elif d.get('how') == 'new':
        b0, _ = (None, []) if src == 'import' else source(a, src); r = newskin.create(a, src, b0, clean(sl), d.get('title') or '', bool(d.get('all')), d.get('hair'), d.get('icon'), tell, live=False); notes = r['notes']
        try: f = newskin.export(r['mark'])
        finally: shutil.rmtree(newskin.D/r['mark'], ignore_errors=True)
    else:
        PACK = []
        try: r = move_head(a, src, str(d['slot'])) if d.get('slot') else wear_on(a, src, sl, str(d['girl']), str(d['number'])) if d.get('girl') else put_in_game(a, src, sl); notes = r['notes']; f = newskin.folder(str(d.get('title') or a)); [shutil.copyfile(str(o)+e, f/(o.name+e)) for o in PACK for e in outfit.EXT]
        finally: PACK = None
    show(f)
    return dict(notes=notes, folder=str(f.relative_to(outfit.PROJECTS.parent)))
def put_import(a, sl, slot=None):
    closed()
    tell('Building the mod…'); o, rep, _ = impbuild.build(a, clean(sl), tell, slot); off = place(o); return dict(name=o.name, notes=rep, off=off)
def model(a, src):
    """everything the window needs: [u32 length][json][points][normals][triangles][piece, material, hidden per triangle][sliders][bare feet][saved edit]"""
    b, rep = (None, []) if src == 'import' else source(a, src); E = edit.with_bodies(edit.base(a, src, b), edit.saved_bodies(a, src)); D = edit.deltas(E); keys = list(D); st, note = edit.load(E); B = np.asarray(E['bones'], float); k = secrets.token_hex(8); MODEL[k] = E; [MODEL.pop(x) for x in list(MODEL)[:-6]]
    pad = lambda x: x+bytes(-len(x) % 4); arr = lambda x, t: pad(np.ascontiguousarray(x, t).tobytes()); N = np.zeros((len(E['pos']), 4), 'i1'); N[:, :3] = np.round(np.clip(E['nor'], -1, 1)*127); sh, sb = edit.pack(st) if st else (None, b'')
    h = json.dumps(dict(asset=a, source=src, stamp=k, nverts=len(E['pos']), ntris=len(E['tri']), sliders=keys, notes=list(rep)+([note] if note else []), colors=colors(a, src), pieces=E['pieces'], sections=E['sections'], bare=E['bare'] is not None, feel=E.get('feel', 'light'), bodies=E.get('bodies', []), names=list(E['names']), par=[int(x) for x in E['par']], bones=np.round(B, 3).ravel().tolist(), state=sh)).encode(); h += b' '*(-len(h) % 4)
    return struct.pack('<I', len(h))+h+arr(E['pos'], '<f4')+N.tobytes()+arr(E['tri'], '<u4')+arr(E['tp'], '<u2')+arr(E['ts'], 'u1')+arr(E['hid'], 'u1')+arr(E['bi'], '<u2')+arr(bytes_of(E['bw']), 'u1')+b''.join(arr(D[x], '<f4') for x in keys)+(arr(E['bare'], '<f4') if E['bare'] is not None else b'')+sb
def add_body(k, girl):
    """a whole body for the open outfit: the arrays the window adds behind its own"""
    E = opened(dict(stamp=k)); n, m = len(E['pos']), len(E['tri']); F = MODEL[k] = edit.with_bodies(E, E.get('bodies', [])+[girl]); D = edit.deltas(F); pad = lambda x: x+bytes(-len(x) % 4); arr = lambda x, t: pad(np.ascontiguousarray(x, t).tobytes()); N = np.zeros((len(F['pos'])-n, 4), 'i1'); N[:, :3] = np.round(np.clip(F['nor'][n:], -1, 1)*127)
    h = json.dumps(dict(nverts=len(N), ntris=len(F['tri'])-m, sliders=list(D), piece=F['pieces'][-1])).encode(); h += b' '*(-len(h) % 4)
    return struct.pack('<I', len(h))+h+arr(F['pos'][n:], '<f4')+N.tobytes()+arr(F['tri'][m:], '<u4')+arr(F['ts'][m:], 'u1')+arr(F['uv'][n:, 0], '<f4')+arr(F['bi'][n:], '<u2')+arr(bytes_of(F['bw'][n:]), 'u1')+b''.join(arr(D[x][n:], '<f4') for x in D)
def bytes_of(w):
    """weights as bytes that add up to 255"""
    w = w/np.maximum(w.sum(1, keepdims=True), 1e-9)*255; r = np.round(w).astype(int); k = w.argmax(1); r[np.arange(len(r)), k] += 255-r.sum(1); return np.clip(r, 0, 255)
def swinging(q):
    """what swings: chains the Studio makes by itself (with the weights they give), and chains the outfit came with"""
    E = opened(q); st = edit.load(E)[0] or edit.start(E); out = dict(auto=[], verts=[], wb=[], wv=[], pieces=[], game=[], ball=None)
    if outfit.is_head(E['asset']): return out
    if E['src'] == 'import':
        import rig, swing
        co = edit.final(E, st, st['sliders'])[0]; bi, bw = edit.weights(E, st); R, b2, w2, pcs = impbuild.automatic(E, st, co.astype(float), st['tri'].astype(np.int64), st['tp'].astype(int), bi, bw)
        if R:
            k = np.nonzero((b2 >= rig.CODE+1800*32).any(1))[0]; x = b2[k].astype(np.int64); x[x >= rig.CODE+1800*32] -= 1800*32; out.update(auto=[dict(name='Dress chain %d' % (j+1), at='hips', feel=r['feel'], J=np.round(r['M'][-r['joints']:, :3, 3], 2).tolist()) for j, r in enumerate(R)], verts=k.tolist(), wb=x.ravel().tolist(), wv=bytes_of(w2[k]).ravel().tolist(), pieces=pcs)
    else:
        import rig
        f = rig.own_file(E['asset']); N = list(E['names']); par = E['par']
        if f:
            for n in dict.fromkeys(n for q in rig.blocks(iostore.game().read(F[f], dec)) for n in q['roots']):
                if n not in N: continue
                c = [N.index(n)]
                while True:
                    k = [i for i in range(len(N)) if par[i] == c[-1] and N[i].startswith('Bn_')]
                    if not k or len(c) > 15: break
                    c.append(k[0])
                if len(c) > 1: out['game'].append(c)
    return out
def opened(q):
    if q.get('stamp') not in MODEL: raise outfit.Problem('Open the outfit again.')
    return MODEL[q['stamp']]
def hanging(q):
    """pieces that can swing in the game"""
    E = opened(q)
    if E['src'] != 'import': return dict(can=[])
    st = edit.load(E)[0] or edit.start(E); return dict(can=[p['id'] for p, _, _ in impbuild.hanging(E, st, edit.final(E, st)[0], st['tri'].astype(np.int64), st['tp'].astype(int))])
def skin(q, keep):
    """triangles of the skin that must be there when only these imported pieces are left"""
    E = opened(q)
    if E['src'] != 'import': return dict(show=[])
    return dict(show=np.nonzero(E['hid'] & ~impbuild.covered(E, set(keep)))[0].tolist())
def presets(new=None, gone=None):
    """body sliders saved under a name, for every outfit"""
    f = outfit.PROJECTS/'presets.json'; d = json.loads(f.read_text(encoding='utf8')) if f.exists() else {}
    if new is None and gone is None: return d
    if gone is not None: d.pop(gone, None)
    else:
        n = str(new['name']).strip()[:60]
        if not n: raise outfit.Problem('Give the preset a name first.')
        d[n] = {str(k)[:40]: v for k, v in clean(new['sliders']).items()}
    t = f.with_name('saving_presets.json'); t.write_text(json.dumps(d, indent=1), encoding='utf8'); t.replace(f); return d
def to_blender(a):
    f = outfit.PROJECTS/a/(a+'.blend')
    if not f.exists(): outfit.export(a)
    if '--no-window' not in sys.argv: subprocess.Popen([str(outfit.blender()), str(f)], creationflags=0x00000008)
    return 'Save in Blender, then pick "Blender" as source.'
def put_in_game(a, src, sl):
    if src == 'import': return put_import(a, sl)
    closed()
    b0, rep = source(a, src); tell('Building the mod…'); b, r, st, after = edit.finish(a, src, b0, clean(sl), tell); rep = list(rep)+[x for x in r if 'NOTE' in x or 'barefoot' in x]
    if src != 'blender' and b == b0 and not after and not pics.changed(a, src): raise outfit.Problem('Nothing is changed yet.')
    t, p, i, _ = outfit.read(a); c = t.chunk_id(i); e = list(pack.header_entries(home.header())(struct.unpack_from('<Q', c)[0])); more = []
    if after: tell('Making the physics file…'); b, e[2], more, x = after(bytes(e[2])); rep += x
    if after and a[:6] in GIRLS and not outfit.is_head(a): b, e[2], more, x = girl.fit(b, e[2], more, a[:6], a[:6]); rep += x
    od = outfit.PROJECTS/a/'mod'; od.mkdir(parents=True, exist_ok=True); o = od/(('outfit_' if src == 'blender' else 'shape_')+a); x = outfit.extras(outfit.PROJECTS/a) if src == 'blender' else ([], []); b, e[2], pk, bk = pics.dress(a, src, b, e[2], x[0]+more, x[1]); pack.write(o, [(p, c, b, tuple(e))]+pk, bulk=bk); m = iostore.Toc(o)
    if m.read(m.files()[p], None) != b: raise outfit.Problem('The finished mod file is damaged. It was not installed.')
    off = place(o); return dict(name=o.name, notes=rep, off=off)
def wear_on(a, src, sl, girl, number):
    """the open outfit, with its sliders and brush edits, on another girl (or on all of them)"""
    closed()
    if not wear.dress(a): raise outfit.Problem('This outfit cannot be moved to another girl.')
    girls = [g for g in shape.girls() if g != a[:6]] if girl == 'all' else [girl]; slots = ['%s_A_%s' % (g, number) for g in girls]
    if not slots or any(not wear.dress(s) or s not in A or s[:6] == a[:6] for s in slots): raise outfit.Problem('Pick another girl and the outfit it should take the place of.')
    sl = {k: v for k, v in clean(sl).items() if not k.startswith('to:')}; done, offs, notes = [], [], []
    if src != 'import':
        b0, rep = source(a, src); t = iostore.game(); e = pack.header_entries(home.header())(struct.unpack_from('<Q', t.chunk_id(F[A[a]] if A[a] in F else outfit.read(a)[2]))[0]); x = outfit.extras(outfit.PROJECTS/a) if src == 'blender' else ([], []); E0 = edit.base(a, src, b0); own = E0['skins']; skin = wear.skin_of(a) if E0['host'] else None; skin = impbuild.game(skin) if skin else None; added = impbuild.game(wear.skins()[a[:6]][0]) if not skin else None
        if any(s['cloth'] for s in outfit.model(b0)[4](mesh.lods(b0)[0])): notes.append('NOTE: swinging cloth can keep the shape of the first girl')
    for s in slots:
        tell('Making it for %s (%d of %d)…' % (NAMES.get(s[:6], s[:6]), len(done)+1, len(slots))); m = dict(sl, **{'to:'+s[:6]: 100.})
        if src == 'import': q = put_import(a, m, s); done.append(q['name']); offs += q['off']; continue
        b, r, _, after = edit.finish(a, src, b0, m, tell); e1, x1 = list(e), x; notes += [q for q in r if 'NOTE' in q and q not in notes]
        if after: b, e1[2], more, r = after(bytes(e[2])); x1 = (list(x[0])+more, x[1]); notes += [q for q in r if q not in notes]
        b, e1[2], *x1 = pics.dress(a, src, b, bytes(e1[2]), *x1, skip=[g for g in (skin, added) if g])
        k = skin or (added if impbuild.q8(added) in [bytes(e1[2])[j:j+8] for j in range(0, len(e1[2]), 8)] else None); n = 'NOTE: visible skin keeps the color of the first girl'
        if not k and n not in notes: notes.append(n)
        p, i, b, e2, pk, bk = wear.identity(b, tuple(e1), k, s[:6], s, *x1, own=own+([len(E0['info']['sections'])] if k == added else []), src=a[:6]); z = wear.mismatch(b, s[:6], s, own); notes += [z] if z and z not in notes else []; od = outfit.PROJECTS/a/'mod'; od.mkdir(parents=True, exist_ok=True); o = od/('wear_%s_from_%s%s' % (s, a, '_edit' if src == 'blender' else '')); pack.write(o, [(p, t.chunk_id(i), b, e2)]+pk, bulk=bk); z = iostore.Toc(o)
        if z.read(z.files()[p], None) != b: raise outfit.Problem('The finished mod file is damaged. It was not installed.')
        offs += place(o); done.append(o.name)
    return dict(name=', '.join(done), count=len(done), notes=notes, off=sorted(set(offs)-set(done)))
def places(a):
    """heads that can be replaced by this one: the same kind, on every descendant"""
    k = look.hangs_on(a); return dict(places=[x for x in sorted(A) if outfit.is_head(x) and re.match(r'PC_\d+_A_(F|M|MF|AGT|VAR)_HEAD_\d+$', x) and look.hangs_on(x) == k])
def move_head(a, src, slot):
    """the open hair or hat in the place of another one"""
    closed()
    if slot not in A or not outfit.is_head(slot) or look.hangs_on(slot) != look.hangs_on(a): raise outfit.Problem('Pick a head it can take the place of.')
    b0, _ = source(a, src); tell('Building the mod…'); b, rep, _, _ = edit.finish(a, src, b0, {}, tell); t, _, i, _ = outfit.read(a); e = list(pack.header_entries(home.header())(struct.unpack_from('<Q', t.chunk_id(i))[0])); b, e[2], pk, bk = pics.dress(a, src, b, e[2]); _, p, j, dst = outfit.read(slot); b = zen.retarget(b, dst); od = outfit.PROJECTS/a/'mod'; od.mkdir(parents=True, exist_ok=True); o = od/('wear_%s_from_%s%s' % (slot, a, '_edit' if src == 'blender' else '')); pack.write(o, [(p, t.chunk_id(j), b, tuple(e))]+pk, bulk=bk); m = iostore.Toc(o)
    if m.read(m.files()[p], None) != b: raise outfit.Problem('The finished mod file is damaged. It was not installed.')
    off = place(o); return dict(name=o.name, count=1, notes=[x for x in rep if 'NOTE' in x], off=off)
def new_list():
    """new outfits; after a game update their tables are made again"""
    if not outfit.game_running(): newskin.adopt(tell)
    if newskin.stale() and not outfit.game_running(): newskin.apply(tell)
    mine.refresh()
    return newskin.listing()
def new_make(d):
    a, src = d['asset'], str(d.get('source')); b0, rep = (None, []) if src == 'import' else source(a, src); r = newskin.create(a, src, b0, clean(d.get('sliders') or {}), d.get('title') or '', bool(d.get('all')), d.get('hair'), d.get('icon'), tell); mine.refresh(); return dict(notes=[*rep, *r['notes']], list=newskin.listing())
def new_set(d):
    m = str(d.get('mark'))
    if m not in newskin.marks(): raise outfit.Problem('This outfit is gone.')
    if d.get('delete'): newskin.delete(m); mine.forget(m); return newskin.listing()
    newskin.set_title(m, d['title']) if 'title' in d else newskin.set_on(m, d.get('on')); return newskin.listing()
def drop_mod(n):
    """a replacement goes away for good"""
    if n not in [m['name'] for m in modlist()]: raise outfit.Problem('This mod is gone.')
    if outfit.game_running(): raise outfit.Problem('Close the game first.')
    try: [(d/(n+e)).unlink(missing_ok=True) for d in (outfit.MODS, outfit.MODS/'off') for e in outfit.EXT]
    except OSError: raise outfit.Problem('Windows is still using this mod. Close the game and try again.')
    return modlist()
def texture_out(a, src, i): p = pics.out(a, src, i); show(p); return dict(file=str(p.relative_to(outfit.PROJECTS.parent)))
def show(p):
    if '--no-window' not in sys.argv: subprocess.Popen('explorer /select,"%s"' % p)
def modlist(): return [dict(name=n, on=o, outfits=[x[:-7] for x in (q.rsplit('/', 1)[1] for q in t) if x.endswith('.uasset') and re.fullmatch(r'PC_\d+_\w+_(BODY|HEAD)_\d+\.uasset', x)]) for n, o, t in outfit.mods() if not n.startswith('newskin_')]
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def send(self, body, kind='application/json', code=200):
        if not isinstance(body, bytes): body = json.dumps(body).encode()
        self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'max-age=86400' if kind == 'image/png' else 'no-store'); self.end_headers(); self.wfile.write(body)
    def go(self, post):
        u = urllib.parse.urlparse(self.path); q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}; n = int(self.headers.get('Content-Length') or 0); big = u.path in ('/edit', '/texture'); raw = self.rfile.read(n) if 0 < n < (1 << 28 if big else 1 << 22) else b''
        if self.headers.get('Host', '').split(':')[0] == '127.0.0.1' and not post and re.fullmatch(r'/app/[\w.-]+\.(js|css)', u.path) and (HERE/u.path[1:]).is_file():   # the window's own program files, nothing of the user
            return self.send((HERE/u.path[1:]).read_bytes(), 'text/javascript; charset=utf-8' if u.path.endswith('js') else 'text/css; charset=utf-8')
        if self.headers.get('Host', '').split(':')[0] != '127.0.0.1' or not secrets.compare_digest((self.headers.get('X-Studio') or q.get('t', '')).encode(), TOKEN.encode()): return self.send({'error': 'not allowed'}, code=403)
        try:
            d = json.loads(raw) if post and not big else q; a = d.get('asset')
            if a is not None and a not in A: raise outfit.Problem('This outfit is gone.')
            if not post and u.path == '/': return self.send((HERE/'app'/'studio.html').read_bytes(), 'text/html; charset=utf-8')
            if not post and u.path == '/ping': return self.send({'ok': 1})
            if not post and u.path == '/now': return self.send(NOW)
            if not post and u.path == '/icon' and a and (home.here()/'pictures'/(a+'.png')).exists(): return self.send(icon(a), 'image/png')   # does not wait for a running build
            with LOCK:
                if not post and u.path == '/icon' and icon_path(a): return self.send(icon(a), 'image/png')
                if not post and u.path == '/model': return self.send(model(a, d.get('source')), 'application/octet-stream')
                if not post and u.path == '/around': return self.send(look.around(a), 'application/octet-stream')
                if post and u.path == '/body': return self.send(add_body(d['stamp'], str(d['girl'])), 'application/octet-stream')
                if not post and u.path == '/look': return self.send(looks(q), 'application/octet-stream')
                if not post and u.path == '/texture': return self.send(pics.small(a, q.get('source'), q.get('id', '')), 'image/png')
                r = {(False, '/textures'): lambda: pics.listing(a, d.get('source')), (True, '/texture'): lambda: (tell('Making the texture…'), pics.put(a, q.get('source'), q.get('id', ''), int(q['w']), int(q['h']), raw), pics.listing(a, q.get('source')))[2], (True, '/texture_out'): lambda: texture_out(a, d.get('source'), str(d.get('id'))), (True, '/texture_back'): lambda: (pics.back(a, d.get('source'), str(d.get('id'))), pics.listing(a, d.get('source')))[1], (True, '/drop'): lambda: drop_mod(str(d.get('name'))), (False, '/about'): lambda: newskin.about(a), (False, '/new'): new_list, (True, '/new'): lambda: new_make(d), (True, '/newset'): lambda: new_set(d), (True, '/export'): lambda: export(a, d), (True, '/update'): lambda: dict(notes=mine.update(a, clean(d.get('sliders') or {}), tell)), (True, '/colors'): lambda: colors(a, str(d.get('source')), d['colors']), (False, '/list'): listing, (False, '/mods'): modlist, (True, '/blender'): lambda: {'text': to_blender(a)}, (True, '/pick'): pick, (True, '/scan'): lambda: scan(d['file']), (True, '/import'): lambda: do_import(a, d['file'], d.get('body'), d['kinds']), (True, '/edit'): lambda: edit.save(opened(q), edit.unpack(raw)), (False, '/hanging'): lambda: hanging(q), (False, '/swinging'): lambda: swinging(q), (True, '/last'): lambda: last(a), (False, '/last'): last, (False, '/places'): lambda: places(a), (True, '/skin'): lambda: skin(d, [int(x) for x in d['keep']]), (False, '/presets'): presets, (True, '/presets'): lambda: presets(d.get('save'), d.get('delete')), (True, '/put'): lambda: put_in_game(a, d.get('source'), d.get('sliders') or {}), (True, '/wear'): lambda: move_head(a, d.get('source'), str(d.get('slot'))) if outfit.is_head(a) else wear_on(a, d.get('source'), d.get('sliders') or {}, str(d.get('girl')), str(d.get('number'))), (True, '/switch'): lambda: (outfit.switch(next(m['name'] for m in modlist() if m['name'] == d['name']), bool(d['on'])), modlist())[1]}.get((post, u.path))
                if not r: return self.send({'error': 'not found'}, code=404)
                self.send(r())
        except (ConnectionError, BrokenPipeError): pass
        except outfit.Problem as e: self.send({'error': str(e)}, code=400)
        except Exception as e: traceback.print_exc(); self.send({'error': 'Something broke: %s: %s' % (type(e).__name__, str(e)[:200])}, code=500)
    def do_GET(self): self.go(False)
    def do_POST(self): self.go(True)
