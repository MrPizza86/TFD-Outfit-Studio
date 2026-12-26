"""Starts TFD Outfit Studio: small server on this computer only, and a window that shows it.
  start.py                 the window
  start.py --no-window     only the server on port 8791 (tests)"""
import ctypes, http.server, json, os, pathlib, re, secrets, subprocess, sys, threading, time, traceback, urllib.parse, urllib.request
HERE = pathlib.Path(__file__).resolve().parent; os.chdir(HERE); sys.path.insert(0, str(HERE))
import dialogs, home, loader
VERSION = '1.0'; TEST = '--no-window' in sys.argv; TOKEN = os.environ.setdefault('STUDIO_TOKEN', secrets.token_urlsafe(18)); APP = None; STEP = {'text': '', 'error': '', 'busy': False}; LOCK = threading.Lock(); TYPES = {'js': 'text/javascript', 'css': 'text/css', 'png': 'image/png'}
arg = lambda n: sys.argv[sys.argv.index(n)+1] if n in sys.argv else None
def settings():
    g, t, b = home.game_folder(), home.tfd(), home.blender(); return dict(game=str(g or ''), tfd=str(t or ''), blender=str(b or ''), loader=loader.state(t) if t else 'none', version=VERSION, loaded=APP is not None)
def browse(what):
    """folder or file picked by the user -> new settings"""
    if what == 'blender':
        p = dialogs.file('Pick blender.exe', 'Blender', 'blender.exe')
        if p and not home.blender_ok(p): raise home.Problem('This is not Blender.')
    else:
        p = dialogs.folder('Pick the folder of The First Descendant' if what == 'game' else 'Pick the TFD Offline folder')
        if p:
            q = home.game_in(p) if what == 'game' else home.tfd_in(p)
            if not q: raise home.Problem('The game is not in this folder.' if what == 'game' else 'TFD Offline is not in this folder.')
            p = q
    was = settings()
    if p: home.save({what: str(p)})
    now = settings(); return dict(now, restart=APP is not None and (was['game'], was['tfd']) != (now['game'], now['tfd']))
def tool(): return sys.executable.replace('pythonw.exe', 'python.exe'), HERE/'newskin.py'
def set_loader(on):
    t = home.tfd()
    if not t: raise home.Problem('Pick your TFD Offline folder first.')
    try: loader.install(t, tool()) if on else loader.remove(t)
    except loader.Problem as e: raise home.Problem(str(e))
    return settings()
def load():
    """reads the game and starts the Studio itself. Runs beside the window, which shows how far it is"""
    global APP
    with LOCK:
        if APP: return
        STEP.update(busy=True, error='', text='Reading the game files…')
        try:
            home.prepare(lambda t: STEP.update(text=t)); STEP['text'] = 'Starting…'; import app
            app.TOKEN = TOKEN; APP = app
            t = home.tfd()
            if t and not TEST and loader.state(t) == 'old':   # a newer Studio brings a newer mod loader
                try: loader.install(t, tool())
                except loader.Problem: pass
        except home.Problem as e: STEP['error'] = str(e)
        except Exception as e: traceback.print_exc(); STEP['error'] = 'Something broke: %s: %s' % (type(e).__name__, str(e)[:200])
        finally: STEP['busy'] = False
def restart():
    """the same window, a new Studio: other folders count from here on"""
    def go():
        time.sleep(.4)
        if APP: APP.LOCK.acquire()
        SERVER.server_close(); subprocess.Popen([sys.executable, '-X', 'utf8', str(HERE/'start.py'), '--port', str(PORT), '--window', str(WINDOW), *(['--no-window'] if TEST else [])], env=dict(os.environ, STUDIO_TOKEN=TOKEN), creationflags=0x08000000); os._exit(0)
    threading.Thread(target=go, daemon=True).start(); return {'ok': 1}
class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True; allow_reuse_address = False
    def handle_error(self, *a):
        if not isinstance(sys.exc_info()[1], ConnectionError): super().handle_error(*a)
