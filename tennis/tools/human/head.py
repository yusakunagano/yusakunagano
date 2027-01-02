# 選手の頭（models/face.js）。MakeHuman（CC0）の頭を切り出し、選手ごとの形、表情の変形、かげりを書き出す。
# 座標は試合の頭と同じ：原点は両目の高さの頭の中心、+x=選手の右、−z=前、単位はm。
import human as h,numpy as np,json,base64,sys
from scipy.spatial import cKDTree
T='expression/units/caucasian/'
SEX={'f':'female','m':'male'}
# id:(性別, 顔立ちの混ぜ方[欧,亜,阿], 形の調整)。実在の人物に似せず、骨格の幅と長さだけを少しずつ変える。
LOOK={
 'mederer':('m',(.9,.05,.05),[('head/head-oval',.35),('head/head-age-incr',.28),('chin/chin-width-incr',.15)]),
 'cinnamon':('m',(1,0,0),[('head/head-rectangular',.30),('head/head-fat-decr',.25),('head/head-age-decr',.15)]),
 'nadare':('m',(.75,.05,.2),[('head/head-square',.25),('cheek/l-cheek-bones-incr',.3),('cheek/r-cheek-bones-incr',.3),('head/head-age-incr',.12)]),
 'alcaros':('m',(.8,.05,.15),[('head/head-oval',.25),('nose/nose-width2-incr',.25),('chin/chin-prominent-incr',.15)]),
 'shakovic':('m',(1,0,0),[('head/head-triangular',.20),('head/head-fat-decr',.40),('head/head-age-incr',.15)]),
 'nishikigoi':('m',(.1,.9,0),[('head/head-oval',.30),('head/head-fat-decr',.10)]),
 'naoko':('f',(0,.35,.65),[('head/head-oval',.30),('cheek/l-cheek-bones-incr',.2),('cheek/r-cheek-bones-incr',.2)]),
 'kimiko':('f',(.1,.9,0),[('head/head-round',.25),('chin/chin-width-decr',.15)]),
 'univ':('m',(.1,.9,0),[('head/head-square',.18),('head/head-age-decr',.2)]),
 'hs':('f',(.1,.9,0),[('head/head-oval',.35),('head/head-age-decr',.15)]),
 'kids':('m',(.25,.75,0),[('head/head-round',.25)],.8),
}
MORPHS={
 'blink':[('eye-left-closure',1),('eye-right-closure',1)],
 'open':[('mouth-open',.85),('mouth-part-later',.25)],
 'strain':[('eyebrows-left-down',.9),('eyebrows-right-down',.9),('eye-left-slit',.45),('eye-right-slit',.45),('nose-compression',.5),('mouth-retraction',.55),('mouth-upward-retraction',.4)],
 'smile':[('mouth-corner-puller',.8)],
}
def person(sex,mix,extra,child=0):
    v,f,g=h.base();s=SEX[sex]
    for age,a in (('young',1-child),('child',child)):
        for e,k in zip(('caucasian','asian','african'),mix):h.target(v,f'macrodetails/{e}-{s}-{age}',k*a)
    if child:h.target(v,f'macrodetails/universal-{s}-child-averagemuscle-averageweight',child)
    if child>.5:
        for p,k in extra:h.target(v,p,k)
        return v,f,g
    h.target(v,f'macrodetails/universal-{s}-young-{"maxmuscle" if sex=="m" else "averagemuscle"}-averageweight',.6 if sex=='m' else 1)
    if sex=='m':h.target(v,f'macrodetails/universal-{s}-young-averagemuscle-averageweight',.4)
    for p,k in extra:h.target(v,p,k)
    return v,f,g
v0,f,g=person('m',(1/3,1/3,1/3),[])
ids=lambda *names:sorted({i for q,a in zip(f,g) if a in names for i in q})
W=h.weights();w=np.zeros(len(v0));neck=np.zeros(len(v0))
for i,x in W['head']:w[i]=x
for i,x in W['neck_01']:neck[i]=x
LE,RE=ids('helper-l-eye'),ids('helper-r-eye')
body=[q for q,a in zip(f,g) if a=='body' and all(w[i]>.30 and v0[i,1]>6.62 for i in q)]
teeth=[q for q,a in zip(f,g) if a in('helper-upper-teeth','helper-lower-teeth')]
tongue=[q for q,a in zip(f,g) if a=='helper-tongue']
# 口の奥と鼻の奥の見えない面は残す（口を開けた時に中が暗く見える）。
used=sorted({i for q in body+teeth+tongue for i in q});ix={i:k for k,i in enumerate(used)};used=np.array(used)
tri=np.array([t for q in body+teeth+tongue for t in ([q[0],q[1],q[2]],[q[0],q[2],q[3]]) if len(set(t))==3])
tri=np.vectorize(ix.get)(tri);N=len(used)
part=np.zeros(N,np.uint8)
for q in teeth:
    for i in q:part[ix[i]]=1
for q in tongue:
    for i in q:part[ix[i]]=2
