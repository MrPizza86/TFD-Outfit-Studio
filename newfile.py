"""New packages for a mod: ids (CityHash64) and renaming a cooked package to a path that does not exist in the game."""
import struct, re, zen, skel
M=(1<<64)-1; k0,k1,k2=0xc3a5c85c97cb3127,0xb492b66fbe98f273,0x9ae16a3b2f90404f
f64=lambda b,i: struct.unpack_from('<Q',b,i)[0]
f32=lambda b,i: struct.unpack_from('<I',b,i)[0]
rot=lambda v,s: ((v>>s)|(v<<(64-s)))&M if s else v
shm=lambda v: v^(v>>47)
bsw=lambda v: int.from_bytes(v.to_bytes(8,'little'),'big')
def h16(u,v,mul=0x9ddfea08eb382d69):
    a=((u^v)*mul)&M; a^=a>>47; b=((v^a)*mul)&M; b^=b>>47; return (b*mul)&M
def city(s):
    n=len(s)
    if n<=16:
        if n>=8: m=(k2+n*2)&M; a=(f64(s,0)+k2)&M; b=f64(s,n-8); c=(rot(b,37)*m+a)&M; d=((rot(a,25)+b)*m)&M; return h16(c,d,m)
        if n>=4: m=(k2+n*2)&M; return h16((n+(f32(s,0)<<3))&M,f32(s,n-4),m)
        if n>0: y=(s[0]+(s[n>>1]<<8))&0xffffffff; z=(n+(s[n-1]<<2))&0xffffffff; return (shm((y*k2^z*k0)&M)*k2)&M
        return k2
    if n<=32:
        m=(k2+n*2)&M; a=(f64(s,0)*k1)&M; b=f64(s,8); c=(f64(s,n-8)*m)&M; d=(f64(s,n-16)*k2)&M; return h16((rot((a+b)&M,43)+rot(c,30)+d)&M,(a+rot((b+k2)&M,18)+c)&M,m)
    if n<=64:
        m=(k2+n*2)&M; a=(f64(s,0)*k2)&M; b=f64(s,8); c=f64(s,n-24); d=f64(s,n-32); e=(f64(s,16)*k2)&M; f=(f64(s,24)*9)&M; g=f64(s,n-8); h=(f64(s,n-16)*m)&M
        u=(rot((a+g)&M,43)+(rot(b,30)+c)*9)&M; v=(((a+g)&M)^d)+f+1&M; w=(bsw(((u+v)*m)&M)+h)&M; x=(rot((e+f)&M,42)+c)&M; y=((bsw(((v+w)*m)&M)+g)*m)&M; z=(e+f+c)&M; a=(bsw(((x+z)*m+y)&M)+b)&M; b=(shm(((z+a)*m+d+h)&M)*m)&M; return (b+x)&M
    def weak(i,a,b):
        w,x,y,z=[f64(s,i+8*j) for j in range(4)]; a=(a+w)&M; b=rot((b+a+z)&M,21); c=a; a=(a+x+y)&M; b=(b+rot(a,44))&M; return (a+z)&M,(b+c)&M
    x=f64(s,n-40); y=(f64(s,n-16)+f64(s,n-56))&M; z=h16((f64(s,n-48)+n)&M,f64(s,n-24)); v=weak(n-64,n,z); w=weak(n-32,(y+k1)&M,x); x=(x*k1+f64(s,0))&M; p=0; L=(n-1)&~63
    while L:
        x=(rot((x+y+v[0]+f64(s,p+8))&M,37)*k1)&M; y=(rot((y+v[1]+f64(s,p+48))&M,42)*k1)&M; x^=w[1]; y=(y+v[0]+f64(s,p+40))&M; z=(rot((z+w[0])&M,33)*k1)&M; v=weak(p,(v[1]*k1)&M,(x+w[0])&M); w=weak(p+32,(z+w[1])&M,(y+f64(s,p+16))&M); z,x=x,z; p+=64; L-=64
    return h16((h16(v[0],w[0])+shm(y)*k1+z)&M,(h16(v[1],w[1])+x)&M)
pid=lambda pkg: city(pkg.lower().encode('utf-16le'))      # package id, also the hash of an exported object's name
nameh=lambda s: struct.pack('<Q',city(s.lower().encode()))
def rename(src,new):
    """src's content as the new package `new` ('/Game/...'); its main object gets the last part of the path"""
    h=zen.head(src); A,end=zen.names_raw(src); ps=A[h['name'][0]][0]; a,n=ps.rsplit('/',1)[1],new.rsplit('/',1)[1]; sub={ps:new,a:n}; L=[(sub[x],nameh(sub[x])) if x in sub else (x,y) for x,y in A]; assert sum(x in sub for x,_ in A)==2
    enc=[x.encode() for x,_ in L]; o=zen.namepos(src); blk=struct.pack('<IIQ',len(L),sum(map(len,enc)),0xC1640000)+b''.join(y for _,y in L)+b''.join(struct.pack('>H',len(e)) for e in enc)+b''.join(enc); d=o+len(blk)-end; b=bytearray(src[:o]+blk+src[end:]); struct.pack_into('<I',b,4,h['hs']+d); struct.pack_into('<5i',b,24,*[x+d for x in h['off']])
    for e in zen.exports(bytes(b)):
        if e['hash']: assert e['name']==n,e; struct.pack_into('<Q',b,e['o']+56,pid(n))
    return bytes(b)
