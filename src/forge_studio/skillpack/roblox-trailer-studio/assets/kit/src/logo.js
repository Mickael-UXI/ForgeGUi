import {T,C,PI} from './util.js';
import {GB,std,glowMat} from './geo.js';
import {TTFLoader} from 'three/examples/jsm/loaders/TTFLoader.js';
import {Font} from 'three/examples/jsm/loaders/FontLoader.js';
/* Extruded neon logo. cfg.logo = {rows:[{text,size,color,neon,accent?}], drips?} or the short form {text, accent}.
 * An accent row lands later than the others (its own hit), can be tilted and can drip slime. */
export function normalizeLogo(L,title){
 if(L?.rows)return L.rows.map(q=>({size:3.3,neon:'#23cfff',color:'#28324a',...q}));
 const t=(L?.text||title||'MEU JOGO').toUpperCase(),n=L?.neon||'#23cfff',c=L?.color||'#28324a',a=L?.accentColor||'#ffd34a';
 const words=t.split(' ');const rows=[];
 if(L?.accent){rows.push({text:t,size:3.3,neon:n,color:c},{text:L.accent.toUpperCase(),size:L.accentSize||5.2,neon:a,color:L.accentBase||'#2a2f22',accent:true,inline:L.inline??L.accent.length<=2,drips:L.drips,tilt:L.tilt??-.08})}
 else if(words.length>1&&t.length>9){const last=words.pop();rows.push({text:words.join(' '),size:2.9,neon:n,color:c},{text:last,size:4.4,neon:a,color:L?.accentBase||'#2a2f22',accent:true,tilt:0,drips:L?.drips})}
 else rows.push({text:t,size:4.2,neon:n,color:c});
 return rows}
export function makeLogo(rows){
 const bin=Uint8Array.from(atob(window.FONT64),c=>c.charCodeAt(0)).buffer,font=new Font(new TTFLoader().parse(bin)),grp=new T.Group(),letters=[];
 const mk=(ch,q)=>{const{size,color,neon}=q,depth=size*.26,tube=size*.0175;const sh=font.generateShapes(ch,size),g=new T.ExtrudeGeometry(sh,{depth,bevelEnabled:true,bevelSize:.07,bevelThickness:.08,bevelSegments:2,curveSegments:6});g.computeBoundingBox();const bb=g.boundingBox,cx=(bb.min.x+bb.max.x)/2;
  const L=new GB;L.add(g,-cx,0,0,color);const N=new GB;
  const line=pts=>{const n=pts.length;for(let i=0;i<n;i++){const a=pts[i],b=pts[(i+1)%n],d=Math.hypot(b.x-a.x,b.y-a.y);if(d<.004)continue;N.cyl(tube,tube,d+tube*.6,(a.x+b.x)/2-cx,(a.y+b.y)/2,depth+.16,neon,{rz:Math.atan2(b.y-a.y,b.x-a.x)-PI/2,seg:7,k:1})}};
  for(const s of sh){line(s.getPoints(6));s.holes.forEach(h=>line(h.getPoints(6)))}
  const o=new T.Group(),gm=glowMat(0),m=new T.Mesh(L.geo(),std({roughness:.3,metalness:.5,emissive:new T.Color(neon),emissiveIntensity:0}));m.castShadow=true;
  // dark sticker outline: hidden at night, shown under a bright sky where neon alone has no contrast
  const e=size*.085,bg=new T.ExtrudeGeometry(sh,{depth:size*.08,bevelEnabled:true,bevelSize:e,bevelThickness:.12,bevelSegments:1,curveSegments:6}),back=new T.Mesh(bg,new T.MeshBasicMaterial({color:new T.Color(neon).multiplyScalar(.06).add(new T.Color(.008,.008,.02)),fog:false}));back.position.set(-cx,0,-size*.1);back.visible=false;
  o.add(m,back,new T.Mesh(N.geo(),gm));return{o,gm,m,back,w:bb.max.x-bb.min.x,h:bb.max.y,lo:bb.min.y,neon:new T.Color(neon),accent:!!q.accent,size}};
 const lines=[];for(const q of rows){const inl=q.inline&&lines.length;const ln=inl?lines[lines.length-1]:{items:[],w:0,h:0,lo:0};if(!inl)lines.push(ln);
  for(const ch of q.text){if(ch===' '){ln.w+=q.size*.36;continue}const l=mk(ch,q);l.x=ln.w+l.w/2;l.dy=inl?-(q.size-3.3)*.36:0;ln.w+=l.w+q.size*.115;ln.h=Math.max(ln.h,l.h+l.dy);ln.lo=Math.min(ln.lo,l.lo+l.dy);l.o.rotation.z=q.tilt||0;ln.items.push(l);letters.push(l);
   if(q.drips){const d=new GB,k=q.size/5.6;[[-.3,1.1],[-.12,.6],[.1,1.5],[.26,.7]].forEach(([f,len])=>{const x=f*l.w;d.box(.26*k,len*k,.3*k,x,-.05-len*k/2+.1,l.size*.22,q.neon,{r:.12*k,seg:2}).sph(.2*k,x,-.05-len*k+.1,l.size*.22,q.neon)});l.dm=glowMat(0);l.o.add(new T.Mesh(d.geo(),l.dm))}}
  ln.w-=q.size*.115}
 const GAP=.75;let y=0;for(let i=lines.length-1;i>=0;i--){const ln=lines[i];if(i<lines.length-1)y-=ln.lo;/* cedilla of the upper row must clear the accents of the lower one */for(const l of ln.items){l.o.position.set(l.x-ln.w/2,y+l.dy,l.accent?.3:0);grp.add(l.o)}y+=ln.h+GAP}
 const W=Math.max(...lines.map(l=>l.w)),H=y-GAP;
 letters.forEach((l,i)=>l.i=i);return{grp,letters,W,H,lines:lines.length}}
