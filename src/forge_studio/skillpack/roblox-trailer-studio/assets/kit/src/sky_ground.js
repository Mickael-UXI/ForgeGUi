import {T,V,C} from './util.js';
import {NOISE} from './vfx.js';
/* ---------- SKY: gradient + stars + moon/sun disc + clouds, driven by S.mood() ---------- */
export function makeSky(scene){
 const u={top:{value:new T.Color()},bot:{value:new T.Color()},moonD:{value:V(.12,.3,-1).normalize()},moonC:{value:new T.Color(1.25,1.4,1.7)},moonS:{value:.055},t:{value:0},stars:{value:1},cloudC:{value:new T.Color(0,0,0)},cloudK:{value:.75}};
 const sky=new T.Mesh(new T.SphereGeometry(330,32,20),new T.ShaderMaterial({side:T.BackSide,depthWrite:false,uniforms:u,
  vertexShader:`varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
  fragmentShader:NOISE+`varying vec3 d;uniform vec3 top,bot,moonD,moonC,cloudC;uniform float t,moonS,stars,cloudK;
   void main(){vec3 n=normalize(d);float h=clamp(n.y,0.,1.);vec3 c=mix(bot,top,pow(h,.55));vec2 q=n.xz/(max(n.y,0.)+.12);float cl=fbm(q*1.1+vec2(t*.02,0.));float md=acos(clamp(dot(n,moonD),-1.,1.));
    vec2 sp=floor(vec2(atan(n.x,n.z)*110.,n.y*170.));float st=step(.9965,hh(sp))*hh(sp+4.);c+=stars*st*vec3(.9,.95,1.2)*smoothstep(.05,.35,h)*(1.-smoothstep(.4,.6,cl));
    float m=smoothstep(moonS,moonS*.95,md);vec3 u=normalize(cross(moonD,vec3(0,1,0))),v=cross(u,moonD);vec2 mp=vec2(dot(n,u),dot(n,v))/moonS;float cr=fbm(mp*1.7+5.);c=mix(c,moonC*(.55+.7*cr*stars+.6*(1.-stars)),m);c+=moonC*(.16*exp(-md*5.)+.35*exp(-max(0.,md-moonS)*22.)*(1.-m));
    vec3 cc=dot(cloudC,vec3(1.))>.01?cloudC*(.75+.5*fbm(q*2.4+3.)):mix(bot*1.25,moonC*.12,exp(-md*3.));
    c=mix(c,cc,smoothstep(.45,.8,cl)*smoothstep(.02,.2,h)*cloudK);gl_FragColor=vec4(c,1.);}`}));
 sky.renderOrder=5;scene.add(sky);return sky}
/* ---------- GROUND: one shader, four styles. road = asphalt with lane paint, path = grass + dirt trail, tiles = stone slabs, plain = one material ---------- */
const STYLE={road:0,path:1,tiles:2,plain:3};
export function makeGround(scene,refl,o={}){
 const{style='path',a='#4f8f42',b='#6fb552',path='#8f6d47',wet=1,studs=false,lava=0,lavaC='#ff5a12',w=400,len=400}=o;
 const mat=new T.MeshPhongMaterial({color:'#ffffff',shininess:style==='road'?40:14,specular:style==='road'?0x444a55:0x1c1e22});
 const U={gA:{value:C(a)},gB:{value:C(b)},gP:{value:C(path)},uLava:{value:lava},uLavaC:{value:C(lavaC)}};
 mat.onBeforeCompile=sh=>{Object.assign(sh.uniforms,refl,U);
  sh.vertexShader=sh.vertexShader.replace('void main() {','varying vec3 vW;varying vec4 vRf;uniform mat4 texM;void main() {').replace('#include <project_vertex>','#include <project_vertex>\n vec4 w_=modelMatrix*vec4(transformed,1.);vW=w_.xyz;vRf=texM*w_;');
  const color={
   0:`diffuseColor.rgb=vec3(.042,.047,.06);float n1=fbm(vW.xz*.35),pud=smoothstep(.42,.62,n1)*uWet;diffuseColor.rgb*=.55+.8*n2;diffuseColor.rgb*=1.-.35*pud;
    float on=step(abs(vW.x),7.9);float da=step(abs(vW.x),.16)*step(.42,fract(vW.z/5.));float ed=step(abs(abs(vW.x)-7.2),.1);float cz=step(abs(vW.z-2.),2.)*step(.5,fract(vW.x/1.8))*step(abs(vW.x),7.);
    vec3 pc=mix(vec3(.75,.55,.12),vec3(.62),max(ed,cz));float pm=max(max(da*(1.-step(abs(vW.z-2.),2.6)),ed),cz)*on*(.45+.55*smoothstep(.3,.5,n2));diffuseColor.rgb=mix(diffuseColor.rgb,pc,pm*.85);
    float ck=smoothstep(.012,.0,abs(ns(vW.xz*.6+4.)-.5))*.6;diffuseColor.rgb*=1.-ck*(1.-pud);`,
   1:`float n1=fbm(vW.xz*.35+9.);float ex=abs(vW.x+(ns(vec2(vW.z*.22,3.))-.5)*2.);float pk=1.-smoothstep(5.0,6.4,ex+(n2-.5)*3.);float pud=smoothstep(.55,.72,n1)*uWet*pk;
    float bl=hh(floor(vW.xz*1.25))*.5+ns(vW.xz*.5)*.5;vec3 gr=mix(gA,gB,bl)*(.72+.5*n2);vec3 pt=gP*(.6+.75*n2);float pb=smoothstep(.62,.7,hh(floor(vW.xz*2.1+7.)))*.35;pt*=1.+pb;
    diffuseColor.rgb=mix(gr,pt,pk);diffuseColor.rgb*=1.-.3*pud;`,
   2:`float n1=fbm(vW.xz*.3+2.);float pud=smoothstep(.5,.68,n1)*uWet;vec2 q=vW.xz/3.;q.x+=.5*mod(floor(q.y),2.);vec2 f=abs(fract(q)-.5);float jn=smoothstep(.478,.462,max(f.x,f.y));float tn=hh(floor(q));
    diffuseColor.rgb=mix(gA,gB,tn)*(.65+.6*n2)*mix(.35,1.,jn);float hl=smoothstep(.462,.45,max(f.x,f.y));diffuseColor.rgb*=.9+.12*hl;float ck=smoothstep(.012,.0,abs(ns(vW.xz*.7+4.)-.5))*.5;diffuseColor.rgb*=1.-ck;`,
   3:`float n1=fbm(vW.xz*.35);float pud=smoothstep(.45,.65,n1)*uWet;diffuseColor.rgb=mix(gA,gB,fbm(vW.xz*.7))*(.7+.55*n2);`}[STYLE[style]];
  const stud=studs?`{vec2 sc=fract(vW.xz)-.5;float sd=length(sc);float fd=exp(-length(vViewPosition)*.035);float rg=smoothstep(.06,.0,abs(sd-.32));diffuseColor.rgb*=1.+fd*(rg*dot(sc/max(sd,.001),vec2(-.6,-.8))*.75+smoothstep(.33,.3,sd)*.10);}`:'';
  const crack=`float lk=uLava>0.?smoothstep(.055,.0,abs(ns(vW.xz*.32+4.)-.5))*smoothstep(6.,8.5,abs(vW.x)+ns(vW.xz)*2.):0.;`;
  sh.fragmentShader='varying vec3 vW;varying vec4 vRf;uniform sampler2D tRefl;uniform float uSeed,uWet,uLava;uniform vec3 gA,gB,gP,uLavaC;\n'+NOISE+sh.fragmentShader
   .replace('#include <color_fragment>',`#include <color_fragment>\n float n2=fbm(vW.xz*2.3);${color}${stud}${crack}`)
   .replace('#include <emissivemap_fragment>',`#include <emissivemap_fragment>
    vec2 hs=vec2(hh(mod(gl_FragCoord.xy,613.)+uSeed*13.7),hh(mod(gl_FragCoord.yx,587.)+uSeed*31.3))-.5;float rg=mix(.055,.006,pud);vec2 rp=vRf.xy/vRf.w+hs*vec2(rg*.6,rg*1.8)+(vec2(n2,ns(vW.xz*6.))-.5)*mix(.03,.006,pud);
    float fr=mix(${style==='road'?'.12':'.05'},1.,pow(1.-saturate(dot(normal,normalize(vViewPosition))),3.));totalEmissiveRadiance+=min(texture2D(tRefl,clamp(rp,0.002,.998)).rgb,vec3(6.))*fr*mix(${style==='road'?'.28':'.06'},.95,pud)*uWet;totalEmissiveRadiance+=uLavaC*lk*uLava*(1.6+1.2*n2);`)};
 const g=new T.Mesh(new T.PlaneGeometry(w,len),mat);g.rotation.x=-Math.PI/2;g.receiveShadow=true;g.userData.wet=wet;scene.add(g);return g}
