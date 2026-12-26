"""Local add-on: load TFD Outfit Studio mods from <install>/mods. The Steam folder is never touched; no mods means no change to the launch."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def mods():
    folder = ROOT / 'mods'
    # A name ending in _P would move the mod's pak in front of the game's own and break all game text (see studio_mods.js).
    return [p.with_suffix('.pak') for p in sorted(folder.glob('*.utoc')) if not p.stem.upper().endswith('_P') and p.with_suffix('.pak').is_file() and p.with_suffix('.ucas').is_file()]


def prepare(client_sha256):
    """(script source, reason). Source is None when there is nothing to load or this game build is not known."""
    try:
        import studio_items
        taken = studio_items.take_in(client_sha256) if (ROOT / 'mods').is_dir() else ''
    except Exception as exc:
        taken = 'dropped files: %s: %s' % (type(exc).__name__, exc)
    found, extra = mods(), ''
    data = json.loads((ROOT / 'mod-mount-profiles.json').read_text(encoding='utf-8-sig'))
    known = any(p['client_sha256'].lower() == client_sha256.lower() for p in data['profiles'])
    try:                    # new outfits: the save must only hold items the game is going to know
        import studio_items
        items, skip, extra = studio_items.installed(client_sha256) if known else ([], set(), '')
        found = [p for p in found if p.stem not in skip]
        done = []
        studio_items.sync(items, lambda **k: done.append('%s %s' % (k['event'][13:], k['items'])))
        extra = '; '.join(x for x in [extra, *done] if x)
    except Exception as exc:
        extra = 'new outfits: %s: %s' % (type(exc).__name__, exc)
    extra = '; '.join(x for x in [taken, extra] if x)
    extra = '; ' + extra if extra else ''
    if not found:
        bad = [p.name for p in (ROOT / 'mods').glob('*.utoc')]
        return None, ('skipped, name must not end in _P: ' + ', '.join(bad)) if bad else ('no mods' + extra)
    profile = next((p for p in data['profiles'] if p['client_sha256'].lower() == client_sha256.lower()), None)
    if profile is None:
        return None, 'this game build has no mod profile; mods skipped' + extra
    config = {'mods': [str(p).replace('\\', '/') for p in found], 'functions': {f['name']: f for f in profile['functions']}}
    source = (Path(__file__).resolve().parent / 'tools' / 'studio_mods.js').read_text(encoding='utf8')
    return source.replace('__STUDIO_CONFIG__', json.dumps(config)), f'{len(found)} mod(s)' + extra

