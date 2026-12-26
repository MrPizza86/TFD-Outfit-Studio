"""Makes the two packages for other people: the Studio, and the mod loader for players without the Studio.
  release.py [folder]      default: Release
Needs Windows, a normal Python install (its own files go into the packages) and the modules of requirements.txt."""
import os, pathlib, py_compile, re, shutil, subprocess, sys, zipfile
import numpy
HERE = pathlib.Path(__file__).resolve().parent; OUT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else (HERE.parents[1] if HERE.parent.name == 'work' else HERE)/'Release'; BASE = pathlib.Path(sys.base_prefix); SITE = pathlib.Path(numpy.__file__).parents[1]; VERSION = re.search(r"VERSION = '([^']+)'", (HERE/'start.py').read_text(encoding='utf8'))[1]
CSC = pathlib.Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
CORE = 'brush cleanskin edit fit girl grow holes home impbuild importer iostore look match mats mesh mine newfile newskin outfit pack pics rebuild refit rig shape skel swing vt vtmake wear zen'.split(); STUDIO = CORE+['app', 'start', 'dialogs', 'tex', 'bl_export', 'bl_import', 'bl_lod', 'bl_scan', 'bl_pics']
def python(d):
    """a small Python of its own: nothing has to be installed, nothing of the user's own Python is used"""
    (d/'DLLs').mkdir(parents=True); v = 'python%d%d' % sys.version_info[:2]
    for n in ('python.exe', 'pythonw.exe', 'python3.dll', v+'.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'LICENSE.txt'): shutil.copy2(BASE/n, d/n)
    for p in (BASE/'DLLs').iterdir():
        if p.suffix in ('.pyd', '.dll') and not re.search('test|tkinter|tcl|tk86|zlib1|sqlite|winsound|zoneinfo', p.name): shutil.copy2(p, d/'DLLs'/p.name)
    skip = {'test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'site-packages', '__pycache__', 'lib2to3', 'pydoc_data', 'venv', 'sqlite3', '__phello__', 'turtle.py'}
    with zipfile.ZipFile(d/(v+'.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        t = d/'x.pyc'
        for p in sorted((BASE/'Lib').rglob('*.py')):
            r = p.relative_to(BASE/'Lib')
            if skip & set(r.parts) or 'tests' in r.parts: continue
            py_compile.compile(str(p), str(t), dfile=r.as_posix(), doraise=True, invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH); z.write(t, r.with_suffix('.pyc').as_posix())
        t.unlink()
    s = d/'Lib/site-packages'; s.mkdir(parents=True); no = shutil.ignore_patterns('__pycache__', 'tests', '*.pyi', '*.lib', '*.h', '*.c', '*.pyx', '*.pxd', 'f2py', 'distutils')
    for p in SITE.iterdir():
        if re.match(r'(?i)(numpy|cryptography|cffi|_cffi|pycparser|pyooz|ooz)', p.name): shutil.copytree(p, s/p.name, ignore=no) if p.is_dir() else shutil.copy2(p, s/p.name)
    (d/(v+'._pth')).write_text('%s.zip\nDLLs\nLib\\site-packages\n..\\studio\n' % v)
def code(d, names):
    d.mkdir(parents=True)
    for n in names: shutil.copy2(HERE/(n+'.py'), d)
    shutil.copy2(HERE/'names.json', d); shutil.copytree(HERE/'loader', d/'loader', ignore=shutil.ignore_patterns('__pycache__', 'setup.py', '*.txt'))
def exe(p, title, run):
    """small program with an icon that starts Python"""
    c = p.with_suffix('.cs'); c.write_text('''using System; using System.Diagnostics; using System.IO; using System.Windows.Forms; using System.Reflection;
[assembly: AssemblyTitle("%s")] [assembly: AssemblyProduct("%s")] [assembly: AssemblyVersion("%s.0.0")]
static class P { [STAThread] static void Main() { string d = AppDomain.CurrentDomain.BaseDirectory, py = Path.Combine(d, @"%s"), s = Path.Combine(d, @"%s");
if (!File.Exists(py) || !File.Exists(s)) { MessageBox.Show("Unpack the whole zip first.", "%s"); return; }
Process.Start(new ProcessStartInfo(py, "-X utf8 \\"" + s + "\\"") { UseShellExecute = false, WorkingDirectory = d }); } }''' % (title, title, VERSION, *run, title), encoding='utf8')
    r = subprocess.run([str(CSC), '/nologo', '/target:winexe', '/platform:anycpu', '/win32icon:'+str(HERE/'app/icon.ico'), '/r:System.Windows.Forms.dll', '/out:'+str(p), str(c)], capture_output=True, text=True, errors='replace'); c.unlink()
    if r.returncode: raise SystemExit(r.stdout)
def pack(d):
    z = d.with_name(d.name+'.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as f:
        for p in sorted(d.rglob('*')):
            if p.is_file(): f.write(p, p.relative_to(d.parent))
    print(z.name, round(z.stat().st_size/1e6, 1), 'MB,', round(sum(p.stat().st_size for p in d.rglob('*') if p.is_file())/1e6, 1), 'MB unpacked')
if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True); a, b = OUT/('TFD Outfit Studio %s' % VERSION), OUT/('TFD Offline Mod Loader %s' % VERSION)
    for d in (a, b, a.with_name(a.name+'.zip'), b.with_name(b.name+'.zip')):
        if d.exists(): raise SystemExit('%s is there already. Pick another folder or a new version number.' % d)
    python(a/'python'); code(a/'studio', STUDIO); shutil.copytree(HERE/'app', a/'studio/app', ignore=shutil.ignore_patterns('package.json')); shutil.copytree(a/'python', b/'files/python'); code(b/'files/studio', CORE+['dialogs']); shutil.copy2(HERE/'loader/setup.py', b/'files')
    exe(a/'TFD Outfit Studio.exe', 'TFD Outfit Studio', (r'python\pythonw.exe', r'studio\start.py')); exe(b/'Mod Loader Setup.exe', 'TFD Offline Mod Loader', (r'files\python\pythonw.exe', r'files\setup.py'))
    for d, n in ((a, 'readme_studio.txt'), (b, 'readme_loader.txt')): shutil.copy2(HERE/'loader'/n, d/'README.txt'); shutil.copy2(HERE/'loader/license.txt', d/'LICENSE.txt')
    pack(a); pack(b)
