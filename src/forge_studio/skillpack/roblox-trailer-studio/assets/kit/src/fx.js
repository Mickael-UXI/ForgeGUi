import {T,V,C,lerp,clamp,ss,eo,ei,hash,inv,cut,PI,back} from './util.js';
import * as S from './stage.js';
import {P} from './rig.js';
/* Higher level effects built on vfx.js. All take absolute shot time t and an event time t0. */
const Q=()=>S.vfx;
export const mul=(c,k)=>c.clone().multiplyScalar(k);
export const groundCols=()=>{const b=S.set.biome;return b?[C(b.a,.55),C(b.b,.6),C(b.path||b.stone||'#777777',.7),C(b.rock||b.trim||'#888888',.6)]:['#3a3d45','#50545e','#2a2c33','#6b6f78'].map(c=>C(c))};
export const fogTint=(k=1.6)=>mul(S.scene.fog.color,k);
export const halos=()=>S.set.lamps.forEach(l=>{if(!(l.k>.02))return;const c=l.c;if(S.set.kind==='city'){Q().cone(l.p,V(0,-1,0),8.3,3.3,mul(c,.34*l.k));Q().pool(V(l.p.x,.05,l.p.z),5.2,c,.55*l.k)}else Q().pool(V(l.p.x*.94,.06,l.p.z),4.4,c,.32*l.k);Q().soft(l.p,2.0,c,.75*l.k)});
/* nearest lamps as real point lights */
export const lampLights=(z,n=3,k=1)=>{[...S.set.lamps].filter(l=>l.k>.02).sort((a,b)=>Math.abs(a.z-z)-Math.abs(b.z-z)).slice(0,n).forEach(l=>S.pt(l.p,l.c,95*l.k*k,34))};
export const embers=(t,n,c,box=[30,12,30],cz=0)=>{for(let i=0;i<n;i++){const r=k=>hash(i*3.7+k*17.1),y=(r(1)*box[1]+t*(.6+r(4)*1.4))%box[1];Q().soft(V((r(0)-.5)*box[0]+Math.sin(t*.8+i)*.8,y,cz+(r(2)-.5)*box[2]),.09+.1*r(5),c,.9*Math.sin(y/box[1]*PI))}};
export const dust=(t,n,p,col,s=7,a=.16)=>{for(let i=0;i<n;i++)Q().smokeP(p.clone().add(V((hash(i)-.5)*30+Math.sin(t*.3+i)*1.5+t*.4,.8+hash(i+9)*2.2,(hash(i+20)-.5)*24)),s*(.7+hash(i+4)*.8),i*2.1+t*.06,col,a)};
/* heavy landing: shock ring, light pool, debris, sparks, dust wall */
export const impact=(t,t0,p,col,R=7,n=34)=>{const v=Q(),d=t-t0;if(d<0||d>1.4)return;const k=eo(d/.55),day=S.M?.day;if(d<.55){v.ring(p.clone().setY(p.y+.12),.6+R*k,mul(col,day?1.2:2.4),(1-d/.55));v.pool(p.clone().setY(p.y+.1),R*.8,col,(day?.5:1.1)*(1-d/.55))}if(d<.14)v.flare(p.clone().add(V(0,1,0)),R*(day?.8:1.2),mul(col,2.5),1-d/.14);
 const seed=Math.floor(t0*10)+Math.floor(p.x*7);v.burst(t0,{n,pos:p.clone().add(V(0,.3,0)),spd:R*1.5,up:5,life:.9,size:.34,cols:groundCols(),seed});v.burst(t0,{n:40,pos:p.clone().add(V(0,.4,0)),spd:R*2.4,up:5,life:.6,size:.32,cols:[mul(col,3)],kind:'spark',seed:seed+3});
 for(let i=0;i<14;i++){const a=i*.449+t0,kk=eo(d/1.1);if(d<1.1)v.smokeP(p.clone().add(V(Math.cos(a)*(.8+R*.6*kk),.5+.6*kk,Math.sin(a)*(.8+R*.6*kk))),1.4+2.4*kk,i+d,day?C('#d9cdb4'):fogTint(2.4).lerp(C('#7d7a80'),.5),.42*Math.pow(1-d/1.1,1.5))}};
