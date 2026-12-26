"""Fills a cooked virtual texture (template) with a new picture of the same size. Encoders: DXT1, DXT5, BC5 (numpy)."""
import numpy as np, struct, hashlib, vt
T=136
def blocks(a): h,w,c=a.shape; return a.reshape(h//4,4,w//4,4,c).transpose(0,2,1,3,4).reshape(-1,16,c).astype(np.float32)
def color(b):   # (n,16,3) -> 8 bytes, 4-colour mode
    m=b.mean(1,keepdims=True); d=b-m; C=np.einsum('nki,nkj->nij',d,d); v=np.ones((len(b),3),np.float32)*[.3,.6,.1]; v=C@v[:,:,None]
    for _ in range(4): v=v/(np.linalg.norm(v,axis=1,keepdims=True)+1e-6); v=C@v
    v=v/(np.linalg.norm(v,axis=1,keepdims=True)+1e-6); t=(d@v)[:,:,0]; lo,hi=t.min(1)[:,None],t.max(1)[:,None]; ins=(hi-lo)/32; e0,e1=(m[:,0]+v[:,:,0]*(hi-ins)).clip(0,255),(m[:,0]+v[:,:,0]*(lo+ins)).clip(0,255)
    q=lambda e: np.rint(e*[31/255,63/255,31/255]).astype(np.int64)
    def pack5(q): return q[:,0]<<11|q[:,1]<<5|q[:,2]
    def idx(p0,p1):
        P,Q=vt.c565(p0),vt.c565(p1); pal=np.stack([P,Q,(2*P+Q)/3,(P+2*Q)/3],1).astype(np.float32); return ((b[:,:,None]-pal[:,None])**2).sum(3).argmin(2)
    p0,p1=pack5(q(e0)),pack5(q(e1)); i=idx(p0,p1); w=np.array([1,0,2/3,1/3],np.float32)[i]; aa=(w*w).sum(1); bb=((1-w)**2).sum(1); ab=(w*(1-w)).sum(1); det=aa*bb-ab*ab; ax=(w[:,:,None]*b).sum(1); bx=((1-w)[:,:,None]*b).sum(1); g=det>1e-3; dd=np.where(g,det,1)[:,None]; r0=np.where(g[:,None],(ax*bb[:,None]-bx*ab[:,None])/dd,e0).clip(0,255); r1=np.where(g[:,None],(bx*aa[:,None]-ax*ab[:,None])/dd,e1).clip(0,255); p0,p1=pack5(q(r0)),pack5(q(r1)); s=p0<p1; p0,p1=np.where(s,p1,p0),np.where(s,p0,p1); i=idx(p0,p1); i[p0==p1]=0
    o=np.zeros((len(b),8),'u1'); o[:,0]=p0&255; o[:,1]=p0>>8; o[:,2]=p1&255; o[:,3]=p1>>8
    for r in range(4): o[:,4+r]=(i[:,4*r:4*r+4]<<np.array([0,2,4,6])).sum(1)
    return o
def single(b):  # (n,16) -> 8 bytes, 8-value mode
    hi=np.rint(b.max(1)).astype(np.int64); lo=np.rint(b.min(1)).astype(np.int64); r=np.maximum(hi-lo,1)[:,None]; k=np.rint((hi[:,None]-b)/r*7).astype(np.int64).clip(0,7); c=np.where(k==0,0,np.where(k==7,1,k+1)); c[hi==lo]=0; bits=(c.astype(np.uint64)<<(3*np.arange(16,dtype=np.uint64))).sum(1,dtype=np.uint64); o=np.zeros((len(b),8),'u1'); o[:,0]=hi; o[:,1]=lo; o[:,2:]=bits.astype('<u8').view('u1').reshape(-1,8)[:,:6]; return o
def encode(a,kind):
    b=blocks(a)
    if kind=='DXT1': return color(b[:,:,:3]).tobytes()
    if kind=='DXT5': return np.concatenate([single(b[:,:,3]),color(b[:,:,:3])],1).tobytes()
    return np.concatenate([single(b[:,:,0]),single(b[:,:,1])],1).tobytes()
def smaller(a,kind):
    a=a.astype(np.float32); h=(a[::2,::2]+a[1::2,::2]+a[::2,1::2]+a[1::2,1::2])/4
    if kind=='BC5': v=h[...,:2]/127.5-1; z=np.sqrt(np.maximum(1-(a[...,:2]/127.5-1)**2@np.ones(2,np.float32),0)); z=(z[::2,::2]+z[1::2,::2]+z[::2,1::2]+z[1::2,1::2])/4; l=np.sqrt((v**2).sum(-1)+z*z)+1e-6; h=(v/l[...,None]+1)*127.5
    return h
def fill(u,k,a,kind,cut=None):
    """u, k: template .uasset/.ubulk; a: picture (n,n,c) -> new pair"""
    size=len(a); tb=T*T//(2 if kind=='DXT1' else 1); L=[]; m=a.astype(np.float32); lv=0; s=size
    while 1:
        n=max(s//128,1); 
        for i in range(n*n if n>1 else 1):
            x,y=vt.unmorton(i); r=(np.arange(-4,132)+y*128)%s; c=(np.arange(-4,132)+x*128)%s; L.append(encode(m[r][:,c],kind))
        if s==1: break
        m=smaller(m,kind); s//=2
    z=b''.join(L); assert all(len(x)==tb for x in L); n0=(size//128)**2; cut=cut or ([n0,n0//4,len(L)-n0-n0//4] if n0==256 else [n0,len(L)-n0]); out=[]; o=0
    for c in cut: out.append(b'\0\0\0\0'+z[o:o+c*tb]); o+=c*tb
    new=b''.join(out); assert len(new)==len(k),(len(new),len(k)); u=bytearray(u); p=0; first=None
    for c in out:
        h=u.find(hashlib.sha1(k[p:p+len(c)]).digest()); assert h>0; first=first or h; u[h:h+20]=hashlib.sha1(c).digest(); p+=len(c)
    f=first-4-16; assert struct.unpack_from('<i',u,first-4)[0]==len(cut); old=struct.unpack_from('<4f',u,f); assert all(-.01<=v<=1.01 for v in old),old
    v=[1.]*4; mean=m.reshape(-1)[:m.shape[-1]]/255; v[:len(mean)]=mean
    if kind!='BC5': struct.pack_into('<4f',u,f,*map(float,v))
    return bytes(u),new
