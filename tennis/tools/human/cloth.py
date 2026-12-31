import bpy,bmesh,numpy as np,math
from mathutils import Vector,Matrix
from scipy.spatial import cKDTree
B2=lambda v:[(x,-z,y) for x,y,z in v]           # game -> blender
def back(o):
    a=np.array([o.matrix_world@v.co for v in o.data.vertices]);return np.stack([a[:,0],a[:,2],-a[:,1]],1)
def faces(o):return [tuple(p.vertices) for p in o.data.polygons]
def mesh(name,v,f):
    m=bpy.data.meshes.new(name);m.from_pydata(B2(v),[],f);m.update();o=bpy.data.objects.new(name,m);bpy.context.scene.collection.objects.link(o);return o
def tube(rows,n=48,cap=True):
    """rows of (center, axis_u, axis_v, ru, rv, power)"""
    v=[];f=[]
    for j,(c,u,w,a,b,p) in enumerate(rows):
        for k in range(n):
            t=2*math.pi*k/n;s,q=math.sin(t),math.cos(t)
            v.append(np.array(c)+np.array(u)*a*np.sign(s)*abs(s)**p+np.array(w)*b*np.sign(q)*abs(q)**p)
            if j:f.append((j*n-n+k,j*n-n+(k+1)%n,j*n+(k+1)%n,j*n+k))
    if cap:
        f.append(tuple(range(n))[::-1]);f.append(tuple(range(len(v)-n,len(v))))
    return np.array(v),f
def union(parts,voxel,smooth=6):
    v=[];f=[]
    for a,b in parts:
        o=len(v);v+=list(a);f+=[tuple(i+o for i in q) for q in b]
    ob=mesh('garment',v,f);bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    bm=bmesh.new();bm.from_mesh(ob.data);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(ob.data);bm.free()
    md=ob.modifiers.new('r','REMESH');md.mode='VOXEL';md.voxel_size=voxel;md.adaptivity=0
    bpy.ops.object.modifier_apply(modifier='r')
    if smooth:
        md=ob.modifiers.new('s','SMOOTH');md.factor=.5;md.iterations=smooth;bpy.ops.object.modifier_apply(modifier='s')
    return ob
def keep(ob,test):
    bm=bmesh.new();bm.from_mesh(ob.data)
    kill=[f for f in bm.faces if not test(np.array([f.calc_center_median().x,f.calc_center_median().z,-f.calc_center_median().y]))]
    bmesh.ops.delete(bm,geom=kill,context='FACES')
    # largest island only
    seen=set();best=[]
    bm.verts.ensure_lookup_table()
    for v in bm.verts:
        if v.index in seen:continue
        st=[v];isl=[];seen.add(v.index)
        while st:
            a=st.pop();isl.append(a)
            for e in a.link_edges:
                b=e.other_vert(a)
                if b.index not in seen:seen.add(b.index);st.append(b)
        if len(isl)>len(best):best=isl
    s=set(best);bmesh.ops.delete(bm,geom=[v for v in bm.verts if v not in s],context='VERTS')
    bm.to_mesh(ob.data);bm.free();ob.data.update()
def cut(ob,point,normal):
    """bisect and drop the side the normal points to (game coords)"""
    bm=bmesh.new();bm.from_mesh(ob.data)
    p=(point[0],-point[2],point[1]);n=(normal[0],-normal[2],normal[1])
    bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=p,plane_no=n,clear_outer=True)
    bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.003)
    bm.to_mesh(ob.data);bm.free();ob.data.update()
def collide(ob,thick=.003):
    ob.modifiers.new('c','COLLISION');c=ob.collision;c.thickness_outer=thick;c.thickness_inner=.02;c.cloth_friction=8
