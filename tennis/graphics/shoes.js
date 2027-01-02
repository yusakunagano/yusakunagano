// テニスシューズ：足型の輪郭から、ソールの層、アッパー、履き口、タン、ひもを作る。
// 座標は m。+z がつま先、y は足首の少し下が0。+x が親指側（左右の足は鏡写し）。
// 接地の計算（motion.js の clearance）が使う靴底の高さ。
const SOLE_LINE=[[-.084,-.041],[-.072,-.0465],[-.055,-.0505],[-.02,-.0535],[.043,-.054],[.09,-.0515],[.114,-.047],[.128,-.043],[.146,-.035],[.158,-.027],[.168,-.018]];
const curveAt=(table,x)=>{
  let i=0;while(i<table.length-2&&x>table[i+1][0])i++;
  const [a,b]=table[i],[c,d]=table[i+1],t=Math.min(1,Math.max(0,(x-a)/(c-a)));
  // 前後の傾きも使って、節でカクつかない曲線にする。
  const m=k=>k<=0||k>=table.length-1?(table[Math.min(table.length-1,k+1)][1]-table[Math.max(0,k-1)][1])/(table[Math.min(table.length-1,k+1)][0]-table[Math.max(0,k-1)][0]):(table[k+1][1]-table[k-1][1])/(table[k+1][0]-table[k-1][0]);
  const h=c-a,t2=t*t,t3=t2*t;
  return (2*t3-3*t2+1)*b+(t3-2*t2+t)*h*m(i)+(3*t2-2*t3)*d+(t3-t2)*h*m(i+1);
};
// 上から見た足型。親指側は張り出しが前、小指側は後ろ寄り。土踏まずは内側だけくびれる。
const INNER=[[-.084,0],[-.080,.0165],[-.066,.0295],[-.04,.0345],[0,.0315],[.04,.0345],[.085,.0455],[.115,.0465],[.14,.0385],[.158,.0225],[.168,0]];
const OUTER=[[-.084,0],[-.080,.0165],[-.066,.0295],[-.04,.0345],[0,.0365],[.04,.0435],[.075,.0475],[.10,.0445],[.13,.0335],[.153,.0185],[.168,0]];
// 輪郭を一周する点。u=0 がかかと、.5 がつま先、前半が親指側。
function footprint(u){
  const s=u<.5?1:-1,t=u<.5?u*2:2-u*2;
  const z=.042-.126*Math.cos(Math.PI*t);
  return [s*Math.max(0,curveAt(s>0?INNER:OUTER,z))*(z<=-.0839||z>=.1679?0:1),z,s];
}
let shoeGeometry=null;
function buildShoe(){
  if(shoeGeometry)return shoeGeometry;
  const pos=[],tag=[],uv=[],idx=[],smooth=THREE.MathUtils.smoothstep,lerp=THREE.MathUtils.lerp,N=72;
  // kind: 0 アッパー 1 ミッドソール 2 アウトソール 3 ひも 4 内張り・タン 5 靴下
  const sheet=(rows,cols,kind,point,closed=false)=>{
    const base=pos.length/3;
    for(let j=0;j<=rows;j++)for(let i=0;i<=cols;i++){const p=point(i/cols,j/rows);pos.push(p[0],p[1],p[2]);tag.push(kind);uv.push(p[3]??i/cols,p[4]??j/rows);}
    for(let j=0;j<rows;j++)for(let i=0;i<cols;i++){const a=base+j*(cols+1)+i,b=a+1,c=a+cols+1,d=c+1;idx.push(a,b,c,b,d,c);}
  };
  const tube=(points,r,kind,sides=7)=>{
    const curve=new THREE.CatmullRomCurve3(points.map(p=>new V3(...p))),n=Math.max(6,points.length*4),f=curve.computeFrenetFrames(n,false);
    sheet(n,sides,kind,(i,j)=>{const k=Math.round(j*n),c=curve.getPoint(j),a=i*2*Math.PI,R=typeof r==='function'?r(j):r,v=c.addScaledVector(f.normals[k],Math.cos(a)*R).addScaledVector(f.binormals[k],Math.sin(a)*R);return [v.x,v.y,v.z];});
  };
  const out=(x,z,s,d)=>{ // 輪郭から外へ d だけ広げる
    const e=.002,mid=.03,l=Math.hypot(x,(z-mid)*.55)||1;return [x+d*x/l,z+d*(z-mid)*.55/l];
  };
  const rim=z=>curveAt(SOLE_LINE,z);
  const band=z=>.021+.007*(1-smooth(z,-.06,.05))-.004*smooth(z,.10,.165); // ミッドソールの厚み（かかとが厚い）
  // アウトソール：溝のある薄いゴム。つま先では前へ巻き上がる。
  sheet(3,N,2,(u,v)=>{const [x,z,s]=footprint(u),d=[-.004,.0012,.0022,.0016][Math.round(v*3)],[X,Z]=out(x,z,s,d);return [X,rim(z)+[0,.0004,.0032,.0062][Math.round(v*3)],Z,u,v];});
  sheet(1,N,2,(u,v)=>{const [x,z]=footprint(u),[X,Z]=out(x,z,1,-.004);return [X*v,rim(z),lerp(.04,Z,v),u,v];});
  // ミッドソール：まん中がふくらみ、上の縁で少しくびれる。
  sheet(8,N,1,(u,v)=>{
    const [x,z,s]=footprint(u),heel=1-smooth(z,-.07,-.01),d=.0014+.0042*Math.sin(Math.PI*Math.min(1,v*1.02))**.7+.0022*heel*(1-v)-.0012*v-.0016*Math.exp(-(((v-.56)/.07)**2)),[X,Z]=out(x,z,s,d);
    return [X,rim(z)+.0058+(band(z)-.0058)*v,Z,u,v];
  });
  // 履き口の輪。後ろは足首を囲み、前はひもの通る開口へ細く続く。
  const mouth=u=>{
    const t=u<.5?u*2:2-u*2,s=u<.5?1:-1,a=Math.PI*t,z=lerp(-.0705,.088,(1-Math.cos(a))/2);
    const wide=z<-.034?Math.sqrt(Math.max(0,1-(((z+.034)/.0365)**2)))*.0345:lerp(.0345,.0125,smooth(z,-.034,.036))*(z>.074?Math.sqrt(Math.max(0,1-(((z-.074)/.0141)**2))):1);
    const y=z<-.034?lerp(.046,.056,smooth(-z,.040,.0705)):lerp(.046,.0115,smooth(z,-.03,.088)*.55+.45*Math.min(1,Math.max(0,(z+.03)/.118)));
    return [s*wide,y,z];
  };
  // アッパー：ミッドソールの縁から履き口まで、つま先はふくらませて閉じる。
  const upper=(u,v)=>{
    const [x,z,s]=footprint(u),[bx,bz]=out(x,z,s,-.0012),by=rim(z)+band(z)-.002,[mx,my,mz]=mouth(u);
    const toe=smooth(z,.06,.15),heel=1-smooth(z,-.075,-.03);
    const rise=Math.sin(v*Math.PI/2),close=1-Math.cos(v*Math.PI/2);
    const ky=lerp(v,rise,lerp(.35,.92,toe)),kx=lerp(v*v*.55+v*.45,close,lerp(.55,.95,toe));
    let X=lerp(bx,mx,kx),Y=lerp(by,my,ky),Z=lerp(bz,mz,kx);
    // かかとのふくらみとアキレス腱側のくびれ。
    Z+=heel*(-.0032*Math.sin(Math.PI*v*.9)+.0055*Math.sin(Math.PI*Math.min(1,Math.max(0,(v-.45)/.5))));
    // 屈曲する所の浅いしわ。
    Y-=.0011*Math.exp(-(((Z-.096)/.004)**2))*smooth(v,.3,.8)+.0009*Math.exp(-(((Z-.108)/.004)**2))*smooth(v,.3,.8);
    return [X,Y,Z,u,v];
  };
  const upperAt=pos.length/3;
  sheet(18,N,0,upper);
  // 履き口の厚いパッドと内張り。
  sheet(7,N,4,(u,v)=>{
    const [x,y,z]=mouth(u),back=1-smooth(z,-.02,.03),r=lerp(.0016,.0044,back),a=Math.PI*(1-v*1.15),l=Math.hypot(x,z+.03)||1,ix=-x/l,iz=-(z+.03)/l;
    const c=r*(1+Math.cos(a)),h=r*Math.sin(a)*1.25-(v>.8?(v-.8)*.14*back:0);
    return [x+ix*c*(z>.03?.35:1),y+h,z+iz*c*(z>.03?.2:1),u,v];
  });
  // タン：甲に沿って起き、履き口の前から上へ出る。
  const tongueLine=t=>{const z=lerp(.090,.006,t),y=lerp(.0085,.0435,t)+.022*smooth(t,.62,1);return [y-.0005,z-.004*smooth(t,.8,1)];};
  sheet(14,12,4,(i,t)=>{const [y,z]=tongueLine(t),w=lerp(.0115,.0265,smooth(t,0,.8))*(1-.25*smooth(t,.9,1)**2),a=(i-.5)*2;return [a*w,y+.0055*Math.cos(a*1.35)-.0045-.006*a*a*smooth(t,.4,1),z-.006*a*a*smooth(t,.6,1),i,t];});
  sheet(14,12,4,(i,t)=>{const [y,z]=tongueLine(t),w=lerp(.0115,.0265,smooth(t,0,.8))*(1-.25*smooth(t,.9,1)**2),a=(.5-i)*2;return [a*w,y+.0055*Math.cos(a*1.35)-.0075-.006*a*a*smooth(t,.4,1),z-.006*a*a*smooth(t,.6,1)-.0035*smooth(t,.6,1),i,t];});
  // ひも：6段の編み上げ。左右の穴を交互に渡り、いちばん上で蝶結び。
  const hole=(k,s)=>{const z=lerp(.076,.016,k/5),t=(.090-z)/.084,[y]=tongueLine(Math.min(1,t));return [s*(lerp(.0135,.0265,k/5)),y+.0005+lerp(.001,-.0035,k/5),z];};
  for(let k=0;k<6;k++){
    const a=hole(k,1),b=hole(k,-1),m=(x,y,z)=>[x,y,z];
    if(k===0)tube([a,m(0,a[1]+.0062,a[2]+.0012),b],.00165,3);
    else for(const s of [1,-1]){const f=hole(k-1,s),t=hole(k,-s),mid=[(f[0]+t[0])/2,Math.max(f[1],t[1])+.0052+(s>0?.0016:0),(f[2]+t[2])/2];tube([f,[lerp(f[0],mid[0],.5),lerp(f[1],mid[1],.72),lerp(f[2],mid[2],.5)],mid,[lerp(mid[0],t[0],.5),lerp(t[1],mid[1],.72),lerp(mid[2],t[2],.5)],t],.00165,3);}
  }
  {
    const [,y,z]=hole(5,1),c=[0,y+.0085,z+.001];
    for(const s of [1,-1]){
      tube([c,[s*.012,c[1]+.0055,c[2]+.004],[s*.026,c[1]-.001,c[2]+.010],[s*.024,c[1]-.0045,c[2]+.016],[s*.010,c[1]-.0005,c[2]+.007],c],.0015,3);
      tube([c,[s*.009,c[1]+.001,c[2]+.011],[s*.017,c[1]-.0055,c[2]+.024],[s*.020,c[1]-.0125,c[2]+.033]],.0014,3);
    }
    tube([[-.0045,c[1],c[2]],[0,c[1]+.0026,c[2]],[.0045,c[1],c[2]]],.0031,3);
  }
  // 足首の靴下：すねの靴下の下端を包み、どの角度でもすき間を見せない。
  sheet(12,20,5,(i,j)=>{
    const a=i*2*Math.PI,e=lerp(-1.25,Math.PI/2,j),r=Math.cos(e),h=Math.sin(e);
    return [Math.sin(a)*r*.0335,.040+h*(h>0?.036:.046),-.034+Math.cos(a)*r*(.0365)+(h<0?.010*-h:0),i,j];
  });
  const g=new THREE.BufferGeometry();
  g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(uv,2));
  g.setAttribute('kind',new THREE.Float32BufferAttribute(tag,1));g.setIndex(idx);g.computeVertexNormals();
  // 一周の継ぎ目の法線をそろえる。
  {
    const P=g.attributes.position,M=g.attributes.normal,seen=new Map(),a=new V3(),b=new V3();
    for(let i=0;i<P.count;i++){const k=[tag[i],Math.round(P.getX(i)*2e4),Math.round(P.getY(i)*2e4),Math.round(P.getZ(i)*2e4)].join();if(seen.has(k)){const j=seen.get(k);a.fromBufferAttribute(M,i).add(b.fromBufferAttribute(M,j)).normalize();M.setXYZ(i,a.x,a.y,a.z);M.setXYZ(j,a.x,a.y,a.z);}else seen.set(k,i);}
  }
  // アッパーの面のつながりをなめらかに見せる（輪郭の節が光の縞にならないように）。
  {
    const M=g.attributes.normal,W1=N+1,R1=19,a=new V3(),b=new V3();
    for(let pass=0;pass<5;pass++){
      const old=M.array.slice();
      for(let j=0;j<R1;j++)for(let i=0;i<W1;i++){
        a.set(0,0,0);
        for(const [di,dj,w] of [[0,0,2],[1,0,1.5],[-1,0,1.5],[0,1,.7],[0,-1,.7]]){
          const x=((i+di)%N+N)%N,y=Math.min(R1-1,Math.max(0,j+dj));a.addScaledVector(b.fromArray(old,(upperAt+y*W1+x)*3),w);
        }
        a.normalize();M.setXYZ(upperAt+j*W1+i,a.x,a.y,a.z);
      }
    }
  }
  return shoeGeometry=g;
}
function shoeMaterial(accent,base='#f3f4f3'){
  const mat=new THREE.MeshStandardMaterial({color:'#ffffff',roughness:.6,metalness:0,side:THREE.DoubleSide});
  const trim={value:new THREE.Color(accent)},body={value:new THREE.Color(base)};
  mat.customProgramCacheKey=()=>'court-shoe';
  mat.onBeforeCompile=shader=>{
    shader.uniforms.trim=trim;shader.uniforms.body=body;
    shader.vertexShader='attribute float kind;varying float vKind;varying vec3 sp;varying vec2 su;\n'+shader.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nvKind=kind;sp=position;su=uv;');
    shader.fragmentShader='varying float vKind;varying vec3 sp;varying vec2 su;uniform vec3 trim,body;\n'+skinNoise+shader.fragmentShader.replace('#include <color_fragment>',`
      #include <color_fragment>
      float px=length(fwidth(sp)),fine=1.-smoothstep(.00025,.0007,px),middle=1.-smoothstep(.0012,.004,px);
      float rough=.6,bump=0.,dirt=skinTone(sp*90.)*.6+skinTone(sp*260.)*.4;
      float around=su.x<.5?su.x*2.:2.-su.x*2.;
      vec3 c=body;
      if(vKind<.5){ // アッパー：編み目、つま先の補強、かかとの芯、はとめの台、縫い目
        float v=su.y;
        float toeGuard=smoothstep(.0,.0016,sp.z-.118-.55*(.012-sp.y)*step(0.,.012-sp.y)*.35+abs(sp.x)*.10)*(1.-smoothstep(.52,.535,v));
        float heelCup=smoothstep(.0,.0016,-.040-sp.z+.35*(v-.5)*.06)*(1.-smoothstep(.80,.815,v));
        float eyelets=smoothstep(.835,.845,v)*smoothstep(-.012,-.009,sp.z);
        float saddle=smoothstep(.0,.0016,.0155-abs(sp.z-.030+.55*(sp.y-.0)))*(1.-eyelets);
        float panel=max(max(toeGuard,heelCup),eyelets);
        vec2 weave=vec2(around*330.,v*58.);
        float cellRow=mod(floor(weave.y),2.)*.5;
        float pit=(1.-smoothstep(.18,.36,length(fract(vec2(weave.x+cellRow,weave.y))-.5)))*(1.-panel);
        c*=mix(1.,.94,(1.-panel));
        c*=1.-.34*pit*fine-.07*(1.-fine)*(1.-panel);
        // 側面の2本線（服と同じ印）。
        float slant=sp.z-.020+.62*(sp.y+.004);
        float bars=max(1.-smoothstep(.0042,.0048,abs(slant)),1.-smoothstep(.0042,.0048,abs(slant-.0165)));
        bars*=smoothstep(.10,.13,v)*(1.-smoothstep(.70,.73,v));
        c=mix(c,trim,bars*.94);
        c=mix(c,trim,heelCup*smoothstep(.58,.60,v)*.94);
        c=mix(c,body*.985,panel*(1.-heelCup*step(.59,v))*(1.-bars));
        // 補強の縁の影と、2本の縫い目。
        float ev=abs(v-.525)*.06,eh=abs(v-.84)*.05;
        float stitch=(1.-smoothstep(.0004,.0009,abs(abs(eh-.0018)-.0006)))*step(-.010,sp.z);
        stitch=max(stitch,(1.-smoothstep(.0004,.0009,abs(sp.z+.0385-.021*(v-.5))))*step(v,.80));
        stitch*=step(.35,fract(su.x*230.));
        c*=1.-.28*stitch*fine;
        float lip=(1.-smoothstep(0.,.022,abs(v-.837)))*step(-.011,sp.z)*.16;
        c*=1.-lip;
        bump=(-pit*.00035+panel*.0006+bars*.0003-stitch*.0002)*fine;
        rough=mix(.86,.46,max(panel,bars));
        // 下ほどコートの汚れが付く。
        c*=1.-(.10+.16*dirt)*(1.-smoothstep(.0,.30,v));
        c*=mix(.72,1.,smoothstep(0.,.07,v));
      }else if(vKind<1.5){ // ミッドソール
        float line=1.-smoothstep(.010,.030,abs(su.y-.56));
        float bubble=smoothstep(.0,.002,-.030-sp.z)*smoothstep(.16,.2,su.y)*(1.-smoothstep(.42,.46,su.y));
        c=vec3(.93,.93,.92)*(1.-.22*line);
        c=mix(c,trim*.9,bubble*.92);
        c*=1.-(.06+.20*dirt)*(1.-smoothstep(.0,.8,su.y));
        bump=-line*.0005*middle;rough=.58;
      }else if(vKind<2.5){ // アウトソール：杉あや模様
        float zig=abs(fract(sp.x*85.)-.5),herring=step(.5,fract(sp.z*150.+zig*1.5));
        c=vec3(.15,.155,.165)*(1.-.45*herring*middle*step(su.y,.99));c=mix(c,vec3(.30,.27,.24),.35*dirt);rough=.93;
      }else if(vKind<3.5){ // ひも
        c=vec3(.95,.95,.94)*(.90+.10*sin(su.y*210.+su.x*6.28)*fine);rough=.9;
      }else if(vKind<4.5){ // 内張りとタン
        c=mix(body*.86,trim*.55,.18);c*=.88+.12*sin(su.x*520.)*fine;rough=.95;
        c*=mix(.55,1.,smoothstep(-.004,.030,sp.y));
      }else{ // 靴下
        c=vec3(.935)*(.94+.06*sin(su.x*175.)*fine);rough=.95;
        c*=mix(.60,1.,smoothstep(.030,.052,sp.y));
      }
      diffuseColor.rgb=c;
    `).replace('#include <roughnessmap_fragment>','float roughnessFactor=rough;')
      .replace('#include <normal_fragment_maps>','#include <normal_fragment_maps>\n'+bumpNormal('bump','1.0'));
  };
  return mat;
}
function setShoeModel(holder,p){
  while(holder.children.length)holder.remove(holder.children[0]);
  const shoe=new THREE.Mesh(buildShoe(),shoeMaterial(p.team===0?'#2459b8':'#c23a2c'));
  shoe.castShadow=shoe.receiveShadow=true;shoe.name='shoe';holder.add(shoe);holder.userData.mesh=shoe;
}