def frame(v):
    eye=(v[LE].mean(0)+v[RE].mean(0))/2;b=v[used][part==0]
    s=b[(b[:,1]>eye[1]-1.05)]
    chin=b[(abs(b[:,0])<.12)&(b[:,2]>eye[2]-.45)&(b[:,1]<eye[1]-.7)];cy=chin[chin[:,2]>chin[:,2].max()-.25][:,1].min()
    k=.229/(s[:,1].max()-cy);mid=(s[:,2].max()+s[:,2].min())/2
    o=np.array([0,eye[1],mid]);return k,o
def place(v,k,o):return (v-o)*k*np.array([-1,1,-1])+np.array([0,.003,.004])
delta=lambda items,base:(lambda d:d)(sum_targets(items))
def sum_targets(items):
    d=np.zeros_like(v0)
    for p,k in items:h.target(d,T+p,k)
    return d
def enc(a):return base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
k0,o0=frame(v0);P0=place(v0,k0,o0)[used]
# 唇とまつ毛の生え際
mag=lambda p:(lambda d:np.linalg.norm(d,axis=1)[used])((lambda d:(h.target(d,p,1),d)[1])(np.zeros_like(v0)))
lip=mag('mouth/mouth-upperlip-volume-incr')+mag('mouth/mouth-lowerlip-volume-incr');lip=np.clip(lip/np.percentile(lip[lip>1e-5],75),0,1)*(part==0)
lash=ids('helper-l-eyelashes-1','helper-l-eyelashes-2','helper-r-eyelashes-1','helper-r-eyelashes-2')
d,_=cKDTree(v0[lash]).query(v0[used]);rim=np.clip(1-(d-.012)/.022,0,1)*(part==0)
# 環境光のかげり：各点から半球へ光線を飛ばし、自分の頭でふさがる割合を測る。
V=P0;n=np.zeros_like(V);a,b,c=(V[tri[:,i]] for i in range(3));fn=np.cross(b-a,c-a)
for i in range(3):np.add.at(n,tri[:,i],fn)
n/=np.linalg.norm(n,axis=1)[:,None]+1e-12
rng=np.random.default_rng(3);R=rng.normal(size=(56,3));R/=np.linalg.norm(R,axis=1)[:,None]
e1,e2=b-a,c-a;hit=np.zeros((N,len(R)),bool);mid=(a+b+c)/3
reach=np.sqrt(max(((x-mid)**2).sum(1).max() for x in (a,b,c)))
for r,D in enumerate(R):
    # 光線に垂直な面へ投影し、近くにある三角形だけを調べる。
    X=np.cross(D,[0,1,0] if abs(D[1])<.9 else [1,0,0]);X/=np.linalg.norm(X);Y=np.cross(D,X);B=np.stack([X,Y],1)
    O=V+n*.0009;near=cKDTree(mid@B).query_ball_point(O@B,reach)
    pi=np.repeat(np.arange(N),[len(x) for x in near]);ti=np.concatenate([np.array(x,int) for x in near])
    fr=((mid[ti]-O[pi])@D>-reach);pi,ti=pi[fr],ti[fr]
    p=np.cross(D,e2[ti]);det=(e1[ti]*p).sum(1);ok=abs(det)>1e-14;inv=np.where(ok,1/np.where(ok,det,1),0)
    tv=O[pi]-a[ti];u=(tv*p).sum(1)*inv;q=np.cross(tv,e1[ti]);vv=(q@D)*inv;t=(q*e2[ti]).sum(1)*inv
    h_=(u>=0)&(vv>=0)&(u+vv<=1)&(t>1e-5)&(t<.09)&ok;hit[pi[h_],r]=True
cosw=np.clip(n@R.T,0,None);ao=(cosw*~hit).sum(1)/cosw.sum(1)
out=dict(n=N,tri=len(tri),index=enc(tri.astype(np.uint16)),part=enc(part),ao=enc((ao*255).astype(np.uint8)),lip=enc((lip*255).astype(np.uint8)),rim=enc((rim*255).astype(np.uint8)),unit=.25/32767,morph={},heads={})
for name,items in MORPHS.items():
    m=sum_targets(items)[used]*k0*np.array([-1,1,-1]);print(name,abs(m).max())
    out['morph'][name]=[float(abs(m).max()),enc((m/abs(m).max()*127).round().astype(np.int8))]
for pid,look in LOOK.items():
    v,_,_=person(*look);k,o=frame(v);p=place(v,k,o);q=p[used]
    eye=p[RE].mean(0);r=(p[RE].max(0)-p[RE].min(0)).max()/2
    L=q[(lip>.5)&(abs(q[:,0])<.006)];up=L[L[:,2]<L[:,2].min()+.02]
    # 口の合わせ目：正面から見て唇の前後が入れかわる高さ
    mid=(up[:,1].max()+up[:,1].min())/2
    out['heads'][pid]=dict(p=enc((q/.25*32767).round().astype(np.int16)),eye=[round(float(x),5) for x in (*eye,r)],lip=round(float(mid),5))
    print(pid,q.min(0).round(3),q.max(0).round(3),out['heads'][pid]['eye'],mid.round(4))
open(sys.argv[1] if len(sys.argv)>1 else '../../models/face.js','w').write('window.FACES='+json.dumps(out,separators=(',',':'))+';\n')
print(N,len(tri))
