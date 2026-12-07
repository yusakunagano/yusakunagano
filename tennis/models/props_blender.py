import bpy, bmesh, math, sys, random
from mathutils import Vector, noise
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene; random.seed(3)
def srgb(h): h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]; return tuple(((x+0.055)/1.055)**2.4 if x>0.04045 else x/12.92 for x in c)
MATS={}
def mat(name,col='#ffffff',rough=0.7):
    if name in MATS: return MATS[name]
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*srgb(col),1); b.inputs['Roughness'].default_value=rough; MATS[name]=m; return m
def B(x,y,z): return Vector((x,-z,y))
def G(v): return v.x, v.z, -v.y
class Part:
    def __init__(s,name): s.name=name; s.bm={}
    def get(s,m):
        if m not in s.bm: s.bm[m]=bmesh.new()
        return s.bm[m]
    def ell(s,m,c,r,seg=(12,8),rx=0.0):
        bm=s.get(m); vs=bmesh.ops.create_uvsphere(bm,u_segments=seg[0],v_segments=seg[1],radius=1)['verts']
        for v in vs:
            x,y,z=G(v.co); x*=r[0]; y*=r[1]; z*=r[2]; cy,sy=math.cos(rx),math.sin(rx); y,z=y*cy-z*sy,y*sy+z*cy; v.co=B(x+c[0],y+c[1],z+c[2])
    def cap(s,m,a,b,r,seg=8):
        a=Vector(a); b=Vector(b); d=b-a; L=d.length; bm=s.get(m)
        vs=bmesh.ops.create_cone(bm,cap_ends=True,segments=seg,radius1=r,radius2=r,depth=L)['verts']
        q=Vector((0,1,0)).rotation_difference(d.normalized())
        for v in vs:
            x,y,z=v.co.x,v.co.z,-v.co.y; p=q@Vector((x,y,z))+(a+b)/2; v.co=B(*p)
        s.ell(m,tuple(b),(r,r,r),(8,6)); s.ell(m,tuple(a),(r,r,r),(8,6))
    def box(s,m,c,sz,rx=0.0):
        bm=s.get(m); vs=bmesh.ops.create_cube(bm,size=1)['verts']
        for v in vs:
            x,y,z=v.co.x*sz[0],v.co.z*sz[1],-v.co.y*sz[2]; cy,sy=math.cos(rx),math.sin(rx); y,z=y*cy-z*sy,y*sy+z*cy; v.co=B(x+c[0],y+c[1],z+c[2])
    def build(s,smooth=True,merge=False):
        objs=[]
        for m,bm in s.bm.items():
            me=bpy.data.meshes.new(s.name+'_'+m); bm.to_mesh(me); ob=bpy.data.objects.new(s.name if len(s.bm)==1 else s.name+'__'+m,me); sc.collection.objects.link(ob)
            me.materials.append(mat(m)); 
            for p in me.polygons: p.use_smooth=smooth
            objs.append(ob)
        if len(objs)>1:
            par=bpy.data.objects.new(s.name,None); sc.collection.objects.link(par)
            for o in objs: o.parent=par
        return objs
# ---- 観客（インスタンス用：胴と頭を別々に。前は −z） ----
p=Part('SpecBody')  # 軽さ優先（数千人を並べる）
p.ell('Spec',(0,0.0,0),(0.16,0.21,0.12),(6,4))
for sx in (-1,1):
    p.box('Spec',(sx*0.17,0.04,-0.05),(0.08,0.24,0.09),0.5)
    p.box('Spec',(sx*0.08,-0.19,-0.1),(0.12,0.1,0.26))
p.build(False)
p=Part('SpecHead'); p.ell('SpecH',(0,0,0),(0.09,0.105,0.095),(7,5)); p.build()
# ---- 線審（いすに座る）とボールパーソン（しゃがむ） ----
p=Part('Judge')
p.box('Chair',(0,0.22,0.02),(0.44,0.44,0.44))
p.ell('Low',(0,0.5,-0.12),(0.16,0.08,0.22),(12,8))
for sx in (-1,1): p.cap('Low',(sx*0.08,0.48,-0.3),(sx*0.08,0.05,-0.34),0.055); p.ell('Shoe',(sx*0.08,0.04,-0.4),(0.05,0.035,0.09))
p.ell('Top',(0,0.85,0),(0.19,0.26,0.13),(14,10))
for sx in (-1,1): p.cap('Top',(sx*0.18,1.03,0),(sx*0.2,0.8,-0.08),0.05); p.cap('Skin',(sx*0.2,0.78,-0.08),(sx*0.1,0.66,-0.22),0.04)
p.cap('Skin',(0,1.06,0),(0,1.14,0),0.05)
p.ell('Skin',(0,1.25,0),(0.1,0.115,0.105),(14,10))
p.ell('Cap',(0,1.31,0.0),(0.108,0.07,0.112),(14,8)); p.ell('Cap',(0,1.29,-0.1),(0.09,0.015,0.07),(10,6))
p.build()
p=Part('Kid')
p.ell('Top',(0,0.6,-0.08),(0.17,0.23,0.12),(14,10),-0.35)
for sx in (-1,1):
    p.cap('Low',(sx*0.09,0.38,0.0),(sx*0.1,0.32,-0.3),0.065); p.cap('Low',(sx*0.1,0.32,-0.3),(sx*0.1,0.05,-0.28),0.055)
    p.ell('Shoe',(sx*0.1,0.04,-0.33),(0.05,0.035,0.09))
    p.cap('Top',(sx*0.16,0.74,-0.14),(sx*0.18,0.5,-0.22),0.045); p.cap('Skin',(sx*0.18,0.5,-0.22),(sx*0.13,0.36,-0.33),0.038)
