import {T,V,C,hash,noise1} from './util.js';
import {Engine} from './engine.js';
import {VFX} from './vfx.js';
import {std,rimU} from './geo.js';
import {hero,weapon,drone} from './heroes.js';
import {foe,pet,titan,serpent,egg} from './creatures.js';
import {buildCity} from './set_city.js';
import {buildNature,buildArena} from './set_nature.js';
import {PROPS} from './props.js';
import {makeLogo,normalizeLogo} from './logo.js';
import {MOODS} from './moods.js';
/* Singletons for the whole film. Shots only pose, light and frame what setup() built. */
export let E,scene,cam,vfx,set,cfg,aspect=16/9,H={},HK=[],Z=[],A={},AK=[],B=null,W={},props={},pool={},eggs=[],L={},logo,comp;
const SETS={city:buildCity,nature:buildNature,arena:buildArena};
export const SET_KINDS=Object.keys(SETS);
export function setup(w,h,config){cfg=config;aspect=w/h;
 E=new Engine(w,h);scene=new T.Scene();scene.fog=new T.FogExp2(0,.01);cam=new T.PerspectiveCamera(40,w/h,.4,500);scene.add(cam);
 vfx=new VFX(scene,new T.MeshPhongMaterial({shininess:20,specular:0x222222}));
 set=SETS[cfg.set?.kind||'nature'](scene,E.reflU,cfg.set||{});
 for(const[k,s]of Object.entries(cfg.heroes||{})){const a=H[k]=hero(s,k);HK.push(k);a.id=k;a.name=s.name||k.toUpperCase();a.role=s.role||'';a.element=s.element||'electric';a.stance=s.stance;scene.add(a.root);if(s.weapon){const wp=a.weapon=weapon(s.weapon,s.weaponColor||s.accent||'#22cfff');(s.weapon==='bow'||s.weapon==='shield'||s.weapon==='tablet'?a.handL:a.handR).add(wp);wp.scale.setScalar(s.weaponSize||1)}
  a.torch=weapon('flashlight');a.handL.add(a.torch);if(s.drone){a.drone=drone(s.accent);scene.add(a.drone)}}
 const fs=cfg.foes||[];const n=cfg.foeCount??(fs.length?42:0);for(let i=0;i<n;i++){const z=foe(fs[i%fs.length]);z.id=i;Z.push(z);scene.add(z.root)}
 for(const[k,s]of Object.entries(cfg.pets||{})){const a=A[k]=pet(s,k);AK.push(k);a.id=k;a.name=s.name||k.toUpperCase();a.rarity=s.rarity||'Common';scene.add(a.root)}
 if(cfg.boss){B=(cfg.boss.kind==='serpent'?serpent:titan)(cfg.boss);B.name=cfg.boss.name||'CHEFE';scene.add(B.root)}
 if(AK.length)for(let i=0;i<3;i++){const e=egg(...((cfg.eggs||[])[i]||[['#fff1d6','#5dff9c'],['#dff3ff','#4f8dff'],['#ffe9b0','#ff7a1a']][i]));eggs.push(e);scene.add(e)}
 L={hemi:new T.HemisphereLight(0xffffff,0xffffff,1),dir:new T.DirectionalLight(0xffffff,1),sp:[],pt:[]};scene.add(L.hemi,L.dir,L.dir.target);
 L.dir.castShadow=true;L.dir.shadow.mapSize.set(1536,1536);const sc=L.dir.shadow.camera;sc.left=sc.bottom=-34;sc.right=sc.top=34;sc.near=1;sc.far=170;L.dir.shadow.bias=-.0006;L.dir.shadow.normalBias=.06;L.dir.userData.soft=1.6;
 for(let i=0;i<2;i++){const l=new T.SpotLight(0xffffff,0,90,.5,.6,1.6);l.castShadow=true;l.shadow.mapSize.set(1024,1024);l.shadow.camera.near=.5;l.shadow.bias=-.0008;l.shadow.normalBias=.05;l.userData.soft=.25;scene.add(l,l.target);L.sp.push(l)}
 for(let i=0;i<5;i++){const l=new T.PointLight(0xffffff,0,40,1.7);scene.add(l);L.pt.push(l)}
 logo=makeLogo(normalizeLogo(cfg.logo,cfg.title));scene.add(logo.grp);logo.grp.visible=false}
/* prop(name,i): props are created on first use and reused; begin() hides them again */
export function prop(name,i=0,color){const k=name+'#'+i+(color||'');if(!pool[k]){if(!PROPS[name])throw Error('unknown prop '+name+'; use '+Object.keys(PROPS));pool[k]=PROPS[name](color);scene.add(pool[k])}const o=pool[k];o.visible=true;return o}
let ip=0,is=0;const HIDE=V(0,-50,0);
export function begin(t){ip=0;is=0;for(const l of L.pt){l.intensity=0;l.position.copy(HIDE)}for(const l of L.sp){l.intensity=0;l.position.copy(HIDE);l.target.position.set(0,-60,0)}
 for(const a of[...Object.values(H),...Z,...Object.values(A),...(B?[B]:[])]){a.root.visible=false;a.glow.color.setScalar(1);a.root.rotation.set(0,0,0);a.root.scale.setScalar(1);a.root.position.set(0,0,0)}
 for(const a of Object.values(H)){a.torch.visible=false;a.torch.rotation.set(2.2,0,0);if(a.drone)a.drone.visible=false;const w=a.weapon;if(w){w.visible=true;w.rotation.set(w.userData.rest,0,0);w.position.set(0,0,0);w.userData.glow.color.setScalar(1);w.scale.setScalar(a.spec.weaponSize||1)}}
 for(const o of Object.values(pool)){o.visible=false;o.scale.setScalar(1);o.rotation.set(0,0,0);o.position.set(0,0,0);o.userData.glow?.color.setScalar(1)}for(const o of eggs)o.visible=false;
 cam.up.set(0,1,0);set.grp.visible=set.road.visible=set.sky.visible=true;if(set.flags)set.flags.visible=true;set.glowK(1);if(set.front)set.front.visible=true;logo.grp.visible=false;vfx.begin(t);set.sky.material.uniforms.t.value=t}
