import os,sys,numpy as np
from PIL import Image
R=os.environ.get('ES_STUDY_ROOT','.')
SRC=os.environ.get('ES_DUMP',f'{R}/dump'); REF=os.environ.get('ES_REF',f'{R}/ref_pack')
cls={}
for l in open(os.environ.get('ES_CLASSES','texpack/tex_classes.txt')):
    if l[0]!='#': k,c=l.split(); cls[k]=c
def load(p): return np.asarray(Image.open(p).convert('RGBA'),dtype=np.float32)
def prem(a): return np.concatenate([a[...,:3]*a[...,3:]/255,a[...,3:]],-1)
def luma(a): return (0.299*a[...,0]+0.587*a[...,1]+0.114*a[...,2])*a[...,3]/255   # premult luma
def grad(l):
    gy,gx=np.gradient(l); return np.hypot(gx,gy)
def box_down(a,f):
    h,w=a.shape[:2]; return a.reshape(h//f,f,w//f,f,-1).mean((1,3))
def local_range(l,f):
    # min/max of 3x3 source neighbourhood luma, expanded to f x
    h,w=l.shape; p=np.pad(l,1,mode='edge'); st=np.stack([p[i:i+h,j:j+w] for i in range(3) for j in range(3)])
    return np.kron(st.min(0),np.ones((f,f))),np.kron(st.max(0),np.ones((f,f)))
def metrics(name,up,src,ref):
    f=up.shape[0]//src.shape[0]
    lu=luma(up); lo,hi=local_range(luma(src),f)
    over=np.maximum(lu-hi,lo-lu); over=np.maximum(over,0)
    m={}
    m['grad']=grad(lu).mean()
    # sharp edge energy: 95th pct gradient
    m['g95']=np.percentile(grad(lu),95)
    m['over%']=100*(over>8).mean()
    m['overmax']=over.max()
    # dark fringe: partial alpha pixels whose straight colour luma is far below the darkest opaque source colour
    a=up[...,3]; part=(a>10)&(a<245)
    sl=src[...,0]*.299+src[...,1]*.587+src[...,2]*.114; sop=src[...,3]>200
    if part.any() and sop.any():
        ul=up[...,0]*.299+up[...,1]*.587+up[...,2]*.114
        m['fringe%']=100*((ul[part]<sl[sop].min()-20).mean())
    else: m['fringe%']=0
    m['chg%']=100*(np.abs(up-np.kron(src,np.ones((f,f,1),dtype=np.float32))).max(-1)>2).mean()
    P=prem(up); 
    d=((P-prem(ref))**2).mean(); m['psnr_ref']=10*np.log10(255**2/max(d,1e-9))
    d=((box_down(P,f)-prem(src))**2).mean(); m['psnr_back']=10*np.log10(255**2/max(d,1e-9))
    return m
algos=sys.argv[1:]
res={a:{} for a in algos}
files=[f for f in sorted(os.listdir(SRC)) if f.endswith('.png')]
for f in files:
    s=load(f'{SRC}/{f}'); r=load(f'{REF}/{f}')
    if s.shape[0]<8 or s.shape[1]<8: continue
    for a in algos:
        if a=='nearest': u=np.kron(s,np.ones((4,4,1),dtype=np.float32))
        elif a=='ref': u=r
        elif a=='bilinear':
            p=prem(s); ch=[np.asarray(Image.fromarray(p[...,i],mode='F').resize((s.shape[1]*4,s.shape[0]*4),Image.BILINEAR)) for i in range(4)]
            P=np.stack(ch,-1); al=np.maximum(P[...,3:],1e-3); u=np.concatenate([np.where(P[...,3:]>0.5,P[...,:3]*255/al,0),P[...,3:]],-1)
        else: u=load(f'up_{a}/{f}')
        res[a][f]=metrics(a,u,s,r)
import json
json.dump(res,open("metrics.json","w"),default=float)
def agg(group):
    print(f"\n== {group} ==")
    print("%-9s %7s %7s %7s %8s %8s %9s %9s %6s"%("algo","grad","g95","over%","overmax","fringe%","psnr_ref","psnr_back","chg%"))
    for a in algos:
        ks=[k for k in res[a] if group=='all' or cls.get(k[:16])==group]
        if not ks: continue
        g=lambda key: np.mean([res[a][k][key] for k in ks])
        print("%-9s %7.3f %7.2f %7.2f %8.1f %8.2f %9.2f %9.2f %6.2f n=%d"%(a,g('grad'),g('g95'),g('over%'),max(res[a][k]['overmax'] for k in ks),g('fringe%'),g('psnr_ref'),g('psnr_back'),g('chg%'),len(ks)))
for g in ['all','track','interface','illustration']: agg(g)
