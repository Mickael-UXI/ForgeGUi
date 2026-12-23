import {T,V,rng} from './util.js';
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import {mergeGeometries} from 'three/examples/jsm/utils/BufferGeometryUtils.js';
export const rimU={uRim:{value:new T.Color(.2,.35,.6)}};
const lerpS=r=>4+110*Math.pow(1-r,2);
export function std(o={}){const{roughness=.55,metalness=0,...rest}=o;const m=new T.MeshPhongMaterial({vertexColors:true,shininess:lerpS(roughness),specular:new T.Color().setScalar(.06+.5*metalness+(1-roughness)*.1),...rest});
 m.onBeforeCompile=s=>{s.uniforms.uRim=rimU.uRim;s.fragmentShader='uniform vec3 uRim;\n'+s.fragmentShader.replace('#include <emissivemap_fragment>','#include <emissivemap_fragment>\n float rf=pow(1.-saturate(dot(normal,normalize(vViewPosition))),3.2);totalEmissiveRadiance+=uRim*rf*(.35+.65*saturate(normal.y+.35))*(diffuseColor.rgb*.6+.4);')};return m}
export const MAT=std();export const MATM=std({roughness:.32,metalness:.55});
/* unlit HDR: color*power */
export const glowMat=(p=1)=>{const m=new T.MeshBasicMaterial({vertexColors:true});m.color.setScalar(p);return m};
const _c=new T.Color(),_m=new T.Matrix4(),_q=new T.Quaternion(),_e=new T.Euler();
export class GB{
 constructor(){this.a=[]}
 add(g,x,y,z,c,o={}){g=g.index?g.toNonIndexed():g;for(const k of Object.keys(g.attributes))if(k!=='position'&&k!=='normal')g.deleteAttribute(k);
  _e.set(o.rx||0,o.ry||0,o.rz||0);_q.setFromEuler(_e);_m.compose(V(x,y,z),_q,V(o.sx||1,o.sy||1,o.sz||1));g.applyMatrix4(_m);
  _c.set(c);if(o.k)_c.multiplyScalar(o.k);const n=g.attributes.position.count,a=new Float32Array(n*3);
  const ny=g.attributes.normal,py=g.attributes.position;for(let i=0;i<n;i++){let f=1;if(o.grad){f=1+o.grad*((py.getY(i)-y))}a[i*3]=_c.r*f;a[i*3+1]=_c.g*f;a[i*3+2]=_c.b*f}
  g.setAttribute('color',new T.BufferAttribute(a,3));this.a.push(g);return this}
 box(w,h,d,x,y,z,c,o={}){const r=Math.min(o.r??.07,w*.49,h*.49,d*.49);return this.add(r>.012?new RoundedBoxGeometry(w,h,d,o.seg||1,r):new T.BoxGeometry(w,h,d),x,y,z,c,o)}
 raw(w,h,d,x,y,z,c,o={}){return this.add(new T.BoxGeometry(w,h,d),x,y,z,c,o)}
 cyl(a,b,h,x,y,z,c,o={}){return this.add(new T.CylinderGeometry(a,b,h,o.seg||14),x,y,z,c,o)}
 sph(r,x,y,z,c,o={}){return this.add(new T.SphereGeometry(r,o.seg||14,o.seg2||10),x,y,z,c,o)}
 tor(r,t,x,y,z,c,o={}){return this.add(new T.TorusGeometry(r,t,8,o.seg||22,o.arc||6.283),x,y,z,c,o)}
 geo(){return this.a.length?mergeGeometries(this.a):null}
}