def drape(ob,frames=60,pin=None,mass=.18,tension=12,bend=.08,shrink=0,gravity=1.,selfc=True,air=1.,dist=.004):
    md=ob.modifiers.new('cloth','CLOTH');s=md.settings
    s.quality=5;s.mass=mass;s.tension_stiffness=tension;s.compression_stiffness=tension;s.shear_stiffness=tension*.35;s.bending_stiffness=bend
    s.tension_damping=5;s.compression_damping=5;s.shear_damping=5;s.bending_damping=.5;s.air_damping=air;s.shrink_min=shrink
    s.effector_weights.gravity=gravity
    if pin is not None:
        g=ob.vertex_groups.new(name='pin')
        for i,w in enumerate(pin):
            if w>0:g.add([i],float(w),'REPLACE')
        s.vertex_group_mass='pin'
    c=md.collision_settings;c.use_collision=True;c.distance_min=dist;c.collision_quality=4;c.use_self_collision=selfc;c.self_distance_min=.003
    sc=bpy.context.scene;sc.frame_start=1;sc.frame_end=frames;md.point_cache.frame_start=1;md.point_cache.frame_end=frames
    for i in range(1,frames+1):sc.frame_set(i)
    dg=bpy.context.evaluated_depsgraph_get();e=ob.evaluated_get(dg);m=bpy.data.meshes.new_from_object(e)
    ob.modifiers.clear();ob.data=m
def mod(ob,kind,**k):
    bpy.ops.object.select_all(action='DESELECT');bpy.context.view_layer.objects.active=ob;ob.select_set(True)
    md=ob.modifiers.new('m',kind)
    for a,b in k.items():setattr(md,a,b)
    bpy.ops.object.modifier_apply(modifier='m')
import scipy.sparse as sp
def adj(n,f):
    a=[];b=[]
    for q in f:
        for i in range(len(q)):a+=[q[i],q[i-1]];b+=[q[i-1],q[i]]
    m=sp.csr_matrix((np.ones(len(a)),(a,b)),shape=(n,n));m.data[:]=1
    return sp.diags(1/np.maximum(1,np.asarray(m.sum(1)).ravel()))@m,m
def taubin(v,f,n=10,l=.5,mu=-.53,lock=None):
    A,_=adj(len(v),f);v=v.copy()
    for i in range(n):
        for k in(l,mu):
            d=(A@v-v)*k
            if lock is not None:d*=(1-lock)[:,None]
            v+=d
    return v
def setv(ob,v):
    for a,b in zip(ob.data.vertices,B2(v)):a.co=b
    ob.data.update()
def boundary(f):
    from collections import Counter
    c=Counter()
    for q in f:
        for i in range(len(q)):c[(min(q[i],q[i-1]),max(q[i],q[i-1]))]+=1
    e=[k for k,n in c.items() if n==1];return e
def trim(ob,phi):
    """keep phi<0; snap the raw edge onto phi=0 and even it out"""
    v=C_back(ob);f=faces(ob);p=phi(v)
    f=[q for q in f if p[list(q)].mean()<0]
    # biggest island
    _,m=adj(len(v),f);n,lab=sp.csgraph.connected_components(m);u=lab[[q[0] for q in f]];best=np.bincount(u).argmax()
    f=[q for q,l in zip(f,u) if l==best]
    used=np.unique(np.concatenate([np.array(q) for q in f]));mp=-np.ones(len(v),int);mp[used]=range(len(used))
    v=v[used];f=[tuple(mp[list(q)]) for q in f]
    for _ in range(3):
        # drop corner-only teeth: boundary vertices with a single face
        cnt=np.zeros(len(v),int)
        for q in f:cnt[list(q)]+=1
        be=boundary(f);bv=np.unique(be)
        teeth=set(bv[cnt[bv]==1]);
        if not teeth:break
        f=[q for q in f if not(teeth&set(q))]
    used=np.unique(np.concatenate([np.array(q) for q in f]));mp=-np.ones(len(v),int);mp[used]=range(len(used));v=v[used];f=[tuple(mp[list(q)]) for q in f]
    be=np.array(boundary(f));bv=np.unique(be);bv=bv[abs(phi(v[bv]))<.02]
    A,_=adj(len(v),[tuple(e) for e in be])
    for it in range(14):
        if it%2:v[bv]+=.5*((A@v)[bv]-v[bv])
        eps=1e-4;p=phi(v[bv]);g=np.stack([(phi(v[bv]+eps*np.eye(3)[k])-p)/eps for k in range(3)],1)
        v[bv]-=(p/np.maximum(.2,(g**2).sum(1)))[:,None]*g
    lock=np.zeros(len(v));lock[np.unique(be)]=1
    v=taubin(v,f,4,lock=lock)
    old=ob.data;m=bpy.data.meshes.new('t');m.from_pydata(B2(v),[],f);m.update();ob.data=m
