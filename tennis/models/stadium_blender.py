import bpy, bmesh, math, sys
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
def srgb(h): h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]; return tuple(((x+0.055)/1.055)**2.4 if x>0.04045 else x/12.92 for x in c)
MATS={}
def mat(name,col,rough=0.85,metal=0.0):
    m=bpy.data.materials.new(name); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*srgb(col),1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal; MATS[name]=m; return m
for n,c,r,mt in [('StepA','#5f7068',.9,0),('StepB','#516159',.9,0),('Riser','#45524c',.9,0),('Aisle','#8d9893',.9,0),('Wall','#1c3a2a',.8,0),
                 ('Floor','#203a2b',.9,0),('Steel','#3a3f45',.5,.5),('RoofTop','#2c3136',.6,.3),('Concrete','#6d726e',.9,0),
                 ('ChairW','#e9eef2',.5,0),('ChairB','#3aa3c9',.5,0),('Screen','#111418',.4,0)]: mat(n,c,r,mt)
# ゲーム座標(x右, y上, z手前) → Blender(x,-z,y)
def B(x,y,z): return Vector((x,-z,y))
OBJ={}  # 材質ごとに1つのbmeshへまとめる
def bmf(m):
    if m not in OBJ: OBJ[m]=bmesh.new()
    return OBJ[m]
def box(m,c,s,ry=0.0,rx=0.0):
    bm=bmf(m); r=bmesh.ops.create_cube(bm,size=1)['verts']
    for v in r:
        x,y,z=v.co.x*s[0],v.co.z*s[1],-v.co.y*s[2]  # 単位立方体のゲーム座標
        cy,sy=math.cos(rx),math.sin(rx); y,z=y*cy-z*sy,y*sy+z*cy
        c2,s2=math.cos(ry),math.sin(ry); x,z=x*c2+z*s2,-x*s2+z*c2
        v.co=B(x+c[0],y+c[1],z+c[2])
def seg(m,a,b,t):  # 2点を結ぶ角材
    a=Vector(a); b=Vector(b); d=b-a; L=d.length; c=(a+b)/2
    ry=math.atan2(d.x,d.z); rx=-math.atan2(d.y,math.hypot(d.x,d.z))
    box(m,c,(t,t,L),ry,rx)
def ring(m_top,m_side,xi,zi,xo,zo,y0,y1):  # 四角い輪（すり鉢の1段）
    bm=bmf(m_top); P=[(-xi,-zi),(xi,-zi),(xi,zi),(-xi,zi)]; Q=[(-xo,-zo),(xo,-zo),(xo,zo),(-xo,zo)]
    it=[bm.verts.new(B(x,y1,z)) for x,z in P]; ot=[bm.verts.new(B(x,y1,z)) for x,z in Q]
    for i in range(4): j=(i+1)%4; bm.faces.new((it[i],ot[i],ot[j],it[j]))
    bs=bmf(m_side); ib=[bs.verts.new(B(x,y0,z)) for x,z in P]; it2=[bs.verts.new(B(x,y1,z)) for x,z in P]
    for i in range(4): j=(i+1)%4; bs.faces.new((ib[i],ib[j],it2[j],it2[i]))
HL,DW=11.885,5.485; sideX=DW+2.6; backZ=-HL-4.2; SX=sideX+8.8; BZ=HL+6.2; rows=16; RH=0.55; RD=0.78
top=lambda r:1.135+r*RH
# コートを囲む低い壁と、左右の通路の床
box('Wall',(0,0.55,backZ),(sideX*2+0.3,1.1,0.3))
for s in (-1,1):
    box('Wall',(s*sideX,0.55,0),(0.3,1.1,HL*2+8.4))
    box('Floor',(s*(sideX+SX)/2,0.02,0),(SX-sideX,0.05,BZ*2))
# すり鉢状の観客席（段ごとに四角い輪）
for r in range(rows):
    xi,zi=SX+0.21+RD*r,BZ+0.21+RD*r
    ring('StepA' if r%2 else 'StepB','Riser',xi,zi,xi+RD,zi+RD,0 if r==0 else top(r-1),top(r))
# 一番上の後ろの壁
xi,zi=SX+0.21+RD*rows,BZ+0.21+RD*rows
ring('Concrete','Concrete',xi,zi,xi+0.4,zi+0.4,0,top(rows-1)+1.3)
ring('Concrete','Concrete',xi+0.4,zi+0.4,xi+0.4,zi+0.4,0,0.01)
# 外壁（外側の面）
bm=bmf('Concrete')
for i,(a,b2) in enumerate([((-1,-1),(1,-1)),((1,-1),(1,1)),((1,1),(-1,1)),((-1,1),(-1,-1))]):
    X,Z=xi+0.4,zi+0.4; y1=top(rows-1)+1.3
    v=[bm.verts.new(B(a[0]*X,0,a[1]*Z)),bm.verts.new(B(b2[0]*X,0,b2[1]*Z)),bm.verts.new(B(b2[0]*X,y1,b2[1]*Z)),bm.verts.new(B(a[0]*X,y1,a[1]*Z))]
    bm.faces.new(v)