class H(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *a): pass
    def send(self, body, kind='application/json', code=200):
        body = body if isinstance(body, bytes) else json.dumps(body).encode(); self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(body))); self.send_header('Cache-Control', 'max-age=86400' if kind == 'image/png' and '/app/' not in self.path else 'no-store'); self.end_headers(); self.wfile.write(body)
    def go(self, post):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); mine = self.headers.get('Host', '').split(':')[0] == '127.0.0.1'
        if mine and not post and re.fullmatch(r'/app/[\w.-]+\.(js|css|png)', u.path) and (HERE/u.path[1:]).is_file(): return self.send((HERE/u.path[1:]).read_bytes(), TYPES[u.path.rsplit('.', 1)[1]]+('' if u.path.endswith('png') else '; charset=utf-8'))   # the window's own program files, nothing of the user
        if not mine or not secrets.compare_digest((self.headers.get('X-Studio') or q.get('t', '')).encode(), TOKEN.encode()): return self.send({'error': 'not allowed'}, code=403)
        if u.path in ('/ping', '/start', '/settings', '/browse', '/loader', '/load', '/restart') or u.path == '/' and not APP:
            try:
                n = int(self.headers.get('Content-Length') or 0); d = json.loads(self.rfile.read(n)) if post and 0 < n < 1 << 16 else {}
                if u.path == '/' and not post: return self.send((HERE/'app'/'start.html').read_bytes(), 'text/html; charset=utf-8')
                r = {(False, '/ping'): lambda: {'ok': 1}, (False, '/start'): lambda: dict(STEP, pid=os.getpid(), ready=APP is not None, game=bool(home.game_folder())), (False, '/settings'): settings, (True, '/browse'): lambda: browse(d['what'] if d.get('what') in ('game', 'tfd', 'blender') else 'game'), (True, '/loader'): lambda: set_loader(bool(d.get('on'))), (True, '/load'): lambda: (STEP['busy'] or threading.Thread(target=load, daemon=True).start(), {'ok': 1})[1], (True, '/restart'): restart}.get((post, u.path))
                return self.send(r() if r else {'error': 'not found'}, code=200 if r else 404)
            except (ConnectionError, BrokenPipeError): return
            except home.Problem as e: return self.send({'error': str(e)}, code=400)
            except Exception as e: traceback.print_exc(); return self.send({'error': 'Something broke: %s: %s' % (type(e).__name__, str(e)[:200])}, code=500)
        return APP.H.go(self, post) if APP else self.send({'error': 'The Studio is still starting.'}, code=503)
    def do_GET(self): self.go(False)
    def do_POST(self): self.go(True)
def edge():
    for p in (os.environ.get('ProgramFiles(x86)', ''), os.environ.get('ProgramFiles', ''), os.environ.get('LOCALAPPDATA', '')):
        for x in ('Microsoft/Edge/Application/msedge.exe', 'Google/Chrome/Application/chrome.exe'):
            if p and (pathlib.Path(p)/x).exists(): return pathlib.Path(p)/x
def window(url): return subprocess.Popen([str(edge()), '--app='+url, '--user-data-dir='+str(home.CACHE/'window'), '--window-size=1500,940', '--no-first-run', '--no-default-browser-check', '--disable-sync', '--disable-extensions', '--disable-background-mode']).pid
def wait(pid):
    k = ctypes.WinDLL('kernel32'); k.OpenProcess.restype = ctypes.c_void_p; h = k.OpenProcess(0x100000, False, pid)
    if h: k.WaitForSingleObject(ctypes.c_void_p(h), 0xffffffff)
if __name__ == '__main__':
    home.CACHE.mkdir(parents=True, exist_ok=True); os.environ.update(TEMP=str(home.CACHE), TMP=str(home.CACHE)); run = home.CACHE/'running.json'; again = arg('--port')
    if not TEST: sys.stdout = sys.stderr = open(home.CACHE/'log.txt', 'a' if again else 'w', encoding='utf8', buffering=1)
    if not TEST and not again and run.exists():   # it is open already: show it
        try: url = json.loads(run.read_text())['url']; urllib.request.urlopen(url.replace('/?', '/ping?'), timeout=2).read(); window(url); sys.exit()
        except (OSError, ValueError, KeyError): pass
    if not TEST and not edge(): dialogs.message('Microsoft Edge or Google Chrome is needed.'); sys.exit(1)
    for i in range(40):
        try: SERVER = Server(('127.0.0.1', int(again or (8791 if TEST else 0))), H); break
        except OSError: time.sleep(.25)
    else: sys.exit('The port is in use.')
    PORT = SERVER.server_address[1]; url = 'http://127.0.0.1:%d/?t=%s' % (PORT, TOKEN); WINDOW = int(arg('--window') or 0)
    threading.Thread(target=load, daemon=True).start()
    if TEST: print(url, flush=True); SERVER.serve_forever()
    for p in home.CACHE.glob('*.blend'): p.unlink(missing_ok=True)   # left behind by Blender
    run.write_text(json.dumps(dict(url=url))); threading.Thread(target=SERVER.serve_forever, daemon=True).start(); WINDOW = WINDOW or window(url); wait(WINDOW)
    if APP: APP.LOCK.acquire()   # a running build finishes first
    run.unlink(missing_ok=True); os._exit(0)
