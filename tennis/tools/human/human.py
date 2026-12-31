import os,json,gzip,numpy as np
D=os.environ.get('MPFB2','data/mpfb2').rstrip('/')+'/'   # MakeHuman base mesh, targets, rigs
SP=os.environ.get('WORK','work').rstrip('/')+'/'          # intermediate files
os.makedirs(SP,exist_ok=True)
def base():
    v=[];f=[];g=None;vt=[];groups=[]
    for l in open(D+'3dobjs/base.obj'):
        if l.startswith('v '):v.append([float(x) for x in l.split()[1:4]])
        elif l.startswith('g '):g=l.split()[1]
        elif l.startswith('f '):f.append([int(p.split('/')[0])-1 for p in l.split()[1:]]);groups.append(g)
    return np.array(v),f,groups
def target(v,path,k):
    if abs(k)<1e-6:return
    for l in gzip.open(D+'targets/'+path+'.target.gz','rt'):
        p=l.split()
        if len(p)==4 and p[0].isdigit():v[int(p[0])]+=k*np.array([float(x) for x in p[1:]])
def person(sex='male',muscle=.8,weight=0.,extra=()):
    v,f,g=base()
    # age 25 "young", caucasian/asian/african equal mix so that no one group leads
    for e in ('caucasian','asian','african'):target(v,f'macrodetails/{e}-{sex}-young',1/3)
    M={'maxmuscle':max(0,muscle),'averagemuscle':1-abs(muscle),'minmuscle':max(0,-muscle)}
    W={'maxweight':max(0,weight),'averageweight':1-abs(weight),'minweight':max(0,-weight)}
    for m,a in M.items():
        for w,b in W.items():target(v,f'macrodetails/universal-{sex}-young-{m}-{w}',a*b)
    for p,k in extra:target(v,p,k)
    return v,f,g
def rig():return json.load(open(D+'rigs/standard/rig.game_engine.json'))
def weights():return json.load(open(D+'rigs/standard/weights.game_engine.json'))['weights']
