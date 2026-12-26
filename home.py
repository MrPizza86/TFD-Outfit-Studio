"""Where everything is (game, TFD Offline, Blender, the user's own files) and what has to be read once per game version: list of files, key, package list.
Settings of the user: Outfits/settings.json {game, tfd, blender}; everything that is not set is looked for.
Per game version: cache/<stamp>/. After a game update it is made again by itself."""
import functools, json, os, pathlib, re, shutil, struct, subprocess, time
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get('STUDIO_HOME') or (HERE.parents[1] if HERE.parent.name == 'work' else HERE.parent))
DEV = HERE.parent.name == 'work' and 'STUDIO_HOME' not in os.environ; PROJECTS = ROOT/'Outfits'; CONFIG = PROJECTS/'settings.json'; CACHE = pathlib.Path(os.environ.get('STUDIO_CACHE') or HERE/'cache'); PAK = pathlib.Path('M1/Content/Paks/M1-Windows.utoc'); EXE = pathlib.Path('M1/Binaries/Win64/M1-Win64-Shipping.exe')
class Problem(Exception): pass
def config():
    try: return json.loads(CONFIG.read_text(encoding='utf8'))
    except (OSError, ValueError): return {}
def save(new):
    d = {k: v for k, v in {**config(), **new}.items() if v}; CONFIG.parent.mkdir(parents=True, exist_ok=True); t = CONFIG.with_suffix('.tmp'); t.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding='utf8'); os.replace(t, CONFIG); tfd.cache_clear()
def reg(root, path, name=''):
    import winreg
    try:
        with winreg.OpenKey(getattr(winreg, root), path) as k: return str(winreg.QueryValueEx(k, name)[0])
    except OSError: return ''
def steam():
    """folders with games of every Steam library"""
    out = []
    for s in (reg('HKEY_CURRENT_USER', r'Software\Valve\Steam', 'SteamPath'), reg('HKEY_LOCAL_MACHINE', r'SOFTWARE\WOW6432Node\Valve\Steam', 'InstallPath')):
        if not s: continue
        try: more = re.findall(r'"path"\s+"([^"]+)"', (pathlib.Path(s)/'steamapps/libraryfolders.vdf').read_text(encoding='utf8', errors='replace'))
        except OSError: more = []
        out += [pathlib.Path(x.replace('\\\\', '\\'))/'steamapps/common' for x in [s, *more]]
    return list(dict.fromkeys(out))
# ---- game
def game_in(d):
    """the game's main folder, also when a folder inside it or right above it was picked"""
    d = pathlib.Path(d)
    for x in [d, *list(d.parents)[:6], d/'The First Descendant']:
        if (x/PAK).is_file(): return x
@functools.lru_cache(1)
def found_game(): return next((g for g in (game_in(d/'The First Descendant') for d in steam()) if g), None)
def game_folder(): c = config().get('game'); return (game_in(c) if c else None) or found_game()
def game():
    """path of the game's big container without its ending"""
    g = game_folder()
    if not g: raise Problem('The game was not found. Pick its folder in Settings.')
    return (g/PAK).with_suffix('')
def stamp(): s = game().with_suffix('.utoc').stat(); return '%d_%d' % (s.st_size, s.st_mtime_ns)
# ---- TFD Offline
def is_tfd(d): d = pathlib.Path(d); return (d/'offline_entry.py').is_file() and (d/'backend/launcher_runtime.py').is_file()
def tfd_in(d):
    d = pathlib.Path(d); return next((x for x in [d, *list(d.parents)[:4]] if is_tfd(x)), None) or (next((x for x in sorted(d.iterdir()) if x.is_dir() and is_tfd(x)), None) if d.is_dir() else None)
@functools.lru_cache(1)
def tfd():
    c = config().get('tfd'); x = tfd_in(c) if c else None
    for d in () if x else (ROOT/'TFD Offline', ROOT, ROOT.parent):
        try: x = x or tfd_in(d)
        except OSError: pass
    return x
