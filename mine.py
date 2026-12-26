"""New outfits as outfits of every girl who can wear them: PC_016_A_F_BODY_M011 = new outfit M011 on Hailey. The Studio opens and edits them like the game's own ones.
Their files are laid over the game's (iostore.EXTRA), always in the state from before her edits; her edits live in Outfits/<name>/edit_game.npz.
update() puts the edited model of ONE girl into the mod; the version from before is kept in New outfits/<mark>/own."""
import json, os, pathlib, pickle, re, shutil, struct
import outfit, iostore, pack, pics, vt, look, zen, impbuild, edit, girl, newskin as ns
NAME = re.compile(r'(PC_\d+)_A_F_(BODY|HEAD)_(M\d{3})$'); X0 = 1 << 40; PLACES = {}   # {mark: [(paths, names, pids)]}
def split(a): m = NAME.fullmatch(a or ''); return m.groups() if m else None
def file(m): return ns.D/m/'mod'/('newskin_'+m)
def own(m, a): return ns.D/m/'own'/(a+'.pkl')
def items(m): return {('BODY' if i['category'] == 2 else 'HEAD'): i for i in json.loads((ns.D/m/'items.json').read_text(encoding='utf8'))}
def load(m): return load_file(file(m))
def load_file(o):
    """every file of a mod -> {path: [path, chunk id, bytes, store entry]}, pictures {path: (path, chunk id, bytes)}. The file is closed again, so it can be replaced"""
    t = iostore.Toc(o); F = t.files(); H = pack.header_entries(next(t.read(i, None) for i in range(t.n) if t.chunk_id(i)[11] == 6)); pk, bk = {}, {}
    for p, i in F.items():
        c = t.chunk_id(i)
        if p.endswith('.uasset'): pk[p] = [p, c, t.read(i, None), H(struct.unpack_from('<Q', c)[0])]
        else: bk[p] = (p, c, t.read(i, None))
    t._f and t._f.close(); return pk, bk
def before(m, p, name):
    """model file of a girl as it was before her edits"""
    f = own(m, name); return pickle.loads(f.read_bytes())[p] if f.exists() else None
def add(m):
    """lays a mod's files over the game's"""
    remove(m); t = iostore.Toc(file(m)); F = t.files(); H = pack.header_entries(next(t.read(i, None) for i in range(t.n) if t.chunk_id(i)[11] == 6)); t._f and t._f.close(); A, f = outfit.files(); I = look.ids(); I_ = items(m); T = ns.info(m)['girls']; paths, names, pids = [], [], []
    bodies = {ns.path(ns.model(g, 'BODY', m)): '%s_A_F_BODY_%s' % (g, m) for g in T}
    for p, i in F.items():
        k = X0+len(iostore.EXTRA)+1
        while k in iostore.EXTRA: k += 1
        c = t.chunk_id(i)
        def read(p=p, i=i):
            if p in bodies:
                q = before(m, p, bodies[p])
                if q: return q[2]
            z = iostore.Toc(file(m)); j = z.files()[p]; b = z.read(j, None); z._f.close(); return b
        iostore.EXTRA[k] = (c, read); vt.F[p] = f[p] = k; paths.append(p)
        if p.endswith('.uasset'):
            pid, = struct.unpack_from('<Q', c); q = before(m, p, bodies[p]) if p in bodies else None; pack.EXTRA[pid] = q[3] if q else H(pid); pids.append(pid)
            if '/PC/' in p: I[c[:8]] = p
    for k, it in I_.items():
        for g, w in zip(T, it['girls']):
            a = '%s_A_F_%s_%s' % (g, k, m); A[a] = ns.path(ns.model(g, 'BODY', m)) if k == 'BODY' else shared(m); names.append(a)
    PLACES[m] = paths, names, pids; look.imports.cache_clear()
def shared(m): h = ns.info(m); x = h['hair'] or h['asset']; return ns.path(ns.model(x[:6], 'HEAD', m))
def remove(m):
    if m not in PLACES: return
    A, f = outfit.files(); paths, names, pids = PLACES.pop(m); I = look.ids()
    for p in paths: iostore.EXTRA.pop(vt.F.pop(p, None), None); f.pop(p, None)
    for a in names: A.pop(a, None)
    for i in pids: pack.EXTRA.pop(i, None); I.pop(struct.pack('<Q', i), None)
    look.imports.cache_clear()
    for o in [o for o in PLACES if set(PLACES[o][0]) & set(paths)]: o in PLACES and add(o)   # files that another outfit brings too stay there
