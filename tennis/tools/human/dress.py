import sys,fit,look,cloth as C,bpy,numpy as np,math,time,pickle
from human import SP
def section(v,y,h=.012,xmax=.3):
    s=v[(abs(v[:,1]-y)<h)&(abs(v[:,0])<xmax)];return s[:,0].max(),s[:,2].min(),s[:,2].max()
def dress(d,o):
    v=d['v'];J=d['J'];body=[q for q,g in zip(d['f'],d['g']) if g=='body'];N=np.arange(len(v))<13380
    W=d['W'];nm=d['names']
    armw=sum(W[:,nm.index(b+s)] for b in('delt','uarm','farm','wris') for s in'RL')
    tor=v[(armw<.35)&N]
    look.scene()
    SB=(v[:13380],body);bo=C.mesh('body',*SB);C.collide(bo)
    ux,uz=np.array([1.,0,0]),np.array([0,0,1.])
    def sec(y,h=.012):
        s=tor[abs(tor[:,1]-y)<h];return s[:,0].max(),s[:,2].min(),s[:,2].max()
    out={}
    if o['skirt']:
        n=168;rows=20;y0,y1=1.02,.655;vv=[];ff=[];x0,a0,b0=sec(y0);zc=(a0+b0)/2
        for j in range(rows):
            t=j/(rows-1);y=y0+(y1-y0)*t;x,a,b=sec(max(y,.90));k=t**.95
            for i in range(n):
                u=2*math.pi*i/n;pl=.0085*math.sin(u*28)*min(1,t*2.2)
                rx=max(x,x0)+.009+.066*k+pl;rz=(b-a)/2+.010+.076*k+pl
                vv.append((rx*math.sin(u),y,zc*(1-t)+(a+b)/2*t+rz*math.cos(u)))
                if j:ff.append((j*n-n+i,j*n-n+(i+1)%n,j*n+(i+1)%n,j*n+i))
        sh=C.mesh('skirt',np.array(vv),ff);C.pushed(sh,[SB],.006);pin=np.clip((np.array(vv)[:,1]-.985)/.02,0,1)
        C.drape(sh,30,pin,mass=.16,tension=14,bend=.3,selfc=False)
    else:
        parts=[];rows=[]
        for y,e in((1.03,.004),(1.0,.006),(.97,.012),(.93,.017),(.89,.020),(.86,.022)):
            x,a,b=sec(y);rows.append(((0,y,(a+b)/2),ux,uz,x+e,(b-a)/2+e,.86))
        parts.append(C.tube(rows))
        hem=o['short_hem']
        for s,G in((1,'R'),(-1,'L')):
            h,k=J['hip'+G],J['kne'+G];rows=[]
            for y,r in((.93,.09),(.88,.102),(.83,.108),(.78,.108),(.72,.107),(.66,.107),(.60,.108),(.55,.109)):
                t=(h[1]-y)/(h[1]-k[1]);c=h+(k-h)*t
                m=v[(abs(v[:,1]-y)<.012)&(s*v[:,0]>.012)&(armw<.3)&N]
                zc=(m[:,2].min()+m[:,2].max())/2;xc=(m[:,0].min()+m[:,0].max())/2 if y<.8 else c[0]
                rows.append(((max(.094,abs(xc)+.004)*s,y,zc+.002),ux,uz,min(r,.098 if y>.7 else .103),r+.008,.95))
            parts.append(C.tube(rows))
        sh=C.union(parts,.0105,0);C.setv(sh,C.taubin(C.back(sh),C.faces(sh),40))
        C.clip(sh,lambda p:p[:,1]-1.015);C.clip(sh,lambda p:hem-p[:,1])
        C.pushed(sh,[SB],.005)
        q=C.back(sh);pin=np.clip((q[:,1]-.985)/.015,0,1)
        C.drape(sh,36,pin,mass=.2,tension=14,bend=.14,selfc=False)
    out['shorts']=(C.back(sh),C.faces(sh));o['skirt'] or C.collide(sh,.003)
    parts=[];rows=[];cx,ca,cb=sec(1.21)
    for y in(.78,.86,.94,1.02,1.10,1.16,1.21,1.26,1.30,1.335,1.36,1.385,1.40):
        x,a,b=sec(y,.014);e=0
        if y<1.21:
            t=(1.21-y)/.43;f=o['fit']
            X=max(x+.013,cx+.010-.012*t);A=min(a-.012,ca-.010+.022*t);Bb=max(b+.012,cb+.016-.020*t)
            x=X*(1-f)+(x+.017)*f;a=A*(1-f)+(a-.014)*f;b=Bb*(1-f)+(b+.014)*f
        else:e=o['ease']-.008*np.clip((y-1.26)/.12,0,1)
        rows.append(((0,y,(a+b)/2),ux,uz,x+e,(b-a)/2+e,.82 if y<1.3 else .95))
    parts.append(C.tube(rows))
    for s,G in((1,'R'),(-1,'L')):
        a,b=J['sho'+G],J['elb'+G];u=(b-a)/np.linalg.norm(b-a);n=np.cross(u,uz);n/=np.linalg.norm(n);n*=np.sign(n[1])
        rows=[];g=o['sleeve_r']
        for t,rn,rz,lift in((-.36,.052,.075,-.026),(-.2,.068,.084,-.020),(-.05,.077,.087,-.018),(.08,.079,.085,-.017),(.2,.080,.081,-.012),(.35,.074,.075,-.010),(.5,.071,.071,-.008),(.75,.069,.069,-.007)):
            c=a+(b-a)*t+n*lift
            m=v[(armw>.5)&(s*v[:,0]>0)];tt=((m-a)@u)/np.linalg.norm(b-a);m=m[abs(tt-t)<.05]
            if len(m)>5 and t>.05:c=c+uz*((m@uz).min()+(m@uz).max())*.5
            rows.append((c,n,uz,rn*g,rz*g,1.))
        parts.append(C.tube(rows))
    st=C.union(parts,.0105,0);C.setv(st,C.taubin(C.back(st),C.faces(st),30))
    hem=o['hem'];C.clip(st,lambda p:hem-p[:,1])
    for s,G in((1,'R'),(-1,'L')):
        a,b=J['sho'+G],J['elb'+G];u=(b-a)/np.linalg.norm(b-a);c=a+(b-a)*o['sleeve']
        C.clip(st,lambda p:np.where(s*p[:,0]>.235,(p-c)@u,-1.))
    neck=v[(abs(v[:,1]-1.425)<.01)&(abs(v[:,0])<.1)&N];nz=(neck[:,2].min()+neck[:,2].max())/2
    nx,nd=o['neck']
    C.clip(st,lambda p:np.where(p[:,1]>1.27,nx*(1-np.sqrt((p[:,0]/nx)**2+((p[:,2]-nz+.010)/nd)**2)),-1.))
    C.pushed(st,[SB]+([] if o['skirt'] else [out['shorts']]),.0065)
    C.drape(st,44,None,mass=.15,tension=10,bend=.06,selfc=False)
    if o['skirt']: # tuck the top into the waistband
        q=C.back(st);t=C.BVHTree.FromPolygons([C.Vector(p) for p in SB[0]],SB[1])
        for i,p in enumerate(q):
            w=np.clip((1.075-p[1])/.045,0,1);w=w*w*(3-2*w)
            if w>0:
                a,n,_,l=t.find_nearest(C.Vector(p));q[i]=p*(1-w)+np.array(a+n*.004)*w
        C.setv(st,q)
    out['shirt']=(C.back(st),C.faces(st));print({k:len(x[0]) for k,x in out.items()})
    return out