/* foe breaks into its own coloured cubes. No blood: keeps the trailer all-ages. */
export const pop=(t,t0,pos,z,seed,dir,col)=>{const v=Q(),d=t-t0;if(d<0||d>1.7)return;const m=z.debris,e=z.eyeColor;v.burst(t0,{n:46,pos:pos.clone().add(V(0,2.4,0)),spd:13,up:6,life:1.3,size:.42,cols:m,seed,spread:1,dir,cone:.75});v.burst(t0,{n:26,pos:pos.clone().add(V(0,2.6,0)),spd:15,up:5,life:.7,size:.2,cols:[mul(col,4),mul(e,3)],kind:'neon',seed:seed+3,spread:.7,dir,cone:.9});v.burst(t0,{n:7,pos:pos.clone().add(V(0,2.2,0)),spd:3.5,up:1,grav:0,life:.8,size:1.6,cols:[mul(m[0],.6),mul(m[4],1.2)],kind:'smoke',seed:seed+5,drag:3,alpha:.5});if(d<.16)v.flare(pos.clone().add(V(0,2.6,0)),7*(1-d/.16)+2,mul(col,3),1-d/.16,seed)};
export const eyes=(z,k)=>{z.glow.color.setScalar(k);if(k>.05)Q().soft(S.wpos(z.j.head,0,.85,.8),2.4,z.eyeColor,.10*k)};
export const gait=(z,t,i,fast=true)=>z.gait==='zombie'?(fast?P.zrun(t,i*.371):P.zwalk(t,i*.37)):{...(fast?P.run(t+i*.13,1.9+.4*hash(i)):P.walk(t+i*.21,.9,.5)),jaw:[.35+.25*Math.sin(t*9+i)]};
export const foeRun=(z,t,i,x,zz,ry=0,fast=true)=>{S.show(z,V(x,0,zz),ry,gait(z,t,i,fast),z.size)};
export const horde=(t,a,b,place,o={})=>{for(let i=a;i<Math.min(b,S.Z.length);i++){const p=place(i);if(!p)continue;foeRun(S.Z[i],t,i,p[0],p[1],p[2]||0,o.fast!==false);eyes(S.Z[i],o.eyes??1.4)}};
/* ---- elements: how a hero's power looks. k 0..1 ---- */
export const aura=(a,t,k=1,light=true)=>{const v=Q(),c=a.accent,p0=S.base(a),tp=S.tip(a),m=S.mid(a),el=a.element,rest=!a.weapon;if(a.weapon)a.weapon.userData.glow.color.setScalar(.05+k*(.95+.2*Math.sin(t*40)));if(k<=.01)return;const day=S.M?.day?.45:1;
 v.streak(p0.clone().lerp(tp,-.15),p0.clone().lerp(tp,1.15),1.5*k,c,.9*k*day);v.soft(m,5.2*k,c,.33*k*day);if(light)S.pt(m,c,85*k,24);const f=Math.floor(t*12);
 if(el==='electric'&&k>.3)for(let i=0;i<3;i++)v.bolt(p0.clone().lerp(tp,hash(i+f)),tp.clone().add(V((hash(i*3+f)-.5)*3,(hash(i*5+f)-.5)*3,(hash(i*7)-.5)*2)),.09,mul(c.clone().lerp(C('#fff'),.35),2),i*5+1,.2,6,.9*k);
 if(el==='fire')for(let i=0;i<20;i++){const h=(t*2.6+hash(i))%1,q=p0.clone().lerp(tp,.25+.75*hash(i+3)).add(V((hash(i+5)-.5)*.5,h*2.2,(hash(i+7)-.5)*.5));v.soft(q,(.95-.75*h)*k,C(i%3?'#ff5a10':'#ffb03a',1.4),(1-h)*day)}
 if(el==='ice')for(let i=0;i<16;i++){const h=(t*.9+hash(i))%1,an=i*2.4+t*1.4,q=m.clone().add(V(Math.cos(an)*(.4+h*1.6),(hash(i+2)-.5)*2.6-h*.8,Math.sin(an)*(.4+h*1.6)));v.neon.add(q,.13*(1-h),.13*(1-h),.13*(1-h),t*3+i,i,t*2,mul(C('#bff3ff'),1.4*k));if(i%4===0)v.smokeP(q,1.3*k,i+t,C('#bfe6ff'),.22*(1-h))}
 if(el==='nature')for(let i=0;i<18;i++){const h=(t*.8+hash(i))%1,an=i*2.4+t*3.2,R=(.5+1.7*Math.sin(h*PI))*k,q=p0.clone().lerp(tp,h).add(V(Math.cos(an)*R,0,Math.sin(an)*R));v.lit.add(q,.34,.06,.2,t*5+i,an,i,C(i%3?'#5fbf4a':'#b6e34a'));if(i%3===0)v.soft(q,.7,c,.9*k*day)}
 if(el==='shadow')for(let i=0;i<14;i++){const h=(t*1.1+hash(i))%1,q=p0.clone().lerp(tp,hash(i+3)).add(V((hash(i+5)-.5)*1.4,h*2.4,(hash(i+7)-.5)*1.4));v.smokeP(q,(1+1.6*h)*k,i+t,C(i%2?'#1a0f2a':'#3b1d5a'),.5*(1-h));if(i%2)v.soft(q,.5,c,1.2*(1-h)*day)}
 if(el==='wind'){for(let i=0;i<3;i++)v.arc(m.clone().add(V(0,(i-1)*1.0,0)),new T.Quaternion().setFromEuler(new T.Euler(-PI/2+.2*Math.sin(t*2+i),.15*i,0)),1.7+.5*i,-t*(9-i),4.2,c,.7*k*day,.3);for(let i=0;i<12;i++){const an=t*7+i*.52,R=1.2+1.6*hash(i),q=m.clone().add(V(Math.cos(an)*R,(hash(i+4)-.5)*4,Math.sin(an)*R));v.streak(q,q.clone().add(V(Math.sin(an)*.9,.1,-Math.cos(an)*.9)),.12,c,1.1*k*day)}}
 if(el==='water')for(let i=0;i<18;i++){const h=(t*1.3+hash(i))%1,an=i*2.4+t*4,q=p0.clone().lerp(tp,h).add(V(Math.cos(an)*.9*k,Math.sin(h*PI)*.4,Math.sin(an)*.9*k));v.neon.add(q,.16,.16,.16,t*2,i,0,mul(c,1.2));v.streak(q,q.clone().add(V(Math.sin(an)*.8,-.35,-Math.cos(an)*.8)),.3,c,.8*k*day)}
 if(el==='light'){v.flare(tp,3.2*k,mul(c,1.6),.9*k*day,t*.6);for(let i=0;i<14;i++){const h=(t*.9+hash(i))%1;v.soft(m.clone().add(V((hash(i+2)-.5)*2.6,h*3-1,(hash(i+5)-.5)*2.6)),.22,mul(c,2),Math.sin(h*PI)*k)}}
 if(el==='magic')for(let i=0;i<16;i++){const an=i*.785+t*2.6,R=(1.1+.9*hash(i))*k,q=m.clone().add(V(Math.cos(an)*R,Math.sin(an*1.7)*1.3,Math.sin(an)*R));v.flare(q,.55+.3*Math.sin(t*9+i),mul(C(['#ff7ad9','#7df9ff','#ffe27a'][i%3]),1.5),.8*day,i+t)}};
