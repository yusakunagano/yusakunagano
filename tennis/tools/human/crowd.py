# 観客の絵を焼く。座る・拍手・立つ姿勢を4方向から撮り、1枚の表にまとめて models/crowd.js に書き出す。
# Channels: R = shirt or hat, G = skin, B = trousers or hair (each already shaded), A = coverage.
import sys,pickle,json,base64,io,math,numpy as np,bpy
from pathlib import Path
from PIL import Image
from scipy.spatial import cKDTree
from human import SP
import look,cloth as C
N=13380;CELL=128;HEAD=64;WIDE=1.15;HWIDE=.46
YAWS=(0,30,60,90);HYAWS=(0,25,50,75,100)
unit=lambda a:np.asarray(a,float)/max(1e-9,np.linalg.norm(a))
def arc(a,b):
    a,b=unit(a),unit(b);c=np.cross(a,b);d=a@b
    if d<-.9999:return -np.eye(3)
    K=np.array([[0,-c[2],c[1]],[c[2],0,-c[0]],[-c[1],c[0],0]]);return np.eye(3)+K+K@K/(1+d)
def rx(t):c,s=math.cos(t),math.sin(t);return np.array([[1,0,0],[0,c,-s],[0,s,c]])
def ry(t):c,s=math.cos(t),math.sin(t);return np.array([[c,0,s],[0,1,0],[-s,0,c]])
# lean: + is forward (towards -z). Hands are targets relative to the seat, x is to the person's right.
POSES=[
 dict(name='lap',lean=.10,hands=[(.13,.20,-.36),(-.10,.19,-.37)]),
 dict(name='rest',lean=.24,twist=.05,hands=[(.17,.13,-.44),(-.19,.13,-.42)]),
 dict(name='clapOpen',lean=.08,hands=[(.17,.50,-.36),(-.15,.47,-.37)]),
 dict(name='clapShut',lean=.08,hands=[(.055,.49,-.38),(-.05,.48,-.38)]),
 dict(name='chin',lean=.20,hands=[(.03,.62,-.24),(-.10,.19,-.36)]),
 dict(name='standOpen',stand=1,lean=.03,hands=[(.19,.70,-.36),(-.17,.68,-.37)]),
 dict(name='standShut',stand=1,lean=.03,hands=[(.055,.70,-.40),(-.05,.69,-.40)]),
 dict(name='armsUp',stand=1,lean=-.03,hands=[(.36,1.38,-.10),(-.32,1.42,-.06)])]
STEP=.50 # the feet rest on the tread below the seat
def posed(v,W,ix,J,P):
    """Pose vertices with the 18 player bones. Origin: the seat under the hips."""
    M={};stand=P.get('stand')
    hip=J['pelvis'];seat=np.array([0,hip[1]-.105,0.])if not stand else np.array([0,STEP,0.])
    at=lambda p:p-seat
    tilt=rx(-P['lean']);turn=ry(P.get('twist',0));T=turn@tilt
    top=lambda p:T@(p-J['pelvis'])+at(J['pelvis'])
    for n in('spine','chest','neck','clavR','clavL','hips'):M[n]=(T,J['pelvis'],at(J['pelvis']))
    if not stand:M['hips']=(np.eye(3),J['pelvis'],at(J['pelvis']))
    for k,(s,S) in enumerate(((1,'R'),(-1,'L'))):
        a,b,w=J['sho'+S],J['elb'+S],J['wri'+S];A=top(a);t=np.array(P['hands'][k],float)
        l1,l2=np.linalg.norm(b-a),np.linalg.norm(w-b);d=t-A;D=min(np.linalg.norm(d),(l1+l2)*.985);u=unit(d);t=A+u*D
        pole=np.array([s*.75,-.65 if t[1]<A[1]+.2 else .1,.25]);pole=unit(pole-u*(pole@u))
        x=(l1*l1-l2*l2+D*D)/(2*D);E=A+u*x+pole*math.sqrt(max(0,l1*l1-x*x))
        U=arc(b-a,E-A);F=arc(w-b,t-E)
        M['delt'+S]=(arc(b-a,unit(E-A)*.75+unit(b-a)*.25),a,A);M['uarm'+S]=(U,a,A);M['farm'+S]=(F,b,E);M['wris'+S]=(F,b,E)
        h,q,f=J['hip'+S],J['kne'+S],J['ank'+S];H=at(h)
        if 'thigh' in P:
            Rt=arc(q-h,P['thigh'][k]);Q=H+Rt@(q-h);M['thigh'+S]=(Rt,h,H);M['shin'+S]=(arc(f-q,P['shin'][k]),q,Q)
        elif stand:
            for n in('thigh','shin'):M[n+S]=(np.eye(3),h,H)
        else:
            Rt=arc(q-h,[s*.24,-.10,-1]);Q=H+Rt@(q-h);M['thigh'+S]=(Rt,h,H);M['shin'+S]=(arc(f-q,[s*.02,-1,.10]),q,Q)
    o=np.zeros_like(v)
    for n,(R,p,q) in M.items():o+=W[:,ix[n]][:,None]*((v-p)@R.T+q)
    return o,top
