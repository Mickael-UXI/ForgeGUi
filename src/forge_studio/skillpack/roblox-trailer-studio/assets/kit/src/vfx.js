import {T,V,hash,clamp,lerp,rng,eo} from './util.js';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
const NOISE=`float hh(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}float ns(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(hh(i),hh(i+vec2(1,0)),f.x),mix(hh(i+vec2(0,1)),hh(i+vec2(1,1)),f.x),f.y);}float fbm(vec2 p){return ns(p)*.5+ns(p*2.1+3.)*.27+ns(p*4.3+7.)*.15+ns(p*8.7)*.08;}`.replace(/$/,'\n');
export {NOISE};
/* billboard/aligned/ground sprites, immediate mode */
class Sprites{
 constructor(n,add){this.n=n;const g=this.g=new T.InstancedBufferGeometry();const q=new T.PlaneGeometry(1,1);g.index=q.index;g.attributes.position=q.attributes.position;g.attributes.uv=q.attributes.uv;
  const A=(k,s)=>{const a=new T.InstancedBufferAttribute(new Float32Array(n*s),s);a.setUsage(T.DynamicDrawUsage);g.setAttribute(k,a);return a};
  this.p=A('iP',3);this.x=A('iX',3);this.s=A('iS',4);this.c=A('iC',4);
  this.m=new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,blending:add?T.AdditiveBlending:T.NormalBlending,
   vertexShader:`uniform float rf;attribute vec3 iP,iX;attribute vec4 iS,iC;varying vec2 vU;varying vec4 vC;varying float vT,vR,vZ;
    void main(){vU=uv*2.-1.;vC=iC;vT=iS.w;vR=iS.z;vec4 mv;float mode=floor(iS.w/10.);
     if(mode<.5){mv=viewMatrix*vec4(iP,1.);float c=cos(iS.z),s=sin(iS.z);vec2 q=position.xy*iS.xy;mv.xy+=vec2(q.x*c-q.y*s,q.x*s+q.y*c);}
     else if(mode<1.5){vec3 a=(viewMatrix*vec4(iX,0.)).xyz;mv=viewMatrix*vec4(iP,1.);vec3 d=normalize(a+1e-5);vec3 sd=normalize(cross(d,normalize(mv.xyz)));mv.xyz+=a*position.x+sd*position.y*iS.y;}
     else{mv=viewMatrix*vec4(iP+vec3(position.x*iS.x,0.,position.y*iS.y),1.);mv.xyz*=.985;if(rf>.5)mv=vec4(0.,0.,9.,1.);}
     vZ=-mv.z;gl_Position=projectionMatrix*mv;}`,
   fragmentShader:NOISE+`varying vec2 vU;varying vec4 vC;varying float vT,vR,vZ;uniform vec3 fogC;uniform float fogD;
    void main(){float ty=mod(vT+.02,10.);float r=length(vU),a=0.;vec3 c=vC.rgb;
     if(ty<.5){a=exp(-r*r*5.)*smoothstep(1.,.6,r);}
     else if(ty<1.5){float w=.12;a=smoothstep(w,0.,abs(r-.82))+.35*smoothstep(.4,.8,r)*smoothstep(.9,.8,r);a*=.7+.5*ns(vec2(atan(vU.y,vU.x)*6.,vR));}
     else if(ty<2.5){a=exp(-r*r*14.)+.6*exp(-abs(vU.x)*26.)*exp(-abs(vU.y)*2.6)+.6*exp(-abs(vU.y)*26.)*exp(-abs(vU.x)*2.6);a*=smoothstep(1.,.5,r);}
     else if(ty<3.5){float w=smoothstep(1.,.0,abs(vU.x));a=pow(max(0.,1.-abs(vU.y)/max(.05,w)),1.6)*w;c+=vec3(1.)*pow(a,5.)*dot(vC.rgb,vec3(.2));}
     else if(ty<4.5){float n=fbm(vU*1.6+vR*9.+vec2(0.,vR));a=smoothstep(1.,.1,r+ (n-.5)*1.1)*n*1.3;c*=.55+.75*smoothstep(-.8,.9,vU.y+(n-.5));}
     else if(ty<5.5){float an=atan(vU.y,vU.x);float n=ns(vec2(an*5.,vR*3.));a=smoothstep(1.,.0,r/(.35+.65*n))*1.2;}
     else{a=smoothstep(1.,.92,max(abs(vU.x),abs(vU.y)));}
     a*=vC.a;float f=exp(-fogD*fogD*vZ*vZ);
     ${add?'gl_FragColor=vec4(c*a*mix(f,1.,.35),1.);':'gl_FragColor=vec4(mix(fogC,c,f),clamp(a,0.,1.));'}}`,uniforms:{rf:{value:0},fogC:{value:new T.Color()},fogD:{value:0}}});
  this.mesh=new T.Mesh(g,this.m);this.mesh.frustumCulled=false;this.mesh.renderOrder=add?20:15;this.i=0}
 reset(){this.i=0}
 add(p,sx,sy,rot,type,col,a=1,ax){if(this.i>=this.n)return;const i=this.i++;this.p.setXYZ(i,p.x,p.y,p.z);if(ax)this.x.setXYZ(i,ax.x,ax.y,ax.z);this.s.setXYZW(i,sx,sy,rot,type);this.c.setXYZW(i,col.r,col.g,col.b,a)}
 flush(){this.g.instanceCount=this.i;for(const a of[this.p,this.x,this.s,this.c])a.needsUpdate=true;this.mesh.visible=this.i>0}
}
class Cubes{constructor(n,mat,geo){this.n=n;this.m=new T.InstancedMesh(geo,mat,n);this.m.frustumCulled=false;this.m.setColorAt(0,new T.Color());this.i=0;this.M=new T.Matrix4();this.q=new T.Quaternion();this.e=new T.Euler();this.s=V()}
 reset(){this.i=0}add(p,sx,sy,sz,rx,ry,rz,c){if(this.i>=this.n)return;this.e.set(rx,ry,rz);this.q.setFromEuler(this.e);this.s.set(sx,sy,sz);this.M.compose(p,this.q,this.s);this.m.setMatrixAt(this.i,this.M);this.m.setColorAt(this.i,c);this.i++}
 flush(){this.m.count=this.i;this.m.visible=this.i>0;this.m.instanceMatrix.needsUpdate=true;this.m.instanceColor.needsUpdate=true}}