# ---- Blender
def blender_ok(p): p = pathlib.Path(p); return p.is_file() and p.name.lower() == 'blender.exe'
def blender():
    c = [os.environ.get('TFD_BLENDER'), config().get('blender')]; num = lambda p: [int(x) for x in re.findall(r'\d+', p.parent.name)]
    for e in ('ProgramFiles', 'ProgramFiles(x86)'):
        if os.environ.get(e): c += sorted((pathlib.Path(os.environ[e])/'Blender Foundation').glob('Blender */blender.exe'), key=num, reverse=True)
    c += [d/'Blender/blender.exe' for d in steam()]; m = re.match(r'"([^"]+)"', reg('HKEY_CLASSES_ROOT', r'blendfile\shell\open\command')); c += [pathlib.Path(m[1]).with_name('blender.exe')] if m else []
    return next((pathlib.Path(p) for p in c if p and blender_ok(p)), None)
# ---- read once per game version
def here():
    d = CACHE/stamp(); d.mkdir(parents=True, exist_ok=True); return d
def put(f, b): t = f.with_name(f.name+'.%d.tmp' % os.getpid()); t.write_bytes(b); os.replace(t, f)
@functools.lru_cache(1)
def key(say=lambda t: None):
    """the key of the game's containers, found in the user's own copy of the game"""
    import iostore
    f = here()/'key.json'; g = game()
    if f.exists(): return bytes.fromhex(json.loads(f.read_text())['aes'])
    say('Looking for the key in the game…'); t = iostore.Toc(g); k = None
    if not t.flags & 2: k = bytes(32)
    else:
        x = t.d[t.o_dir:t.o_dir+16]; good = lambda k: iostore.aes(k, x)[4:13] == b'../../../'
        one = rb'\x41?\xc7(?:[\x00-\x03\x06\x07]|[\x40-\x43\x45-\x47].|\x44\x24.|[\x80-\x83\x85-\x87]....|\x84\x24....|\x05....)(....)'; many = re.compile(rb'(?:'+one.replace(b'(....)', b'....')+rb'[^\xc7]{0,8}?){8}', re.S); one = re.compile(one, re.S); seen = set(); b = (game_folder()/EXE).read_bytes()
        for m in many.finditer(b):
            v = one.findall(m.group())
            for a in range(max(1, len(v)-7)):
                q = b''.join(v[a:a+8])
                if len(q) == 32 and q not in seen and len(set(q)) > 14: seen.add(q); k = q if good(q) else k
            if k: break
    if not k: raise Problem('The Studio cannot read this version of the game yet.')
    put(f, json.dumps(dict(aes=k.hex())).encode()); return k
@functools.lru_cache(1)
def files(say=lambda t: None):
    """{path of every file in the game: its number}"""
    f = here()/'files.json'
    if not f.exists():
        import iostore
        k = key(say); say('Reading the list of files…'); put(f, json.dumps(iostore.Toc(game(), k).files()).encode())
    return json.loads(f.read_bytes())
@functools.lru_cache(1)
def header(say=lambda t: None):
    """the game's list of packages and what each one needs"""
    f = here()/'header.bin'
    if not f.exists():
        import iostore, ooz
        t = iostore.Toc(game(), key(say)); say('Reading the list of packages…'); i = next(i for i in range(t.n-1, -1, -1) if t.d[t.o_ids+12*i+11] == 6); put(f, t.read(i, lambda m, x, u: ooz.decompress(x, u)))
    return f.read_bytes()
def ready():
    try: return all((here()/x).exists() for x in ('key.json', 'files.json', 'header.bin'))
    except (Problem, OSError): return False
def prepare(say=lambda t: None):
    """everything the Studio needs of this game version; the data of older versions goes away"""
    key(say); files(say); header(say); now = here()
    for d in CACHE.iterdir():
        if d.is_dir() and re.fullmatch(r'\d+_\d+', d.name) and d != now: shutil.rmtree(d, ignore_errors=True)
def game_running(): return 'M1-Win64-Shipping' in subprocess.run(['tasklist', '/FI', 'IMAGENAME eq M1-Win64-Shipping.exe'], capture_output=True, text=True, creationflags=0x08000000).stdout
