import sys,pickle,numpy as np,bpy,math,json,base64,cloth as C,look
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from scipy.spatial import cKDTree
from human import SP
ss=lambda x,a,b:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def compact(v,f,*extra):
    used=np.unique(np.concatenate([np.array(q) for q in f]));mp=-np.ones(len(v),int);mp[used]=range(len(used))
    return (v[used],[tuple(int(i) for i in mp[list(q)]) for q in f],*[e[used] for e in extra])
def normals(v,f):
    n=np.zeros_like(v)
    for q in f:
        a=np.cross(v[q[1]]-v[q[0]],v[q[-1]]-v[q[0]])
        if len(q)==4:a=a+np.cross(v[q[3]]-v[q[2]],v[q[1]]-v[q[2]])
        for i in q:n[i]+=a
    return n/np.maximum(1e-12,np.linalg.norm(n,axis=1))[:,None]
def tri(f):
    o=[]
    for q in f:
        for i in range(1,len(q)-1):o.append((q[0],q[i],q[i+1]))
    return np.array(o)
def near(tree,W,p,k=6):
    d,i=tree.query(p,k);w=1/(d+.0015)**2;w/=w.sum(1)[:,None];return (W[i]*w[...,None]).sum(1)
def decimate(v,f,count):
    ob=C.mesh('dec',v,f);n=len(tri(f));C.mod(ob,'DECIMATE',ratio=min(1,2*count/n))
    return C.back(ob),C.faces(ob)
def subdiv(v,f):
    ob=C.mesh('sub',v,f);C.mod(ob,'SUBSURF',levels=1);return C.back(ob),C.faces(ob)
def fold(v,f,n,W,depth=.011,thick=.0022):
    """turn the raw edge inside so that a hem has thickness"""
    be=C.boundary(f);bv=np.unique(np.array(be));mp={int(b):i for i,b in enumerate(bv)}
    A,_=C.adj(len(v),f);inw=(A@v-v)[bv];inw-=n[bv]*(inw*n[bv]).sum(1)[:,None];inw/=np.maximum(1e-9,np.linalg.norm(inw,axis=1))[:,None]
    A2,_=C.adj(len(bv),[(mp[a],mp[b]) for a,b in be]);
    for _ in range(4):inw=A2@inw;inw/=np.maximum(1e-9,np.linalg.norm(inw,axis=1))[:,None]
    a=len(v);r1=v[bv]-n[bv]*thick;r2=v[bv]-n[bv]*thick*1.2+inw*depth
    # orient new quads like the garment
    ori={}
    for q in f:
        for i in range(len(q)):ori[(q[i],q[(i+1)%len(q)])]=1
    nf=[]
    for x,y in be:
        x,y=int(x),int(y)
        if (x,y) not in ori:x,y=y,x
        i,j=mp[x],mp[y];m=len(bv);nf+=[(y,x,a+i,a+j),(a+j,a+i,a+m+i,a+m+j)]
    return np.vstack([v,r1,r2]),list(f)+nf,np.vstack([W,W[bv],W[bv]]),np.concatenate([np.zeros(a),np.full(len(bv),.45),np.ones(len(bv))])
def ao(parts,rays=56,dist=.45,seed=3):
    V=[];F=[]
    for p in parts:
        o=len(V);V+=[Vector(x) for x in p['v']];F+=[tuple(i+o for i in q) for q in p['f']]
    t=BVHTree.FromPolygons(V,F);r=np.random.default_rng(seed)
    for p in parts:
        out=np.zeros(len(p['v']))
        for i,(x,n) in enumerate(zip(p['v'],p['n'])):
            d=r.normal(size=(rays,3));d/=np.linalg.norm(d,axis=1)[:,None];d+=n*1.02;d/=np.linalg.norm(d,axis=1)[:,None]
            o=Vector(x+n*.004);h=0
            for q in d:
                e=t.ray_cast(o,Vector(q),dist)
                if e[0] is not None:h+=1-.75*(e[3]/dist)
            out[i]=h/rays
        A,_=C.adj(len(out),p['f']);out=.5*out+.5*(A@out);p['ao']=1-out
