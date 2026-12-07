import bpy, bmesh, math, sys
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
# 単位球の座標で作る（ゲームでは 0.115, 0.132, 0.115 倍）。ゲーム(x右,y上,z後ろ) → Blender(x,-z,y)。顔は Blender の +Y
def G(v): return v.x, v.z, -v.y   # Blender→ゲーム
def Bv(x,y,z): return Vector((x,-z,y))
def add_obj(name,bm):
    me=bpy.data.meshes.new(name); bm.to_mesh(me); ob=bpy.data.objects.new(name,me); sc.collection.objects.link(ob); return ob
def bump(x,y,z,cx,cy,cz,r): d2=((x-cx)**2+(y-cy)**2+(z-cz)**2)/(r*r); return math.exp(-d2*2.5)
# 頭蓋
bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=64,v_segments=40,radius=1)
for v in bm.verts:
    x,y,z=G(v.co)
    low=(-y)**1.5 if y<0 else 0
    x*=0.88*(1-0.3*low); z*=(0.97 if z<0 else 1.06)*(1-0.14*low)
    if z>0 and y>-0.2: z*=1.04
    if y<-0.55: z-=0.07*low
    f=max(0,-z)  # 顔側
    # 頬骨
    for s in (-1,1): x+= s*0.04*bump(x,y,z,s*0.6,-0.18,-0.7,0.35)
    # 目のくぼみ・眉の出っ張り
    for s in (-1,1):
        z+=0.045*bump(x,y,z,s*0.36,0.08,-0.88,0.22)
        z-=0.03*bump(x,y,z,s*0.36,0.30,-0.9,0.22)
    # あご先
    z-=0.05*bump(x,y,z,0,-0.85,-0.55,0.3)
    # 下あご：顔の下半分を下と前へ伸ばし、えらから顎先へ細くする
    fr=min(1,max(0,(-z+0.1)/0.7)); fr=fr*fr*(3-2*fr)
    if y<-0.25:
        t=(-y-0.25)
        y-=0.32*t*t*(0.35+0.65*fr)
        z-=0.35*t*t*fr
        x*=1-0.28*max(0,-y-0.7)
    v.co=Bv(x,y,z)
skull=add_obj('skull',bm)
# 鼻（くさび形）
bm=bmesh.new()
P=[(0,0.16,-0.86),(0,-0.22,-1.13),(-0.1,-0.24,-0.98),(0.1,-0.24,-0.98),(-0.07,0.05,-0.88),(0.07,0.05,-0.88),(0,-0.27,-1.02)]
vs=[bm.verts.new(Bv(*p)) for p in P]
for f in [(0,4,1),(0,1,5),(4,2,1),(5,1,3),(1,2,6),(1,6,3),(2,4,0,5,3,6)]:
    try: bm.faces.new([vs[i] for i in f])
    except: pass
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
nose=add_obj('nose',bm)
# 耳
ears=[]
for s in (-1,1):
    bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=20,v_segments=14,radius=1)
    for v in bm.verts:
        x,y,z=G(v.co); x*=0.09; y*=0.27; z*=0.17
        x+= 0.05*(1-y*y/0.07)  # 外へ反らす
        y-=0.17; x=s*(x+0.86); z+=0.03+ (0.04 if y>-0.1 else 0)
        v.co=Bv(x,y,z)
    ears.append(add_obj('ear',bm))
# くっつけて1枚の皮膚に
for o in bpy.data.objects: o.select_set(True)
bpy.context.view_layer.objects.active=skull; bpy.ops.object.join()
ob=skull
r=ob.modifiers.new('r','REMESH'); r.mode='VOXEL'; r.voxel_size=0.025
s=ob.modifiers.new('s','SMOOTH'); s.iterations=14; s.factor=0.7
d=ob.modifiers.new('d','DECIMATE'); d.ratio=0.2
for m in ('r','s','d'): bpy.ops.object.modifier_apply(modifier=m)
bpy.ops.object.shade_smooth()
m=bpy.data.materials.new('Skin'); ob.data.materials.append(m)
print('verts',len(ob.data.vertices))
bpy.ops.export_scene.gltf(filepath=sys.argv[-1]+'/head.glb',export_format='GLB',use_selection=True)
