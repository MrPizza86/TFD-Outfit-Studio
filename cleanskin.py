"""Ines's skin bump map without strap marks: 049's map outside the torso, 067's torso (049 has marks at the sides of the waist). Whole 4x4 blocks are copied, nothing is recompressed."""
import home,vt,hashlib,pathlib,pack,iostore,struct,numpy as np
B='M1/Content/Characters/PC/MESH/018/A/Skel/SKIN/F/Material/%s/Texture/PC_018_A_F_%sA_Body_N.uasset'; S=136*136; BOX=(.3555,.6452,.135,.70)
def levels():
    o,side,left=0,16,0
    # chunk 0: mip 0; chunk 1: mip 1; chunk 2: mips 2, 3, 4... (16+4+1+... tiles)
    yield 4,16,256; o=4+256*S; yield o+4,8,64; o+=4+64*S+4
    for side,n in((4,16),(2,4),(1,1),(1,1),(1,1),(1,1),(1,1),(1,1),(1,1),(1,1)): yield o,side,n; o+=n*S
def make():
    (_,a),(u,b)=[vt.raw(B%(n,n)) for n in('049','067')]; A,Z=np.frombuffer(a,'u1').copy(),np.frombuffer(b,'u1'); g=np.arange(34)*4-2
    lv=list(levels()); assert lv[-1][0]+S==len(a),(lv[-1][0]+S,len(a))
    for lvl,(o,side,n) in enumerate(lv):
        size=2048>>lvl
        for i in range(n):
            x,y=vt.unmorton(i); U=((x*128+g)%max(size,128))/max(size,1) if size>=128 else (g%size)/size; V=((y*128+g)%max(size,128))/max(size,1) if size>=128 else (g%size)/size
            m=((V>=BOX[2])&(V<=BOX[3]))[:,None]&((U>=BOX[0])&(U<=BOX[1]))[None]; r=slice(o+i*S,o+(i+1)*S); t=A[r].reshape(34,34,16); t[m]=Z[r].reshape(34,34,16)[m]; A[r]=t.reshape(-1)
    k=A.tobytes(); u=bytearray(u); p=0
    for s in(4734980,1183748,517892):
        h=u.find(hashlib.sha1(b[p:p+s]).digest()); assert h>0; u[h:h+20]=hashlib.sha1(k[p:p+s]).digest(); p+=s
    return bytes(u),k
def files():
    """what a mod needs to carry it: (packages, bulk)"""
    t=iostore.game(); p=B%('067','067'); q=p[:-7]+'.ubulk'; u,k=make(); c=t.chunk_id(vt.F[p]); e=pack.header_entries(home.header())(struct.unpack_from('<Q',c)[0]); return [(p,c,u,e)],[(q,t.chunk_id(vt.F[q]),k)]
if __name__=='__main__':
    import holes,tex
    u,k=make(); a,b=[vt.raw(B%(n,n))[1] for n in('049','067')]; T=lambda k,o,n,s: vt.put(vt.tiles(k,o,n),s)/127.5-1
    from concurrent.futures import ThreadPoolExecutor
    o1=4+256*S+4; print('edges fit, big level %.2f, mip1 %.2f, mip2 %.2f'%(vt.seam(vt.tiles(k,4,64),8),vt.seam(vt.tiles(k,o1,64),8),vt.seam(vt.tiles(k,o1+64*S+4,16),4)))
    M={n:T(x,o1,64,8) for n,x in(('049',a),('067',b),('clean',k))}; l,kk,tr,sl,_=holes.body('PC_018_A_F_BODY_049'); P,U=l['pos'],l['uv'][:,0]; on=np.isin(np.arange(len(P)),np.unique(tr))
    for nme,q in(('thighs',on&(P[:,2]>66)&(P[:,2]<98)&(abs(P[:,0])<19)),('waist sides',on&(P[:,2]>98)&(P[:,2]<118)&(abs(P[:,0])>8)&(abs(P[:,0])<20)),('chest/back',on&(P[:,2]>120)&(P[:,2]<143)&(abs(P[:,0])<17)),('shoulders',on&(P[:,2]>138)&(abs(P[:,0])<20))): x=np.clip((U[q]*1024).astype(int),0,1023); print(nme,{n:'mean %.3f max %.2f'%((lambda v:(v.mean(),v.max()))(np.linalg.norm(m[x[:,1],x[:,0]],axis=1))) for n,m in M.items()})
    pic=[np.clip(128+(m[::2,::2,0]-m[::2,::2,1])*170,0,255).astype('u1') for m in M.values()]; tex.png('tmp/hp/clean.png',np.repeat(np.concatenate(pic,1)[...,None],3,2))
