import * as S from './stage.js';
import cfg from '../trailer.config.js';
import {ALL,resolve} from './timeline.js';
const TL=resolve(cfg);let cur=TL.list[0];
/* The shot is picked on the first sub-frame only, so motion blur never crosses a cut. */
function update(t,k){if(!k){cur=TL.list[0];for(const s of TL.list)if(t>=s.at-1e-6)cur=s}const u=Math.max(0,t-cur.at);S.begin(u);S.vfx.t=u;const p=ALL[cur.shot].draw(u,cur);const x=p.text;p.text=x&&((g,W,H)=>x(g,W,H));S.vfx.end(S.scene.fog);return p}
window.init=async(w,h)=>{await document.fonts.ready;for(const f of['Bungee','Anton','RussoOne','LilitaOne'])await document.fonts.load('40px '+f);if(TL.err.length)throw Error(TL.err.join('\n'));S.setup(w,h,cfg);S.E.onRefl=k=>{S.vfx.glow.m.uniforms.rf.value=k};return{total:TL.total,shots:TL.list.length}};
window.render=(f,N,fps)=>S.E.frame(S.scene,S.cam,f/fps,fps,N,update,[S.set.road,S.vfx.smoke.mesh],[S.L.dir,...S.L.sp]);
window.grab=(q=.95)=>S.E.r.domElement.toDataURL('image/jpeg',q);
window.TL=TL.list;
