"""Local add-on: new outfits made with TFD Outfit Studio. Runs at every start, before the game opens (studio_mods.prepare).
<install>/mods/newskin_items.json says which new items the installed mods bring. The server's item list and every save are made to fit it:
missing items are added, items whose mod is gone are taken out (whoever wore one gets her default skin back). So mod files can be added and deleted freely.
All item numbers of the Studio lie in two ranges nothing else uses."""
import copy
import json
import os
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OVERLAY = Path(__file__).resolve().parent / 'content-overlay' / 'M1CustomizingItemData.json'
RANGES = {2: 282189000, 1: 282089000}      # body, head: first number - 1
PAINTS = ('PaintIndices', 'HairPaintIndices', 'GlassPaintIndices', 'EmissivePaintIndices', 'SubPaintIndices', 'SubGlassPaintIndices', 'SubEmissivePaintIndices')


def category(tid):
    return next((c for c, b in RANGES.items() if isinstance(tid, int) and b < tid <= b + 999), None)


def installed(client_sha256):
    """(items the game will know, names of mods that must not be loaded, note)"""
    folder = ROOT / 'mods'
    names = {p.stem for p in folder.glob('newskin_*.utoc') if p.with_suffix('.pak').is_file() and p.with_suffix('.ucas').is_file()}
    try:
        d = json.loads((folder / 'newskin_items.json').read_text(encoding='utf8'))
    except (OSError, ValueError):
        return [], names, 'new outfits: no list' if names else ''
    if d['client_sha256'].lower() != client_sha256.lower():
        return [], names, 'new outfits skipped: made for another game version'
    if 'newskin_tables' not in names:
        return [], names, 'new outfits skipped: newskin_tables is missing'
    return [i for i in d['items'] if i['mod'] in names], set(), ''


def added():
    """new outfits in the server's own format"""
    try:
        return [r for r in json.loads(OVERLAY.read_text(encoding='utf8')) if isinstance(r, dict)]
    except (OSError, ValueError):
        return []


def hook():
    """TFD Offline as it comes knows only the game's own outfits. Here its item list and its outfit list get the new ones too, from the first moment on
    (launcher_runtime calls this when it is loaded: the save is read long before the game starts)."""
    import runtime_content as c
    if hasattr(c, '_overlay_rows') or hasattr(c, '_studio_outfits'):
        return
    c._studio_outfits = True
    load, asset = c._load_rows, c.asset_bytes

    def rows(table, *a, **k):
        r = load(table, *a, **k)
        if table != OVERLAY.stem:
            return r
        have = {x.get('TemplateId') for x in r}
        return tuple(r) + tuple(x for x in added() if x.get('TemplateId') not in have)

    def outfits(name, *a, **k):
        b = asset(name, *a, **k)
        if name != 'assets/switching-catalog.json':
            return b
        d = json.loads(b)
        for x in added():
            d['skins'].setdefault(str(x['TemplateId']), {
                'Name': x.get('RowName') or x.get('StringId', ''), 'Category': x['Category'], 'ConditionType': x.get('ConditionType', 0),
                'CommonSkinList': [{k: v.get(k, [] if k == 'TargetNames' else 0) for k in ('EvolutionIndex', 'TargetNames', *PAINTS)} for v in x.get('CommonSkinList', [])]})
        return json.dumps(d, ensure_ascii=False).encode('utf8')
    c._load_rows, c.asset_bytes = rows, outfits
    c.clear_caches()


def tool():
    """the program that adds dropped outfits: the Studio's when it is there, else the one that came with the mod loader (modloader/tool.json)"""
    found = []
    try:
        found = [(Path(t['python']), Path(t['tool'])) for t in json.loads((ROOT / 'modloader' / 'tool.json').read_text(encoding='utf8'))]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    found.append((ROOT / 'modloader' / 'python' / 'python.exe', ROOT / 'modloader' / 'studio' / 'newskin.py'))
    return next(((p, t) for p, t in found if p.is_file() and t.is_file()), None)


def outdated(client_sha256):
    """new outfits were listed for another game version"""
    try:
        return json.loads((ROOT / 'mods' / 'newskin_items.json').read_text(encoding='utf8'))['client_sha256'].lower() != client_sha256.lower()
    except (OSError, ValueError, KeyError):
        return False


def take_in(client_sha256=''):
    """what was dropped into the mods folder: files out of a dropped folder one level up; new outfits join the shared list. After a game update the list is made again
    -> note"""
    import subprocess
    mods = ROOT / 'mods'
    for d in [d for d in mods.iterdir() if d.is_dir() and d.name != 'off' and any(d.glob('*.utoc'))]:
        for p in list(d.iterdir()):
            if p.is_file() and not (mods / p.name).exists():
                os.replace(p, mods / p.name)
        if not any(d.iterdir()):
            d.rmdir()
    new = []
    for j in mods.glob('*.json'):
        if j.name != 'newskin_items.json' and j.with_suffix('.utoc').is_file():
            try:
                if 'tfd_studio_outfit' in json.loads(j.read_text(encoding='utf8')):
                    new.append(j.stem)
            except (OSError, ValueError):
                continue
    if not new and not (client_sha256 and outdated(client_sha256)):
        return ''
    found = tool()
    if not found:
        return 'new outfits not added, install the mod loader again: ' + ', '.join(new)
    r = subprocess.run([str(found[0]), '-X', 'utf8', str(found[1]), 'adopt'], capture_output=True, text=True, encoding='utf8', errors='replace', timeout=180, creationflags=0x08000000)
    return ('added: ' + ', '.join(new)) if r.returncode == 0 else 'new outfits not added: ' + (r.stderr.strip().splitlines() or ['no reason given'])[-1][:200]


