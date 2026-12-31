// 光の計算：見た目の色（sRGB）を実際の光の量に直してから照らし、最後にフィルム調のカーブで画面の色へ戻す。
// 各素材の模様はこれまでの色のまま書けるように、共通のシェーダー部品だけを差し替える。
THREE.ShaderChunk.lights_physical_fragment=`
  diffuseColor.rgb=pow(max(diffuseColor.rgb,0.),vec3(2.2));
  totalEmissiveRadiance=pow(max(totalEmissiveRadiance,0.),vec3(2.2));
`+THREE.ShaderChunk.lights_physical_fragment;
THREE.ShaderChunk.encodings_fragment=`
  #ifdef STANDARD
    vec3 film=max(gl_FragColor.rgb,0.)*.92;
    film=clamp(film*(2.51*film+.03)/(film*(2.43*film+.59)+.14),0.,1.);
    film=mix(vec3(dot(film,vec3(.25,.65,.1))),film,.88);
    gl_FragColor.rgb=pow(film,vec3(1./2.2));
  #endif
`+THREE.ShaderChunk.encodings_fragment;

const M = (color, opt = {}) => new THREE.MeshStandardMaterial(Object.assign({ color, roughness: 0.75, metalness: 0 }, opt));

// ライト：空からの光、影を作る主光、反対側からの照明
const skyLight=new THREE.HemisphereLight('#ffffff','#888888',1);
const rimLight=new THREE.DirectionalLight('#ffffff',1);
const sun = new THREE.DirectionalLight('#ffffff', 1);
scene.add(skyLight,rimLight,sun);
// ナイトセッションでは反対側の照明も選手の影を落とす。手前の選手のまわりだけを描いて軽くする。
rimLight.shadow.mapSize.set(1024,1024);
Object.assign(rimLight.shadow.camera,{left:-3.4,right:3.4,top:3.4,bottom:-3.4,near:1,far:60});
rimLight.shadow.bias=-.0004;rimLight.shadow.normalBias=.015;
scene.add(rimLight.target);
function aimSecondShadow(player){
  if(!rimLight.castShadow||!player)return;
  const target=rimLight.target.position;
  rimLight.position.sub(target);target.set(player.x,.6,player.y);rimLight.position.add(target);
}
sun.castShadow = true;
const shadowSize=Math.min(renderer.capabilities.maxTextureSize,innerWidth<700?2048:3072);
sun.shadow.mapSize.set(shadowSize,shadowSize);
Object.assign(sun.shadow.camera, { left:-19,right:19,top:19,bottom:-19, near: 1, far: 110 });
sun.shadow.bias=-.00012;
sun.shadow.normalBias=.012;

// 会場ごとの時間帯。ハードはナイトセッション、クレーは夕方、芝は晴れた午後。
const MOODS={
  hard:{sky:'night',fog:['#0a1220',46,150],hemi:['#c3d0ee','#6c7f92',.5],
    key:['#fff1dc',1.5,17,17,-11],rim:['#e2ecff',.72,-15,13,17]},
  clay:{sky:'dusk',fog:['#c7bfcb',60,170],hemi:['#d6d6ec','#a8786a',.9],
    key:['#ffdcb8',1.45,-20,12.5,7],rim:['#b9c8f5',.55,14,10,-14]},
  grass:{sky:'day',fog:['#cfe3f2',70,140],hemi:['#cfe2ff','#8f9a72',.7],
    key:['#fff1d6',1.95,-15,23,9],rim:['#c0dbff',.4,6,4,-9]}
};
// 描画が遅い端末では、解像度→2つ目の影の順に軽くする。効果がなければ（省電力の30fps制限など）元に戻す。
const frameGuard={time:0,frames:0,level:0,before:0,light:false,off:false};
function guardFrameRate(){
  const g=frameGuard;
  if(g.off||VIEWER||replay||state==='menu'||state==='over'||document.hidden){g.time=g.frames=0;return;}
  g.time+=frameDt;
  if(++g.frames<100)return;
  const mean=g.time/g.frames;g.time=g.frames=0;
  const ratios=[2,1.5,1.2].map(r=>Math.min(r,devicePixelRatio||1));
  const apply=()=>{renderer.setPixelRatio(ratios[Math.min(g.level,2)]);renderer.setSize(cv.clientWidth,cv.clientHeight,false);};
  if(g.before&&mean>g.before*.92){g.level--;apply();g.off=true;return;}
  if(mean<.023){g.before=0;return;}
  if(g.level<2){g.before=mean;g.level++;apply();}
  else{g.light=g.off=true;rimLight.castShadow=false;}
}
function setMood(kind){
  const mood=MOODS[kind];
  setSky(mood.sky);
  rimLight.castShadow=kind==='hard'&&!frameGuard.light;
  scene.fog.color.set(mood.fog[0]);scene.fog.near=mood.fog[1];scene.fog.far=mood.fog[2];
  const hue=(target,hex)=>target.set(hex).convertGammaToLinear(2.2);
  hue(skyLight.color,mood.hemi[0]);hue(skyLight.groundColor,mood.hemi[1]);skyLight.intensity=mood.hemi[2];
  for(const [light,[color,power,x,y,z]] of [[sun,mood.key],[rimLight,mood.rim]]){
    hue(light.color,color);light.intensity=power;
    light.position.set(x,y,z).add(light.target.position);
  }
}