CROTCH=.785
def part_legs(v,f,body):
    """The simulated shorts are one tube below the crotch. Cut them down the middle, wrap each half around its thigh and sew the inside seam."""
    import bmesh
    ob=C.mesh('sh',v,f);bm=bmesh.new();bm.from_mesh(ob.data) # Blender's z is the game's height, -y the game's z
    geom=set(q for q in bm.faces if min(p.co.z for p in q.verts)<CROTCH)
    for q in list(geom):
        if isinstance(q,bmesh.types.BMFace):geom.update(q.edges);geom.update(q.verts)
    bmesh.ops.bisect_plane(bm,geom=list(geom),plane_co=(0,0,0),plane_no=(1,0,0),dist=1e-5)
    seam=[e for e in bm.edges if all(abs(p.co.x)<2e-5 and p.co.z<CROTCH for p in e.verts)]
    top=[max((p for e in seam for p in e.verts if w*p.co.y>0),key=lambda p:p.co.z) for w in(1,-1)]
    bmesh.ops.split_edges(bm,edges=seam)
    chain={}
    for e in bm.edges:
        if len(e.link_faces)==1 and all(abs(p.co.x)<2e-5 and p.co.z<=CROTCH for p in e.verts):
            s=1 if sum(p.co.x for p in e.link_faces[0].verts)>0 else -1
            for p in e.verts:chain.setdefault((s,1 if p.co.y>0 else -1),set()).add(p)
    sewn=[]
    for s in(1,-1):
        A,B=[sorted(chain[s,w],key=lambda p:-p.co.z) for w in(1,-1)];i=j=0
        while i<len(A)-1 or j<len(B)-1:
            if j==len(B)-1 or i<len(A)-1 and A[i+1].co.z>=B[j+1].co.z:t=(A[i],A[i+1],B[j]);i+=1
            else:t=(A[i],B[j+1],B[j]);j+=1
            sewn.append(bm.faces.new(t if s>0 else t[::-1]))
    side={}
    for q in bm.faces:
        s=np.sign(sum(p.co.x for p in q.verts))
        for p in q.verts:
            if p.co.z<CROTCH and abs(p.co.x)>2e-5:side[p]=s
    for (s,_),c in chain.items():
        for p in c:side[p]=s
    seamv=set(p for c in chain.values() for p in c);bm.verts.index_update()
    low={s:np.array([[p.co.x,p.co.z,-p.co.y] for p,t in side.items() if t==s]) for s in(1,-1)};new={}
    for p,s in side.items():
        x,y,z=p.co.x,p.co.z,-p.co.y;k=ss(CROTCH-y,0,.06)
        r=body[(s*body[:,0]>0)&(abs(body[:,1]-y)<.016)];ring=low[s][abs(low[s][:,1]-y)<.012]
        inner=max(.004,(s*r[:,0]).min()-.007);cx=.105;x*=s
        if x<cx:
            t=math.pi/2*(1-max(0,x)/cx);zc=(ring[:,2].min()+ring[:,2].max())/2
            x,z=x*(1-k)+(cx-(cx-inner)*math.sin(t))*k,z*(1-k)+(zc+(z-zc)*math.cos(t))*k
        new[p]=(s*x,-z,y)
    for p,q in new.items():p.co=q
    for s in(1,-1):bmesh.ops.remove_doubles(bm,verts=[p for p in seamv if p.is_valid and side.get(p)==s],dist=.0045)
    for _ in range(3):
        long=[e for e in set(e for q in sewn if q.is_valid for e in q.edges) if e.calc_length()>.03 and len(e.link_faces)>1]
        if not long:break
        r=bmesh.ops.subdivide_edges(bm,edges=long,cuts=1);bmesh.ops.triangulate(bm,faces=[q for q in bm.faces if len(q.verts)>4]);sewn=[q for q in r['geom'] if isinstance(q,bmesh.types.BMFace) and q.is_valid]+[q for q in sewn if q.is_valid]
    bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
    far=max(bm.faces,key=lambda q:q.calc_center_median().x)
    if far.normal.x<0:bmesh.ops.reverse_faces(bm,faces=bm.faces)
    bm.to_mesh(ob.data);bm.free();v=C.back(ob);f=C.faces(ob);o=v.copy()
    leg=np.where(v[:,1]<CROTCH,np.sign(v[:,0]),0)
    be=C.boundary(f);edge=np.zeros(len(o),bool);edge[np.unique(np.array(be))]=True;A,_=C.adj(len(o),f)
    print('open edges',len(be));near_seam=1-ss(abs(v[:,0]),.05,.09);w=(np.where(v[:,1]<CROTCH+.03,near_seam,0)*~edge)[:,None]
    for _ in range(8):o=o*(1-.6*w)+(A@o)*.6*w
    return o,f,leg
