# 線審・主審・ボールパーソン。選手と同じ人体データを、座る・ひざをつく・立つ姿勢で固めて models/staff.js に書き出す。
import json,base64,numpy as np,bpy
from pathlib import Path
import look,cloth as C
from crowd import body,head_parts,posed
from post import decimate,normals,ao,tri,compact
# material numbers: 0 top, 1 skin, 2 trousers, 3 shoes, 4 cap, 5 hair, 6 dark, 7 lips
CODE=dict(R=0,G=1,B=2,BK=3);HEADCODE=dict(R=4,G=1,B=5,K=6,BK=5,GK=7)
FIGURES=dict(
 judge=dict(sex='male',head=2,up=.46,lean=.36,hands=[(.19,.14,-.47),(-.19,.14,-.47)]),
 umpire=dict(sex='male',head=3,up=0,lean=.03,hands=[(.10,.21,-.33),(-.12,.21,-.34)]),
 kneel=dict(sex='female',head=2,up=.49,lean=.16,hands=[(.03,.12,-.42),(-.10,.12,-.45)],thigh=[(.10,-1,-.10),(-.16,-.16,-1)],shin=[(.02,-.12,1),(0,-1,.04)],drop=.105),
 stand=dict(sex='male',head=2,up=0,stand=1,lean=.02,hands=[(.05,.42,.17),(-.05,.45,.18)],floor=1))
COUNT=dict(R=430,G=250,B=300,BK=110);HCOUNT=dict(R=150,G=330,B=170,K=40,BK=24,GK=16) # vertices
if __name__=='__main__':
    look.scene();B={s:body(s,1.27) for s in('male','female')};out={}
    for name,P in FIGURES.items():
        b=B[P['sex']];parts=[]
        for m,v,f,W in b['parts']:
            v=np.array(v);v,f,W=compact(v,f,W);o,top=posed(v,W,b['ix'],b['J'],P)
            if m=='BK': # toes become a trainer: swell, melt together, stand on a flat sole
                A,_=C.adj(len(o),f)
                for _ in range(24):o=.35*o+.65*(A@o)
                o=o+normals(o,f)*.013
                for s_ in(1,-1):
                    k=o[:,0]*s_>0
                    if k.any() and name!='kneel':y=o[k][:,1].min()+.006;o[k,1]=np.maximum(o[k,1],y)
            if len(v)>COUNT[m]:dv,df=decimate(o,f,COUNT[m])
            else:dv,df=o,f
            parts.append(dict(v=dv,f=df,code=CODE[m]))
        J=np.array(b['d']['j']['head.head'])+[0,-.02,.02];hd=top(J)
        first=True
        for m,v,f in head_parts(P['head'],B):
            if not len(f):continue
            if m=='R' and first: # a cap with a clean lower edge
                first=False;b=B['male'];sk=b['d']['w']['head'][:len(v)]>.35;top_=v[sk][:,1].max();n_=b['n']
                q=[t for t in b['f'] if (sk[list(t)]&(v[list(t)][:,1]>top_*.40)).all()];cv,cf=compact(np.array(v)+n_*.004,q)[:2]
                ob=C.mesh('cap',cv,cf);C.setv(ob,C.taubin(cv,cf,6));z0=(cv[:,2].min()+cv[:,2].max())/2;C.clip(ob,lambda p:top_*.60-.10*(p[:,2]-z0)-p[:,1]);v,f=C.back(ob),C.faces(ob)
            v,f=compact(np.array(v),f)[:2]
            if len(v)>HCOUNT[m]:v,f=decimate(v,f,HCOUNT[m])
            parts.append(dict(v=v+hd,f=f,code=HEADCODE[m]))
        for p in parts:p['n']=normals(p['v'],p['f'])
        ao(parts,40)
        # the seat is the origin of a pose; move the figure onto the floor
        low=min(p['v'][:,1].min() for p in parts);shift=-low if name!='umpire' else 0
        V=np.vstack([p['v'] for p in parts])+[0,shift,0];Nn=np.vstack([p['n'] for p in parts]);sh=np.concatenate([.34+.66*p['ao'] for p in parts]);code=np.concatenate([np.full(len(p['v']),p['code']) for p in parts])
        ix=[];o=0
        for p in parts:ix.append(tri(p['f'])+o);o+=len(p['v'])
        ix=np.vstack(ix);q=np.round((V+[1,.8,1])/2.8*65535).clip(0,65535).astype('<u2')
        blob=q.T.tobytes()+np.round(Nn*127).astype('i1').T.tobytes()+np.stack([np.clip(sh*255,0,255),code],0).astype('u1').tobytes()
        if len(blob)%2:blob+=b'\0'
        out[name]=dict(n=len(V),t=len(ix),data=base64.b64encode(blob+ix.astype('<u2').tobytes()).decode());print(name,len(V),len(ix),round(shift,3))
    (Path(__file__).resolve().parents[2]/'models/staff.js').write_text('// Umpire, line judges and ball crew. Built by tools/human/staff.py from MakeHuman data (CC0).\nwindow.STAFF_MESH='+json.dumps(out,separators=(',',':'))+';\n')
