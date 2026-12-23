import {T,halton,clamp,V} from './util.js';
import {FullScreenQuad} from 'three/examples/jsm/postprocessing/Pass.js';
const VS=`varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}`;
const mk=(fs,u,o={})=>new T.ShaderMaterial({vertexShader:VS,fragmentShader:`varying vec2 vUv;\n`+fs,uniforms:u,depthTest:false,depthWrite:false,...o});
/* Offline renderer. frame() accumulates N jittered sub-frames (AA + motion blur + soft shadows + DOF),
 * then runs bloom, anamorphic streak, ACES, chromatic aberration, zoom blur, grain and the 2D text overlay.
 * Post params a shot may return: dof focus exp0 bloom th streak sat con vig ca flash flashC fade zoomB[x,y,k] tint lift bars grain ao refl text(g,W,H,t) */
export class Engine{
 constructor(W,H){
  this.W=W;this.H=H;const Q=Math.max(W,H)>=1900?2/3:1;const IW=this.IW=Math.round(W*Q),IH=this.IH=Math.round(H*Q);
  const r=this.r=new T.WebGLRenderer({antialias:false,preserveDrawingBuffer:true,powerPreference:'high-performance'});
  r.setPixelRatio(1);r.setSize(W,H,false);r.shadowMap.enabled=true;r.shadowMap.type=T.BasicShadowMap;r.toneMapping=T.NoToneMapping;r.outputColorSpace=T.LinearSRGBColorSpace;r.autoClear=true;r.info.autoReset=true;
  r.clippingPlanes=[new T.Plane(V(0,1,0),1e4)];
  document.body.appendChild(r.domElement);
  const hf={type:T.HalfFloatType,minFilter:T.LinearFilter,magFilter:T.LinearFilter};
  this.rtS=new T.WebGLRenderTarget(IW,IH,{...hf,depthTexture:new T.DepthTexture(IW,IH,T.UnsignedIntType)});
  this.rtR=new T.WebGLRenderTarget(IW>>1,IH>>1,hf);
  this.rtA=new T.WebGLRenderTarget(W,H,{...hf,type:T.FloatType,depthBuffer:false});
  this.mips=[];for(let i=1;i<=6;i++)this.mips.push([0,1].map(()=>new T.WebGLRenderTarget(Math.max(2,W>>i),Math.max(2,H>>i),{...hf,depthBuffer:false})));
  this.q=new FullScreenQuad();
  this.mAcc=mk(`uniform sampler2D tC,tD;uniform vec2 jt;uniform float w,near,far,seed,ao;uniform vec2 res;uniform mat4 P,iP;
   // snap to depth texel centres: at 2/3 resolution every third row lands on a texel edge and gave dark scan lines
   vec3 vp(vec2 u){u=(floor(u*res+1e-3)+.5)/res;float d=texture2D(tD,u).x;vec4 p=iP*vec4(vec3(u,d)*2.-1.,1.);return p.xyz/p.w;}
   float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+seed*7.13)*43758.5453);}
   void main(){vec3 c=min(texture2D(tC,vUv-jt).rgb,vec3(60.));c=max(c,vec3(0.));
    vec3 p=vp(vUv);float o=0.;
    if(ao>0.&&-p.z<90.){vec2 e=1./res;vec3 r=vp(vUv+vec2(e.x,0.))-p,l=p-vp(vUv-vec2(e.x,0.)),u=vp(vUv+vec2(0.,e.y))-p,d=p-vp(vUv-vec2(0.,e.y));
     vec3 dx=abs(r.z)<abs(l.z)?r:l,dy=abs(u.z)<abs(d.z)?u:d;vec3 n=normalize(cross(dx,dy));
     float a0=h(gl_FragCoord.xy)*6.283;float rad=.85;
     for(int i=0;i<6;i++){float fi=(float(i)+h(gl_FragCoord.yx+3.))/6.;float a=a0+float(i)*2.4;vec2 off=vec2(cos(a),sin(a))*fi*rad*P[1][1]*.5/-p.z*vec2(res.y/res.x,1.);
      vec3 s=vp(vUv+off)-p;float ds=length(s);o+=max(0.,dot(n,s)/(ds+.001)-.12)*smoothstep(rad*1.6,0.,ds);}
     o=1.-clamp(o/6.*2.6*ao,0.,.85);o=mix(o,1.,smoothstep(40.,90.,-p.z));}else o=1.;
    gl_FragColor=vec4(c*o*w,1.);}`,
   {tC:{value:null},tD:{value:null},jt:{value:new T.Vector2()},w:{value:1},near:{value:.1},far:{value:100},seed:{value:0},ao:{value:1},res:{value:new T.Vector2(IW,IH)},P:{value:new T.Matrix4()},iP:{value:new T.Matrix4()}},{blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneFactor,blendEquation:T.AddEquation,transparent:true});
  this.mDown=mk(`uniform sampler2D t;uniform vec2 e;uniform float th;void main(){vec3 c=texture2D(t,vUv).rgb*4.;c+=texture2D(t,vUv+e*vec2(1.,1.)).rgb+texture2D(t,vUv+e*vec2(-1.,1.)).rgb+texture2D(t,vUv+e*vec2(1.,-1.)).rgb+texture2D(t,vUv+e*vec2(-1.,-1.)).rgb;c/=8.;
    if(th>0.){float l=max(c.r,max(c.g,c.b));c*=smoothstep(th*.6,th*1.8,l);c=min(c,vec3(14.));}gl_FragColor=vec4(c,1.);}`,{t:{value:null},e:{value:new T.Vector2()},th:{value:0}});
  this.mUp=mk(`uniform sampler2D t,b;uniform vec2 e;uniform float k;void main(){vec3 c=vec3(0.);
    c+=texture2D(t,vUv+e*vec2(-1.,0.)).rgb*2.+texture2D(t,vUv+e*vec2(1.,0.)).rgb*2.+texture2D(t,vUv+e*vec2(0.,1.)).rgb*2.+texture2D(t,vUv+e*vec2(0.,-1.)).rgb*2.;
    c+=texture2D(t,vUv+e).rgb+texture2D(t,vUv-e).rgb+texture2D(t,vUv+e*vec2(-1.,1.)).rgb+texture2D(t,vUv+e*vec2(1.,-1.)).rgb+texture2D(t,vUv).rgb*4.;
    gl_FragColor=vec4(texture2D(b,vUv).rgb+c/16.*k,1.);}`,{t:{value:null},b:{value:null},e:{value:new T.Vector2()},k:{value:1}});
  this.mStreak=mk(`uniform sampler2D t;uniform float e;void main(){vec3 c=vec3(0.);float s=0.;for(int i=-14;i<=14;i++){float w=exp(-abs(float(i))*.17);c+=texture2D(t,vUv+vec2(float(i)*e,0.)).rgb*w;s+=w;}gl_FragColor=vec4(c/s,1.);}`,{t:{value:null},e:{value:0}});
  this.ov=document.createElement('canvas');this.ov.width=W;this.ov.height=H;this.g=this.ov.getContext('2d');
  this.tOv=new T.CanvasTexture(this.ov);this.tOv.minFilter=T.LinearFilter;this.tOv.generateMipmaps=false;this.tOv.premultiplyAlpha=true;
  this.mFin=mk(`uniform sampler2D tC,tB,tS,tO;uniform float bloom,streak,exp0,sat,con,vig,ca,flash,fade,seed,bars,grain,ovA;uniform vec3 tint,lift,flashC,zoomB;uniform vec2 res;
   float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+seed)*43758.5453);}
   vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
   vec3 S(vec2 u){vec2 d=(u-.5);float a=ca*dot(d,d);vec3 c;c.r=texture2D(tC,u-d*a).r;c.g=texture2D(tC,u).g;c.b=texture2D(tC,u+d*a).b;return c;}
   void main(){vec3 c;if(zoomB.z>0.){c=vec3(0.);for(int i=0;i<12;i++){float k=(float(i)+h(gl_FragCoord.xy))/12.;c+=S(mix(vUv,zoomB.xy,k*zoomB.z));}c/=12.;}else c=S(vUv);
    c+=texture2D(tB,vUv).rgb*bloom+texture2D(tS,vUv).rgb*streak*vec3(.6,.8,1.2);
    vec2 d=vUv-.5;c*=1.-vig*smoothstep(.15,.95,length(d*vec2(1.,.8))*1.45);
    c*=exp0*tint;c=aces(c);c=pow(c,vec3(1./2.2));
    c=mix(vec3(dot(c,vec3(.3,.59,.11))),c,sat);c=(c-.5)*con+.5;c+=lift*(1.-c);
    c+=(h(gl_FragCoord.xy)-.5)*grain;
    c=mix(c,flashC,flash);c*=1.-fade;
    float b=step(vUv.y,bars)+step(1.-bars,vUv.y);c*=1.-min(b,1.);
    vec4 o=texture2D(tO,vUv);c=c*(1.-o.a*ovA)+o.rgb*ovA;
    gl_FragColor=vec4(clamp(c,0.,1.),1.);}`,
   {tC:{value:this.rtA.texture},tB:{value:null},tS:{value:null},tO:{value:this.tOv},bloom:{value:.9},streak:{value:.15},exp0:{value:1},sat:{value:1.1},con:{value:1.08},vig:{value:.6},ca:{value:.02},flash:{value:0},fade:{value:0},seed:{value:0},bars:{value:0},grain:{value:.035},ovA:{value:1},tint:{value:new T.Color(1,1,1)},lift:{value:new T.Color(0,0,0)},flashC:{value:new T.Color(1,1,1)},zoomB:{value:V(.5,.5,0)},res:{value:new T.Vector2(W,H)}});
  this.vc=new T.PerspectiveCamera();this.texM=new T.Matrix4();
  this.reflU={tRefl:{value:this.rtR.texture},texM:{value:this.texM},uSeed:{value:0},uWet:{value:1}};
 }
 pass(m,rt){this.q.material=m;this.r.setRenderTarget(rt);this.q.render(this.r)}
 reflect(scene,cam,hide){
  const v=this.vc,p=V(),f=V(),u=V();cam.updateMatrixWorld();cam.getWorldPosition(p);
  f.set(0,0,-1).transformDirection(cam.matrixWorld);u.set(0,1,0).transformDirection(cam.matrixWorld);
  v.position.set(p.x,-p.y,p.z);v.up.set(u.x,-u.y,u.z);
  v.lookAt(p.x+f.x,-(p.y+f.y),p.z+f.z);v.near=cam.near;v.far=cam.far;v.projectionMatrix.copy(cam.projectionMatrix);v.projectionMatrixInverse.copy(cam.projectionMatrixInverse);v.updateMatrixWorld();v.matrixWorldInverse.copy(v.matrixWorld).invert();
  this.texM.set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1).multiply(v.projectionMatrix).multiply(v.matrixWorldInverse);
  hide.forEach(o=>{o._v=o.visible;o.visible=false});this.r.clippingPlanes[0].constant=-.02;
  if(this.onRefl)this.onRefl(1);this.r.setRenderTarget(this.rtR);this.r.clear();this.r.render(scene,v);if(this.onRefl)this.onRefl(0);
  this.r.clippingPlanes[0].constant=1e4;hide.forEach(o=>o.visible=o._v);
 }
 /* update(t) must be a pure function of t; returns shot params */
 frame(scene,cam,t,fps,N,update,hide,lights){
  const r=this.r;r.setRenderTarget(this.rtA);r.setClearColor(0,0);r.clear();let p;
  for(let k=0;k<N;k++){
   const tt=t+(N>1?((k+.5)/N)*.55/fps:0);
   cam.clearViewOffset();p=update(tt,k);
   const jx=halton(k+1,2)-.5,jy=halton(k+1,3)-.5;
   if(p.dof){const a=halton(k+1,2)*6.283,R=Math.sqrt(halton(k+1,3))*Math.min(p.dof,1.15*Math.sqrt(N)*2*Math.tan(cam.fov*Math.PI/360)*p.focus/this.H);/* blur radius capped to what N samples can fill, else edges show as copies */const fwd=V(0,0,-1).applyQuaternion(cam.quaternion),rt=V(1,0,0).applyQuaternion(cam.quaternion),up=V(0,1,0).applyQuaternion(cam.quaternion);const foc=cam.position.clone().addScaledVector(fwd,p.focus);cam.position.addScaledVector(rt,Math.cos(a)*R).addScaledVector(up,Math.sin(a)*R);const upv=up.clone();cam.up.copy(upv);cam.lookAt(foc);cam.up.set(0,1,0);}
   cam.setViewOffset(this.IW,this.IH,jx,jy,this.IW,this.IH);cam.updateProjectionMatrix();cam.updateMatrixWorld();
   lights.forEach((l,i)=>{const R=(l.userData.soft||0);l.position.x+=(halton(k+1,2)-.5)*R;l.position.z+=(halton(k+1,3)-.5)*R;l.updateMatrixWorld()});
   this.reflU.uSeed.value=k*1.37+.1;
   r.setClearColor(0,1);
   if(p.refl!==false){this.reflect(scene,cam,hide);r.shadowMap.autoUpdate=false}
   r.setRenderTarget(this.rtS);r.clear();r.render(scene,cam);r.shadowMap.autoUpdate=true;
   const u=this.mAcc.uniforms;u.tC.value=this.rtS.texture;u.tD.value=this.rtS.depthTexture;u.w.value=1/N;u.jt.value.set(jx/this.IW,-jy/this.IH);u.seed.value=k;u.ao.value=p.ao??1;u.P.value.copy(cam.projectionMatrix);u.iP.value.copy(cam.projectionMatrixInverse);
   r.autoClear=false;this.pass(this.mAcc,this.rtA);r.autoClear=true;
  }
  // bloom
  let src=this.rtA.texture,sw=this.W,sh=this.H;const d=this.mDown.uniforms;
  this.mips.forEach(([a],i)=>{d.t.value=src;d.e.value.set(1/sw,1/sh);d.th.value=i===0?(p.th??.9):0;this.pass(this.mDown,a);src=a.texture;sw=a.width;sh=a.height});
  const up=this.mUp.uniforms;let hi=this.mips[5][0];
  for(let i=4;i>=0;i--){const o=this.mips[i][1];up.t.value=hi.texture;up.b.value=this.mips[i][0].texture;up.e.value.set(1/hi.width,1/hi.height);up.k.value=1.05;this.pass(this.mUp,o);hi=o}
  this.mStreak.uniforms.t.value=this.mips[2][0].texture;this.mStreak.uniforms.e.value=.012;this.pass(this.mStreak,this.mips[2][1].texture?this.sk||(this.sk=this.mips[2][1].clone()):null);
  const f=this.mFin.uniforms;f.tB.value=hi.texture;f.tS.value=this.sk.texture;f.seed.value=(t*fps)%97*1.71;
  const D={bloom:.16,streak:.25,exp0:1,sat:1.12,con:1.08,vig:.65,ca:.009,flash:0,fade:0,bars:0,grain:.03,ovA:1};
  for(const k in D)f[k].value=p[k]??D[k];f.tint.value.set(...(p.tint||[1,1,1]));f.lift.value.set(...(p.lift||[0,0,0]));f.flashC.value.set(...(p.flashC||[1,1,1]));f.zoomB.value.set(...(p.zoomB||[.5,.5,0]));
  this.g.clearRect(0,0,this.W,this.H);this.g.save();if(p.text)p.text(this.g,this.W,this.H,t);this.g.restore();this.tOv.needsUpdate=true;
  this.pass(this.mFin,null);
 }
}
