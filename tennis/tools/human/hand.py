import pickle,numpy as np,look,cloth as C,post,sys,json,base64
from scipy.optimize import least_squares
from mathutils import Vector
SP=post.SP
d,_=pickle.load(open(SP+'male.pkl','rb'));v=d['src'][:13380];j=d['j'];w=d['w']
o=j['hand_l.head'];Y=j['middle_01_l.head']-o;Y/=np.linalg.norm(Y);X=j['index_01_l.head']-j['pinky_01_l.head'];X-=Y*(X@Y);X/=np.linalg.norm(X);Z=np.cross(X,Y)
R=np.stack([X,Y,Z]);L=lambda p:(p-o)@R.T
P=L(v);J={k:L(b) for k,b in j.items() if k.split('.')[0].endswith('_l') and k.split('_')[0] in('thumb','index','middle','ring','pinky','hand')}
F=['thumb','index','middle','ring','pinky'];wt={k:w[k][:13380] for k in w if k.endswith('_l')}
hw=sum(wt[k] for k in wt if k.split('_')[0] in F+['hand'])
bf=[q for q,g in zip(d['f'],d['g']) if g=='body']
keep=[q for q in bf if P[list(q)][:,1].mean()>-.022 and (hw[list(q)]+wt['lowerarm_l'][list(q)]).mean()>.6 and abs(P[list(q)]).max()<.3]
def rod(a,t):
    a=a/np.linalg.norm(a);K=np.array([[0,-a[2],a[1]],[a[2],0,-a[0]],[-a[1],a[0],0]]);return np.eye(3)+np.sin(t)*K+(1-np.cos(t))*K@K
print({k:J[k].round(3).tolist() for k in J if 'head' in k and('01' in k or 'hand' in k)},J['middle_03_l.tail'].round(3))
def chain(f,ang):
    """flex angles (and for the thumb an opposition angle) -> 3 matrices and joint path"""
    p=[J[f'{f}_0{i}_l.head'] for i in(1,2,3)]+[J[f'{f}_03_l.tail']]
    M=[];Rn=np.eye(3);pos=p[0].copy();path=[pos]
    for i in range(3):
        u=p[i+1]-p[i];u/=np.linalg.norm(u)
        if f=='thumb':
            if i==0:
                r=np.array(ang[2:5],float);t=np.linalg.norm(r);Rn=rod(r,t) if t>1e-6 else Rn
            else:
                n=np.cross(u,np.array([-.6,.25,-.75]));Rn=Rn@rod(n,ang[i-1])
        else:
            n=np.array([1.,0,0]);n-=u*(n@u)
            if i==0:Rn=Rn@rod(np.array([0,0,1.]),ang[3])
            Rn=Rn@rod(-n,ang[i])
        M.append((Rn,p[i],pos.copy()));pos=pos+Rn@(p[i+1]-p[i]);path.append(pos)
    return M,np.array(path)
H=np.array([0,.098,-.031]);RC=.0165
def fitgrip(f,x0,lo,hi,rad):
    def err(a):
        _,p=chain(f,a);e=[]
        q=[p[1],p[2],p[3],(p[0]+p[1])/2,(p[1]+p[2])/2,(p[2]+p[3])/2]
        for k,r in enumerate(q):
            dist=np.hypot(r[1]-H[1],r[2]-H[2]);t=RC+rad
            e.append((dist-t)*(3 if dist<t else 1)*(.4 if k==3 else 1))
        return np.array(e+list(.003*(np.array(a)-x0)))
    return least_squares(err,x0,bounds=(lo,hi)).x
def pose(ang):
    out=np.zeros_like(P);tot=np.zeros(len(P))
    for f in F:
        M,_=chain(f,ang[f])
        for i,(Rm,a,b) in enumerate(M):
            ww=wt[f'{f}_0{i+1}_l'];out+=ww[:,None]*(b+(P-a)@Rm.T);tot+=ww
    r=np.clip(1-tot,0,1);return out+r[:,None]*P
grip={}
for f,rad in zip(F[1:],(.0085,.0085,.008,.0072)):
    grip[f]=fitgrip(f,[1.0,1.3,.75,0],[.55,1.05,.5,-.05],[1.35,1.7,1.05,.05],rad)