def export(sex):
    d,g=pickle.load(open(SP+sex+'.pkl','rb'));import dress;d['radial']=dress.fit.fit(*dress.KIND[sex]['body'])['radial'];o=dict(male=(.40,.672),female=(.15,.75))[sex]
    look.scene();v=d['v'][:13380];J=d['J'];nm=d['names'];W=d['W'][:13380];N=len(nm);ix={n:i for i,n in enumerate(nm)}
    bf=[q for q,k in zip(d['f'],d['g']) if k=='body'];tree=cKDTree(v)
    armw=sum(W[:,ix[b+s]] for b in('delt','uarm','farm','wris') for s in'RL')
    def collar(p,w):
        """The throat and the collar around it bend by one and the same rule, so that the skin never folds over the edge of the shirt."""
        w=w.copy();a,b=ix['chest'],ix['neck'];t=w[:,a]+w[:,b];m=ss(p[:,1]+.25*np.minimum(0,p[:,2]-nz),1.36,1.54);w[:,b]=t*m;w[:,a]=t*(1-m);return w
    parts=[]
    # ---- skin -------------------------------------------------------------
    c=np.array([v[list(q)].mean(0) for q in bf]);aw=np.array([armw[list(q)].mean() for q in bf]);keep=np.zeros(len(bf),bool)
    nz=(lambda q:(q[:,2].min()+q[:,2].max())/2)(v[(abs(v[:,1]-1.425)<.01)&(abs(v[:,0])<.1)])
    ring=lambda p:np.hypot(p[:,0]/dress.KIND[sex]['neck'][0],(p[:,2]-nz+.010)/dress.KIND[sex]['neck'][1])
    neck=(ring(c)<2.0)&(c[:,1]>1.24)&(c[:,1]<1.535)&~((c[:,2]<-.030)&(c[:,1]>1.50))&(aw<.45)&(abs(c[:,0])<.175);keep|=neck
    for s,G in((1,'R'),(-1,'L')):
        a,b,w=J['sho'+G],J['elb'+G],J['wri'+G];t=((c-a)@(b-a))/((b-a)@(b-a));u=((c-b)@(w-b))/((w-b)@(w-b))
        keep|=(aw>.5)&(s*c[:,0]>.1)&(t>o[0])&(u<.985)
    leg=(aw<.3)&(c[:,1]<o[1])&(c[:,1]>.085)&(abs(c[:,0])>.004);keep|=leg
    lo=C.mesh('x',[(0,0,0)],[])
    f=[q for q,k in zip(bf,keep) if k];sv,sf=compact(v,f)
    sw=near(tree,W,sv,1) if 0 else W[tree.query(sv)[1]]
    # normals come from the subdivided surface, the count from the base mesh
    hv,hf=subdiv(sv,sf);hn=normals(hv,hf);n=hn[cKDTree(hv).query(sv)[1]]
    # tuck covered skin away from the cloth, and the throat under the jaw
    sl=dict(male=.60,female=.36)[sex];hide=ss(ring(sv),1.0,1.16)*(sv[:,1]>1.27)*(sv[:,1]<1.47)*(abs(sv[:,0])<.2)*.013
    sw=collar(sv,sw)
    for s_,G in((1,'R'),(-1,'L')):
        a,b=J['sho'+G],J['elb'+G];t=((sv-a)@(b-a))/((b-a)@(b-a));hide=np.maximum(hide,(s_*sv[:,0]>.2)*(sv[:,1]>1.0)*ss(sl-t,.02,.12)*.006)
    hide=np.maximum(hide,(sv[:,1]<.9)*ss(sv[:,1],dict(male=.60,female=.67)[sex],dict(male=.66,female=.74)[sex])*.008)
    sv=sv-n*hide[:,None];k=ss(sv[:,1],1.43,1.49);xl=.066-.012*k;j=ss(sv[:,1],1.44,1.505);sv[:,0]+=(np.clip(sv[:,0],-xl,xl)-sv[:,0])*j
    zf=-.056+.012*k;sv[:,2]+=(np.maximum(sv[:,2],zf)-sv[:,2])*ss(sv[:,1],1.41,1.45);sv[:,2]+=.004*k
    A,_=C.adj(len(sv),sf);curv=((A@sv-sv)*n).sum(1)
    for _ in range(2):curv=A@curv
    parts.append(dict(name='Skin',v=sv,f=sf,W=sw,n=n,curv=curv))
    # ---- socks ------------------------------------------------------------
    top=.255;c=np.array([sv[list(q)].mean(0) for q in sf]);k=(c[:,1]<top+.02)
    kv,kf,kw=compact(sv,[q for q,z in zip(sf,k) if z],sw);kn=normals(kv,kf);kv=kv+kn*.0028
    kn=normals(kv,kf);kv,kf,kw,inn=fold(kv,kf,kn,kw,.006,.0024);parts.append(dict(name='Socks',v=kv,f=kf,W=kw,inner=inn))
    # drop skin that the sock hides
    parts[0]['f']=[q for q,z in zip(sf,c[:,1]>top-.03) if z];r=compact(sv,parts[0]['f'],sw,n,curv);parts[0].update(v=r[0],f=r[1],W=r[2],n=r[3],curv=r[4])
    # ---- wristbands: a short band just above the hand ---------------------
    for G in'RL':
        b,w=J['elb'+G],J['wri'+G];u=(w-b)/np.linalg.norm(w-b);L=np.linalg.norm(w-b)
        q=v[armw>.5];q=q[q[:,0]*(1 if G=='R' else -1)>.2];t=(q-b)@u/L
        x=np.array([0,0,1.])-u*u[2];x/=np.linalg.norm(x);y=np.cross(u,x);rows=[]
        for tt,e in((.70,-.002),(.705,.003),(.72,.0052),(.75,.0058),(.79,.0056),(.83,.0056),(.87,.0058),(.905,.0052),(.925,.003),(.93,-.002)):
            s=q[abs(t-tt)<.05];r=s-b;cx,cy=((r@x).max()+(r@x).min())/2,((r@y).max()+(r@y).min())/2
            rows.append((b+u*L*tt+x*cx+y*cy,x,y,((r@x).max()-(r@x).min())/2+e,((r@y).max()-(r@y).min())/2+e,1.))
        bv,bfc=C.tube(rows,28,cap=False);cen=np.array([r[0] for r in rows]).mean(0)
        if (normals(bv,bfc)*(bv-b-np.outer((bv-b)@u,u))).sum()<0:bfc=[q[::-1] for q in bfc]
        bw=near(tree,W,bv,4);k=ix['farm'+G];m=ix['wris'+G];tt=((bv-b)@u/L);bw=np.zeros((len(bv),N));bw[:,m]=np.clip((tt-.08)/.86,0,1);bw[:,k]=1-bw[:,m]
        parts.append(dict(name='Socks',v=bv,f=bfc,W=bw,band=1))
    # ---- cloth ------------------------------------------------------------
    for name,count in(('Shorts',2900 if sex=='male' else 3360),('Shirt',4700)):
        gv,gf=g[name.lower()];gv=np.array(gv)
        if name=='Shorts' and sex=='male':gv,gf,leg=part_legs(gv,gf,v)
        if name=='Shirt':
            # press the collar flat: the simulation leaves its cut edge crumpled
            be=np.array(C.boundary(gf));e=np.unique(be);cu=e[(gv[e][:,1]>1.25)&(abs(gv[e][:,0])<.17)];on=np.zeros(len(gv),bool);on[cu]=True
            A1,_=C.adj(len(gv),gf);A2,_=C.adj(len(gv),[tuple(x) for x in be if on[x[0]]]);w=(1-ss(cKDTree(gv[cu]).query(gv)[0],.006,.035))[:,None]
            for _ in range(24):
                q=A1@gv;q[on]=(A2@gv)[on];gv=gv+(q-gv)*w*.5
                q=A1@gv;q[on]=(A2@gv)[on];gv=gv-(q-gv)*w*.51
            gv=gv+normals(gv,gf)*.0015*w
        gw=near(tree,W,gv,8)
        for G in'RL':
            if name=='Shirt':
                # the hem rides up on the thigh with the shorts beneath it
                t=gw[:,ix['thigh'+G]]+gw[:,ix['shin'+G]];gw[:,ix['hips']]+=t*.04;gw[:,ix['thigh'+G]]=t*.96;gw[:,ix['shin'+G]]=0
                gw[:,ix['uarm'+G]]+=gw[:,ix['farm'+G]]+gw[:,ix['wris'+G]];gw[:,ix['farm'+G]]=gw[:,ix['wris'+G]]=0
            else:
                gw[:,ix['thigh'+G]]+=gw[:,ix['shin'+G]];gw[:,ix['shin'+G]]=0
        A,_=C.adj(len(gv),gf)
        if name=='Shirt' and sex=='male':
            # below the waist the shirt moves exactly with the shorts under it
            m=ss(1.09-gv[:,1],0,.09)[:,None];gw=gw*(1-m)+near(shorts[0],shorts[1],gv,6)*m
        if name=='Shorts' and sex=='female':
            t=ss(.965-gv[:,1],0,.17);side=ss(abs(gv[:,0]),.004,.10);front=ss(-gv[:,2],-.05,.06);gw[:]=0
            z=t*(.42+.18*side+.36*front);gw[:,ix['hips']]=1-z
            for s,G in((1,'R'),(-1,'L')):gw[:,ix['thigh'+G]]=z*(.5+.5*np.sign(s*gv[:,0])*side)
        for _ in range(6 if name=='Shorts' else 12):gw=.4*gw+.6*(A@gw)
        gw=collar(gv,gw)
        if name=='Shorts' and sex=='male':
            # each leg of the shorts follows its own thigh, so they part when the legs do
            total=gw[:,ix['thighR']]+gw[:,ix['thighL']]
            for _ in range(3):
                k=ss(CROTCH+.01-gv[:,1],0,.05)*(leg!=0)
                for s,G in((1,'R'),(-1,'L')):gw[:,ix['thigh'+G]]=gw[:,ix['thigh'+G]]*(1-k)+total*k*(leg==s)
                gw=.6*gw+.4*(A@gw)
        if name=='Shorts':shorts=(cKDTree(gv),gw.copy())
        hn=normals(gv,gf);dv,df=(gv,gf) if name=='Shorts' and sex=='female' else decimate(gv,gf,count)
        # look neighbours up with the legs held apart, so that the inside seams never borrow from each other
        apart=(lambda p:p+np.stack([np.sign(p[:,0])*np.clip((CROTCH-p[:,1])*4,0,1),0*p[:,0],0*p[:,0]],1)) if name=='Shorts' and sex=='male' else (lambda p:p)
        t4=cKDTree(apart(gv));dw=near(t4,gw,apart(dv),4);dn=near(t4,hn,apart(dv),4);dn/=np.linalg.norm(dn,axis=1)[:,None]
        be=C.boundary(df);_,lab=C.sp.csgraph.connected_components(C.adj(len(dv),[tuple(e) for e in be])[1]);bv=np.unique(np.array(be))
        dist=np.full(len(dv),.06);kindv=np.zeros(len(dv),int)
        for l in np.unique(lab[bv]):
            lp=np.array([e for e in be if lab[e[0]]==l]);P0,P1=dv[lp[:,0]],dv[lp[:,1]];m=dv[np.unique(lp)].mean(0);ext=np.ptp(dv[np.unique(lp)],0)
            kd=(3 if abs(m[0])<.05 and m[1]>1.25 else 2 if abs(m[0])>.2 else 1) if name=='Shirt' else (4 if m[1]>.95 else 1)
            for i,p in enumerate(dv):
                if np.min(abs(P0-p).max(1))>.075:continue
                u=P1-P0;t=np.clip(((p-P0)*u).sum(1)/np.maximum(1e-12,(u*u).sum(1)),0,1);q=np.linalg.norm(P0+u*t[:,None]-p,axis=1).min()
                if q<dist[i]:dist[i]=q;kindv[i]=kd
        nb=len(bv);dv,df,dw,inn=fold(dv,df,normals(dv,df),dw);dist=np.concatenate([dist,np.zeros(2*nb)]);kindv=np.concatenate([kindv,kindv[bv],kindv[bv]]);dn=np.vstack([dn,normals(dv,df)[len(dn):]])
        # slack: how far the cloth hangs from the body, for its sway
        dd,_=tree.query(dv);parts.append(dict(name=name,v=dv,f=df,W=dw,n=dn,inner=inn,slack=dd,edge=dist,kind=kindv))
    if sex=='female':
        c=np.array([v[list(q)].mean(0) for q in bf]);k=(c[:,1]<.95)&(c[:,1]>.735)&(aw<.3)
        hv,hf,hw=compact(v,[q for q,z in zip(bf,k) if z],W);hv=C.taubin(hv,hf,3);hv=hv+normals(hv,hf)*.004;hw=near(tree,W,hv,4)
        parts.append(dict(name='Shorts',v=hv,f=hf,W=hw,under=1))
    for p in parts:
        if 'n' not in p or len(p['n'])!=len(p['v']):p['n']=normals(p['v'],p['f'])
    ao(parts)
    for p in parts:
        s=.30+.70*p['ao']**.9 if p['name']!='Skin' else .36+.64*p['ao']**.8
        if 'curv' in p:s*=np.clip(1-p['curv']*42,.80,1.12)
        if 'inner' in p:s*=1-.55*p['inner']
        p['shade']=np.clip(s,0,1.2)
        print(p['name'],len(p['v']),len(tri(p['f'])),'ao',p['ao'].min().round(2),p['ao'].mean().round(2))
    return d,parts
