import bpy, bmesh, math, sys
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def srgb(h): h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]; return tuple(((x+0.055)/1.055)**2.4 if x>0.04045 else x/12.92 for x in c)
def mat(name,col,rough=0.5):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*srgb(col),1); b.inputs['Roughness'].default_value=rough; return m
mUp=mat('Upper','#efefec',0.5); mSole=mat('Sole','#8f8f8f',0.85); mAcc=mat('Accent','#2f6fd6',0.4); mLace=mat('Lace','#ffffff',0.9); mIn=mat('Inner','#3a3a3a',0.9)
# 長さ方向：かかと(y=+0.08) → つま先(y=-0.165)。原点は足首。Blender -Y がゲームの前（+Z）
YH,YT=0.08,-0.165
def Y(t): return YH+(YT-YH)*t
def W(t):
    w=0.043+0.006*math.sin(math.pi*min(t,0.3)/0.3*0.5)-0.004*math.exp(-((t-0.45)/0.1)**2)+0.014*max(0,min(1,(t-0.45)/0.25))
    if t>0.72: w=0.0615*math.sqrt(max(0.0,1-((t-0.72)/0.28)**2))+0.004
    if t<0.1: w*=math.sqrt(max(0.05,1-((0.1-t)/0.1)**2))
    return w
def H(t): # アッパーの高さ（ソールの上から）
    return 0.068-0.012*t if t<0.33 else 0.064-0.042*((t-0.33)/0.67)**1.15
ZS=-0.031; ZB=-0.055
def SP(t): return 0.05*max(0,t-0.82)**1.5*4 # つま先を少し反らす
NT,NA=40,20
bm=bmesh.new(); grid=[]
for i in range(NT+1):
    t=i/NT; w=W(t)*0.97; h=H(t); row=[]
    for j in range(NA+1):
        a=math.pi*j/NA; c,s=math.cos(a),math.sin(a)
        x=w*math.copysign(abs(c)**0.7,c); z=ZS+h*(abs(s)**0.75)+SP(t)
        row.append(bm.verts.new((x,Y(t),z)))
    grid.append(row)
for i in range(NT):
    t=(i+0.5)/NT
    for j in range(NA):
        a=(j+0.5)/NA
        if t<0.36 and 0.3<a<0.7: continue # 履き口
        f=bm.faces.new((grid[i][j],grid[i+1][j],grid[i+1][j+1],grid[i][j+1]))
        side=min(a,1-a)
        f.material_index=0 # 横のライン
# かかとの後ろを閉じる
bm.faces.new([grid[0][j] for j in range(NA+1)]).material_index=0
bm.faces.new([grid[NT][j] for j in range(NA+1)][::-1]).material_index=0
# 横のライン：表面に沿った、なめらかな帯（かかと側は低く、前に向かって上がる）
def surf(t,a,off):
    w=W(t)*0.97+off; h=H(t)+off; c,s_=math.cos(a),math.sin(a)
    return Vector((w*math.copysign(abs(c)**0.7,c),Y(t),ZS+h*(abs(s_)**0.75)+SP(t)))
for sd in (0,1):
    prev=None
    for k in range(31):
        t=0.28+0.42*k/30; a0=0.16+0.2*(k/30)**1.2; a1=a0+0.2*(1-0.45*k/30)
        if sd: a0,a1=math.pi-a0,math.pi-a1
        v0=bm.verts.new(surf(t,a0,0.0016)); v1=bm.verts.new(surf(t,a1,0.0016))
        if prev:
            f=bm.faces.new((prev[0],v0,v1,prev[1]) if not sd else (prev[1],v1,v0,prev[0])); f.material_index=2
        prev=(v0,v1)
me=bpy.data.meshes.new('Up'); bm.to_mesh(me); up=bpy.data.objects.new('Upper',me); sc.collection.objects.link(up)
for m in (mUp,mSole,mAcc,mLace,mIn): me.materials.append(m)
bm.free()
# ソール：少し大きい足型を厚みのある板に
bm=bmesh.new(); NS=60; top=[]; bot=[]
pts=[]
for i in range(NS+1): t=i/NS; pts.append((W(t)+0.008,Y(t)))
outline=[(x,y) for x,y in pts]+[(-x,y) for x,y in reversed(pts[1:-1])]
for x,y in outline: tt=(YH-y)/(YH-YT); top.append(bm.verts.new((x,y,ZS+0.004+SP(tt)))); bot.append(bm.verts.new((x*0.97,y,ZB+SP(tt)*1.1)))
n=len(outline)
for k in range(n): bm.faces.new((bot[k],bot[(k+1)%n],top[(k+1)%n],top[k]))
bm.faces.new(top); bm.faces.new(bot[::-1])
bmesh.ops.recalc_face_normals(bm,faces=bm.faces)
me=bpy.data.meshes.new('So'); bm.to_mesh(me); so=bpy.data.objects.new('Sole',me); sc.collection.objects.link(so); me.materials.append(mSole); bm.free()
# 履き口のふち（黒い内側＋白いふち）
pts=[]
for k in range(32):
    a=2*math.pi*k/32; t=0.18+0.17*math.cos(a)*-1; 
for k in range(33):
    u=k/32; a=2*math.pi*u
    t=0.17-0.155*math.cos(a); w=W(max(0,min(1,t)))*0.6*abs(math.sin(a))**0.8
    x=w*math.copysign(1,math.sin(a)) if abs(math.sin(a))>1e-3 else 0
    pts.append(Vector((x,Y(t),ZS+H(t)*0.96)))
cu=bpy.data.curves.new('col','CURVE'); cu.dimensions='3D'; sp=cu.splines.new('POLY'); sp.points.add(len(pts)-1)
for i,p in enumerate(pts): sp.points[i].co=(*p,1)
sp.use_cyclic_u=True; cu.bevel_depth=0.006; cu.bevel_resolution=3
co=bpy.data.objects.new('Collar',cu); sc.collection.objects.link(co); cu.materials.append(mUp)
bpy.context.view_layer.objects.active=co; co.select_set(True); bpy.ops.object.convert(target='MESH'); co.select_set(False)
# 中の黒い面（履き口からのぞく）
bpy.ops.mesh.primitive_plane_add(size=1,location=(0,Y(0.18),ZS+0.01)); ins=bpy.context.object; ins.scale=(0.07,0.1,1); ins.data.materials.append(mIn)
# ひも
for k in range(5):
    t=0.42+0.055*k; z=ZS+H(t)+0.003; w=W(t)*0.42
    bpy.ops.mesh.primitive_cylinder_add(vertices=6,radius=0.0035,depth=w*2,location=(0,Y(t),z),rotation=(0,math.pi/2,0)); l=bpy.context.object; l.data.materials.append(mLace)
for o in sc.objects:
    if o.type=='MESH':
        for p in o.data.polygons: p.use_smooth=True
bpy.ops.object.select_all(action='SELECT'); bpy.context.view_layer.objects.active=up
bpy.ops.object.join(); up.name='Shoe'
# なめらかに（1段だけ細分化）
mod=up.modifiers.new('sub','SUBSURF'); mod.levels=1
bpy.ops.object.modifier_apply(modifier='sub')
bpy.ops.export_scene.gltf(filepath=sys.argv[-1]+'/shoe.glb',export_format='GLB',use_selection=True)
print('OK', len(up.data.vertices))