grip['pinky']=np.array([.80,1.30,.85,0.]);grip['ring']=np.array([.70,1.10,.62,0.])
T3=np.array([[.030,.068,-.040],[.008,.094,-.057],[-.018,.108,-.055]])
grip['thumb']=least_squares(lambda a:np.concatenate([(chain('thumb',a)[1][1:]-T3).ravel(),.004*np.array(a)]),[.3,.4,.3,.3,.3],bounds=([-.1,0,-2,-2,-2],[.9,1.1,2,2,2])).x
print(chain('thumb',grip['thumb'])[1].round(3).tolist())
print({k:np.round(a,2).tolist() for k,a in grip.items()})
relax={'index':[.22,.38,.22,0],'middle':[.32,.46,.26,0],'ring':[.38,.52,.28,0],'pinky':[.40,.5,.28,0],'thumb':[.2,.2,.1,.25,.1]}
opened={'index':[-.05,.04,.03,.06],'middle':[-.04,.05,.03,0],'ring':[0,.07,.04,-.05],'pinky':[.0,.09,.05,-.12],'thumb':[.0,.02,0,-.1,0]}
def tilt(p,t):
    # raise the knuckles into the slightly extended wrist of a grip
    s=np.clip((p[:,1]+.012)/.045,0,1);a=t*s*s*(3-2*s);q=p.copy()
    q[:,1]=p[:,1]*np.cos(a)-p[:,2]*np.sin(a);q[:,2]=p[:,1]*np.sin(a)+p[:,2]*np.cos(a);return q
T=.16
poses=[tilt(pose(grip),T),tilt(pose(relax),.14),pose(opened)]
hc=tilt(H[None],T)[0];print('handle at',hc.round(4))
off=np.array([0,.092,-.016])-hc
sh=np.clip((P[:,1]-.0)/.05,0,1)[:,None]
poses[0]=poses[0]+off*sh
vs=[];
for p in poses:
    q,f=C.back(C.mesh('t',p,[])),None
    vs.append(p)
g,f=post.compact(vs[0],keep);g1,_=post.compact(vs[1],keep);g2,_=post.compact(vs[2],keep)
print(len(g),len(post.tri(f)))
N=[post.normals(a,f) for a in(g,g1,g2)]
part=dict(name='Skin',v=g1,f=f,n=N[1]);post.ao([part],rays=40,dist=.06)
A,_=C.adj(len(g),f);cu=((A@g1-g1)*N[1]).sum(1)
shade=np.clip((.55+.45*part['ao'])*np.clip(1-cu*160,.72,1.1),0,1.2)
pickle.dump((g,g1,g2,f,shade),open(SP+'hand.pkl','wb'))
lo=np.array([-.12,-.06,-.12]);sz=.36
qz=lambda a:np.round((a-lo)/sz*65535).clip(0,65535).astype('<u2').T.tobytes()
blob=b''.join(qz(a) for a in(g,g1,g2))+b''.join(np.round(n*127).astype('i1').T.tobytes() for n in N)+np.round(shade/1.2*255).astype('u1').tobytes()
if len(blob)%2:blob+=b'\0'
ix=post.tri(f).astype('<u2');blob+=ix.tobytes()
json.dump(dict(count=len(g),tris=len(ix),lo=lo.tolist(),size=sz,data=base64.b64encode(blob).decode()),open(SP+'hand.json','w'),separators=(',',':'))
if len(sys.argv)>1:
    from PIL import Image
    ims=[]
    for k,a in enumerate((g,g1,g2)):
        look.scene();look.add('h',a*6,f,col=(.75,.5,.38))
        if k==0:
            t=[(np.array([x,.092,-.016])*6,np.array([0,1.,0]),np.array([0,0,1.]),.0155*6,.0155*6,1.) for x in(-.09,.12)];look.add('g',*C.tube(t,24),col=(.1,.1,.12))
        for az,el in((0,-10),(150,10),(0,70)):
            look.shot(SP+'h.png',az,el,(0,-0.0,.4),2.2,(420,420),36,12);ims.append(Image.open(SP+'h.png').copy())
    o=Image.new('RGB',(1260,1260));[o.paste(m,(i%3*420,i//3*420)) for i,m in enumerate(ims)];o.save(SP+'hand.png')
