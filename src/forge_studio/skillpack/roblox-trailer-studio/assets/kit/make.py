#!/usr/bin/env python3
"""One entry point for the whole job. Run inside the project folder.

  python3 make.py check               validate trailer.config.js, list the shots
  python3 make.py previa              contact sheet, 4 frames per shot        -> out/previa.jpg
  python3 make.py previa --shot 3     12 frames of shot number 3 (0 = first)   -> out/previa_3.jpg
  python3 make.py audio               score + effects + voice                  -> audio/mix.wav
  python3 make.py rascunho            whole video, 960x540, light quality      -> out/rascunho.mp4
  python3 make.py final               whole video, 1920x1080, full quality     -> out/final.mp4 + out/final_720p.mp4

Options: --vertical (1080x1920 for Shorts/TikTok/Reels), --workers N, --tempo SECONDS (stop after that time and exit 3;
run the same command again to continue), --qualidade N (sub-frames per frame), --limpar (discard frames already rendered)."""
import argparse,glob,hashlib,json,os,re,shutil,subprocess,sys,time
R=os.path.dirname(os.path.abspath(__file__)); os.chdir(R)
U=dict(text=True,encoding='utf-8',errors='replace')      # Windows would read the output in its own code page
def run(c,**k): return subprocess.run(c,**k)
def die(m,c=1): print(m); sys.exit(c)
def need():
    for b in('node','ffmpeg','ffprobe'):
        if not shutil.which(b): die(f'falta o programa "{b}"')
    if not os.path.isdir('node_modules/three') or not os.path.isdir('node_modules/esbuild'): print('instalando dependencias (npm install)...'); (run([shutil.which('npm') or 'npm','install','--no-audit','--no-fund','--silent']).returncode==0) or die('npm install falhou')
def build(quiet=False):
    r=run(['node','build.mjs'],capture_output=True,**U)
    if r.returncode or not quiet: print((r.stdout+r.stderr).strip())
    if r.returncode: sys.exit(1)
    return json.load(open('out/info.json',encoding='utf-8'))
def signature():   # frames rendered from an older config or code must never be mixed with new ones
    h=hashlib.sha1(); h.update(open('out/app.js','rb').read()); return h.hexdigest()[:12]
def render(W,H,N,d,spec,workers,maxt=0,resume=False):
    ps=[]
    for i in range(workers):
        e=dict(os.environ,PART=f'{i}/{workers}')
        if resume: e['SKIP']='1'
        if maxt: e['MAXT']=str(maxt)
        ps.append(subprocess.Popen(['node','render.cjs',str(W),str(H),str(N),d,spec],env=e,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,**U))
    bad=0
    for i,p in enumerate(ps):
        o=p.communicate()[0]; bad|=p.returncode
        for l in o.splitlines():
            if 'cena pronta' not in l and not re.match(r'^\d+/\d+ ',l): print(f'  [{i}] {l}')
    if bad: die('a renderizacao teve erro (veja acima)')
def frames(d): return {int(os.path.basename(f)[1:6]) for f in glob.glob(d+'/f*.jpg')}
def audio():
    r=run([sys.executable,'audio/mix.py'],capture_output=True,**U); print((r.stdout+r.stderr).strip()); r.returncode and sys.exit(1)
def encode(d,out,info,crf,rate,size=None):
    vf='scale='+(size+':flags=lanczos:' if size else '')+'in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p'
    c=['ffmpeg','-v','error','-y','-framerate',str(info['fps']),'-i',d+'/f%05d.jpg','-i','audio/mix.wav','-vf',vf,'-c:v','libx264','-preset','medium','-crf',str(crf),'-maxrate',rate,'-bufsize',str(int(rate[:-1])*2)+'M','-profile:v','high','-color_primaries','bt709','-color_trc','bt709','-colorspace','bt709','-color_range','tv','-c:a','aac','-b:a','256k','-t',str(info['total']),'-movflags','+faststart',out]
    run(c).returncode and die('ffmpeg falhou ao juntar o video')