p.ell('Low',(0,0.38,0.02),(0.16,0.09,0.13))
p.ell('Skin',(0,0.92,-0.2),(0.1,0.115,0.105),(14,10))
p.ell('Top',(0,0.98,-0.2),(0.108,0.07,0.112),(14,8)); p.ell('Top',(0,0.96,-0.3),(0.09,0.015,0.07),(10,6))
p.build()
# ---- 看板（前の面に絵を貼る。前は +z） ----
p=Part('AdBoard'); p.box('AdFrame',(0,0.45,-0.02),(2.6,0.9,0.12)); p.box('AdFrame',(0,0.04,-0.25),(2.4,0.06,0.5))
for sx in (-1,1): p.box('AdFrame',(sx*1.1,0.25,-0.25),(0.06,0.5,0.5),0.75)
p.build(False)
bpy.ops.mesh.primitive_plane_add(size=1); ad=bpy.context.active_object; ad.name='AdFace'
ad.scale=(2.5,0.82,1); ad.rotation_euler=(math.pi/2,0,0); ad.location=B(0,0.45,0.045); ad.data.materials.append(mat('Ad'))
bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
# ---- ネット ----
HL,DW,NET_H=11.885,5.485,0.914; L=DW+0.9; H=1.07
bpy.ops.mesh.primitive_grid_add(x_subdivisions=60,y_subdivisions=2,size=1); net=bpy.context.active_object; net.name='Net'
for v in net.data.vertices:
    u=v.co.x+0.5; t=v.co.y+0.5; x=(u-0.5)*2*L; top=H-(H-NET_H)*(1-abs(x)/L); y=t*top
    sag=0.04*(1-abs(x)/L)*math.sin(t*math.pi)
    v.co=B(x,y,sag)
net.data.materials.append(mat('Net','#222222'))
p=Part('NetFrame')
for s in (-1,1):
    p.cap('Post',(s*L,0,0),(s*L,H+0.03,0),0.045,12); p.ell('Post',(s*L,H+0.05,0),(0.05,0.03,0.05))
    p.box('Post',(s*L,0.01,0),(0.16,0.02,0.16))
    a=Vector((s*L,H,0)); b=Vector((0,NET_H,0)); d=b-a
    # 白いテープ：上の縁に沿って
    for k in range(30):
        t0=k/30; t1=(k+1)/30; pa=a+d*t0; pb=a+d*t1
        sag=lambda t:0.04*(t)*0
        p.box('Tape',tuple((pa+pb)/2+Vector((0,-0.025,0))),(abs(pb.x-pa.x)+0.002,0.06,0.03))
p.box('Tape',(0,NET_H/2,0),(0.05,NET_H,0.02))
p.box('Post',(0,0.01,0),(0.08,0.02,0.08))
p.build()
# ---- ボール（毛羽のある球と白い縫い目） ----
bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16,radius=0.075); ball=bpy.context.active_object; ball.name='Ball'
bpy.ops.object.shade_smooth(); ball.data.materials.append(mat('Ball','#dfff3a',0.9))
bm=bmesh.new(); N=96; R=0.0752; a=0.44
pts=[]
for i in range(N):
    t=i/N*2*math.pi
    x=math.cos(t)+a*math.cos(3*t); z=math.sin(t)-a*math.sin(3*t); y=2*math.sqrt(a*(1-a))*math.sin(2*t)
    v=Vector((x,y,z)).normalized()*R; pts.append(v)
ring=[]
for i,pnt in enumerate(pts):
    nx=pts[(i+1)%N]-pts[i-1]; nrm=pnt.normalized(); side=nrm.cross(nx).normalized()*0.0035
    ring.append((bm.verts.new(B(*(pnt+side))),bm.verts.new(B(*(pnt-side)))))
