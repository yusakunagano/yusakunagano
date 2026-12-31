import human as h,numpy as np,json
def joints(v):
    r=h.rig();vg=json.load(open(h.D+'mesh_metadata/basemesh_vertex_groups.json'))
    out={}
    for n,b in r.items():
        for e in ('head','tail'):
            s=b[e]
            if s['strategy']=='CUBE':
                idx=[i for a,c in vg[s['cube_name']] for i in range(a,c+1)]
            elif s['strategy']=='MEAN':idx=s['vertex_indices']
            else:idx=[s['vertex_index']]
            out[n+'.'+e]=v[idx].mean(0)
    return out
if __name__=='__main__':
    for sex,m in (('male',.85),('female',.45)):
        v,f,g=h.person(sex,m,0)
        s=v[:13380];lo=s[:,1].min();H=s[:,1].max()-lo
        j=joints(v);print(sex,H)
        k=1.72/H
        for n in ('pelvis.head','spine_01.head','spine_02.head','spine_03.head','neck_01.head','head.head','head.tail','clavicle_r.head','upperarm_r.head','lowerarm_r.head','hand_r.head','middle_01_r.head','middle_03_r.tail','thigh_r.head','calf_r.head','foot_r.head','ball_r.head'):
            p=(j[n]-[0,lo,0])*k;print(' ',n,p.round(3))
        print('chin y',[(j['head.head'][1]-lo)*k])