def refresh():
    """same outfits here as on the disk"""
    M = ns.marks(); [remove(m) for m in list(PLACES) if m not in M]; [add(m) for m in M if m not in PLACES]
def listing(g=None):
    """[(girl, name, kind, mark, title, edited)]"""
    r = []
    for m in PLACES:
        I = ns.info(m)
        for a in PLACES[m][1]: g, k, _ = split(a); r.append(dict(girl=g, id=a, head=k == 'HEAD', mark=m, title=I['title'], edit=edit.path(a, 'game').exists() or bool(pics.changed(a, 'game'))))
    return r
def picture(a): g, k, m = split(a); return ns.path(next(w['icon'][0] for h, w in zip(ns.info(m)['girls'], items(m)[k]['girls']) if h == g))
def update(a, sl, say=lambda t: None, live=True):
    """her edits go into the mod, only for her -> notes. Without edits she gets the version from before back"""
    if live and outfit.game_running(): raise outfit.Problem('Close the game first.')
    g, k, m = split(a); f = own(m, a); had = f.exists(); b0 = outfit.read(a)[3]; _, ent = impbuild.entries(); say('Building the mod…'); b, r, _, after = edit.finish(a, 'game', b0, sl, say); notes = [x for x in r if 'NOTE' in x]; new = b != b0 or after or pics.changed(a, 'game')
    if not new and not had: raise outfit.Problem('Nothing is changed yet.')
    pk, bk = load(m); sp = ns.path(ns.skinfile(g, k, m)); mp = ns.path(ns.model(g, 'BODY', m))
    if had:   # back to the version from before first
        old = pickle.loads(f.read_bytes())
        for p in old['added']: pk.pop(p, None); bk.pop(p, None)
        for p, v in old.items():
            if p != 'added': pk[p] = list(v)
    keep = {p: list(pk[p]) for p in ([mp] if k == 'BODY' else [sp])}; added = []
    if new:
        e = list(ent(outfit.files()[0][a])); more = []
        if after:
            say('Making the physics file…'); b, e[2], more, x = after(bytes(e[2])); notes += [q for q in x if 'NOTE' in q]
            if k == 'BODY' and g in girl.facts(): b, e[2], more, x = girl.fit(b, e[2], more, g, g); notes += x
        b, e[2], more, x = pics.dress(a, 'game', b, e[2], more); [bk.__setitem__(q[0], q) for q in x]; added += [q[0] for q in x]
        if k == 'BODY': pk[mp][2:] = [b, tuple(e)]
        else:   # hair is shared by all girls: she gets a file of her own
            n = ns.model(g, 'HEAD', m)+'_Own'; ps = zen.names_raw(b)[0][zen.head(b)['name'][0]][0]; p = ns.path(n); pk[p] = [p, ns.q8(n)+bytes(pk[shared(m)][1])[8:], ns.rename(b, {ps: n, ns.last(ps): ns.last(n)}), tuple(e)]; added.append(p); pk[sp][2] = ns.rename(pk[sp][2], {ps: n, ns.last(ps): ns.last(n)})
        for x in more:
            if x[0] not in pk: pk[x[0]] = list(x); added.append(x[0])
    say('Writing the mod…'); d = file(m).parent/'new'; shutil.rmtree(d, ignore_errors=True); d.mkdir(); pack.write(d/file(m).name, [tuple(x) for x in pk.values()], note='TFD Outfit Studio: '+m, bulk=list(bk.values()))
    try: ns.check(d/file(m).name, json.loads((ns.D/m/'items.json').read_text(encoding='utf8')))
    except BaseException: shutil.rmtree(d, ignore_errors=True); raise
    if new: f.parent.mkdir(exist_ok=True); q = f.with_suffix('.tmp'); q.write_bytes(pickle.dumps(dict(keep, added=added))); os.replace(q, f)
    for x in outfit.EXT: os.replace(str(d/file(m).name)+x, str(file(m))+x)
    if not new: f.unlink(); edit.path(a, 'game').unlink(missing_ok=True)
    d.rmdir(); add(m); live and ns.apply(say); return notes
def forget(m):
    """a deleted outfit takes the edits of all girls along"""
    names = PLACES[m][1] if m in PLACES else []; remove(m)
    for a in names: shutil.rmtree(outfit.PROJECTS/a, ignore_errors=True)