def grown(v,f,n,offset):return v+n*np.asarray(offset)[:,None],f
def material(name,col):
    m=bpy.data.materials.new(name);m.use_nodes=True;t=m.node_tree;t.nodes.clear()
    d=t.nodes.new('ShaderNodeBsdfDiffuse');d.inputs[0].default_value=(*col,1);o=t.nodes.new('ShaderNodeOutputMaterial');t.links.new(d.outputs[0],o.inputs[0]);return m
def stage():
    look.scene();s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.samples=80;s.cycles.use_denoising=False;s.cycles.max_bounces=2
    s.render.film_transparent=True;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.view_settings.view_transform='Standard'
    w=s.world=bpy.data.worlds.new('w');w.use_nodes=True;t=w.node_tree;bg=t.nodes['Background']
    g=t.nodes.new('ShaderNodeTexGradient');c=t.nodes.new('ShaderNodeTexCoord');x=t.nodes.new('ShaderNodeSeparateXYZ');r=t.nodes.new('ShaderNodeMapRange')
    t.links.new(c.outputs['Generated'],x.inputs[0]);t.links.new(x.outputs['Z'],r.inputs[0]);r.inputs[1].default_value=-.5;r.inputs[2].default_value=1;r.inputs[3].default_value=.10;r.inputs[4].default_value=.95
    t.links.new(r.outputs[0],bg.inputs[1]);bg.inputs[0].default_value=(1,1,1,1)
    l=bpy.data.lights.new('key','SUN');l.energy=1.7;l.angle=.35;s.collection.objects.link(bpy.data.objects.new('key',l))
    c=bpy.data.cameras.new('c');c.type='ORTHO';s.camera=bpy.data.objects.new('c',c);s.collection.objects.link(s.camera)
    return dict(R=material('R',(.9,0,0)),G=material('G',(0,.9,0)),B=material('B',(0,0,.9)),K=material('K',(.0,.0,.0)),
        BK=material('BK',(0,0,.35)),GK=material('GK',(0,.42,0)))
def put(mats,v,f,m):
    o=look.add('m',v,f);o.data.materials.clear();o.data.materials.append(mats[m]);return o
def wipe():
    for o in list(bpy.data.objects):
        if o.type=='MESH':bpy.data.meshes.remove(o.data)
def shoot(yaw,mid,wide,px):
    s=bpy.context.scene;s.render.resolution_x=s.render.resolution_y=px;c=s.camera;c.data.ortho_scale=wide
    # The person faces -z in the game, +y in Blender. Positive yaw looks at the person's right side.
    a=math.radians(yaw);c.location=(math.sin(a)*4,math.cos(a)*4,mid+.15);c.rotation_euler=(math.radians(90-2.1),0,math.pi-a)
    bpy.data.objects['key'].rotation_euler=(math.radians(38),0,math.pi-a+.55)
    s.render.filepath=SP+'cell.png';bpy.ops.render.render(write_still=True);im=Image.open(SP+'cell.png').convert('RGBA');im.load();return im
