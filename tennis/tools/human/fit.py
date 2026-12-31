# Fit a CC0 MakeHuman figure to the game's joints. Output: metres, y up, -z forward, +x = player's right.
import human as h,numpy as np,json
from joints import joints
from scipy.interpolate import PchipInterpolator
REST=dict(pelvis=[0,.915,0],belly=[0,1.035,0],chest=[0,1.225,0],neck0=[0,1.385,0],neck1=[0,1.549,-.019],clav=[0,1.345,0])
L1,L2,TH,SH=.345,.30,.42,.402
def rest():
    J={k:np.array(v,float) for k,v in REST.items()}
    for s,n in ((1,'R'),(-1,'L')):
        J['sho'+n]=np.array([.206*s,1.335,0])
        d=np.array([.70*s,-.714,0.]);d/=np.linalg.norm(d)
        J['elb'+n]=J['sho'+n]+L1*d
        e=np.array([.62*s,-.76,-.20]);e/=np.linalg.norm(e)
        J['wri'+n]=J['elb'+n]+L2*e
        J['hip'+n]=np.array([.1*s,.915,0])
        t=np.array([.035*s,-1,-.0]);t/=np.linalg.norm(t)
        J['kne'+n]=J['hip'+n]+TH*t
        t=np.array([.02*s,-1,.03]);t/=np.linalg.norm(t)
        J['ank'+n]=J['kne'+n]+SH*t
    return J
def rot(a,b):
    a=a/np.linalg.norm(a);b=b/np.linalg.norm(b);v=np.cross(a,b);c=a@b
    K=np.array([[0,-v[2],v[1]],[v[2],0,-v[0]],[-v[1],v[0],0]]);return np.eye(3)+K+K@K/(1+c)
def fit(sex,muscle,weight,extra=(),stature=1.72,thick=1.):
    v,f,g=h.person(sex,muscle,weight,extra)
    j=joints(v);lo=v[:13380,1].min();k=stature/(v[:13380,1].max()-lo)
    A=lambda p:(p-np.array([0,lo,0]))*k*np.array([-1,1,-1])
    v=A(v);j={a:A(b) for a,b in j.items()}
    W=h.weights();n=len(v);J=rest()
    w={}
    for b,l in W.items():
        a=np.zeros(n);
        for i,x in l:a[i]=x
        w[b]=a
    tot=sum(w.values());tot[tot==0]=1
    for b in w:w[b]/=tot
    # Torso height map keeps hip, shoulder and jaw levels on the game's joints.
    ys=[0,j['thigh_r.head'][1],j['spine_02.head'][1],j['upperarm_r.head'][1],j['neck_01.head'][1],j['head.head'][1],1.8]
    yt=[0,.915,1.06,1.335,1.424,1.52,1.75]
    ymap=PchipInterpolator(ys,yt)
    zc=j['upperarm_r.head'][2]
    def torso(p):
        q=p.copy();q[:,1]=ymap(p[:,1]);q[:,2]=p[:,2]-zc*.7;return q
    def clav(p,s):
        q=torso(p);x0=abs(j['upperarm_r.head'][0]);t=np.clip(s*p[:,0]/x0,0,1);q[:,0]+=s*(.206-x0)*t;return q
    def seg(p,a,b,A_,B_):
        # rotate and stretch along the bone only
        d=b-a;l=np.linalg.norm(d);u=d/l;D=B_-A_;M=np.linalg.norm(D)/l;R=rot(d,D)
        r=p-a;al=r@u;q=r+np.outer(al*(M-1),u);return A_+q@R.T
    out=np.zeros_like(v)
    for b in ('Root','pelvis','spine_01','spine_02','spine_03','neck_01','head'):out+=w[b][:,None]*torso(v)
    rad={}
    for s,m,G in ((1,'r','R'),(-1,'l','L')):
        out+=w['clavicle_'+m][:,None]*clav(v,s)
        sh,el,wr=(j[x+'_'+m+'.head'] for x in ('upperarm','lowerarm','hand'))
        hi,kn,an=(j[x+'_'+m+'.head'] for x in ('thigh','calf','foot'))
        out+=w['upperarm_'+m][:,None]*seg(v,sh,el,J['sho'+G],J['elb'+G])
        out+=w['lowerarm_'+m][:,None]*seg(v,el,wr,J['elb'+G],J['wri'+G])
        hand=[b for b in w if b.endswith('_'+m) and b.split('_')[0] in('hand','thumb','index','middle','ring','pinky')]
        D=J['wri'+G]-J['elb'+G];Rh=rot(wr-el,D)
        r_=Rh@(j['index_01_'+m+'.head']-j['pinky_01_'+m+'.head']);rad[G]=(r_/np.linalg.norm(r_)).round(4).tolist()
        out+=sum(w[b] for b in hand)[:,None]*(J['wri'+G]+(v-wr)@Rh.T)
        out+=w['thigh_'+m][:,None]*seg(v,hi,kn,J['hip'+G],J['kne'+G])
        out+=w['calf_'+m][:,None]*seg(v,kn,an,J['kne'+G],J['ank'+G])
        Rf=rot(an-kn,J['ank'+G]-J['kne'+G])
        out+=(w['foot_'+m]+w['ball_'+m])[:,None]*(J['ank'+G]+(v-an)@Rf.T)
    # Game bones, with a separate roll for the shoulder and wrist ends.
    B={'hips':w['pelvis']+w['Root'],'spine':w['spine_01']+w['spine_02'],'chest':w['spine_03'],'neck':w['neck_01']+w['head']}
    for m,G in (('r','R'),('l','L')):
        B['clav'+G]=w['clavicle_'+m]
        sh,el,wr=J['sho'+G],J['elb'+G],J['wri'+G]
        t=np.clip((out-sh)@(el-sh)/L1**2,0,1);t=np.clip((t-.12)/.76,0,1)
        B['delt'+G]=w['upperarm_'+m]*(1-t);B['uarm'+G]=w['upperarm_'+m]*t
        t=np.clip((out-el)@(wr-el)/L2**2,0,1);t=np.clip((t-.08)/.86,0,1)
        hand=sum(w[b] for b in w if b.endswith('_'+m) and b.split('_')[0] in('hand','thumb','index','middle','ring','pinky'))
        B['farm'+G]=w['lowerarm_'+m]*(1-t);B['wris'+G]=w['lowerarm_'+m]*t+hand
        B['thigh'+G]=w['thigh_'+m];B['shin'+G]=w['calf_'+m]+w['foot_'+m]+w['ball_'+m]
    names=list(B);WM=np.stack([B[b] for b in names],1)
    return dict(v=out,f=f,g=g,J=J,names=names,W=WM,w=w,src=v,j=j,radial=rad)