def pack(d,parts):
    nm=d['names'];blob=b'';meta=[];lo=np.array([-1,-.1,-.6]);sz=2.2
    order=['Skin','Shirt','Shorts','Socks']
    for name in order:
        P=[p for p in parts if p['name']==name];v=np.vstack([p['v'] for p in P]);n=np.vstack([p['n'] for p in P]);W=np.vstack([p['W'] for p in P])
        sh=np.concatenate([p['shade'] for p in P]);sl=np.concatenate([p.get('slack',np.zeros(len(p['v']))) for p in P])
        tag=np.concatenate([np.full(len(p['v']),1 if p.get('under') or p.get('band') else 0) for p in P])
        eg=np.concatenate([p.get('edge',np.full(len(p['v']),.06)) for p in P]);kn=np.concatenate([p.get('kind',np.zeros(len(p['v']))) for p in P])
        ix=[];o=0
        for p in P:ix.append(tri(p['f'])+o);o+=len(p['v'])
        ix=np.vstack(ix)
        # vertex order follows the triangles, for the cache and for gzip
        first=np.full(len(v),1<<30);fl=ix.ravel();np.minimum.at(first,fl,np.arange(len(fl)));od=np.argsort(first);inv=np.empty(len(v),int);inv[od]=range(len(v))
        v,n,W,sh,sl,tag,eg,kn=v[od],n[od],W[od],sh[od],sl[od],tag[od],eg[od],kn[od];ix=inv[ix]
        q=np.round((v-lo)/sz*65535).astype('<u2');nn=np.round(n*127).astype('i1')
        k=np.argsort(-W,1)[:,:4];w=np.take_along_axis(W,k,1);w/=w.sum(1)[:,None];wb=np.round(w*255).astype(int);wb[:,0]+=255-wb.sum(1)
        c=np.stack([np.clip(sh/1.2*255,0,255),np.clip(sl/.06*255,0,255)*(tag==0)+0,np.where(tag>0,255,kn),np.clip(eg/.06*255,0,255)],1).astype('u1')
        ch=[q.T.tobytes(),nn.T.tobytes(),c.T.tobytes(),k.astype('u1').T.tobytes(),wb.astype('u1').T.tobytes()]
        meta.append([name,len(v),len(ix)]);blob+=b''.join(ch)
        if len(blob)%2:blob+=b'\0'
        blob+=ix.astype('<u2').tobytes()
    J={k:[round(float(x),4) for x in p] for k,p in d['J'].items()}
    return dict(radial=d['radial'],bones=nm,joints=J,parts=meta,lo=lo.tolist(),size=sz,data=base64.b64encode(blob).decode())
if __name__=='__main__':
    sex=sys.argv[1]
    if len(sys.argv)>2:d,p=pickle.load(open(SP+sex+'_out.pkl','rb'))
    else:d,p=export(sex);pickle.dump((d,p),open(SP+sex+'_out.pkl','wb'))
    o=pack(d,p);s=json.dumps(o,separators=(',',':'));open(SP+sex+'.json','w').write(s);print(sex,len(s),o['parts'])