export const ELEMENTS=['electric','fire','ice','nature','shadow','wind','water','light','magic'];
/* energy wave from a strike, coloured by the hero and shaped by the element */
export const elemBurst=(t,t0,p,a,R=8)=>{const v=Q(),d=t-t0,c=a.accent;if(d<0||d>1.2)return;const el=a.element;
 if(el==='electric'||el==='light'||el==='magic')for(let i=0;i<7;i++){const an=i*.9+t0;if(d<.45)v.bolt(p.clone().add(V(0,.4,0)),p.clone().add(V(Math.cos(an)*R*eo(d/.3),.4+2.5*hash(i),Math.sin(an)*R*eo(d/.3))),.12,mul(c,2),i+4,.16,8,1-d/.45)}
 if(el==='fire'||el==='shadow')for(let i=0;i<26;i++){const an=hash(i)*6.28,r=1+hash(i+3)*R*eo(d*2),h=(d*2.4+hash(i+8))%1;v.smokeP(p.clone().add(V(Math.cos(an)*r,.4+h*3.2,Math.sin(an)*r)),1.8*(1-h*.5),i+t*2,el==='fire'?C(i%3?'#ff6a1a':'#ffb040',1.3*(1-h)):C(i%3?'#2a1440':'#5a2a8a',1.1),.6*(1-h)*(1-ss(.45,.95,d)))}
 if(el==='ice'||el==='water')for(let i=0;i<16;i++){const an=i*.393,r=R*.75*(.6+.4*hash(i)),g=back(clamp(d*5-hash(i)*.4))*(1-ss(.8,1.2,d));if(g>.02)v.neon.add(p.clone().add(V(Math.cos(an)*r,.9*g,Math.sin(an)*r)),.55,2.6*g,.55,Math.sin(an)*.5,an,-Math.cos(an)*.5,mul(c,.9))}
 if(el==='nature')for(let i=0;i<16;i++){const an=i*.393,r=R*.7*(.6+.4*hash(i)),g=back(clamp(d*5-hash(i)*.4))*(1-ss(.8,1.2,d));if(g>.02)v.lit.add(p.clone().add(V(Math.cos(an)*r,1.1*g,Math.sin(an)*r)),.45,2.9*g,.45,Math.sin(an)*.6,an,-Math.cos(an)*.6,C(i%2?'#4f9e3a':'#7a5632'))}
 if(el==='wind')for(let i=0;i<4;i++)v.arc(p.clone().add(V(0,.4+i*1.1,0)),new T.Quaternion().setFromEuler(new T.Euler(-PI/2,0,0)),R*(.4+.6*eo(d*2))*(1-.12*i),-t*10+i,4.6,c,1.2*(1-ss(.5,1,d)),.3)};