# 通路の階段（1段に2つの小さな段）
AX=[-13,-6,6,13]; AZ=[-12,-5,5,12]
for r in range(rows):
    off=0.21+RD*r
    for sz in (-1,1):
        for x in AX: box('Aisle',(x,top(r)+RH/4,sz*(BZ+off+RD*0.75)),(1.1,RH/2,RD/2))
    for sx in (-1,1):
        for z in AZ: box('Aisle',(sx*(SX+off+RD*0.75),top(r)+RH/4,z),(RD/2,RH/2,1.1))
# 前後の屋根：片持ちの鉄骨トラス
T=top(rows-1)+2.2; W3=SX*2+4
for sz in (-1,1):
    zb=sz*(BZ+rows*RD+0.5); zf=sz*(BZ+rows*RD*0.5+0.6-(rows*RD+2.5)/2)  # 後ろ（柱）と前の端
    yb,yf=T,T+0.9  # 前に向かって少し上がる
    L=abs(zf-zb); ang=math.atan2(yf-yb,L)
    box('RoofTop',(0,(yb+yf)/2+0.15,(zb+zf)/2),(W3,0.18,L+0.6),0,ang*sz)
    box('Steel',(0,yf-0.25,zf),(W3,0.7,0.3))   # 前の梁
    box('Steel',(0,yb-0.4,zb),(W3,0.5,0.4))    # 後ろの梁
    for i in range(-4,5):
        x=i*W3/9
        seg('Steel',(x,0,zb),(x,yb,zb),0.35)                       # 柱
        lo=(x,yb-1.8,zb); seg('Steel',lo,(x,yf-0.5,zf),0.16)       # 下弦材
        seg('Steel',(x,yb,zb),(x,yf,zf),0.18)                      # 上弦材
        for k in range(1,6):                                       # 斜材
            t0=k/6; t1=(k-0.5)/6
            pa=(x,yb+(yf-yb)*t0,zb+(zf-zb)*t0); pb=(x,lo[1]+(yf-0.5-lo[1])*t1,zb+(zf-zb)*t1)
            seg('Steel',pa,pb,0.09)
            pc=(x,lo[1]+(yf-0.5-lo[1])*(t0),zb+(zf-zb)*t0); seg('Steel',pa,pc,0.09)
    for i in range(-4,4): x=(i+0.5)*W3/9; seg('Steel',(x-W3/18,yb-1.0,zb),(x+W3/18,yb-1.0,zb),0.12)  # 柱の間のつなぎ
# スコアボード（奥のスタンドの上、屋根からつるす）
sbz=-(BZ+3.2); sby=T-3.2
box('Steel',(0,sby,sbz-0.15),(8.6,3.4,0.3)); box('Screen',(0,sby,sbz+0.02),(8.0,2.9,0.06))
for x in (-3,3): seg('Steel',(x,sby+1.7,sbz),(x,T+0.4,sbz),0.12)
# 審判台（コートの右、ネットの横。審判はコート側＝−xを向く）
cx=DW+1.3
for dx in (-0.35,0.35):
    for dz in (-0.4,0.4): seg('ChairB',(cx+dx,0,dz),(cx+dx*0.8,1.8,dz*0.8),0.08)
for y in (0.6,1.2): 
    for dz in (-0.4,0.4): seg('ChairB',(cx-0.35,y,dz),(cx+0.35,y,dz),0.06)
    seg('ChairB',(cx-0.35,y,-0.4),(cx-0.35,y,0.4),0.06)
for k in range(5): seg('ChairW',(cx+0.36,0.3+k*0.33,-0.3),(cx+0.36,0.3+k*0.33,0.3),0.05)  # はしご
box('ChairW',(cx,1.86,0),(0.95,0.1,0.95)); box('ChairW',(cx,2.12,0),(0.55,0.08,0.6))
box('ChairW',(cx+0.3,2.5,0),(0.08,0.75,0.6)); 
for dz in (-0.3,0.3): box('ChairW',(cx,2.35,dz),(0.5,0.06,0.06))
box('ChairB',(cx-0.45,2.0,0),(0.08,0.3,0.95))  # 前の板
seg('Steel',(cx+0.45,1.86,0),(cx+0.45,3.0,0),0.05); box('ChairB',(cx+0.1,3.02,0),(1.0,0.04,1.0))  # 日よけ
# 材質ごとのオブジェクトにして書き出し
for m,bm in OBJ.items():
    me=bpy.data.meshes.new(m); bm.normal_update(); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(me)
    ob=bpy.data.objects.new(m,me); sc.collection.objects.link(ob); me.materials.append(MATS[m])
bpy.ops.object.select_all(action='SELECT')
print('objs',len(OBJ),sum(len(o.data.polygons) for o in sc.objects))
bpy.ops.export_scene.gltf(filepath=sys.argv[-1]+'/stadium.glb',export_format='GLB',use_selection=True)