def body(sex,bare=1.38):
    d,g=pickle.load(open(SP+sex+'.pkl','rb'));v=d['v'][:N];W=d['W'][:N];nm=d['names'];ix={n:i for i,n in enumerate(nm)}
    f=[tuple(q) for q,k in zip(d['f'],d['g']) if k=='body'];tree=cKDTree(v)
    n=C.normals(v,f) if hasattr(C,'normals') else normals(v,f)
    parts=[]
    c=np.array([v[list(q)].mean(0) for q in f]);leg=W[:,[ix[k] for k in('thighR','thighL','shinR','shinL','hips')]].sum(1);fl=np.array([leg[list(q)].mean() for q in f])
    arm=W[:,[ix[k+S] for k in('uarm','farm','wris','delt') for S in'RL']].sum(1);fa=np.array([arm[list(q)].mean() for q in f])
    w=d['w'];head=w['head'][:N]>.5;fh=np.array([head[list(q)].all() for q in f])
    low=(fl>.5)&(c[:,1]>.085);shoe=(fl>.5)&(c[:,1]<=.085)
    t=np.array([max(((c[i]-d['J']['elb'+S])@(d['J']['wri'+S]-d['J']['elb'+S]))/((d['J']['wri'+S]-d['J']['elb'+S])@(d['J']['wri'+S]-d['J']['elb'+S])) for S in(('R',)if c[i,0]>0 else('L',))) for i in range(len(f))])
    long=(fa>.4)&(t<.93) if sex=='female' else np.zeros(len(f),bool)
    skin=~low&~shoe&~fh&~long&(fa+(c[:,1]>bare)>.4)
    pick=lambda k:[q for q,z in zip(f,k) if z]
    loose=.012+.010*np.sin(v[:,1]*41+v[:,0]*17)*.4
    parts.append(('G',v,pick(skin),W));parts.append(('B',v+n*loose[:,None],pick(low),W));parts.append(('BK',v+n*.006,pick(shoe),W))
    if long.any():parts.append(('R',v+n*(.013+.004*np.sin(v[:,1]*63))[:,None],pick(long),W))
    sv,sf=g['shirt'];parts.append(('R',np.array(sv),[tuple(q) for q in sf],W[tree.query(np.array(sv))[1]]))
    if sex=='male':sv,sf=g['shorts'];parts.append(('B',np.array(sv),[tuple(q) for q in sf],W[tree.query(np.array(sv))[1]]))
    return dict(J=d['J'],ix=ix,parts=parts,d=d,n=n,f=f)
def normals(v,f):
    n=np.zeros_like(v)
    for q in f:
        a=np.cross(v[q[1]]-v[q[0]],v[q[2]]-v[q[0]]);n[list(q)]+=a
    return n/np.maximum(1e-9,np.linalg.norm(n,axis=1))[:,None]
def head_parts(k,B):
    """One of eight heads: hair, hats and glasses. Origin: the top of the neck."""
    if 1:
        sex='female' if k in(4,5,6) else 'male';b=B[sex];d=b['d'];v=d['v'][:N];w=d['w'];h=(w['head'][:N]>.35);f=[q for q in b['f'] if h[list(q)].all()]
        o=np.array(d['j']['head.head'])+[0,-.02,.02];p=v-o;n=b['n'];top=p[h][:,1].max();front=p[h][:,2].min();back=p[h][:,2].max();cz=(front+back)/2+.01
        parts=[('G',p,f)]
        q=lambda y:np.clip(y/top,0,1)
        # hairline: high over the forehead, down behind the ears
        fz=(p[:,2]-cz)/(back-cz) # -1 face .. 1 back
        line=np.where(fz<-.25,.80+.10*np.abs(p[:,0])/.07*-1,np.where(fz<.12,.80-.62*(fz+.25)/.37,.12 if k<4 or k==7 else .0))
        if k in(4,5,6):line=np.where((fz<.02)&(p[:,1]/top<.62),2,line)
        hair=h&(p[:,1]/top>line)
        hf=[r for r in f if hair[list(r)].all()]
        rng=np.random.default_rng(k);puff=[.010,.016,.009,.012,.022,.018,.024,.006][k]
        bump=puff*(1+.35*np.sin(p[:,0]*95+k)*np.sin(p[:,1]*80)+.25*np.sin(p[:,2]*120+2*k))
        hv=p+n*bump[:,None]
        if k!=7 or 1:parts.append(('B' if k!=7 else 'B',hv,hf))
        if k in(4,5): # long hair falls behind the shoulders
            sv=[];sf=[];m,r=15,9;L=-.17 if k==4 else -.07
            for i in range(r):
                y=top*.72+(L-top*.72)*i/(r-1);s=1.13+.10*math.sin(i*.6)-.12*(i/(r-1))**3
                for j in range(m):
                    a=(j/(m-1)*2-1)*(1.52-.30*i/(r-1));sv.append((math.sin(a)*.079*s,y,cz+.004+math.cos(a)*.098*s+.018*i/(r-1)+.003*math.sin(j*2.3)))
            for i in range(r-1):
                for j in range(m-1):e=i*m+j;sf.append((e,e+1,e+m+1,e+m))
            parts.append(('B',np.array(sv),sf))
        if k==6: # bun
            sv,sf=ball((0,top*.86,back+.018),.042);parts.append(('B',sv,sf))
        if k in(1,5): # sunglasses
            y=top*.44;x=np.linspace(-.066,.066,9);z=front+.022+3.4*x*x*2
            sv=[(a,y+s*.016*(1 if abs(a)>.008 else .4),c_-.012) for s in(1,-1) for a,c_ in zip(x,z)];parts.append(('K',np.array(sv),[(i,i+1,i+10,i+9) for i in range(8)]))
        if k in(2,): # cap
            cap=h&(p[:,1]/top>.60);parts.append(('R',p+n*.020,[r for r in f if cap[list(r)].all()]))
            sv=[];m=9
            for i in range(4):
                for j in range(m):a=(j/(m-1)*2-1)*1.15;r=.088+i*.026;sv.append((math.sin(a)*r*.92,top*.63-.012*i-.012*abs(math.sin(a)),cz-math.cos(a)*(r+.018)))
            parts.append(('R',np.array(sv),[(i*m+j,i*m+j+1,i*m+m+j+1,i*m+m+j) for i in range(3) for j in range(m-1)]))
        if k==3 or k==6 and False: # straw hat
            cap=h&(p[:,1]/top>.62);parts.append(('R',p+n*.024,[r for r in f if cap[list(r)].all()]))
            sv=[];m=28
            for i in range(4):
                for j in range(m):a=j/m*2*math.pi;r=.085+i*.031;sv.append((math.sin(a)*r,top*.64-.006*i+.008*math.cos(2*a)*i,cz+math.cos(a)*r*1.12))
            parts.append(('R',np.array(sv),[(i*m+j,i*m+(j+1)%m,i*m+m+(j+1)%m,i*m+m+j) for i in range(3) for j in range(m)]))
        # eyes, brows and mouth read as soft marks at this size
        for s in(-1,1):
            e=[r for r in d['f'] if False]
            sv,sf=ball((s*.031,top*.445,front+.030),.013,(1.25,.62,.7));parts.append(('K',sv,sf))
            sv,sf=ball((s*.033,top*.545,front+.022),.012,(1.7,.30,.8));parts.append(('BK',sv,sf))
        sv,sf=ball((0,top*.10,front+.022),.014,(1.6,.36,.8));parts.append(('GK',sv,sf))
        return parts
