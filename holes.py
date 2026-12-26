import outfit,mesh,skel,sys,re,numpy as np
from concurrent.futures import ProcessPoolExecutor
def body(a):
    _,_,_,b=outfit.read(a); l=mesh.lods(b)[0]; n,par,Q,T,S,o=skel.skeleton(b); sl=outfit.slots(b,skel.namemap(b),o); k=[i for i,s in enumerate(l['sections']) if re.search('(?i)skin|body_0*0*_?body|_body$',sl[s['material']])]
    return l,k,np.concatenate([l['idx'][l['sections'][i]['base']:l['sections'][i]['base']+l['sections'][i]['tris']*3].reshape(-1,3) for i in k]).astype(np.int64),sl,n
def loops(P,t):
    _,w=np.unique(np.round(P,3),axis=0,return_inverse=True); w=w.ravel(); f=w[t]; f=f[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])&(f[:,0]!=f[:,2])]; c=np.zeros((w.max()+1,3)); c[w]=P
    e=np.concatenate([f[:,[0,1]],f[:,[1,2]],f[:,[2,0]]]); s=np.sort(e,1); u,inv,ct=np.unique(s,axis=0,return_inverse=True,return_counts=True); B=e[ct[inv.ravel()]==1]; adj={}
    for x,y in B.tolist(): adj.setdefault(x,[]).append(y); adj.setdefault(y,[]).append(x)
    seen=set(); R=[]
    for q in adj:
        if q in seen: continue
        st=[q]; g=[]; seen.add(q)
        while st:
            x=st.pop(); g.append(x)
            for y in adj[x]:
                if y not in seen: seen.add(y); st.append(y)
        p=c[g]; R.append((len(g),p.mean(0).round(1).tolist(),np.ptp(p,0).round(1).tolist()))
    return sorted(R,reverse=True),c,f
def one(a):
    l,k,t,sl,n=body(a); R,c,f=loops(l['pos'],t); pts=np.round(l['pos'][np.unique(t)],2); return a,k,sl,len(t),len(R),R[:9],set(map(tuple,pts.tolist()))
if __name__=='__main__':
    A=['PC_018_A_F_BODY_049','PC_018_A_F_BODY_067','PC_018_A_AGT_BODY_001','PC_018_A_AGT_BODY_005']
    with ProcessPoolExecutor(4) as ex: X=list(ex.map(one,A))
    for a,k,sl,nt,nr,R,s in X: print(a,k,sl,'tris',nt,'open edges loops',nr,'same points as 049: %.1f%%'%(100*len(s&X[0][6])/len(s))); [print('    edge pts %d center %s size %s'%r) for r in R]
