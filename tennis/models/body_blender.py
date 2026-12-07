import bpy, bmesh, math, sys
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def srgb(h): h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]; return tuple(((x+0.055)/1.055)**2.4 if x>0.04045 else x/12.92 for x in c)
def mat(name,col,rough=0.6):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*srgb(col),1); b.inputs['Roughness'].default_value=rough; return m
mSkin=mat('Skin','#f0c8a6',0.6); mShirt=mat('Shirt','#d93b3b',0.7); mShorts=mat('Shorts','#1d2b5a',0.7); mSocks=mat('Socks','#f4f4f4',0.9)
# ゲームの座標(x右, y上, z後ろ) → Blender(x, -z, y)。人は -z（Blenderの+Y）を向く
def B(x,y,z=0.0): return Vector((x,-z,y))
J={ 'pelvis':(0,0.78), 'belly':(0,0.93), 'chest':(0,1.18), 'neck0':(0,1.34), 'neck1':(0,1.54), 'clav':(0,1.30) }
for s,n in ((1,'R'),(-1,'L')):
    J['sho'+n]=(0.24*s,1.29); J['elb'+n]=(0.363*s,0.952); J['wri'+n]=(0.483*s,0.623)
    J['hip'+n]=(0.1*s,0.78); J['kne'+n]=(0.11*s,0.42); J['ank'+n]=(0.12*s,0.08)
# 骨格の線から肉付け（スキンモディファイア）
bm=bmesh.new(); V={}
rad={'pelvis':(0.15,0.105),'belly':(0.14,0.095),'chest':(0.165,0.105),'neck0':(0.066,0.062),'neck1':(0.056,0.054),'clav':(0.12,0.09),
     'sho':(0.058,0.058),'elb':(0.042,0.042),'wri':(0.03,0.026),'hip':(0.085,0.085),'kne':(0.056,0.056),'ank':(0.038,0.038)}
mid={}
def v(name,p): V[name]=bm.verts.new(B(*p)); return V[name]
for k,p in J.items(): v(k,p)
# 中間点（太ももとふくらはぎの膨らみ、上腕・前腕の筋肉）
def midv(a,b,t,name,r): p=(J[a][0]*(1-t)+J[b][0]*t, J[a][1]*(1-t)+J[b][1]*t); J[name]=p; v(name,p); rad[name]=r; return name
chain=[]
E=[('pelvis','belly'),('belly','chest'),('chest','clav'),('clav','neck0'),('neck0','neck1')]
for n in 'RL':
    m1=midv('sho'+n,'elb'+n,0.45,'bic'+n,(0.05,0.048)); m2=midv('elb'+n,'wri'+n,0.3,'fore'+n,(0.044,0.04))
    m3=midv('hip'+n,'kne'+n,0.35,'thi'+n,(0.085,0.08)); m4=midv('kne'+n,'ank'+n,0.3,'calf'+n,(0.058,0.062))
    E+=[('clav','sho'+n),('sho'+n,m1),(m1,'elb'+n),('elb'+n,m2),(m2,'wri'+n),('pelvis','hip'+n),('hip'+n,m3),(m3,'kne'+n),('kne'+n,m4),(m4,'ank'+n)]
for a,b in E: bm.edges.new((V[a],V[b]))
me=bpy.data.meshes.new('Body'); bm.to_mesh(me); ob=bpy.data.objects.new('Body',me); sc.collection.objects.link(ob)
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
sk=ob.modifiers.new('skin','SKIN'); sk.use_smooth_shade=True
names=list(V.keys())
for i,nm in enumerate(names):
    base=nm[:-1] if nm[-1] in 'RL' and nm not in rad else nm
    r=rad.get(nm) or rad.get(base) or (0.05,0.05)
    sv=me.skin_vertices[0].data[i]; sv.radius=(r[0],r[1])
me.skin_vertices[0].data[names.index('pelvis')].use_root=True
sub=ob.modifiers.new('sub','SUBSURF'); sub.levels=2
bpy.ops.object.modifier_apply(modifier='skin'); bpy.ops.object.modifier_apply(modifier='sub')
for m in (mSkin,mShirt,mShorts,mSocks): me.materials.append(m)
# 服の境目で面を切ってから色を分ける（ギザギザ防止）
bm=bmesh.new(); bm.from_mesh(me)
def cut(co,no):
    g=bm.verts[:]+bm.edges[:]+bm.faces[:]; bmesh.ops.bisect_plane(bm,geom=g,plane_co=co,plane_no=no)