/* Immediate mode: call the emitters every frame with absolute shot time; nothing is stored between frames.
 * burst(t0,opts) is ballistic and fully derived from (t - t0), so any frame can be rendered alone. */
export class VFX{
 constructor(scene,stdMat){
  this.glow=new Sprites(5000,true);this.smoke=new Sprites(900,false);
  this.lit=new Cubes(3000,stdMat,new RoundedBoxGeometry(1,1,1,1,.12));this.lit.m.castShadow=true;this.lit.m.receiveShadow=true;
  this.neon=new Cubes(3000,new T.MeshBasicMaterial({color:0xffffff,fog:false}),new T.BoxGeometry(1,1,1));
  scene.add(this.glow.mesh,this.smoke.mesh,this.lit.m,this.neon.m);
  this.arcs=[];for(let i=0;i<8;i++){const m=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,uniforms:{c:{value:new T.Color()},a0:{value:0},len:{value:2},al:{value:1},sd:{value:0},th:{value:.45}},vertexShader:`varying vec2 u;void main(){u=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
   fragmentShader:NOISE+`varying vec2 u;uniform vec3 c;uniform float a0,len,al,sd,th;void main(){float r=length(u),an=atan(u.y,u.x);float k=mod(a0-an,6.28318)/len;if(k>1.||r>1.)discard;
    float w=th*(1.-k)*smoothstep(0.,.06,k);float e=(1.-r)/max(w,.001);if(e>1.)discard;float n=ns(vec2(r*38.+sd,an*1.5));float a=pow(1.-e,1.2)*(1.-k)*(.55+.9*n*n);float core=smoothstep(.28,.0,e)*(1.-k);
    gl_FragColor=vec4((c*a*2.2+vec3(1.)*core*1.6+c*core*3.)*al,1.);}`}));m.visible=false;m.renderOrder=21;scene.add(m);this.arcs.push(m)}
  this.dome=new T.Mesh(new T.SphereGeometry(1,64,40),new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,uniforms:{c:{value:new T.Color()},al:{value:0},t:{value:0}},vertexShader:`varying vec3 n,p,w;void main(){w=position;n=normalize(normalMatrix*normal);vec4 m=modelViewMatrix*vec4(position,1.);p=m.xyz;gl_Position=projectionMatrix*m;}`,
   fragmentShader:NOISE+`varying vec3 n,p,w;uniform vec3 c;uniform float al,t;void main(){float f=pow(1.-abs(dot(normalize(n),normalize(-p))),2.6);vec2 h=vec2(atan(w.z,w.x)*9.55,asin(clamp(w.y,-1.,1.))*11.);vec2 s=vec2(1.,1.732);vec2 a=mod(h,s)-s*.5,b=mod(h-s*.5,s)-s*.5;vec2 g=dot(a,a)<dot(b,b)?a:b;g=abs(g);float hx=max(dot(g,s*.5),g.x);float ln=smoothstep(.44,.5,hx);float wv=.4+.6*ns(vec2(w.y*6.-t*3.,atan(w.z,w.x)*3.));
    float base=smoothstep(.12,0.,w.y);gl_FragColor=vec4(c*al*(f*1.2+ln*(.10+f*.8)*wv+base*.8),1.);if(w.y<0.)discard;}`}));this.dome.visible=false;this.dome.renderOrder=18;scene.add(this.dome);
  // volumetric light cones: apex at origin, axis -Y, unit length
  const cg=new T.CylinderGeometry(.02,1,1,40,1,true);cg.translate(0,-.5,0);this.cones=[];
  for(let i=0;i<26;i++){const m=new T.Mesh(cg,new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,blending:T.AdditiveBlending,uniforms:{c:{value:new T.Color()},t:{value:0}},vertexShader:`varying vec3 n,p,w;void main(){w=(modelMatrix*vec4(position,1.)).xyz;n=normalMatrix*normal;vec4 m=modelViewMatrix*vec4(position,1.);p=m.xyz;gl_Position=projectionMatrix*m;n=vec3(n.xy,n.z);w.xyz=vec3(w.xz,-position.y);}`,
   fragmentShader:NOISE+`varying vec3 n,p,w;uniform vec3 c;uniform float t;void main(){float f=pow(abs(dot(normalize(n),normalize(-p))),1.8);float k=w.z;float a=f*pow(1.-k,1.5)/(1.+k*2.)*smoothstep(0.,.03,k)*(.55+.8*fbm(w.xy*.5+vec2(t*.25,k*3.)));gl_FragColor=vec4(c*a,1.);}`}));m.visible=false;m.renderOrder=17;scene.add(m);this.cones.push(m)}
 }
 begin(t){this.t=t;this.glow.reset();this.smoke.reset();this.lit.reset();this.neon.reset();this.ia=0;this.ic=0;this.arcs.forEach(a=>a.visible=false);this.cones.forEach(a=>a.visible=false);this.dome.visible=false}
 end(fog){for(const s of[this.glow,this.smoke]){s.m.uniforms.fogC.value.copy(fog.color);s.m.uniforms.fogD.value=fog.density;s.flush()}this.lit.flush();this.neon.flush()}
 cone(from,dir,len,rad,col){const m=this.cones[this.ic++];if(!m)return;m.visible=true;m.position.copy(from);m.quaternion.setFromUnitVectors(V(0,-1,0),dir.clone().normalize());m.scale.set(rad,len,rad);m.material.uniforms.c.value.copy(col);m.material.uniforms.t.value=this.t}
 arc(pos,quat,size,a0,len,col,al,th=.45){const m=this.arcs[this.ia++];if(!m)return;m.visible=al>0;m.position.copy(pos);m.quaternion.copy(quat);m.scale.setScalar(size);const u=m.material.uniforms;u.c.value.copy(col);u.a0.value=a0;u.len.value=len;u.al.value=al;u.sd.value=Math.floor(this.t*30)*3.1;u.th.value=th}
 ring(p,r,col,a){this.glow.add(p,r*2,r*2,this.t*2,21,col,a)}
 pool(p,r,col,a=1){this.glow.add(p,r*2,r*2,0,20,col,a)}
 flare(p,s,col,a=1,rot=0){this.glow.add(p,s,s,rot,2,col,a);this.glow.add(p,s*.7,s*.7,0,0,col,a*.6)}
 soft(p,s,col,a=1){this.glow.add(p,s,s,0,0,col,a)}
 streak(a,b,w,col,al=1){const d=b.clone().sub(a);this.glow.add(a.clone().addScaledVector(d,.5),1,w,0,13,col,al,d)}
 bolt(a,b,w,col,seed,amp=.18,n=9,al=1){const f=Math.floor(this.t*22)+seed*17;const L=a.distanceTo(b);let p=a.clone();for(let i=1;i<=n;i++){const q=a.clone().lerp(b,i/n);if(i<n){q.x+=(hash(f+i*3.1)-.5)*L*amp*2;q.y+=(hash(f+i*5.7)-.5)*L*amp*2;q.z+=(hash(f+i*7.3)-.5)*L*amp*2}const d=q.clone().sub(p).multiplyScalar(1.35);const m=p.clone().add(q).multiplyScalar(.5);this.glow.add(m,1,w*4,0,13,col,al*.35,d);this.glow.add(m,1,w,0,13,col,al*2.2,d);
   if(hash(f+i*11)>.72){const r=q.clone().add(V(hash(f+i)-.5,hash(f+i+9)-.5,hash(f+i+4)-.5).multiplyScalar(L*.5));this.streak(q,r,w*.7,col,al)}p=q}}
 smokeP(p,s,rot,col,a){this.smoke.add(p,s,s,rot,4,col,a)}
 /* ballistic burst; kind: 'lit'|'neon'|'spark'|'smoke' */
 burst(t0,o){const dt=this.t-t0;const{n=40,pos,spd=8,up=4,grav=22,life=1.2,size=.25,cols,kind='lit',seed=1,spread=.4,dir=null,cone=1,drag=0,floor=.08,grow=1}=o;if(dt<0||dt>life*1.3)return;const r=rng(seed*977+13);
  for(let i=0;i<n;i++){const th=r()*6.283,cz=r()*2-1,sz=Math.sqrt(1-cz*cz);let v=V(Math.cos(th)*sz,cz*.6,Math.sin(th)*sz);const sp=spd*(.35+.9*r()),l=life*(.55+.6*r()),rz=r(),c=cols[Math.floor(r()*cols.length)],s0=size*(.45+1.1*r()),ox=V((r()-.5)*2*spread,(r()-.5)*2*spread,(r()-.5)*2*spread);
   if(dt>l)continue;if(dir)v=v.multiplyScalar(cone).add(dir).normalize();v.multiplyScalar(sp);v.y+=up*(.4+.8*rz);const k=dt/l;const q=drag?(1-Math.exp(-drag*dt))/drag:dt;const p=pos.clone().add(ox).addScaledVector(v,q);p.y-=grav*.5*dt*dt;let rest=false;if(p.y<floor){if(kind==='lit'){p.y=floor+Math.abs(Math.sin(dt*9+i))*.25*(1-k);rest=true}else if(kind!=='smoke')continue}
   if(kind==='lit'){const s=s0*(k>.7?(1-k)/.3:1);const w=rest?.6:1;this.lit.add(p,s,s,s,dt*8*(rz-.5)*w+i,dt*9*(hash(i)-.5)*w,i,c)}
   else if(kind==='neon'){const s=s0*(1-k*k);this.neon.add(p,s,s,s,dt*7*(rz-.5)+i,dt*8*rz,i,c.clone().multiplyScalar(1-k*.6));if(i%3===0)this.soft(p,s*5,c,.12*(1-k))}
   else if(kind==='spark'){const vv=v.clone().multiplyScalar(drag?Math.exp(-drag*dt):1);vv.y-=grav*dt;this.glow.add(p,1,s0*.35*(1-k),0,13,c,(1-k)*1.6,vv.multiplyScalar(.045))}
   else{const g=s0*(1+grow*eo(k)*2.2);this.smoke.add(p,g,g,i*1.7+dt*(rz-.5),4,c,Math.min(1,dt*9)*Math.pow(1-k,1.4)*(o.alpha??.7))}}}
}
