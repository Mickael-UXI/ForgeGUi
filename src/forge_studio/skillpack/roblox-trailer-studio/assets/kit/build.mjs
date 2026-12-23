/* node build.mjs -> out/app.js, out/index.html, out/info.json (timeline + sound cues). Fails on config mistakes. */
import {build} from 'esbuild';import fs from 'fs';import path from 'path';import {pathToFileURL} from 'url';
const cwd=process.cwd();fs.mkdirSync('out',{recursive:true});
/* TTFLoader imports opentype.js from a CDN URL; point it at the installed copy so nothing is fetched at render time */
const ot={name:'opentype-local',setup(b){b.onResolve({filter:/opentype/},a=>a.path.startsWith('http')||a.path.includes('libs/opentype')?{path:path.join(cwd,'node_modules/opentype.js/dist/opentype.module.js')}:undefined)}};
await build({entryPoints:['src/main.js'],bundle:true,outfile:'out/app.js',logLevel:'error',plugins:[ot]});
fs.writeFileSync('out/_info_entry.js',"import cfg from '../trailer.config.js';import {info} from '../src/timeline.js';export default info(cfg);");
await build({entryPoints:['out/_info_entry.js'],bundle:true,format:'esm',platform:'node',outfile:'out/_info.mjs',logLevel:'error',plugins:[ot]});
const info=(await import(pathToFileURL(path.join(cwd,'out/_info.mjs')).href+'?'+Date.now())).default;fs.writeFileSync('out/info.json',JSON.stringify(info,null,1));
const f={Bungee:'Bungee-Regular',Anton:'Anton-Regular',RussoOne:'RussoOne-Regular',LilitaOne:'LilitaOne-Regular'};
fs.writeFileSync('out/index.html','<!doctype html><meta charset="utf-8"><style>'+Object.entries(f).map(([n,p])=>`@font-face{font-family:${n};src:url(data:font/ttf;base64,${fs.readFileSync('fonts/'+p+'.ttf','base64')})}`).join('')+'</style><script>window.FONT64="'+fs.readFileSync('fonts/Bungee-Regular.ttf','base64')+'"</script><body style="margin:0"></body>');
for(const w of info.warn)console.log('aviso:',w);if(info.err.length){for(const e of info.err)console.log('ERRO:',e);process.exit(1)}
console.log(`ok "${info.title}" ${info.total}s, ${info.shots.length} planos, ${info.cues.length} sons`);for(const s of info.shots)console.log(`  ${s.at.toFixed(2).padStart(6)}s  ${String(s.dur).padEnd(5)} ${s.shot.padEnd(12)} ${s.music}`);
