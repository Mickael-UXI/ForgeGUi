import * as T from 'three';
export {T};
export const PI=Math.PI;
export const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
export const lerp=(a,b,k)=>a+(b-a)*k;
export const inv=(a,b,x)=>clamp((x-a)/(b-a));
export const ss=(a,b,x)=>{const k=inv(a,b,x);return k*k*(3-2*k)};      // smoothstep
export const eo=k=>1-Math.pow(1-clamp(k),3);                            // ease out
export const ei=k=>Math.pow(clamp(k),3);                                // ease in
export const eio=k=>{k=clamp(k);return k<.5?4*k*k*k:1-Math.pow(-2*k+2,3)/2};
export const back=k=>{k=clamp(k);const c=1.9;return 1+(c+1)*Math.pow(k-1,3)+c*Math.pow(k-1,2)}; // overshoot
export const lin=x=>x;
export const hash=n=>{const s=Math.sin(n*127.1+311.7)*43758.5453;return s-Math.floor(s)};
export const rng=s=>()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
export const noise1=x=>{const i=Math.floor(x),f=x-i,u=f*f*(3-2*f);return lerp(hash(i),hash(i+1),u)*2-1};
export const V=(x,y,z)=>new T.Vector3(x,y,z);
export const C=(h,k=1)=>new T.Color(h).multiplyScalar(k);
/* hex helpers for palettes: shade(c,.6) darkens, tintTo(c,'#fff',.5) blends */
export const shade=(c,k)=>'#'+new T.Color(c).multiplyScalar(k).getHexString();
export const tintTo=(c,to,k)=>'#'+new T.Color(c).lerp(new T.Color(to),k).getHexString();
export const halton=(i,b)=>{let f=1,r=0;while(i>0){f/=b;r+=f*(i%b);i=Math.floor(i/b)}return r};
export const mixv=(a,b,k)=>{if(typeof a==='number')return lerp(a,b,k);if(Array.isArray(a))return a.map((x,i)=>lerp(x,b[i],k));const o={};for(const q of new Set([...Object.keys(a),...Object.keys(b)])){const A=a[q]??(Array.isArray(b[q])?b[q].map(()=>0):0),B=b[q]??(Array.isArray(A)?A.map(()=>0):0);o[q]=mixv(A,B,k)}return o};
/* keyframes: [[t,value|array|pose,ease?]...] */
export const kf=(t,ks)=>{if(t<=ks[0][0])return ks[0][1];for(let i=1;i<ks.length;i++){if(t<ks[i][0]){const a=ks[i-1],b=ks[i];let k=(t-a[0])/(b[0]-a[0]);k=(b[2]||(x=>x*x*(3-2*x)))(k);return mixv(a[1],b[1],k)}}return ks[ks.length-1][1]};
export const cut=(t,at,len=.18)=>t>=at?Math.max(0,1-(t-at)/len):0;      // flash / shake decay after an event