export const confetti=(t,t0,p,cols,n=120,R=14)=>Q().burst(t0,{n,pos:p,spd:R,up:R*.8,grav:16,life:2.0,size:.24,cols,seed:Math.floor(t0*31)+7,spread:1.2,drag:1.1});
/* rotating light rays behind a reveal, built from streaks facing the camera */
export const rays=(t,p,col,R=9,a=.5,n=14)=>{const m=S.cam.matrixWorld.elements,rx=V(m[0],m[1],m[2]),uy=V(m[4],m[5],m[6]);for(let i=0;i<n;i++){const an=i*6.283/n+t*.35,l=R*(.7+.3*Math.sin(i*2.3+t*3)),d=rx.clone().multiplyScalar(Math.cos(an)).addScaledVector(uy,Math.sin(an));Q().streak(p.clone().addScaledVector(d,.5),p.clone().addScaledVector(d,l),1.3+.7*(i%2),col,a)}};
export const RARITY={Common:{c:'#cfd6df',pt:'COMUM',k:.3},Uncommon:{c:'#5dff7a',pt:'INCOMUM',k:.45},Rare:{c:'#4fa8ff',pt:'RARO',k:.6},Epic:{c:'#b45cff',pt:'ÉPICO',k:.8},Legendary:{c:'#ffc23a',pt:'LENDÁRIO',k:1},Mythic:{c:'#ff4f8b',pt:'MÍTICO',k:1.15}};
/* ---- boss poses shared by titan and serpent; returns head position ---- */
const coil=(t,rise,hz,sway=1)=>u=>{const L=u*112,Hn=17.5*rise;if(L<26){const k=L/26;return V(Math.sin(k*PI)*4*sway*Math.sin(t*1.1),lerp(Hn,1.6,k*k*(3-2*k)),hz-k*9-Math.sin(k*PI)*5)}const m=L-26;return V(Math.sin(m*.085+t*1.1)*11*Math.min(1,m/14),1.6+Math.max(0,Math.sin(m*.15+t*1.4))*4.5*Math.min(1,m/10),hz-9-m*.5)};
export const boss=(t,o)=>{const B=S.B,{z=-20,scale=4.3,glow=1}=o;B.glow.color.setScalar(glow*(1.1+.3*Math.sin(t*6)));if(B.kind==='serpent'){B.root.visible=true;B.root.position.set(o.x||0,0,0);B.lay(coil(t,o.rise??1,z,o.sway??1),{scale,yaw:o.yaw||0,pitch:o.pitch||0,roll:o.roll||0,jaw:o.jaw??.3})}else S.show(B,V(o.x||0,0,z),o.ry||0,o.pose||{},scale);return S.wpos(B.j.head,0,.75,.9)};
export const bossEyes=(k=1)=>{for(const x of[-1,1]){const e=S.wpos(S.B.j.head,x*.34,.75,.85);Q().flare(e,5*k,mul(S.B.eye,.9),.8*k,.2*x);Q().soft(e,7,S.B.eye,.3*k)}};
