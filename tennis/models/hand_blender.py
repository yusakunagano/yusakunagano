import bpy, sys, math
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
# ゲームの手の座標（x右, y=指先方向へ伸びる柄の向き, z後ろ）→ Blender(x,-z,y)
def Bv(x,y,z): return Vector((x,-z,y))
mb=bpy.data.metaballs.new('Hand'); mb.resolution=0.0022; mb.render_resolution=0.0022; mb.threshold=0.6
ob=bpy.data.objects.new('Hand',mb); sc.collection.objects.link(ob)
def ell(c,s,st=1.0):
    e=mb.elements.new(type='ELLIPSOID'); e.co=Bv(*c); e.size_x,e.size_y,e.size_z=s[0],s[2],s[1]; e.radius=1.0; e.stiffness=st
def cap(a,b,r,st=1.0):
    a=Bv(*a); b=Bv(*b); d=b-a; e=mb.elements.new(type='CAPSULE'); e.co=(a+b)/2; e.radius=r*1.25; e.size_x=d.length/2; e.stiffness=st
    e.rotation=Vector((1,0,0)).rotation_difference(d.normalized())
ell((0,0.0,0.002),(0.026,0.02,0.02))            # 手首
ell((0,0.03,0.006),(0.036,0.04,0.019),2)        # 手のひら
for x,L in [(-0.021,0.9),(-0.007,1),(0.007,0.97),(0.021,0.82)]:
    k0=(x,0.058,0.008); k1=(x,0.058+0.022*L,-0.008); k2=(x,0.05+0.018*L,-0.026)
    cap(k0,k1,0.0092,2); cap(k1,k2,0.0085,2)
cap((0.022,0.012,0.004),(0.027,0.045,-0.022),0.0115,2); cap((0.027,0.045,-0.022),(0.012,0.058,-0.03),0.009,2)  # 親指
bpy.context.view_layer.objects.active=ob; ob.select_set(True)
bpy.ops.object.convert(target='MESH')
me=bpy.context.active_object
d=me.modifiers.new('d','DECIMATE'); d.ratio=0.75; bpy.ops.object.modifier_apply(modifier='d')
bpy.ops.object.shade_smooth(); me.data.materials.append(bpy.data.materials.new('Skin'))
print('verts',len(me.data.vertices))
bpy.ops.export_scene.gltf(filepath=sys.argv[-1]+'/hand.glb',export_format='GLB',use_selection=True)
