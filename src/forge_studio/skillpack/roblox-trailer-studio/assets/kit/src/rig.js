import {T,mixv,clamp} from './util.js';
import {GB,MAT,MATM,glowMat} from './geo.js';
/* Every humanoid shares the same 12 joints, so any pose works on any character.
 * Each joint owns three builders: l (lit plastic), m (metal), g (neon, fades with actor.glow). Geometry is cached per key. */
const J=['pel','spn','head','jaw','shL','elL','shR','elR','hipL','knL','hipR','knR'];
const cache={};export {J};
function parts(){const o={};J.forEach(j=>o[j]={l:new GB,m:new GB,g:new GB});return o}
export function assemble(key,build,D){
 if(!cache[key]){const p=parts();build(p);const c={};J.forEach(j=>c[j]={l:p[j].l.geo(),m:p[j].m.geo(),g:p[j].g.geo()});cache[key]=c}
 const G=cache[key],root=new T.Group(),j={},glow=glowMat(1);
 const mk=(n,par,x,y,z)=>{const o=new T.Group();o.position.set(x,y,z);o.rotation.order='YXZ';par.add(o);j[n]=o;for(const[k,m]of[['l',MAT],['m',MATM],['g',glow]])if(G[n][k]){const me=new T.Mesh(G[n][k],m);if(k!=='g'){me.castShadow=me.receiveShadow=true}o.add(me)}return o};
 const d={hip:2,spn:.35,sep:.48,neck:1.62,shx:1.28,shy:1.36,el:-.92,kn:-.95,jaw:[0,.32,.1],...D};
 const pel=mk('pel',root,0,d.hip,0),spn=mk('spn',pel,0,d.spn,0),head=mk('head',spn,0,d.neck,d.nz||0);mk('jaw',head,...d.jaw);
 for(const[s,x]of[['L',1],['R',-1]]){const a=mk('sh'+s,spn,x*d.shx,d.shy,0);mk('el'+s,a,0,d.el,0);const h=mk('hip'+s,pel,x*d.sep,0,0);mk('kn'+s,h,0,d.kn,0)}
 const hand=(s)=>{const o=new T.Group();o.position.set(0,d.hand??-1.0,.05);j['el'+s].add(o);return o};
 return{root,j,d,glow,handL:hand('L'),handR:hand('R'),key,
  pose(p){if(this.weapon&&p.up)this.weapon.rotation.x=this.weapon.userData.rest+(3.0-this.weapon.userData.rest)*p.up;for(const n of J){const v=p[n];j[n].rotation.set(v?v[0]||0:0,v?v[1]||0:0,v?v[2]||0:0)}j.pel.position.set(p.x||0,d.hip+(p.y||0),p.z||0);return this}}
}
/* ---------- PROCEDURAL POSES: pose = f(time, seed) -> {y,pel,spn,head,jaw,shL,elL,...:[x,y,z]} (+x rot on hips = leg back since char faces +z: leg swings forward with negative x) ---------- */
export const P={
 idle:(t,s=0)=>({y:-.02+Math.sin(t*2+s)*.02,spn:[.03+Math.sin(t*2+s)*.02,0,0],head:[-.03,Math.sin(t*.7+s)*.15,0],shL:[0,0,.12],elL:[-.2],shR:[0,0,-.12],elR:[-.2],hipL:[0,0,.05],hipR:[0,0,-.05]}),
 walk:(t,f=1.1,a=.55)=>{const p=t*f*6.283,s=Math.sin(p),c=Math.cos(p);return{y:-.06+Math.abs(c)*.08,pel:[0,s*.08,0],spn:[.04,-s*.14,0],head:[0,s*.06,0],shL:[s*a*.9,0,.1],elL:[-.35-Math.max(0,-s)*.3],shR:[-s*a*.9,0,-.1],elR:[-.35-Math.max(0,s)*.3],hipL:[-s*a],hipR:[s*a],knL:[Math.max(0,c)*a*1.3],knR:[Math.max(0,-c)*a*1.3]}},
 run:(t,f=2.1,a=1.0)=>{const p=t*f*6.283,s=Math.sin(p),c=Math.cos(p);return{y:-.12+Math.abs(c)*.32,pel:[.1,s*.16,0],spn:[.26,-s*.3,0],head:[-.26,s*.12,0],shL:[s*a*1.1,0,.18],elL:[-1.4],shR:[-s*a*1.1,0,-.18],elR:[-1.4],hipL:[-s*a-.1],hipR:[s*a-.1],knL:[.25+Math.max(0,c)*1.5],knR:[.25+Math.max(0,-c)*1.5]}},
 zwalk:(t,s=0)=>{const p=t*4.6+s*6,a=Math.sin(p),c=Math.cos(p);return{y:-.12+Math.abs(c)*.07,pel:[0,a*.12,a*.08],spn:[.28+a*.05,-a*.2,.12*Math.sin(p*.5+s)],head:[-.1,.2*Math.sin(p*.4+s*3),.3*Math.sin(s*9)],jaw:[.25+.2*Math.sin(p*1.3)],shL:[-1.35+a*.14+.3*Math.sin(s*5),.1,.05],elL:[-.35-.25*Math.sin(s*7)],shR:[-1.15-a*.16+.3*Math.sin(s*8),-.1,-.05],elR:[-.5+.3*Math.sin(s*4)],hipL:[-a*.45],hipR:[a*.38],knL:[Math.max(0,c)*.55],knR:[Math.max(0,-c)*.35]}},
 zrun:(t,s=0)=>{const p=t*(12+3*Math.sin(s*7))+s*6,a=Math.sin(p),c=Math.cos(p);return{y:-.2+Math.abs(c)*.3,pel:[.15,a*.2,a*.06],spn:[.45+a*.05,-a*.3,.1*Math.sin(s*3)],head:[-.45,.12*Math.sin(p*.5+s),.25*Math.sin(p*.5+s*9)],jaw:[.55+.15*Math.sin(p)],shL:[-1.6+a*.55,0,.25],elL:[-.55-.3*c],shR:[-1.5-a*.55,0,-.25],elR:[-.55+.3*c],hipL:[-a*1.05-.1],hipR:[a*1.05-.1],knL:[.25+Math.max(0,c)*1.4],knR:[.25+Math.max(0,-c)*1.4]}},
};
export const mix=(a,b,k)=>mixv(a,b,clamp(k));
/* ---------- HERO STANCES (static key poses, blend them with kf/mix) ---------- */
export const ST={
 ready:{y:-.22,pel:[0,.35,0],spn:[.1,.15,0],head:[-.05,-.45,0],shR:[-2.35,.3,-.6],elR:[-.7],shL:[-.75,-.3,.35],elL:[-1.1],hipL:[-.45,0,.18],knL:[.5],hipR:[.35,0,-.2],knR:[.25]},
 raise:{y:-.05,spn:[-.12,0,0],head:[-.18,0,0],shR:[-2.85,0,-.25],elR:[-.15],up:1,shL:[.1,0,.5],elL:[-.7],hipL:[-.12,0,.2],hipR:[.12,0,-.2],knR:[.1]},
 point:{y:-.2,pel:[0,-.3,0],spn:[.12,-.25,0],head:[-.05,.5,0],shR:[-1.6,.1,-.1],elR:[-.05],shL:[.4,0,.5],elL:[-1.1],hipL:[.4,0,.12],knL:[.25],hipR:[-.6,0,-.1],knR:[.55]},
 crouch:{y:-.75,pel:[.15,0,0],spn:[.5,.2,0],head:[-.35,-.1,0],shR:[.35,0,-.6],elR:[-.35],shL:[-.7,0,.35],elL:[-1.0],hipL:[-1.25,0,.2],knL:[1.6],hipR:[.1,0,-.2],knR:[1.3]},
 gun:{y:-.15,pel:[0,.3,0],spn:[.05,.2,0],head:[-.03,-.4,0],shR:[-1.0,.25,-.05],elR:[-.3],shL:[-.95,-.55,.1],elL:[-.75],hipL:[-.4,0,.15],knL:[.4],hipR:[.3,0,-.18],knR:[.2]},
 heavy:{y:-.12,spn:[.02,-.15,0],head:[0,.1,0],shR:[-1.9,.2,-.7],elR:[-1.0],shL:[-.2,0,.55],elL:[-1.4],hipL:[-.15,0,.28],hipR:[.1,0,-.28],knL:[.15],knR:[.15]},
 tech:{y:-.08,pel:[0,-.3,0],spn:[.08,-.1,0],head:[.02,.35,0],shR:[-1.1,-.4,-.05],elR:[-1.3],shL:[-.85,-.2,.05],elL:[-1.15],hipL:[.15,0,.15],hipR:[-.25,0,-.15],knR:[.3]},
 fall:{y:.1,pel:[.1,0,0],spn:[.1,0,0],shR:[-2.6,0,-.5],elR:[-.4],shL:[-2.4,0,.7],elL:[-.4],hipL:[-1.1,0,.2],knL:[1.4],hipR:[-.3,0,-.2],knR:[1.1]},
 land:{y:-.95,pel:[.2,0,0],spn:[.55,0,0],head:[-.4,0,0],shR:[-.5,0,-.6],elR:[-.7],shL:[-1.0,0,.4],elL:[-.3],hipL:[-1.45,0,.25],knL:[1.9],hipR:[-.35,0,-.25],knR:[1.75]},
 cheer:{y:.05,spn:[-.08,0,0],head:[-.15,0,0],shR:[-2.8,0,-.45],elR:[-.3],up:1,shL:[-2.7,0,.45],elL:[-.3],hipL:[0,0,.18],hipR:[0,0,-.18]},
 guard:{y:-.12,pel:[0,.25,0],spn:[.04,.1,0],head:[-.03,-.3,0],shR:[-.55,-.1,-.42],elR:[-1.0],shL:[-.25,0,.4],elL:[-.75],hipL:[-.35,0,.18],knL:[.35],hipR:[.28,0,-.2],knR:[.2]},
 bow:{y:-.15,pel:[0,-.55,0],spn:[.03,-.25,0],head:[-.03,.7,0],shL:[-1.5,.75,.05],elL:[-.05],shR:[-1.45,-.75,-.25],elR:[-1.5],hipL:[-.35,0,.2],knL:[.3],hipR:[.3,0,-.2],knR:[.25]},
 cast:{y:-.12,pel:[0,.3,0],spn:[.05,.1,0],head:[-.1,-.25,0],shR:[-1.9,.1,-.35],elR:[-.5],shL:[-1.3,-.3,.35],elL:[-.35],hipL:[-.35,0,.18],knL:[.4],hipR:[.3,0,-.2],knR:[.25]},
 fists:{y:-.2,pel:[0,.35,0],spn:[.14,.15,0],head:[-.05,-.45,0],shR:[-.9,.2,-.25],elR:[-1.9],shL:[-1.1,-.3,.2],elL:[-1.6],hipL:[-.45,0,.18],knL:[.5],hipR:[.35,0,-.2],knR:[.25]}};
