"""python3 audio/mix.py  (from the project folder) reads out/info.json, writes audio/mix.wav at about -14 LUFS.
Music follows the shot tags, effects follow the shot cues, narration ducks both. Prints voice-over-bed in dB."""
import json,os,re,subprocess,sys
import numpy as np
from scipy.signal import butter,sosfilt,sosfiltfilt
from scipy.io import wavfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from synth import *; from music import compose
root=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); info=json.load(open(root+'/out/info.json',encoding='utf-8')); DUR=info['total']; N=int(SR*DUR); PADN=N+SR*4
s,sec=compose(PADN,info); fx,vo=Bus(PADN),Bus(PADN); fx.b+=s.fx.b; miss=set()
for c in info['cues']:
    if c['n'] not in SFX: miss.add(c['n']); continue
    f,h,r=SFX[c['n']]; x=f(c.get('p'),c.get('d')); g,p=c['g'],c.get('pan',0); fx.add(x,c['t'],g,p); s.hall.add(x,c['t'],g*h,p); s.room.add(x,c['t'],g*r,p)
if miss: sys.exit(f'sons desconhecidos: {sorted(miss)}. Use: {sorted(SFX)}')
def load(f):
    r=subprocess.run(['ffmpeg','-v','error','-i',f,'-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True)
    if r.returncode: sys.exit(f'nao consegui ler {f}: {r.stderr.decode()[:300]}')
    return np.frombuffer(r.stdout,np.float32).astype(float)
key=np.zeros(PADN); segs=[]; cache={}
for v in info['voice']:
    f=os.path.join(root,v['file'])
    if f not in cache:
        x=filt(load(f),85); x=x+.35*filt(x,2500,7000); e=sosfiltfilt(butter(1,12,fs=SR,output='sos'),np.abs(x)); ref=np.percentile(e[e>.01],80) if (e>.01).any() else .1; x=x*np.clip((np.maximum(e,1e-4)/ref)**-.35,.3,1.8); cache[f]=x/np.abs(x).max()
    raw=cache[f]; a,b=v.get('from',0),v.get('to',len(raw)/SR); x=fades(raw[int(a*SR):int(b*SR)],.02,.05); act=np.abs(x)>.02; x=sat(x*(.2/np.sqrt((x[act]**2).mean())),1.15)*v.get('gain',1); t0=v['at']; vo.add(x,t0,.95); s.hall.add(x,t0,.085); s.room.add(x,t0,.09); i=int(t0*SR); m=min(len(x),PADN-i); key[i:i+m]+=np.abs(x[:m]); segs.append((t0,len(x)/SR))
if segs: key=sosfiltfilt(butter(1,3.5,fs=SR,output='sos'),key); duck=1-np.clip(key/np.percentile(key[key>.02],70),0,1)*.76
else: duck=np.ones(PADN)
tt=np.arange(PADN)/SR; LEV={'calm':1.0,'tense':.75,'riser':.95,'drop':1.,'half':1.,'boss':1.,'charge':1.,'logo':1.05}
att=np.ones(PADN)
for a,b,c in sec: att[int(b*SR):int((b+c)*SR)]=LEV.get(a,1.)
att=sosfiltfilt(butter(1,8,fs=SR,output='sos'),att); mus,drums=s.mus.b,s.drums.b; mus=(mus+.75*filt(mus,2200))*att; drums=(drums+.55*filt(drums,3000))*np.clip(att*1.05,0,1.05)
hall,room=conv(s.hall.b,ir(2.6,6.5,180,6500,1)),conv(s.room.b,ir(.5,6,250,8000,2)); de=sosfilt(butter(1,9,fs=SR,output='sos'),np.abs(drums).sum(0)); pump=1-.32*np.clip(de/(np.percentile(de,97)+1e-9),0,1)
G=dict(d=.60,m=.56,f=.50,v=1.7); mg=info['music'].get('musicGain',1); fg=info['music'].get('sfxGain',1)
mix=(drums*G['d']+mus*G['m']*pump)*mg*duck+(fx.b*G['f']*fg+hall*.75)*(1-(1-duck)*.8)+room*.6+vo.b*G['v']; mix=mix[:,:N]; bed=mix-(vo.b*G['v'])[:,:N]
lv=lambda x: 20*np.log10(np.sqrt((x**2).mean())+1e-9)
for t0,l in segs:
    i,j=int(t0*SR),min(N,int((t0+l)*SR)); print(f'voz {t0:5.2f}s  voz acima do fundo (300-4k Hz) = {lv(filt((vo.b*G["v"])[:,i:j],300,4000))-lv(filt(bed[:,i:j],300,4000)):5.1f} dB')
print('nivel por segundo',[round(lv(mix[:,i*SR:(i+1)*SR])) for i in range(int(DUR))])
g=np.ones(N); t=tt[:N]
for a,b,c in sec:   # a breath of silence right before the logo makes its hit feel bigger
    if a=='logo' and b>1: g*=np.interp(t,[b-.28,b-.07,b-.015,b],[1,.04,0,1])
g*=np.interp(t,[DUR-.45,DUR-.02],[1,0]); mix=filt(mix*g,28); mix=mix+.6*filt(mix,1100)-.2*filt(mix,None,62);   # tilt towards the range phone speakers reproduce
pre=root+'/audio/premaster.wav'; out=root+'/audio/mix.wav'; wavfile.write(pre,SR,(mix/np.abs(mix).max()*.9).T.astype(np.float32))
def measure(f):
    e=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',f,'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True,encoding='utf-8',errors='replace').stderr; e=e[e.rindex('Summary:'):]; return float(re.search(r'I:\s+(-?[\d.]+)',e)[1]),float(re.search(r'Peak:\s+(-?[\d.]+)',e)[1])
target=info['music'].get('lufs',-14); vol=0.; lim=.84
for _ in range(7):
    subprocess.run(['ffmpeg','-v','error','-y','-i',pre,'-af',f'acompressor=threshold=-14dB:ratio=1.8:attack=20:release=200:makeup=1,volume={vol:.2f}dB,alimiter=limit=0.80:level=false:attack=4:release=80,alimiter=limit={lim:.3f}:level=false','-ar','48000',out],check=True); I,P=measure(out)
    if abs(I-target)<.4 and P<=-1: break
    if P>-1: lim*=10**((-1.3-P)/20)      # true peak above -1 dB can clip after AAC
    vol+=(target-I)*1.05
print(f'mix.wav {DUR:.2f}s  {I} LUFS  pico {P} dBFS')