X=[('torso/torso-vshape-incr',.35),('torso/torso-muscle-pectoral-incr',.25),('torso/torso-muscle-dorsi-incr',.4)]
X+=[(f'arms/{s}-upperarm-muscle-incr',.35) for s in'lr']+[(f'arms/{s}-lowerarm-muscle-incr',.5) for s in'lr']+[(f'arms/{s}-upperarm-shoulder-muscle-incr',.3) for s in'lr']
X+=[(f'legs/{s}-lowerleg-muscle-incr',.6) for s in'lr']+[(f'legs/{s}-upperleg-muscle-incr',.45) for s in'lr']
Y=[(f'legs/{s}-lowerleg-muscle-incr',.4) for s in'lr']+[(f'legs/{s}-upperleg-muscle-incr',.3) for s in'lr']+[(f'arms/{s}-upperarm-muscle-incr',.25) for s in'lr']
KIND=dict(
 male=dict(body=('male',1.0,-.15,X),skirt=False,short_hem=.585,fit=0,ease=.016,sleeve_r=1.,sleeve=.60,hem=.835,neck=(.0725,.0745)),
 female=dict(body=('female',.75,-.3,Y),skirt=True,fit=.3,ease=.012,sleeve_r=.86,sleeve=.36,hem=.985,neck=(.0735,.077)))
if __name__=='__main__':
    for sex in sys.argv[1:]:
        o=KIND[sex];d=fit.fit(*o['body']);out=dress(d,o)
        pickle.dump((d,out),open(SP+sex+'.pkl','wb'))
        look.scene()
        look.add('b',d['v'],[q for q,g in zip(d['f'],d['g']) if g=='body'])
        look.add('shirt',*out['shirt'],col=(.75,.8,.86));look.add('shorts',*out['shorts'],col=(.08,.12,.3))
        for az in(15,100,195):look.shot(SP+f'{sex}{az}.png',az,3)
        from PIL import Image
        im=Image.new('RGB',(1500,800));[im.paste(Image.open(SP+f'{sex}{a}.png'),(500*i,0)) for i,a in enumerate((15,100,195))];im.save(SP+f'd_{sex}.png')
