"""Skeletal mesh reader for the game's cooked models (UE 5.2, The First Descendant). Offsets are kept so edits can be written in place."""
import struct, re
import numpy as np
class R:
    def __init__(s, b, p=0): s.b, s.p = b, p
    def u(s, f):
        v = struct.unpack_from('<'+f, s.b, s.p); s.p += struct.calcsize('<'+f); return v if len(v) > 1 else v[0]
    def arr(s, size):
        n = s.u('i')
        if not 0 <= n < 5_000_000 or s.p+n*size > len(s.b): raise ValueError('array')
        o = s.p; s.p += n*size; return n, o
    def boolean(s):
        v = s.u('I')
        if v > 1: raise ValueError('bool')
        return v
def section(r):
    strip = r.u('BB'); q = dict(o=r.p); q['material'] = r.u('h'); q['o_base'] = r.p; q['base'], q['tris'] = r.u('II')
    q['recompute'] = r.boolean(); q['mask'] = r.u('B'); q['shadow'] = r.boolean(); q['rt'] = r.boolean(); q['basevert'] = r.u('I')
    lods = r.u('i')
    if not 0 <= lods < 16: raise ValueError('cloth')
    q['cloth'] = [r.arr(64) for _ in range(lods)]
    n, o = r.arr(2); q['bonemap'] = np.frombuffer(r.b, '<u2', n, o); q['verts'] = r.u('i'); q['maxinf'] = r.u('I') & 0x7fffffff
    q['clothasset'] = r.u('h'); r.p += 20
    if not strip[1] & 1:
        for z in (4, 8):
            n = r.u('i'); o = r.p
            if not 0 <= n < 5_000_000: raise ValueError('dup')
            r.p = o+n*z
    q['o_disabled'] = r.p; q['disabled'] = r.boolean(); return q
LAST = {}
def lods(b):
    """every detail level. Taking a model apart can take 12 s, so the last few are remembered; callers get their own copy"""
    import copy, hashlib
    k = hashlib.sha1(b).digest()
    if k not in LAST:
        r = parse(b)
        while len(LAST) > 3: LAST.pop(next(iter(LAST)))
        LAST[k] = r
    return copy.deepcopy(LAST[k])
def containers(b, w):
    """every place where [w][u32 w][u32 count] starts, and where count numbers of w bytes behind it end"""
    pat = re.escape(bytes([w])+struct.pack('<I', w)); q = np.array([m.start() for m in re.finditer(b'(?='+pat+b')', b)], np.int64); q = q[q+9 <= len(b)]; A = np.frombuffer(b, 'u1'); c = sum(A[q+5+k].astype(np.int64) << 8*k for k in range(4)); return q, q+9+w*c
def parse(b):
    out = []; C = {w: containers(b, w) for w in (2, 4)}
    for m in re.finditer(rb'\x0c\x00\x00\x00(....)\x0c\x00\x00\x00\1', b, re.S):
        P = m.start(); n, = struct.unpack('<I', m.group(1))
        if not 3 <= n < 3_000_000 or m.end()+12*n > len(b): continue
        L = dict(nverts=n, o_pos=m.end()); L['pos'] = np.frombuffer(b, '<f4', n*3, m.end()).reshape(-1, 3)
        # index container directly in front: [u8 width][u32 width][u32 count][data]
        for w in (2, 4):
            q, e = C[w]; q = q[(e == P) & (q >= P-9-w*9_000_000)]
            if len(q): q = int(q[-1]); L.update(w=w, nidx=(P-9-q)//w, o_idx=q+9, o_cont=q); break
        if 'w' not in L: continue
        L['idx'] = np.frombuffer(b, '<u2' if L['w'] == 2 else '<u4', L['nidx'], L['o_idx']).astype(np.uint32)
        r = R(b, m.end()+12*n); L['strip_sm'] = r.u('BB'); L['uvs'], nv, L['fulluv'], L['hptan'] = r.u('iiII')
        assert nv == n, 'static vb'
        es, c = r.u('II'); L['o_tan'], L['tan_size'] = r.p, es; assert c == n; r.p += es*c
        es, c = r.u('II'); L['o_uv'], L['uv_size'] = r.p, es; assert c == n*L['uvs']; 
        L['uv'] = np.frombuffer(b, '<f4' if es == 8 else '<f2', c*2, r.p).reshape(n, L['uvs'], 2).astype(np.float32); r.p += es*c
        L['sw_strip'] = r.u('BB'); L['var'], L['maxinf'], L['nbones'], nv = r.u('IIII'); assert nv == n, 'skin'
        L['b16'] = r.boolean(); save = r.p; L['w16'] = r.boolean() if struct.unpack_from('<I', b, r.p)[0] <= 1 and struct.unpack_from('<I', b, r.p+4)[0] == 1 else 0
        es, c = r.u('II'); assert es == 1, 'weights'; L['o_w'] = r.p; k = L['maxinf']; raw = np.frombuffer(b, np.uint8, c, r.p); r.p += c
        if not L['var']:
            st = k*(2 if L['b16'] else 1)+k*(2 if L['w16'] else 1); assert st*n == c, (st, n, c); a = raw.reshape(n, st)
            nb = k*(2 if L['b16'] else 1); L['bi'] = a[:, :nb].copy().view('<u2').reshape(n, k) if L['b16'] else a[:, :nb]
            L['bw'] = (a[:, nb:].copy().view('<u2').reshape(n, k) if L['w16'] else a[:, nb:]).astype(np.float32); L['bw'] /= np.maximum(L['bw'].sum(1, keepdims=True), 1)
        L['o_end'] = r.p; out.append(L)
    # sections: parse forward from each plausible LOD header until one ends exactly at its index buffer
    for L in out:
        lo = max(0, L['o_cont']-3_000_000)
        for m in re.finditer(rb'(?=([\x00-\x03][\x00-\x03]\x00\x00\x00\x00[\x00\x01]\x00\x00\x00))', b[lo:L['o_cont']]):
            r = R(b, lo+m.start()+10)
            try:
                nreq, oreq = r.arr(2)
                if not 1 <= nreq < 2000: continue
                ns = r.u('i')
                if not 1 <= ns < 64: continue
                S = [section(r) for _ in range(ns)]; na, _ = r.arr(2); r.p += 4; 
            except (ValueError, struct.error): continue
            if r.p+2 == L['o_cont'] and sum(s['tris'] for s in S)*3 == L['nidx']: L['sections'] = S; L['o_lod'] = lo+m.start(); break
    return out