for i in range(N):
    j=(i+1)%N; bm.faces.new((ring[i][0],ring[j][0],ring[j][1],ring[i][1]))
me=bpy.data.meshes.new('Seam'); bm.to_mesh(me); so=bpy.data.objects.new('BallSeam',me); sc.collection.objects.link(so); me.materials.append(mat('Seam','#f4f4f4',0.8))
# ---- 髪型（頭の単位球の座標。頭に子として付ける） ----
def base(x,y,z):
    low=(-y)**1.5 if y<0 else 0
    x*=0.88*(1-0.3*low); z*=(0.97 if z<0 else 1.06)*(1-0.14*low)
    if z>0 and y>-0.2: z*=1.04
    return x,y,z
def hair(name,scale,keep,disp=None,extra=None,seg=(32,22)):
    bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=seg[0],v_segments=seg[1],radius=1)
    dead=[]
    for v in bm.verts:
        x,y,z=G(v.co)
        if not keep(x,y,z): dead.append(v); continue
        k=scale(x,y,z)
        if disp: k+=disp(x,y,z)
        bx,by,bz=base(x,y,z); v.co=B(bx*k,by*k,bz*k)
    bmesh.ops.delete(bm,geom=dead,context='VERTS')
    me=bpy.data.meshes.new(name); bm.to_mesh(me); ob=bpy.data.objects.new(name,me); sc.collection.objects.link(ob)
    bpy.context.view_layer.objects.active=ob
    so=ob.modifiers.new('so','SOLIDIFY'); so.thickness=0.05; so.offset=-1
    sb=ob.modifiers.new('sb','SUBSURF'); sb.levels=1
    for m in ('so','sb'):
        with bpy.context.temp_override(object=ob): bpy.ops.object.modifier_apply(modifier=m)
    if extra: extra(ob)
    for p in ob.data.polygons: p.use_smooth=True
    ob.data.materials.append(mat('Hair','#3b2a1e',0.8)); return ob
def face_open(x,y,z,line=0.42,side=-0.05):  # 額の生え際と、耳の前のもみあげ
    front=-z
    if front>0.35 and y<line+0.12*abs(x): return False
    if front>-0.2 and y<side and abs(x)>0.55: return y>-0.35 and front<0.45
    return True
tuft=lambda x,y,z:0.025*noise.noise(Vector((x*6,y*6,z*6)))
hair('Hair_short',lambda x,y,z:1.07+0.03*max(0,y),lambda x,y,z:face_open(x,y,z) and y>-0.5+0.35*max(0,-z),tuft)
hair('Hair_crop',lambda x,y,z:1.035,lambda x,y,z:face_open(x,y,z,0.5) and y>-0.4+0.35*max(0,-z),lambda x,y,z:0.008*noise.noise(Vector((x*9,y*9,z*9))))
hair('Hair_curly',lambda x,y,z:1.13,lambda x,y,z:face_open(x,y,z,0.38) and y>-0.5+0.3*max(0,-z),lambda x,y,z:0.07*abs(noise.noise(Vector((x*5,y*5,z*5)))),seg=(44,28))
def bobk(x,y,z): return 1.1+0.12*max(0,-y-0.2)
hair('Hair_bob',bobk,lambda x,y,z:(not(-z>0.3 and y<0.38)) and y>-0.85,tuft)
def longx(ob):
    pass
hair('Hair_long',lambda x,y,z:1.09+0.05*max(0,-y),lambda x,y,z:(not(-z>0.3 and y<0.38)) and y>-0.9,tuft)
hair('Hair_bun',lambda x,y,z:1.04,lambda x,y,z:face_open(x,y,z,0.45) and y>-0.45+0.35*max(0,-z),lambda x,y,z:0.006*noise.noise(Vector((x*9,y*9,z*9))))
# 長髪の後ろに垂れる束、おだんご
p=Part('Hair_longTail')
p.ell('Hair',(0,-0.75,0.72),(0.78,0.55,0.34),(16,12)); p.ell('Hair',(0,-1.25,0.72),(0.62,0.6,0.27),(16,12)); p.ell('Hair',(0,-1.75,0.66),(0.42,0.45,0.2),(14,10))
p.build()
p=Part('Hair_bunBall'); p.ell('Hair',(0,0.5,0.95),(0.42,0.4,0.4),(16,12)); p.ell('Hair',(0,0.3,0.8),(0.3,0.2,0.25),(10,8)); p.build()
for o in sc.objects: o.select_set(True)
print('objects',[o.name for o in sc.objects if o.parent is None])
bpy.ops.export_scene.gltf(filepath=sys.argv[-1]+'/props.glb',export_format='GLB',use_selection=True)
