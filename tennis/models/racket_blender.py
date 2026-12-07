import bpy, bmesh, math, sys
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def mat(name,col,rough=0.4,metal=0.0,alpha=1.0):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*col,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if alpha<1: b.inputs['Alpha'].default_value=alpha; m.blend_method='BLEND' if hasattr(m,'blend_method') else None
    return m
def srgb(h): h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]; return tuple(((x+0.055)/1.055)**2.4 if x>0.04045 else x/12.92 for x in c)
mFrame=mat('Frame',srgb('#d23a2a'),0.35,0.1); mDark=mat('Bumper',srgb('#1c1c1c'),0.6); mStr=mat('Strings',srgb('#f2f2ea'),0.5,0,0.85); mGrom=mat('Accent',srgb('#f4f4f4'),0.4)
A,B=0.125,0.1625  # 頭の半径（横・縦）  Blender: X=横, Z=縦(長さ方向), Y=面の向き
def head_pt(t,s=1.0): return Vector((A*s*math.cos(t),0,B*s*math.sin(t)))
# フレーム：楕円のチューブ（角を丸めた四角い断面）
def tube(pts,w,d,name,m,closed=True):
    cu=bpy.data.curves.new(name,'CURVE'); cu.dimensions='3D'; sp=cu.splines.new('POLY'); sp.points.add(len(pts)-1)
    for i,p in enumerate(pts): sp.points[i].co=(*p,1)
    sp.use_cyclic_u=closed
    prof=bpy.data.curves.new(name+'P','CURVE'); prof.dimensions='2D'; ps=prof.splines.new('POLY'); 
    sh=[]; n=16
    for k in range(n):
        a=2*math.pi*k/n; c,s=math.cos(a),math.sin(a); e=0.35
        sh.append((w/2*math.copysign(abs(c)**e,c), d/2*math.copysign(abs(s)**e,s),0))
    ps.points.add(n-1)
    for i,p in enumerate(sh): ps.points[i].co=(*p,1)
    ps.use_cyclic_u=True
    po=bpy.data.objects.new(name+'P',prof); sc.collection.objects.link(po)
    cu.bevel_mode='OBJECT'; cu.bevel_object=po; cu.use_fill_caps=True
    ob=bpy.data.objects.new(name,cu); sc.collection.objects.link(ob); ob.data.materials.append(m)
    bpy.context.view_layer.objects.active=ob; ob.select_set(True); bpy.ops.object.convert(target='MESH'); ob.select_set(False)
    bpy.data.objects.remove(po)
    return bpy.data.objects[name]
N=96
fr=tube([head_pt(2*math.pi*i/N,1.0) for i in range(N)],0.013,0.024,'FrameMesh',mFrame)
# バンパー（上側の黒い保護）
bu=tube([head_pt(math.pi*(0.18+0.64*i/40),1.04) for i in range(41)],0.007,0.026,'BumperMesh',mDark,False)
# スロート：根元から左右に分かれて頭の下につながる
def throat(sx):
    pts=[]
    for i in range(25):
        u=i/24; base=Vector((0,0,-0.29)); end=head_pt(-math.pi/2+sx*0.75,1.0)
        mid=Vector((sx*0.05,0,-0.2))
        p=(1-u)**2*base+2*(1-u)*u*mid+u*u*end; pts.append(p)
    return tube(pts,0.014,0.022,'Throat%d'%(sx>0),mFrame,False)
throat(-1); throat(1)
br=tube([Vector((-0.052+0.104*i/10,0,-0.185+0.006*math.sin(math.pi*i/10))) for i in range(11)],0.009,0.018,'Bridge',mFrame,False)
# 首の下の部分（ハンドル上端の太い部分）
bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=0.016,depth=0.05,location=(0,0,-0.305)); nk=bpy.context.object; nk.name='Neck'; nk.data.materials.append(mFrame); nk.scale=(1,0.8,1)
# ストリング：縦16本・横19本（楕円の内側だけ）
bm=bmesh.new(); r=0.0012
def seg(p0,p1):
    d=p1-p0; L=d.length
    ret=bmesh.ops.create_cone(bm,cap_ends=False,segments=4,radius1=r,radius2=r,depth=L)
    q=Vector((0,0,1)).rotation_difference(d.normalized())
    for v in ret['verts']: v.co=q@v.co+(p0+p1)/2
ai,bi=A-0.006,B-0.006
for k in range(16):
    x=-ai+2*ai*(k+0.5)/16; z=bi*math.sqrt(max(0,1-(x/ai)**2)); seg(Vector((x,0.001,-z)),Vector((x,0.001,z)))
for k in range(19):
    z=-bi+2*bi*(k+0.5)/19; x=ai*math.sqrt(max(0,1-(z/bi)**2)); seg(Vector((-x,-0.001,z)),Vector((x,-0.001,z)))
me=bpy.data.meshes.new('Strings'); bm.to_mesh(me); so=bpy.data.objects.new('StringsMesh',me); sc.collection.objects.link(so); me.materials.append(mStr)
# グロメット（白い小さな点）を少し
for i in range(24):
    t=2*math.pi*i/24; p=head_pt(t,1.0)+Vector((0,0.0125,0))
    bpy.ops.mesh.primitive_uv_sphere_add(segments=6,ring_count=4,radius=0.0035,location=p); g=bpy.context.object; g.data.materials.append(mGrom); g.name='G%d'%i
for o in sc.objects:
    if o.type=='MESH':
        for p in o.data.polygons: p.use_smooth=True
# まとめて1つに
bpy.ops.object.select_all(action='SELECT'); bpy.context.view_layer.objects.active=fr; bpy.ops.object.join(); fr.name='Racket'
out=sys.argv[-1]
bpy.ops.export_scene.gltf(filepath=out+'/racket.glb',export_format='GLB',use_selection=True)
# プレビュー画像
bpy.ops.object.camera_add(location=(0.55,-0.75,0.05)); cam=bpy.context.object; sc.camera=cam
d=Vector((0,0,-0.05))-cam.location; cam.rotation_euler=d.to_track_quat('-Z','Y').to_euler(); cam.data.lens=60
bpy.ops.object.light_add(type='SUN',location=(1,-1,2)); bpy.context.object.data.energy=4
w=bpy.data.worlds.new('W'); sc.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(0.12,0.16,0.2,1)
sc.render.engine='BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'CYCLES'
sc.render.resolution_x=sc.render.resolution_y=700; sc.render.filepath=out+'/racket_preview.png'
try: bpy.ops.render.render(write_still=True)
except Exception as e:
    sc.render.engine='CYCLES'; sc.cycles.samples=24; bpy.ops.render.render(write_still=True)
print('OK')
