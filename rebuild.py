"""Writes the detail levels of a cooked skeletal mesh at any size (UE 5.2 layout, see mesh.py for the reader)."""
import struct, re
import numpy as np
import mesh, zen
arr = lambda a, t: struct.pack('<i', len(a))+np.asarray(a, t).tobytes()
def parts(b, s):
    """a section cut into its fields"""
    r = mesh.R(b, s['o']-2); q = dict(head=b[r.p:r.p+4]); r.p += 4; q['base'], q['tris'] = r.u('II'); q['mid'] = b[r.p:r.p+13]; r.p += 13; q['basevert'] = r.u('I'); o = r.p
    for _ in range(r.u('i')): r.arr(64)
    q['cloth'] = b[o:r.p]; n, o = r.arr(2); q['bonemap'] = np.frombuffer(b, '<u2', n, o); q['verts'], q['maxinf'] = r.u('iI'); q['tail'] = b[r.p:r.p+22]; r.p += 22; q['dup'] = b[r.p:s['o_disabled']]; q['end'] = b[s['o_disabled']:s['o_disabled']+4]; return q
def section(q):
    return q['head']+struct.pack('<II', q['base'], q['tris'])+q['mid']+struct.pack('<I', q['basevert'])+q['cloth']+arr(q['bonemap'], '<u2')+struct.pack('<iI', q['verts'], q['maxinf'])+q['tail']+q['dup']+q['end']
def take(b, L, nxt):
    """detail level -> editable dict; nxt = where the next one starts (None: use the stored size)"""
    r = mesh.R(b, L['o_lod']+10); n, o = r.arr(2); d = dict(head=b[L['o_lod']:L['o_lod']+10], req=np.frombuffer(b, '<u2', n, o)); ns = r.u('i'); [mesh.section(r) for _ in range(ns)]; n, o = r.arr(2); d['act'] = np.frombuffer(b, '<u2', n, o); size = r.u('I'); d['strip'] = b[r.p:r.p+2]; end = r.p+size; assert nxt is None or nxt == end
    d['secs'] = [parts(b, s) for s in L['sections']]; nv = L['nverts']; d['idx'] = L['idx']; d['pos'] = L['pos']; d['smhead'] = b[L['o_pos']+12*nv:L['o_pos']+12*nv+2]; d['uvs'], d['fulluv'], d['hptan'] = L['uvs'], L['fulluv'], L['hptan']
    d['tan'] = np.frombuffer(b, 'u1', nv*8, L['o_tan']).reshape(nv, 8); d['uvsize'] = L['uv_size']; d['uv'] = np.frombuffer(b, 'u1', nv*L['uvs']*L['uv_size'], L['o_uv']).reshape(nv, -1)
    assert L['tan_size'] == 8 and not L['var'] and not L['b16'] and not L['w16'] and L['maxinf'] == 4; o = L['o_uv']+d['uv'].size; d['skin'] = b[o:L['o_w']]; assert struct.unpack_from('<I', d['skin'], len(d['skin'])-4)[0] == nv*8
    d['w8'] = np.frombuffer(b, 'u1', nv*8, L['o_w']).reshape(nv, 8); p = L['o_end']; d['look'] = b[p:p+16]; assert d['look'] == bytes.fromhex('01000000000004000000000000000100'), d['look'].hex()
    st, n1, es, n2 = struct.unpack_from('<4I', b, p+16); assert st == es == 4 and n1 == n2 == nv, 'colours'; p += 32; d['col'] = np.frombuffer(b, 'u1', nv*4, p).reshape(nv, 4); d['rest'] = b[p+4*nv:end]; d['span'] = (L['o_lod'], end); return d
def give(d):
    nv = len(d['pos']); wide = nv > 65535; w = 4 if wide else 2; skin = bytearray(d['skin']); v, k, _, _ = struct.unpack_from('<IIII', skin, 2); struct.pack_into('<IIII', skin, 2, v, k, nv*4, nv); struct.pack_into('<I', skin, len(skin)-4, nv*8)
    buf = d['strip']+bytes([w])+struct.pack('<II', w, len(d['idx']))+np.asarray(d['idx']).astype('<u%d' % w).tobytes()+b''[:0]
    buf = buf+struct.pack('<IIII', 12, nv, 12, nv)+np.asarray(d['pos'], '<f4').tobytes()+d['smhead']+struct.pack('<iiII', d['uvs'], nv, d['fulluv'], d['hptan'])+struct.pack('<II', 8, nv)+np.ascontiguousarray(d['tan']).tobytes()+struct.pack('<II', d['uvsize'], nv*d['uvs'])+np.ascontiguousarray(d['uv']).tobytes()+bytes(skin)+np.ascontiguousarray(d['w8']).tobytes()+d['look']+struct.pack('<4I', 4, nv, 4, nv)+np.ascontiguousarray(d['col']).tobytes()+d['rest']
    return d['head']+arr(d['req'], '<u2')+struct.pack('<i', len(d['secs']))+b''.join(section(q) for q in d['secs'])+arr(d['act'], '<u2')+struct.pack('<I', len(buf)-0)+buf
def take_all(b):
    L = mesh.lods(b); return [take(b, l, L[k+1]['o_lod'] if k+1 < len(L) else None) for k, l in enumerate(L)]
def put_all(b, D, asset):
    """package with its detail levels replaced"""
    new = b''.join(give(d) for d in D); a, e = D[0]['span'][0], D[-1]['span'][1]; o = bytearray(b[:a]+new+b[e:]); d = len(new)-(e-a); X = zen.exports(b); m = next(x for x in X if x['name'] == asset); struct.pack_into('<Q', o, m['o']+8, m['size']+d)
    for x in X:
        if x['off'] > m['off']: struct.pack_into('<Q', o, x['o'], x['off']+d)
    return bytes(o)
