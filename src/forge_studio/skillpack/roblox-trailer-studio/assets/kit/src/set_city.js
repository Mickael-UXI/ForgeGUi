import {T,V,rng} from './util.js';
import {GB,MAT,MATM,std,glowMat} from './geo.js';
import {makeSky,makeGround} from './sky_ground.js';
/* Street set: shops, lamps, power lines, hillside. Playable corridor: |x|<8, z from +40 to -110 (same contract as every set). */
const SIGNS=[['PADARIA','#5a1f0c','#ffd98a'],['FARMÁCIA','#06402a','#7dffb0'],['MERCADO','#0c2f66','#9fd6ff'],['PASTEL','#7a1010','#ffe05a'],['LAN HOUSE','#2a0c55','#ff7af0'],['AÇAÍ','#3b0a4d','#d89aff'],['BARBEARIA','#1a1a1a','#ff6a5a'],['PIZZARIA','#7a2a08','#fff0b0']];
const PAL=['#d9694a','#e0a33c','#3f9c95','#c9577d','#5a7fc0','#8f6bb0','#d8cba8','#6fa35c'];
function sign(txt,bg,fg,font='Bungee'){const c=document.createElement('canvas');c.width=512;c.height=112;const g=c.getContext('2d');g.fillStyle=bg;g.fillRect(0,0,512,112);g.strokeStyle=fg;g.lineWidth=6;g.strokeRect(8,8,496,96);g.fillStyle=fg;g.font=`64px ${font}`;g.textAlign='center';g.textBaseline='middle';g.fillText(txt,256,60,470);const t=new T.CanvasTexture(c);t.colorSpace=T.SRGBColorSpace;return t}
function awning(gb,w,x,y,z,c1,side){const n=Math.round(w/.7);for(let i=0;i<n;i++)gb.box(1.5,.1,w/n,x+side*.7,y,z-w/2+(i+.5)*w/n,i%2?'#f4efe2':c1,{r:.02,rz:-side*.35}).box(.08,.3,w/n,x+side*1.4,y-.4,z-w/2+(i+.5)*w/n,i%2?'#f4efe2':c1,{r:.03})}
export function buildCity(scene,refl,cfg={}){
 const R=rng(42),city={kind:'city',b:[],lamps:[]},grp=new T.Group();scene.add(grp);city.grp=grp;
 const Z0=-112,Z1=44,signs=(cfg.signs||SIGNS).map((q,i)=>Array.isArray(q)?q:[q,...SIGNS[i%SIGNS.length].slice(1)]);let si=0;
 for(const side of[-1,1]){let z=Z1;while(z>Z0){const w=10+R()*4,h=10+Math.floor(R()*5)*3.6,dep=11,cx=side*(13+dep/2),cz=z-w/2,x0=side*13;const col=PAL[Math.floor(R()*PAL.length)];const l=new GB,g=new GB,sh=new GB,g2=new T.Group();
  const tr='#'+new T.Color(col).lerp(new T.Color('#fff4dc'),.72).getHexString(),dk='#'+new T.Color(col).multiplyScalar(.55).getHexString();
  l.raw(dep,h,w-.25,cx,h/2,cz,col,{}).raw(dep+.5,.5,w-.05,cx,h+.1,cz,tr).raw(dep+.35,.35,w-.1,cx,4.4,cz,tr).raw(dep+.12,.9,w-.1,cx,.45,cz,dk);
  const nf=Math.floor((h-5)/3.4),nw=Math.max(2,Math.floor(w/3.2));
  for(let f=0;f<nf;f++)for(let k=0;k<nw;k++){const wz=z-(k+.5)*w/nw,wy=6.6+f*3.4,on=R()<.62;l.raw(.2,2.1,1.7,x0-side*.05,wy,wz,tr).raw(.36,.18,2.0,x0-side*.1,wy-1.1,wz,tr);const wc=on?['#ffc56b','#ffb14a','#ffe2a6','#9fdcff'][Math.floor(R()*4)]:'#1a2433';(on?g:sh).raw(.1,1.8,1.4,x0-side*.12,wy,wz,wc,{k:on?1.15+R()*.9:1});l.raw(.12,1.8,.09,x0-side*.18,wy,wz,tr).raw(.12,.09,1.4,x0-side*.18,wy+.1,wz,tr);
   if(R()<.22)l.box(.8,.65,1.1,x0-side*.45,wy-1.6,wz,'#d5d9dc',{r:.06}).cyl(.22,.22,.08,x0-side*.87,wy-1.6,wz,'#5c636b',{rz:1.57});if(R()<.18){l.raw(1.0,.14,2.3,x0-side*.5,wy-1.2,wz,tr);for(let b=0;b<6;b++)l.raw(.06,.8,.06,x0-side*.95,wy-.8,wz-1.05+b*.42,'#2d3138');l.raw(.08,.08,2.3,x0-side*.95,wy-.4,wz,'#2d3138');l.box(.4,.35,1.4,x0-side*.7,wy-.95,wz,'#8a4a2a').sph(.4,x0-side*.7,wy-.6,wz-.3,'#4f9e4a',{seg:7,seg2:5}).sph(.35,x0-side*.7,wy-.6,wz+.35,'#ff6f91',{seg:7,seg2:5})}}
  // shop front
  const s=signs[si++%signs.length];sh.raw(.12,2.6,w*.52,x0-side*.06,1.9,cz-w*.14,'#1a2433');g.raw(.1,2.4,w*.5,x0-side*.1,1.95,cz-w*.14,'#ffc987',{k:.5});l.raw(.24,2.9,.14,x0-side*.1,1.9,cz-w*.4,tr).raw(.24,2.9,.14,x0-side*.1,1.9,cz+w*.12,tr).raw(.3,3.0,1.6,x0-side*.04,1.6,cz+w*.3,dk).raw(.2,2.7,1.3,x0-side*.14,1.5,cz+w*.3,'#6b4a2b');for(let k=0;k<4;k++)l.raw(.2,.5,.55,x0-side*(.4+.0*k),1.0,cz-w*.32+k*w*.12,PAL[(k*3+si)%8]);
  awning(l,w*.62,x0,3.5,cz-w*.12,s[1]==='#1a1a1a'?'#c0392b':PAL[(si*3)%8],-side);
  const sm=new T.MeshBasicMaterial({map:sign(...s)});const sp=new T.Mesh(new T.PlaneGeometry(w*.56,1.25),sm);sp.position.set(x0-side*.32,5.0,cz-w*.1);sp.rotation.y=-side*Math.PI/2;g2.add(sp);l.raw(.3,1.4,w*.58,x0-side*.14,5.0,cz-w*.1,'#20242c');
  // roof
  if(R()<.6)l.cyl(1.4,1.25,1.7,cx-side*2,h+1.9,cz+R()*3-1.5,'#2f7fd0',{seg:18}).cyl(1.5,1.5,.2,cx-side*2,h+2.8,cz,'#2568ad',{seg:18}).raw(2.4,.9,2.4,cx-side*2,h+.7,cz,'#b8b2a4');if(R()<.6)l.cyl(.05,.05,3,x0+side*2,h+1.6,cz+2,'#8c95a4').raw(.05,.05,1.6,x0+side*2,h+2.8,cz+2,'#8c95a4').raw(.05,.05,1.1,x0+side*2,h+2.4,cz+2,'#8c95a4');
  const gm=glowMat(1);const M=(q,mt,c)=>{const G=q.geo();if(!G)return;const m=new T.Mesh(G,mt);m.receiveShadow=true;m.castShadow=!!c;g2.add(m)};M(l,MAT,1);M(sh,DARK);M(g,gm);grp.add(g2);city.b.push({z:cz,side,h,gm,sm,g:g2,seed:R()});z-=w}}
 // sidewalks, curbs, road
 const s=new GB;for(const x of[-1,1]){s.raw(5,.3,Z1-Z0+10,x*10.5,.15,(Z0+Z1)/2,'#8f8a84').raw(.3,.36,Z1-Z0+10,x*8.05,.18,(Z0+Z1)/2,'#c9c4ba');for(let z=Z0;z<Z1;z+=2.5)s.raw(4.7,.02,.06,x*10.5,.31,z,'#6d6963');
  // wave mosaic like calçada portuguesa
  for(let z=Z0;z<Z1;z+=.8)s.raw(.42,.02,.82,x*(10.6+Math.sin(z*1.1)*.9),.312,z,'#2f2e31')}
 const sw=new T.Mesh(s.geo(),MAT);sw.receiveShadow=true;grp.add(sw);
 city.road=makeGround(scene,refl,{style:'road',wet:cfg.wet??1});
 // lamps + poles
 const pl=new GB,lg=[];for(let z=36,i=0;z>Z0;z-=16,i++){const sd=i%2?1:-1,x=sd*8.9;pl.cyl(.13,.2,8.6,x,4.3,z,'#3d434e').cyl(.35,.4,.6,x,.6,z,'#3d434e').raw(2.6,.14,.14,x-sd*1.2,8.6,z,'#3d434e').box(1.1,.2,.5,x-sd*2.3,8.5,z,'#59616f');const gm=glowMat(1);const q=new GB().raw(.9,.08,.4,x-sd*2.3,8.37,z,'#ffc27a',{k:7});const me=new T.Mesh(q.geo(),gm);grp.add(me);city.lamps.push({p:V(x-sd*2.3,8.35,z),z,gm})}
 for(let z=40,i=0;z>Z0;z-=20,i++){const x=9.6;pl.cyl(.2,.26,12,x,6,z,'#7d6a55').raw(3.4,.2,.2,x,11.2,z,'#6b5a47').raw(2.6,.2,.2,x,10.2,z,'#6b5a47').cyl(.45,.45,1.2,x-.7,9.2,z,'#8d949e');for(const k of[-1.5,-.5,.5,1.5])pl.cyl(.07,.1,.3,x+k,11.45,z,'#a3532c');
  if(z-20>Z0)for(const[k,y,sg]of[[-1.5,11.5,1],[-.5,11.5,1.3],[.5,11.5,.9],[1.5,11.5,1.2],[-1.2,10.3,1.6],[0,9.9,1.9],[.2,9.7,1.4],[.4,9.6,2.1]]){const c=new T.CatmullRomCurve3([V(x+k,y,z),V(x+k,y-sg*.8,z-6),V(x+k,y-sg,z-10),V(x+k,y-sg*.8,z-14),V(x+k,y,z-20)]);pl.add(new T.TubeGeometry(c,8,.035,4),0,0,0,'#111318')}}
 // trees
 for(let i=0,z=30;z>Z0;z-=22,i++){const x=-10.8;pl.raw(1.8,.3,1.8,x,.35,z,'#6b4a2b').cyl(.22,.32,4.4,x,2.4,z,'#6b4a2b');const rr=rng(i+5);for(let k=0;k<7;k++)pl.box(1.6+rr()*1.4,1.3+rr(),1.6+rr()*1.4,x+(rr()-.5)*2.2,5+rr()*2,z+(rr()-.5)*2.2,['#3f8f45','#4fa552','#2f7a3d'][k%3],{r:.35,seg:2,ry:rr()})}
 // street props
 const pr=rng(9);for(let i=0;i<26;i++){const sd=pr()<.5?-1:1,x=sd*(9+pr()*3),z=Z1-6-pr()*120,k=i%5;if(k===0)pl.box(.9,1.3,.9,x,.95,z,'#2f8f5b',{r:.1}).box(1.0,.2,1.0,x,1.65,z,'#256f47',{r:.06});if(k===1)for(let q=0;q<3;q++)pl.sph(.5,x+q*.55-.5,.65,z+(q%2)*.5,'#1b1d22',{sy:.85,seg:9,seg2:7});if(k===2)pl.cyl(.28,.32,.9,x,.75,z,'#d8322a').sph(.28,x,1.2,z,'#d8322a').cyl(.12,.12,.8,x,.85,z,'#d8322a',{rz:1.57});if(k===3)pl.box(1,.8,1,x,.7,z,'#b08a55',{r:.03,ry:.4}).box(.8,.6,.8,x+.1,1.4,z,'#c49b62',{r:.03,ry:-.2});if(k===4)pl.box(.5,.1,2.2,x,.8,z,'#8a5a34').box(.1,.7,2.2,x+sd*.25,1.2,z,'#8a5a34').raw(.4,.5,.1,x,.55,z-.8,'#2d3138').raw(.4,.5,.1,x,.55,z+.8,'#2d3138')}
 // bandeirinhas
 const fl=new GB;for(const z of[10,-6,-22,-38]){const n=26;for(let i=0;i<=n;i++){const k=i/n,x=-13+26*k,y=9.5-Math.sin(k*3.1416)*1.7;if(i<n)fl.raw(26/n+.05,.04,.04,x+13/n,y-.0,z,'#efe6c0',{rz:-Math.cos(k*3.14)*.2});fl.raw(.55,.36,.03,x,y-.22,z,PAL[(i*3+(z&7))%8]).raw(.2,.3,.03,x-.17,y-.5,z,PAL[(i*3+(z&7))%8]).raw(.2,.3,.03,x+.17,y-.5,z,PAL[(i*3+(z&7))%8])}}
 const fm=new T.Mesh(fl.geo(),std({side:T.DoubleSide,roughness:.9}));grp.add(fm);city.flags=fm;
 const pm=new T.Mesh(pl.geo(),MAT);pm.castShadow=pm.receiveShadow=true;grp.add(pm);
 // hill with houses at the end
 const hl=new GB,hg=new GB,hr=rng(77);for(let i=0;i<340;i++){const a=hr(),row=Math.floor(hr()*13),x=(a-.5)*170,env=Math.max(0,1-Math.pow(Math.abs(x+12)/82,2)),y=row*3.1*env,z=-126-row*3.2-hr()*2;const w=3.4+hr()*2.6,h=3+hr()*2.2;hl.raw(w,h+6,4,x,y+h/2-3,z,PAL[Math.floor(hr()*8)],{k:.8});if(hr()<.8){hg.raw(.9,.9,.1,x-w*.2,y+h*.55,z+2.05,hr()<.8?'#ffc56b':'#9fdcff',{k:2.2});if(hr()<.5)hg.raw(.9,.9,.1,x+w*.25,y+h*.55,z+2.05,'#ffd58a',{k:2})}if(hr()<.3)hl.cyl(.7,.7,1,x,y+h+.5,z,'#2f7fd0',{seg:10})}
 city.hillG=glowMat(1);city.hillG.fog=false;const hm=new T.Mesh(hl.geo(),MAT);grp.add(hm,new T.Mesh(hg.geo(),city.hillG));city.hill=hm;const bk=new T.Mesh(new T.BoxGeometry(210,9,2),new T.MeshBasicMaterial({color:'#0c1424'}));bk.position.set(0,2,-126);grp.add(bk);const bf=new GB;for(let r=0;r<13;r++)for(let x=-84;x<=84;x+=4){const e=Math.max(0,1-Math.pow(Math.abs(x+12)/82,2)),h=r*3.1*e+3.2;bf.raw(4.05,h+4,1.5,x,h/2-2,-126-r*3.2-3.4,'#1a2440',{k:.7})}grp.add(new T.Mesh(bf.geo(),MAT));
 // sky
 city.sky=makeSky(scene);
 /* power(z)->0..1 */
 city.power=(f)=>{for(const b of city.b){const k=f(b.z,b.seed);b.gm.color.setScalar(k);b.sm.color.setScalar(.05+k*1.5)}for(const l of city.lamps){l.k=f(l.z,0);l.c=LAMPC;l.gm.color.setScalar(.02+l.k)}city.hillG.color.setScalar(.55*f(-130,0))};
 city.glowK=()=>{};return city}
const LAMPC=new T.Color('#ffb566');
const DARK=std({roughness:.15,metalness:.2});