def heads(mats,B):
    out=[]
    for k in range(8):
        row=[];wipe()
        for m,a,b_ in head_parts(k,B):
            if len(b_):put(mats,a,b_,m)
        for y in HYAWS:row.append(shoot(y,.085,HWIDE,HEAD))
        out.append(row)
    return out
def ball(c,r,s=(1,1,1)):
    v=[];f=[];a,b=10,7
    for i in range(b):
        t=math.pi*(i+.02)/(b-1+.04)
        for j in range(a):u=2*math.pi*j/a;v.append((c[0]+r*s[0]*math.sin(t)*math.cos(u),c[1]+r*s[1]*math.cos(t),c[2]+r*s[2]*math.sin(t)*math.sin(u)))
    for i in range(b-1):
        for j in range(a):f.append((i*a+j,i*a+(j+1)%a,i*a+a+(j+1)%a,i*a+a+j))
    return np.array(v),f
def premultiply(im):
    a=np.asarray(im).astype(float);a[...,:3]*=a[...,3:]/255;return Image.fromarray(np.uint8(np.minimum(255,np.round(a/7.5)*7.5)),'RGBA')
if __name__=='__main__':
    mats=stage();B={s:body(s) for s in('male','female')};meta=dict(poses=[],wide=WIDE,headWide=HWIDE,headMid=.085)
    sheet=Image.new('RGBA',(CELL*8,CELL*8));hs=Image.new('RGBA',(HEAD*8,HEAD*8))
    for i,P in enumerate(POSES):
        mid=.72 if P['name']=='armsUp' else .62 if P.get('stand') else .27
        for si,sex in enumerate(('male','female')):
            b=B[sex];wipe()
            for m,v,f,W in b['parts']:o,top=posed(v,W,b['ix'],b['J'],P);put(mats,o,f,m)
            if si==0:hd=top(np.array(b['d']['j']['head.head'])+[0,-.02,.02]);meta['poses'].append([mid,round(float(hd[1]),3),round(float(-hd[2]),3)])
            for y,yaw in enumerate(YAWS):sheet.paste(shoot(yaw,mid,WIDE,CELL),((y+4*si)*CELL,i*CELL))
    for k,row in enumerate(heads(mats,B)):
        for y,im in enumerate(row):hs.paste(im,(k*HEAD,y*HEAD))
    sheet.save(SP+'crowd_body.png');hs.save(SP+'crowd_head.png')
    def enc(im):f=io.BytesIO();premultiply(im).save(f,'PNG',optimize=True);return base64.b64encode(f.getvalue()).decode()
    meta['body']=enc(sheet);meta['head']=enc(hs)
    (Path(__file__).resolve().parents[2]/'models/crowd.js').write_text('// Spectators baked by tools/human/crowd.py from MakeHuman data (CC0).\nwindow.CROWD='+json.dumps(meta,separators=(',',':'))+';\n')
    print(meta['poses'],len(meta['body']),len(meta['head']))
