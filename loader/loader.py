"""Mod loader for TFD Offline: puts it in, takes it out. It only adds; TFD Offline's own files keep everything they had.
  loader.py state|install|remove [TFD Offline folder]
Added: backend/studio_mods.py, backend/studio_items.py, backend/tools/studio_mods.js, the folders mods and modloader, and three blocks in backend/launcher_runtime.py.
TFD Offline checks its own files by a list of their sums; the sum of the one changed file is written into that list."""
import hashlib, json, os, pathlib, re, shutil, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent; FILES = {'studio_mods.py': 'backend', 'studio_items.py': 'backend', 'studio_mods.js': 'backend/tools'}; RUN = 'backend/launcher_runtime.py'; LISTS = ('adapter/python_desktop_adapter.py', 'backend/external-assets.json', 'member-components.json')
class Problem(Exception): pass
A = '''        mod_source = None
        if owned_process is None:
            try:
                import studio_mods
                mod_source, mod_note = studio_mods.prepare(digest)
                if mod_note != 'no mods': record({'event':'studio_mods','active':mod_source is not None,'note':mod_note})
            except Exception as exc:
                record({'event':'studio_mods_error','description':str(exc)})
'''
B = '''            if mod_source:
                try:
                    mod_script = session.create_script(mod_source)
                    mod_script.on('message', lambda m, d: record(m['payload'] if m.get('type') == 'send' else {'event':'studio_mods_error','description':str(m.get('description'))}))
                    mod_script.load()
                except Exception as exc:
                    record({'event':'studio_mods_error','description':str(exc)})
'''
C = '''try:
    import studio_items
    studio_items.hook()
except Exception as exc:
    print('studio_items:', exc)
'''
AFTER = 'ROOT = Path(__file__).resolve().parent\n'
BEFORE = {A: "        with (out / 'client.log').open('wb') as log:\n", B: "            script = session.create_script(source); script.on('message', on_message)\n"}
sha = lambda b: hashlib.sha256(b).hexdigest()
def text(p): return p.read_bytes().decode('utf8')
def write(p, b): t = p.with_name(p.name+'.tmp'); t.write_bytes(b if isinstance(b, bytes) else b.encode('utf8')); os.replace(t, p)
def is_tfd(d): return (d/'offline_entry.py').is_file() and (d/RUN).is_file()
def blocks(s): n = s.replace('\r\n', '\n'); return [x in n for x in (A, B, C)]
def state(d):
    """installed | old | missing | unknown (this TFD Offline is built differently)"""
    if not d: return 'missing'
    d = pathlib.Path(d); s = text(d/RUN); have = blocks(s); same = [(d/f/n).is_file() and (d/f/n).read_bytes().replace(b'\r\n', b'\n') == (HERE/n).read_bytes().replace(b'\r\n', b'\n') for n, f in FILES.items()]
    if all(have): return 'installed' if all(same) else 'old'
    if not (d/'mod-mount-profiles.json').is_file() or any(s.replace('\r\n', '\n').count(x) != 1 for x in (*BEFORE.values(), AFTER)): return 'unknown'
    return 'old' if any(have) else 'missing'
def running(d):
    """what has to be closed first, None when nothing"""
    r = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True, text=True, errors='replace', creationflags=0x08000000).stdout
    if 'M1-Win64-Shipping' in r: return 'Close the game first.'
    if 'GPW.Client' not in r: return None
    p = subprocess.run(['powershell', '-NoProfile', '-Command', '(Get-Process GPW.Client -ErrorAction SilentlyContinue).Path'], capture_output=True, text=True, errors='replace', creationflags=0x08000000).stdout.lower()
    return 'Close the TFD Offline launcher first.' if str(d.resolve()).lower()+os.sep in p or not p.strip() else None   # the launcher of another folder does not matter
def seal(d, files):
    """the list of sums knows the changed file -> the files that have to be written"""
    p = d/'backend/source-manifest.json'; t = text(p); m = json.loads(t); old = m['final_source_identity_sha256']
    for r in m['files']:
        b = files.get('backend/'+r['relative'])
        if b is None: continue
        at = t.index('"relative": %s' % json.dumps(r['relative'], ensure_ascii=False)); i, j = t.rindex('{', 0, at), t.index('}', at); row = t[i:j].replace(r['sha256'], sha(b)); t = t[:i]+re.sub(r'("bytes":\s*)\d+', lambda k: k[1]+str(len(b)), row)+t[j:]
    m = json.loads(t); new = sha(json.dumps(sorted((r['relative'], r['sha256']) for r in m['files']), ensure_ascii=False, separators=(',', ':')).encode()); out = {'backend/source-manifest.json': t.replace('"final_source_identity_sha256": "%s"' % old, '"final_source_identity_sha256": "%s"' % new).encode('utf8')}
    for f in LISTS:
        s = text(d/f)
        if old not in s: raise Problem('This TFD Offline is built differently. The mod loader needs an update first.')
        out[f] = s.replace(old, new).encode('utf8')
    return out