/* ---- lights. Light budget: 5 point + 2 spot + 1 directional; extra calls are ignored ---- */
export const pt=(p,c,i,d=30)=>{const l=L.pt[ip++];if(!l)return;l.position.copy(p);l.color.copy(c);l.intensity=i*.34;l.distance=d};
export const spot=(p,to,c,i,a=.5,pen=.6,d=90)=>{const l=L.sp[is++];if(!l)return;l.position.copy(p);l.target.position.copy(to);l.target.updateMatrixWorld();l.color.copy(c);l.intensity=i*.4;l.angle=a;l.penumbra=pen;l.distance=d};
export const sun=(c,i,from,to=V(0,0,0),r=34)=>{L.dir.color.copy(c);L.dir.intensity=i;L.dir.position.copy(to).addScaledVector(from.clone().normalize(),80);L.dir.target.position.copy(to);L.dir.target.updateMatrixWorld();const s=L.dir.shadow.camera;if(s.right!==r){s.left=s.bottom=-r;s.right=s.top=r;s.updateProjectionMatrix()}};
/* mood(name,{k,sun,at,r}): sky, fog, ambient, key light and lamp state in one call. k<1 darkens everything. */
export let M=null;
export function mood(name,o={}){const m=M=MOODS[name]||MOODS.noite,k=o.k??1,u=set.sky.material.uniforms;L.hemi.color.copy(C(m.sky));L.hemi.groundColor.copy(C(m.gnd));L.hemi.intensity=m.amb*k;scene.fog.color.copy(C(m.fog,k<1?.4+.6*k:1));scene.fog.density=(o.fog??m.fogD);
 u.top.value.copy(C(m.top,k));u.bot.value.copy(C(m.bot,k));u.stars.value=m.day?0:1;u.cloudC.value.copy(m.cloud?C(m.cloud):C(0));u.cloudK.value=m.cloudK??.75;u.moonD.value.set(...(o.disc||m.disc)).normalize();u.moonS.value=o.discSize??m.discS;u.moonC.value.set(...m.discC);
 rimU.uRim.value.copy(C(m.rim,m.rimK??1));E.reflU.uWet.value=(o.wet??m.wet)*set.road.userData.wet;sun(C(m.key),(o.sun??1)*m.keyI*k,V(...(o.from||m.from)),o.at||V(0,0,0),o.r||34);const p=o.power??(m.lamps??1);set.power(typeof p==='function'?p:()=>p);return m}
export const show=(a,p,ry,pose,s=1)=>{a.root.visible=true;a.root.position.copy(p);a.root.rotation.y=ry;a.root.scale.setScalar(s);if(pose)a.pose(pose);a.root.updateMatrixWorld(true);return a};
export const foeH=(z)=>5.6*(z.size||1);
/* look(): fov is written for 16:9. On narrower frames (1:1, 4:5, 9:16) the vertical fov widens so the subject still fits; keep the action within |x|<0.35 of the frame. */
export const look=(p,to,fov=40,roll=0,shake=0,t=0)=>{cam.position.copy(p);if(shake){cam.position.x+=noise1(t*17)*shake;cam.position.y+=noise1(t*19+40)*shake;to=to.clone();to.x+=noise1(t*15+80)*shake*1.5;to.y+=noise1(t*16+120)*shake*1.5}cam.lookAt(to);let tv=Math.tan(fov*Math.PI/360);const need=tv*16/9*.52;if(tv*aspect<need)tv=need/aspect;cam.fov=Math.min(100,Math.atan(tv)*360/Math.PI);if(roll)cam.rotateZ(roll)};
export const wpos=(o,x=0,y=0,z=0)=>{o.updateWorldMatrix(true,false);return V(x,y,z).applyMatrix4(o.matrixWorld)};
/* weapon points in world space; heroes without a weapon use the right hand */
export const tip=a=>a.weapon?wpos(a.weapon,...a.weapon.userData.tip.toArray()):wpos(a.handR,0,-.2,.2);
export const mid=a=>a.weapon?wpos(a.weapon,...a.weapon.userData.mid.toArray()):wpos(a.handR,0,0,0);
export const base=a=>a.weapon?wpos(a.weapon,...a.weapon.userData.base.toArray()):wpos(a.handR,0,.3,0);
export const muzzle=a=>a.weapon?wpos(a.weapon,...a.weapon.userData.muzzle.toArray()):wpos(a.handR,0,-.3,.4);
export const setComp=o=>comp=o;
