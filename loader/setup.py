"""Mod loader for players: finds TFD Offline, puts the loader in or takes it out."""
import pathlib, shutil, sys, traceback
HERE = pathlib.Path(__file__).resolve().parent; sys.path.insert(0, str(HERE/'studio'))
import dialogs, home, loader
TITLE = 'TFD Offline Mod Loader'; ask = lambda t: dialogs.user.MessageBoxW(None, t, TITLE, 0x24) == 6; tell = lambda t: dialogs.user.MessageBoxW(None, t, TITLE, 0x40)
def find():
    for d in list(HERE.parents)[:3]:
        try: t = home.tfd_in(d)
        except OSError: t = None
        if t and ask('Is this your TFD Offline?\n\n%s' % t): return t
    while True:
        p = dialogs.folder('Pick the TFD Offline folder')
        if not p: return None
        t = home.tfd_in(p)
        if t: return t
        dialogs.message('TFD Offline is not in this folder.', TITLE)
def main():
    t = find()
    if not t: return
    if loader.state(t) == 'installed' and (t/'modloader/studio').is_dir() and not ask('The mod loader is installed.\n\nInstall it again?'):
        if ask('Remove the mod loader?'): loader.remove(t); shutil.rmtree(t/'modloader/python', ignore_errors=True); shutil.rmtree(t/'modloader/studio', ignore_errors=True); tell('Removed. Your mods are still in the mods folder.')
        return
    loader.ready(t); d = t/'modloader'; d.mkdir(exist_ok=True)
    for n in ('python', 'studio'): shutil.rmtree(d/(n+'_new'), ignore_errors=True); shutil.copytree(HERE/n, d/(n+'_new'), ignore=shutil.ignore_patterns('__pycache__', 'cache'))
    for n in ('python', 'studio'):
        if (d/n).exists(): shutil.rmtree(d/n)
        (d/(n+'_new')).rename(d/n)
    loader.install(t); tell('Done.\n\nPut mods into:\n%s' % (t/'mods'))
if __name__ == '__main__':
    try: main()
    except loader.Problem as e: dialogs.message(str(e), TITLE)
    except Exception: dialogs.message('Something broke:\n\n'+traceback.format_exc()[-900:], TITLE)