C_back=back
def clip(ob,phi,h=.0105):
    """cut the mesh exactly along phi=0 and drop phi>0"""
    v=list(map(np.array,C_back(ob)));f=faces(ob);V=np.array(v)
    eps=1e-4;p=phi(V);near=np.where(abs(p)<.36*h)[0]
    for _ in range(3):
        q=phi(V[near]);g=np.stack([(phi(V[near]+eps*np.eye(3)[k])-q)/eps for k in range(3)],1)
        V[near]-=(q/np.maximum(.2,(g**2).sum(1)))[:,None]*g
    p=phi(V);p[near]=0
    v=list(V);cr={};out=[]
    for q in f:
        s=p[list(q)]
        if (s<=0).all():
            if (s<0).any():out.append(tuple(q))
            continue
        if (s>=0).all():continue
        r=[]
        for i in range(len(q)):
            a,b=q[i],q[(i+1)%len(q)]
            if p[a]<=0:r.append(a)
            if p[a]*p[b]<0:
                k=(min(a,b),max(a,b))
                if k not in cr:
                    t=p[a]/(p[a]-p[b]);cr[k]=len(v);v.append(V[a]+(V[b]-V[a])*t)
                r.append(cr[k])
        if len(r)>2:out.append(tuple(r))
    v=np.array(v);f=out
    _,m=adj(len(v),f);n,lab=sp.csgraph.connected_components(m);u=lab[[q[0] for q in f]];best=np.bincount(u).argmax()
    f=[q for q,l in zip(f,u) if l==best]
    used=np.unique(np.concatenate([np.array(q) for q in f]));mp=-np.ones(len(v),int);mp[used]=range(len(used));v=v[used];f=[tuple(mp[list(q)]) for q in f]
    be=np.unique(boundary(f));lock=np.zeros(len(v));lock[be]=1
    v=taubin(v,f,3,lock=lock)
    m=bpy.data.meshes.new('t');m.from_pydata(B2(v),[],f);m.update();ob.data=m
from mathutils.bvhtree import BVHTree
def push(v,f,solids,d,rounds=6,smooth=True,lock=None):
    """lift garment vertices that start under the skin"""
    T=[(BVHTree.FromPolygons([Vector(p) for p in a],b),) for a,b in solids]
    v=v.copy()
    for r in range(rounds):
        moved=np.zeros(len(v))
        for (t,) in T:
            for i,p in enumerate(v):
                q,n,_,l=t.find_nearest(Vector(p),.06)
                if q is None:continue
                s=(Vector(p)-q).dot(n)
                if s<d:v[i]=np.array(q+n*(d*1.05)) if s<0 or l<d else v[i];moved[i]=1
        if not smooth or r==rounds-1 or not moved.any():break
        A,_=adj(len(v),f);w=np.minimum(1,(A@(A@moved))+moved)[:,None]
        if lock is not None:w*=(1-lock)[:,None]
        for _ in range(2):v+=w*.5*(A@v-v)
    return v
def pushed(ob,solids,d):
    f=faces(ob);b=np.unique(boundary(f)) if boundary(f) else [];v=back(ob);l=np.zeros(len(v));l[b]=1
    setv(ob,push(v,f,solids,d,lock=l))
