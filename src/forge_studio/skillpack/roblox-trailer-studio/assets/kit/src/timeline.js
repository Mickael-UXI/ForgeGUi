import {PRE} from './presets.js';
import {CUSTOM} from '../shots.custom.js';
import {OPTIONS,WEAPONS} from './heroes.js';
import {FOES,BOSS_SKIN} from './creatures.js';
import {ELEMENTS,RARITY} from './fx.js';
import {MOODS} from './moods.js';
import {BIOMES} from './set_nature.js';
import {PROPS} from './props.js';
/* Turns config.timeline into a resolved list and reports every mistake at once, before any frame is rendered. */
export const ALL={...PRE,...CUSTOM};
const HAVE={heroes:c=>Object.keys(c.heroes||{}).length,foes:c=>(c.foes||[]).length,pets:c=>Object.keys(c.pets||{}).length,boss:c=>c.boss?1:0};
/* wrong names fail here with the list of valid ones, instead of falling back to a default nobody notices */
function names(c,err){const chk=(w,v,ok)=>{for(const x of [].concat(v??[]))if(!ok.includes(x))err.push(`${w}: "${x}" does not exist. Use: ${ok.join(', ')}`)};
 for(const[k,h]of Object.entries(c.heroes||{})){const w=`heroes.${k}`;chk(w+'.hair',h.hair,OPTIONS.hair);chk(w+'.hat',h.hat,OPTIONS.hat);chk(w+'.extras',h.extras,OPTIONS.extras);chk(w+'.weapon',h.weapon,WEAPONS);chk(w+'.element',h.element,ELEMENTS)}
 (c.foes||[]).forEach((f,i)=>chk(`foes[${i}].kind`,f.kind,FOES));for(const[k,p]of Object.entries(c.pets||{})){chk(`pets.${k}.form`,p.form,['quad','blob','bird','chibi','snake']);chk(`pets.${k}.rarity`,p.rarity,Object.keys(RARITY))}
 if(c.boss){chk('boss.kind',c.boss.kind,['titan','serpent']);chk('boss.skin',c.boss.skin,Object.keys(BOSS_SKIN))}
 chk('set.kind',c.set?.kind,['city','nature','arena']);if(c.set?.kind==='nature')chk('set.biome',c.set.biome,Object.keys(BIOMES));
 (c.timeline||[]).forEach((s,i)=>{chk(`timeline[${i}].mood`,s.mood,Object.keys(MOODS));chk(`timeline[${i}].music`,s.music,['calm','tense','riser','drop','half','boss','charge','logo']);chk(`timeline[${i}].pieces`,s.pieces,Object.keys(PROPS))});chk('audio.style',c.audio?.style,['epico','sombrio','alegre','folclore'])}
export function resolve(cfg){const err=[],warn=[];names(cfg,err);let at=0;const list=(cfg.timeline||[]).map((q,i)=>{const p=ALL[q.shot],tag=`timeline[${i}] "${q.shot}"`;if(!p){err.push(`${tag}: unknown shot. Use: ${Object.keys(ALL).join(', ')}`);return null}
  const n0=Math.min(q.count||4,HAVE.heroes(cfg)),r4=x=>Math.round(x*1e4)/1e4;const s={...q,dur:q.dur??(q.shot==='esquadrao'?r4(.5+n0*(q.step||.5)+1):p.dur),at:r4(q.at??at)};if(q.shot==='esquadrao')s.count=n0;at=s.at+s.dur;for(const n of p.needs||[])if(!HAVE[n](cfg))err.push(`${tag}: needs config.${n}`);
  if(s.hero&&!cfg.heroes?.[s.hero])err.push(`${tag}: hero "${s.hero}" is not in config.heroes`);if(s.pet&&!cfg.pets?.[s.pet])err.push(`${tag}: pet "${s.pet}" is not in config.pets`);for(const k of s.pets||[])if(!cfg.pets?.[k])err.push(`${tag}: pet "${k}" is not in config.pets`);
  if(s.dur<p.dur*.55)warn.push(`${tag}: ${s.dur}s is short for this preset (designed for ${p.dur}s)`);return s}).filter(Boolean);
 list.sort((a,b)=>a.at-b.at);list.forEach((s,i)=>{const n=list[i+1];if(n&&n.at-(s.at+s.dur)>.01)err.push(`gap between "${s.shot}" (ends ${(s.at+s.dur).toFixed(2)}s) and "${n.shot}" (starts ${n.at}s)`);if(n&&s.at+s.dur-n.at>.01)warn.push(`"${s.shot}" is cut by "${n.shot}" at ${n.at}s`)});
 const beat=60/(cfg.audio?.bpm||120);list.forEach(s=>{const k=s.at/beat;if(Math.abs(k-Math.round(k))>.02)warn.push(`"${s.shot}" starts at ${s.at}s, off the beat (use multiples of ${beat.toFixed(3)}s so cuts land on the music)`)});
 if(!list.length)err.push('config.timeline is empty');const total=list.length?Math.max(...list.map(s=>s.at+s.dur)):0;return{list,total,err,warn}}
/* sound events + music sections for audio/mix.py */
export function info(cfg){const r=resolve(cfg),cues=[];for(const s of r.list)for(const[t,n,g,o]of ALL[s.shot].cues?.(s)||[])if(t<s.dur+.6)cues.push({t:+(s.at+t).toFixed(4),n,g:g??1,...(o||{})});for(const c of cfg.audio?.extra||[])cues.push(c);
 return{title:cfg.title,fps:cfg.fps||24,total:r.total,err:r.err,warn:r.warn,music:{bpm:120,style:'epico',root:38,...(cfg.audio||{}),extra:undefined},voice:cfg.voice||[],shots:r.list.map(s=>({shot:s.shot,at:s.at,dur:s.dur,music:s.music||ALL[s.shot].music||'calm'})),cues:cues.sort((a,b)=>a.t-b.t)}}