cut(Vector((0,0,0.86)),Vector((0,0,1))); cut(Vector((0,0,0.62)),Vector((0,0,1))); cut(Vector((0,0,1.37)),Vector((0,0,1))); cut(Vector((0,0,0.27)),Vector((0,0,1)))
SL={}
for n,s in (('R',1),('L',-1)):
    a=B(*J['sho'+n]); b=B(*J['elb'+n]); d=(b-a).normalized(); p=a+(b-a)*0.42; SL[n]=(p,d); cut(p,d)
bm.to_mesh(me); bm.free()
for p in me.polygons:
    c=p.center; x,y=abs(c.x),c.z
    idx=0
    if y>1.37: idx=0
    elif x>0.2 and y>0.95:
        pp,d=SL['R' if c.x>0 else 'L']; idx=1 if (c-pp).dot(d)<0 else 0
    elif x<=0.2 and 0.86<y<=1.37: idx=1
    elif x<=0.24 and 0.62<y<=0.86: idx=2
    elif y<=0.27: idx=3   # 靴下
    p.material_index=idx; p.use_smooth=True
# ゆったりした短パン（太ももから離れた筒。すそが少し広がる）
sb=bmesh.new()
def tube(c0,c1,r0,r1,ex=1.0,seg=20,zs=1.0):
    a=Vector(c0); b=Vector(c1); ring0=[];ring1=[]
    for i in range(seg):
        t=i/seg*2*math.pi; dx,dz=math.cos(t),math.sin(t)
        ring0.append(sb.verts.new(B(a.x+dx*r0*ex,a.y,dz*r0*zs))); ring1.append(sb.verts.new(B(b.x+dx*r1*ex,b.y,dz*r1*zs)))
    for i in range(seg):
        j=(i+1)%seg; sb.faces.new((ring0[i],ring0[j],ring1[j],ring1[i]))
for s_ in (1,-1):
    tube((s_*0.085,0.79),(s_*0.112,0.575),0.098,0.122)
tube((0,0.875),(0,0.75),0.158,0.19,1.0,28,0.7)
# 股の部分をつなぐ板
for s_ in (1,-1): pass
sme=bpy.data.meshes.new('Shorts2'); sb.to_mesh(sme); so=bpy.data.objects.new('Shorts2',sme); sc.collection.objects.link(so)
sme.materials.append(mShorts)
bpy.ops.object.select_all(action='DESELECT'); so.select_set(True); bpy.context.view_layer.objects.active=so
m1=so.modifiers.new('so','SOLIDIFY'); m1.thickness=0.012; m2=so.modifiers.new('sb','SUBSURF'); m2.levels=1
bpy.ops.object.modifier_apply(modifier='so'); bpy.ops.object.modifier_apply(modifier='sb')
for p in sme.polygons: p.use_smooth=True
ob.select_set(True); bpy.context.view_layer.objects.active=ob; bpy.ops.object.join(); me=ob.data
# 骨（親子なし。ゲーム側で1本ずつ位置と向きを決める）
arm=bpy.data.armatures.new('Rig'); ao=bpy.data.objects.new('Rig',arm); sc.collection.objects.link(ao)
bpy.context.view_layer.objects.active=ao; ao.select_set(True); bpy.ops.object.mode_set(mode='EDIT')
BONES=[('hips','pelvis','belly'),('spine','belly','chest'),('chest','chest','neck0'),('neck','neck0','neck1')]
for n in 'RL': BONES+=[('clav'+n,'clav','sho'+n),('uarm'+n,'sho'+n,'elb'+n),('farm'+n,'elb'+n,'wri'+n),('thigh'+n,'hip'+n,'kne'+n),('shin'+n,'kne'+n,'ank'+n)]
for nm,a,b in BONES:
    eb=arm.edit_bones.new(nm); eb.head=B(*J[a]); eb.tail=B(*J[b]); eb.roll=0
bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='DESELECT'); ob.select_set(True); ao.select_set(True); bpy.context.view_layer.objects.active=ao
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
print('groups',[g.name for g in ob.vertex_groups], len(me.vertices))
bpy.ops.object.select_all(action='SELECT')
bpy.ops.export_scene.gltf(filepath=sys.argv[-1]+'/body.glb',export_format='GLB',use_selection=True,export_skins=True,export_animations=False)
print('OK')