def check(d):
    """the same checks TFD Offline does at a start; its own check runs too once it was started for the first time"""
    m = json.loads((d/'backend/source-manifest.json').read_text(encoding='utf8')); bad = [r['relative'] for r in m['files'] if not (d/'backend'/r['relative']).is_file() or sha((d/'backend'/r['relative']).read_bytes()) != r['sha256']]
    if bad: return False, 'Changed or missing: '+', '.join(bad[:5])
    if any(m['final_source_identity_sha256'] not in text(d/f) for f in LISTS): return False, 'The lists do not fit together.'
    if not (d/'config/python-backend.local.xml').is_file(): return True, ''
    c = "import sys; sys.path[:0]=['.','backend','adapter']\nimport offline_entry\noffline_entry.validate_components()\nprint('CHECK_OK')"
    r = subprocess.run([str(d/'runtime/python.exe'), '-B', '-X', 'utf8', '-c', c], cwd=str(d), capture_output=True, text=True, encoding='utf8', errors='replace', creationflags=0x08000000); return 'CHECK_OK' in r.stdout, (r.stderr or r.stdout).strip()[-600:]
def change(d, put, gone=()):
    """all files at once, or none: when TFD Offline does not accept them everything goes back"""
    was = {f: (d/f).read_bytes() if (d/f).exists() else None for f in [*put, *gone]}
    def undo():
        for f, b in was.items(): (d/f).unlink(missing_ok=True) if b is None else write(d/f, b)
    try:
        for f, b in put.items(): (d/f).parent.mkdir(parents=True, exist_ok=True); write(d/f, b)
        for f in gone: (d/f).unlink(missing_ok=True)
        ok, why = check(d)
    except OSError as e: undo(); raise Problem('Windows did not allow the change: %s' % e)
    if not ok: undo(); raise Problem('TFD Offline did not accept the change. Nothing was changed.\n'+why)
def ready(d):
    d = pathlib.Path(d)
    if not is_tfd(d): raise Problem('This is not the TFD Offline folder.')
    if state(d) == 'unknown': raise Problem('This TFD Offline version is not supported yet.')
    t = running(d)
    if t: raise Problem(t)
    return d
def install(d, tool=None):
    """tool: (python, newskin.py) of a program that adds dropped outfits, tried before the loader's own one"""
    d = ready(d); s = text(d/RUN); crlf = '\r\n' in s; s = s.replace('\r\n', '\n')
    for x, y in BEFORE.items():
        if x not in s: s = s.replace(y, x+y)
    if C not in s: s = s.replace(AFTER, AFTER+C)
    b = (s.replace('\n', '\r\n') if crlf else s).encode('utf8'); put = {f+'/'+n: (HERE/n).read_bytes() for n, f in FILES.items()}
    if b != (d/RUN).read_bytes(): put[RUN] = b; put.update(seal(d, {RUN: b}))
    change(d, put); (d/'mods').mkdir(exist_ok=True)
    if tool: use(d, *tool)
def use(d, python, tool):
    f = pathlib.Path(d)/'modloader/tool.json'; me = dict(python=str(python), tool=str(tool))
    try: L = [t for t in json.loads(f.read_text(encoding='utf8')) if t != me and pathlib.Path(t['tool']).is_file()]
    except (OSError, ValueError, KeyError, TypeError): L = []
    f.parent.mkdir(exist_ok=True); write(f, json.dumps([me, *L], indent=1))
def remove(d):
    """mods stay in their folder, they are just not loaded any more"""
    d = ready(d); s = text(d/RUN); crlf = '\r\n' in s; s = s.replace('\r\n', '\n')
    for x in (*BEFORE, C): s = s.replace(x, '')
    b = (s.replace('\n', '\r\n') if crlf else s).encode('utf8'); change(d, {RUN: b, **seal(d, {RUN: b})}, [f+'/'+n for n, f in FILES.items()])
if __name__ == '__main__':
    try:
        a = sys.argv[1:]; d = pathlib.Path(a[1]) if len(a) > 1 else HERE.parent; {'state': lambda: None, 'install': lambda: install(d), 'remove': lambda: remove(d)}[a[0]](); print(state(d))
    except Problem as e: print('PROBLEM:', e); sys.exit(1)