def server_row(i, frames):
    """an item as the server knows its own: the game's universal skin with other girls, files and pictures"""
    r = copy.deepcopy(frames[i['category']])
    r.update(TemplateId=i['tid'], RowName=i['row'], StringId=i['key'], bCommonItem=len(i['girls']) > 1)
    shape = r['CommonSkinList'][0]
    r['CommonSkinList'] = []
    for g in i['girls']:
        e = copy.deepcopy(shape)
        soft = lambda p: {'AssetPath': {'PackageName': p, 'AssetName': p.rsplit('/', 1)[1]}, 'SubPathString': ''}
        e.update(EvolutionIndex=0, TargetNames=g['who'], AssetParams=[soft(g['skin'])], **dict(zip(PAINTS, g['paints'])))
        e['UIData'].update(IconPath=soft(g['icon'][0]), IconBigPath=soft(g['icon'][1]))
        r['CommonSkinList'].append(e)
    return r


def sync(items, note=lambda **k: None):
    """server list and all saves fit exactly these items"""
    import runtime_content
    hook()
    from runtime_content import by_id
    want = {i['tid'] for i in items}
    folders = {ROOT / 'data' / 'launcher'} | ({Path(os.environ['GPW_OFFLINE_PROFILE_ROOT'])} if os.environ.get('GPW_OFFLINE_PROFILE_ROOT') else set())      # the default folder, and the one the player picked
    saves = sorted({f.resolve() for d in folders for f in (d / 'saves').glob('*/characters.sqlite3')})
    for s in saves:
        gone = change(s, want, False)
        if gone:
            note(event='studio_items_removed', items=gone)
    old = json.loads(OVERLAY.read_text(encoding='utf8')) if OVERLAY.is_file() else []
    keep = [r for r in old if not category(r.get('TemplateId'))]
    frames = {}
    if items:
        for r in by_id('M1CustomizingItemData').values():
            if r['Category'] in RANGES and r['bCommonItem'] and not r['bEvolvable'] and not category(r['TemplateId']):
                frames.setdefault(r['Category'], r)
    new = keep + [server_row(i, frames) for i in items]
    if new != old:
        OVERLAY.parent.mkdir(exist_ok=True)
        t = OVERLAY.with_suffix('.tmp')
        t.write_text(json.dumps(new, ensure_ascii=False, indent=1), encoding='utf8')
        os.replace(t, OVERLAY)
        runtime_content.clear_caches()
    for s in saves:
        added = change(s, want, True)
        if added:
            note(event='studio_items_added', items=added)


def backup(store, save):
    folder = ROOT / 'data' / 'studio-backups'
    folder.mkdir(parents=True, exist_ok=True)
    store.backup(str(folder / ('%s-%s.sqlite3' % (save.parent.name[:8], datetime.now().strftime('%Y%m%d-%H%M%S-%f')))))
    for p in sorted(folder.glob(save.parent.name[:8] + '-*.sqlite3'))[:-10]:
        p.unlink()


def change(save, want, add):
    """add missing items or take out surplus ones -> numbers that changed"""
    from storage import Store
    from interaction_inventory import InventoryTransaction
    store = Store(str(save))
    with store.connection() as db:
        account = db.execute('SELECT uid FROM accounts').fetchone()
        if account is None:
            return []
        uid = account[0]
        inv = InventoryTransaction(db, uid).read('customize_inventory')
        have = {v['Tid'] for v in inv['GainItems']}
        used = have | {v['SkinTid'] for c in inv['CustomizeCharacters'] for v in c['Customizes']}
        todo = sorted(want - have) if add else sorted(t for t in used if category(t) and t not in want)
    if not todo:
        return []
    backup(store, save)
    with store.connection() as db:
        db.execute('BEGIN IMMEDIATE')
        tx = InventoryTransaction(db, uid)
        if add:
            for t in todo:      # like any reward; the launcher does not allow its GM modules here
                tx.grant(7, t, 1)
        else:
            take_out(tx, set(todo))
        tx.flush(notify=False)
        db.commit()
    return todo


def take_out(tx, ids):
    from full_profile import catalog
    from runtime_content import by_id
    kinds = by_id('M1CustomizingItemData')
    default = {p['Tid']: p['DefaultSkins'] for p in catalog()[0]['players']}
    inv = tx.read('customize_inventory')
    for c in inv['CustomizeCharacters']:
        for v in c['Customizes']:
            if v['SkinTid'] in ids:
                cat = category(v['SkinTid'])
                v.update(EvolutionIdx=0, SkinTid=next(s for s in default[c['PlayerTid']] if kinds[s]['Category'] == cat))
    for k, rows in inv.items():
        if isinstance(rows, list) and k != 'CustomizeCharacters':
            inv[k] = [v for v in rows if not (isinstance(v, dict) and (v.get('Tid') in ids or v.get('SkinTid') in ids))]


if __name__ == '__main__':      # by hand: studio_items.py <client sha256>
    import sys
    sync(installed(sys.argv[1])[0], lambda **k: print(k))
