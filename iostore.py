"""Read-only reader for the game's IoStore container (.utoc/.ucas) and its directory index."""
import struct, json, pathlib, mmap, zlib
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
HERE = pathlib.Path(__file__).resolve().parent
def aes(key, data): return Cipher(algorithms.AES(key), modes.ECB()).decryptor().update(data)
EXTRA = {}   # files laid over the game's (mine.py): {number: (chunk id, read())}
class Toc:
    def __init__(self, base, key=None):
        self.base = pathlib.Path(base); self.key = key; d = self.d = self.base.with_suffix('.utoc').read_bytes()
        assert d[:16] == b'-==--==--==--==-'
        (self.ver, _, _, self.hsize, self.n, self.nblk, self.blksz, nmeth, methlen, self.cbs, dirsz, self.parts, self.cid) = struct.unpack_from('<BBHIIIIIIIIIQ', d, 16)
        self.guid = d[64+0:64+0+16]; self.flags = d[80]; nph, = struct.unpack_from('<I', d, 84); self.psize, noph = struct.unpack_from('<QI', d, 88)
        p = self.hsize; self.o_ids = p; p += 12*self.n; self.o_ol = p; p += 10*self.n
        self.o_ph = p; p += 4*nph; p += 4*noph; self.o_blk = p; p += 12*self.nblk
        self.methods = ['None']+[d[p+i*methlen:p+(i+1)*methlen].split(b'\0')[0].decode() for i in range(nmeth)]; p += nmeth*methlen
        self.o_sig = None
        if self.flags & 4:
            hs, = struct.unpack_from('<I', d, p); self.o_sig = p; p += 4+2*hs+20*self.nblk
        self.o_dir, self.dirsz = p, dirsz; self.o_meta = p+dirsz
        self._f = None
    def info(self): return {k: getattr(self, k) for k in ('ver','hsize','n','nblk','cbs','flags','methods','parts','psize','dirsz','cid')}
    def files(self):
        raw = self.d[self.o_dir:self.o_dir+self.dirsz]
        if self.flags & 2: raw = aes(self.key, raw[:len(raw)//16*16])
        p = 0
        def fstr():
            nonlocal p
            n, = struct.unpack_from('<i', raw, p); p += 4
            if n < 0: s = raw[p:p-2*n].decode('utf-16le'); p -= 2*n
            else: s = raw[p:p+n].decode('utf8'); p += n
            return s.rstrip('\0')
        self.mount = fstr(); n, = struct.unpack_from('<I', raw, p); p += 4; D = list(struct.iter_unpack('<IIII', raw[p:p+16*n])); p += 16*n
        n, = struct.unpack_from('<I', raw, p); p += 4; F = list(struct.iter_unpack('<III', raw[p:p+12*n])); p += 12*n
        n, = struct.unpack_from('<I', raw, p); p += 4; S = [fstr() for _ in range(n)]
        out = {}; N = 0xffffffff; st = [(0, '')]
        while st:
            i, path = st.pop(); name, child, sib, ff = D[i]
            full = path+(S[name]+'/' if name != N else '')
            if sib != N: st.append((sib, path))
            if child != N: st.append((child, full))
            while ff != N: fn, nx, ud = F[ff]; out[full+S[fn]] = ud; ff = nx
        return out
    def chunk_id(self, i):
        if i in EXTRA: return EXTRA[i][0]
        return self.d[self.o_ids+12*i:self.o_ids+12*i+12]
    def raw_blocks(self, i):
        ol = self.d[self.o_ol+10*i:self.o_ol+10*i+10]; off = int.from_bytes(ol[:5], 'big'); ln = int.from_bytes(ol[5:], 'big')
        a, b = off//self.cbs, (off+ln-1)//self.cbs if ln else off//self.cbs-1; r = []
        for k in range(a, b+1):
            e = self.d[self.o_blk+12*k:self.o_blk+12*k+12]
            r.append((int.from_bytes(e[:5], 'little'), int.from_bytes(e[5:8], 'little'), int.from_bytes(e[8:11], 'little'), e[11]))
        return off, ln, r
    def read(self, i, decompress):
        if i in EXTRA: return EXTRA[i][1]()
        if self._f is None: self._f = open(self.base.with_suffix('.ucas'), 'rb')
        off, ln, bl = self.raw_blocks(i); out = b''
        for o, c, u, m in bl:
            self._f.seek(o); al = (c+15)&~15; x = self._f.read(al)
            if self.flags & 2: x = aes(self.key, x)
            out += x[:u] if m == 0 else decompress(self.methods[m], x[:c], u)
        return out[off % self.cbs:off % self.cbs+ln]
GAME = {}
def game():
    """the game's container; read again only when the game changed"""
    import home
    k = home.stamp()
    if k not in GAME: GAME.clear(); GAME[k] = Toc(home.game(), home.key())
    return GAME[k]
