"""Materials of a model: which picture belongs to which piece, which pieces are skin, and a new material slot for models that have no skin."""
import functools, re, struct
import numpy as np
import impbuild, look, mesh, outfit, rebuild, shape, skel, swing, vt, zen
def slots(b):
    """-> position of the material table, how many entries (40 bytes each)"""
    o = skel.skeleton(b)[5]
    for k in range(1, 64):
        q = o-40*k-4
        if q > 0 and struct.unpack_from('<i', b, q)[0] == k: return q, k
    raise outfit.Problem('The Studio cannot read the materials of this model.')
@functools.lru_cache(400)
def of_outfit(a):
    """file of the material in every slot (None: not found)"""
    return tuple(of_model(outfit.read(a)[3], imports(a)))
def imports(a):
    """packages an outfit's model uses, 8 bytes each"""
    t, ent = impbuild.entries(); return bytes(ent(outfit.files()[0][a])[2])
def of_model(b, im):
    h = zen.head(b)['off']; n = (h[2]-h[1])//8; q, k = slots(b); I = look.ids(); r = []
    for i in range(k):
        x, = struct.unpack_from('<i', b, q+4+40*i); v = struct.unpack_from('<Q', b, h[1]+8*(-x-1))[0] if x < 0 and -x-1 < n else 0; j = (v >> 32) & 0x3fffffff; r.append(I.get(im[8*j:8*j+8]) if v >> 62 == 2 else None)
    return r
def numbers(b, l):
    """material slot of every piece of a detail level"""
    return [s['material'] for s in l['sections']]
def picture(m):
    """colour picture of a material file"""
    return next((q for q in look.imports(m) if re.search(r'_(C|BC|D)$', look.name(q))), None) if m else None
def skin_pieces(girl, l, labels, mats):
    """numbers of the pieces that are her skin: their texture layout puts them where the same spot of her body is. Works for any name the game uses"""
    if girl not in shape.girls(): return [i for i, n in enumerate(labels) if re.search('(?i)skin|sikn|_body$|ba[sc]e_?body', n)]
    import wear
    c = wear.skins()[girl][1]; n = numbers(None, l); out = [i for i in range(len(n)) if n[i] < len(mats) and mats[n[i]] and picture(mats[n[i]]) == c]
    if out: return out   # shows her skin picture
    P, U, _, _ = shape.body(girl); rng = np.random.default_rng(1)
    for i, s in enumerate(l['sections']):
        t = np.unique(l['idx'][s['base']:s['base']+s['tris']*3])
        if len(t) < 30: continue
        v = t if len(t) <= 160 else rng.choice(t, 160, False); u = l['uv'][v, 0]; p = l['pos'][v]; ok = np.zeros(len(v), bool)
        for j in range(0, len(v), 60): d = np.abs(u[j:j+60, None]-U[None]).max(2); near = d < .012; q = np.linalg.norm(p[j:j+60, None]-P[None], axis=2); ok[j:j+60] = (near & (q < 3)).any(1)
        if ok.mean() > .5: out.append(i)
    return out
# ---- a new material slot
def new_import(b, im, path):
    """model that also uses material file `path` -> bytes, its imported packages, number for the material table (negative)"""
    b = bytearray(b); h = zen.head(bytes(b)); o = h['off']; g = impbuild.game(path); n = (o[2]-o[1])//8; k = (o[1]-o[0])//8; graph = struct.pack('<IIBI', 1, n, 0, 0)   # loaded before the model, like its other materials
    if impbuild.q8(g) in [im[i:i+8] for i in range(0, len(im), 8)]: raise outfit.Problem('This model uses that material already.')
    b[h['hs']:h['hs']] = graph; b[o[2]:o[2]] = struct.pack('<Q', 2 << 62 | (len(im)//8) << 32 | k); b[o[1]:o[1]] = impbuild.q8(impbuild.last(g)); struct.pack_into('<5i', b, 24, o[0], o[1]+8, o[2]+16, o[3]+16, o[4]+16); struct.pack_into('<I', b, 4, h['hs']+16+len(graph)); return bytes(b), im+impbuild.q8(g), -(n+1)
def add(a, b, im, path, name='Studio_Skin'):
    """model b of outfit a with one more, still empty piece that shows material `path` -> bytes, imported packages, number of the piece. Every detail level gets one unused point for it"""
    b, im, ref = new_import(b, im, path); b, ix = swing.addnames(b, [name]); q, k = slots(b); e = bytearray(b[q+4:q+44]); struct.pack_into('<iII', e, 0, ref, ix[name], 0); b = swing.splice(b, a, q, q+4+40*k, struct.pack('<i', k+1)+b[q+4:q+4+40*k]+bytes(e)); D = rebuild.take_all(b)
    for d in D:
        v, i, old = len(d['pos']), len(d['idx']), d['secs']; src = next((s for s in old if s['cloth'][:4] == b'\0\0\0\0'), old[0]); w = np.zeros((1, 8), 'u1'); w[0, 4] = 255
        d.update(pos=np.concatenate([d['pos'], d['pos'][-1:]]), tan=np.concatenate([d['tan'], d['tan'][-1:]]), uv=np.concatenate([d['uv'], d['uv'][-1:]]), w8=np.concatenate([d['w8'], w]), col=np.concatenate([d['col'], np.full((1, 4), 255, 'u1')]), idx=np.concatenate([d['idx'], np.full(3, v, np.uint32)]))
        d['secs'] = old+[dict(src, head=src['head'][:2]+struct.pack('<h', k), base=i, tris=1, basevert=v, cloth=struct.pack('<i', 0), bonemap=np.array([src['bonemap'][0]], '<u2'), verts=1, tail=next((s['tail'] for s in old if s['tail'][:2] == b'\xff\xff'), b'\xff\xff'+bytes(20)), dup=struct.pack('<iIi', 1, 0, 1)+bytes(8))]
        if len(d['rest']) > 12:   # table with one line per piece for simulated cloth
            r = d['rest']; o = len(r)-12-12*len(old); assert struct.unpack_from('<i', r, o-4)[0] == len(old), 'cloth table'; d['rest'] = r[:o-4]+struct.pack('<i', len(old)+1)+r[o:-12]+bytes(12)+r[-12:]
    b = rebuild.put_all(b, D, a); return b, im, len(D[0]['secs'])-1