def verify(out,info):
    j=json.loads(run(['ffprobe','-v','error','-count_packets','-show_entries','stream=codec_type,codec_name,width,height,nb_read_packets,avg_frame_rate:format=duration,size','-of','json',out],capture_output=True,**U).stdout)
    v=next(s for s in j['streams'] if s['codec_type']=='video'); ok=True; want=round(info['total']*info['fps'])
    if int(v['nb_read_packets'])!=want: ok=False; print(f"ATENCAO: {v['nb_read_packets']} quadros, esperado {want}")
    if not any(s['codec_type']=='audio' for s in j['streams']): ok=False; print('ATENCAO: sem audio')
    b=run(['ffmpeg','-hide_banner','-nostats','-i',out,'-vf','blackdetect=d=0.7:pix_th=0.06','-an','-f','null','-'],capture_output=True,**U).stderr
    for m in re.findall(r'black_start:([\d.]+) black_end:([\d.]+)',b): print(f'aviso: trecho preto de {m[0]}s a {m[1]}s')
    e=run(['ffmpeg','-hide_banner','-nostats','-i',out,'-af','ebur128=peak=true','-vn','-f','null','-'],capture_output=True,**U).stderr; e=e[e.rindex('Summary:'):]
    print(f"{out}: {v['width']}x{v['height']} {v['codec_name']} {v['avg_frame_rate']} fps, {float(j['format']['duration']):.2f}s, {int(j['format']['size'])/1e6:.1f} MB, {re.search(r'I:\s+(-?[\d.]+)',e)[1]} LUFS, pico {re.search(r'Peak:\s+(-?[\d.]+)',e)[1]} dBFS -> {'OK' if ok else 'COM PROBLEMA'}"); return ok
def main():
    a=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('cmd',choices=['check','previa','audio','rascunho','final']); a.add_argument('--vertical',action='store_true'); a.add_argument('--shot',type=int); a.add_argument('--workers',type=int,default=max(1,min(3,(os.cpu_count() or 2)-1))); a.add_argument('--tempo',type=float,default=0); a.add_argument('--qualidade',type=int); a.add_argument('--limpar',action='store_true'); o=a.parse_args()
    need(); info=build(quiet=o.cmd in('audio',)); fps=info['fps']; last=round(info['total']*fps)-1; tag='_vertical' if o.vertical else ''
    if o.cmd=='check': return
    if o.cmd=='audio': return audio()
    if o.cmd=='previa':
        W,H=(432,768) if o.vertical else (832,468)
        if o.shot is not None:
            if not 0<=o.shot<len(info['shots']): die(f"--shot vai de 0 a {len(info['shots'])-1}")
            s=info['shots'][o.shot]; fs=[s['at']+s['dur']*(i+.5)/12 for i in range(12)]; out=f'out/previa_{o.shot}{tag}.jpg'
        else: fs=[s['at']+s['dur']*k for s in info['shots'] for k in(.12,.38,.62,.86)]; out=f'out/previa{tag}.jpg'
        fs=sorted({min(last,round(t*fps)) for t in fs}); d='out/_previa'; shutil.rmtree(d,ignore_errors=True); render(W,H,o.qualidade or 2,d,','.join(map(str,fs)),o.workers); return sys.exit(run([sys.executable,'sheet.py',d,out,'8' if o.vertical else '4',','.join(map(str,fs))]).returncode)
    W,H,N=(960,540,2) if o.cmd=='rascunho' else (1920,1080,8)
    if o.vertical: W,H=H,W
    N=o.qualidade or N; d=f'out/_{o.cmd}{tag}'; sig=f'{signature()} {W}x{H} N{N}'; sf=d+'/assinatura.txt'
    if o.limpar or (os.path.isdir(d) and (not os.path.exists(sf) or open(sf).read()!=sig)): print('config ou codigo mudou: descartando quadros antigos'); shutil.rmtree(d,ignore_errors=True)
    os.makedirs(d,exist_ok=True); open(sf,'w').write(sig); miss=set(range(last+1))-frames(d)
    if miss:
        print(f'{len(miss)} de {last+1} quadros para renderizar, {o.workers} processos'); T=time.time(); render(W,H,N,d,'all',o.workers,o.tempo,True); left=set(range(last+1))-frames(d); done=len(miss)-len(left)
        if left: die(f'feitos {done} em {time.time()-T:.0f}s. Faltam {len(left)} quadros (~{len(left)*(time.time()-T)/max(1,done):.0f}s). Rode o mesmo comando para continuar.',3)
    audio(); out=f'out/{o.cmd}{tag}.mp4'; encode(d,out,info,18 if o.cmd=='final' else 23,'16M' if o.cmd=='final' else '4M'); ok=verify(out,info)
    if o.cmd=='final': lite=f'out/final{tag}_720p.mp4'; encode(d,lite,info,23,'5M','720:1280' if o.vertical else '1280:720'); ok&=verify(lite,info)
    sys.exit(0 if ok else 1)
if __name__=='__main__': main()
