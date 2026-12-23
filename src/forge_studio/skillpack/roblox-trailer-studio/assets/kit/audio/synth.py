"""Instruments and sound effects, synthesised with numpy/scipy. No samples, so nothing here needs a licence."""
import numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
SR=48000; R=np.random.default_rng(7)
def T(d): return np.arange(int(SR*d))/SR
def filt(x,lo=None,hi=None,o=2):
    if lo and hi: s=butter(o,[lo,min(hi,SR*.48)],'band',fs=SR,output='sos')
    elif lo: s=butter(o,lo,'high',fs=SR,output='sos')
    else: s=butter(o,min(hi,SR*.48),'low',fs=SR,output='sos')
    return sosfilt(s,x,axis=-1)
def noise(d): return R.standard_normal(int(SR*d))
def fades(x,a=.004,b=.01):
    x=x.copy(); na,nb=max(1,int(a*SR)),max(1,int(b*SR)); x[...,:na]*=np.linspace(0,1,na); x[...,-nb:]*=np.linspace(1,0,nb); return x
def phase(f): return 2*np.pi*np.cumsum(f)/SR
def sat(x,g=1.): return np.tanh(x*g)
def m2f(m): return 440*2**((m-69)/12)
def saw(f,d,det=0.,ph=None):
    t=T(d); f=f*2**(det/1200); p=(t*f+(R.random() if ph is None else ph))%1; dt=f/SR; y=2*p-1
    a=p<dt; b=p>1-dt; u=p[a]/dt; y[a]-=2*u-u*u-1; u=(p[b]-1)/dt; y[b]-=u*u+2*u+1; return y
class Bus:
    def __init__(s,n): s.b=np.zeros((2,n))
    def add(s,x,t,g=1.,pan=0.):
        i=int(round(t*SR))
        if i<0: x=x[...,-i:]; i=0
        if i>=s.b.shape[1]: return
        if x.ndim==1: a=(np.clip(pan,-1,1)+1)*np.pi/4; x=np.stack([x*np.cos(a),x*np.sin(a)])*1.2
        n=min(x.shape[1],s.b.shape[1]-i); s.b[:,i:i+n]+=x[:,:n]*g
def ir(d,k,lo,hi,seed):
    r=np.random.default_rng(seed); t=T(d); x=r.standard_normal((2,len(t)))*np.exp(-k*t/d); x=filt(x,lo,hi); x[:,:int(.012*SR)]*=.2; return x/np.sqrt((x**2).sum(1,keepdims=True))
def conv(b,h): return np.stack([fftconvolve(b[i],h[i])[:b.shape[1]] for i in(0,1)])
# ---------- drums
def kick(d=.42,f0=170,f1=46,g=1.6): t=T(d); x=np.sin(phase(f1+(f0-f1)*np.exp(-t*38)))*np.exp(-t*9); x+=.5*filt(noise(d),2000)*np.exp(-t*220); return fades(sat(x,g))
def snare(d=.35): t=T(d); return fades(sat(.6*np.sin(phase(190+90*np.exp(-t*60)))*np.exp(-t*24)+.7*filt(noise(d),1200,9500)*np.exp(-t*16),1.7))*.8
def clap(d=.4):
    t=T(d); e=sum(np.where(t>=o,np.exp(-(t-o)*90),0) for o in(0,.011,.023))+.5*np.where(t>=.03,np.exp(-(t-.03)*17),0); return fades(filt(noise(d),900,7000)*e)*.7
def hat(d=.06,k=70): t=T(d); return fades(filt(noise(d),7500)*np.exp(-t*k))*.5
def tom(f,d=.7): t=T(d); return fades(sat(np.sin(phase(f*(1+.9*np.exp(-t*30))))*np.exp(-t*6.5)+.18*filt(noise(d),None,900)*np.exp(-t*14),1.6))
def shaker(d=.09): t=T(d); return fades(filt(noise(d),5200,12000)*np.minimum(1,t/.02)*np.exp(-t*38))*.45
def triangle(d=.12,k=30): t=T(d); return fades(sum(a*np.sin(2*np.pi*f*t) for f,a in((5120,.5),(7340,.35),(9870,.25)))*np.exp(-t*k)+.2*filt(noise(d),8000)*np.exp(-t*140))*.3
def agogo(hi=True,d=.3): t=T(d); f=1180 if hi else 860; return fades(sum(a*np.sin(2*np.pi*f*r*t)*np.exp(-t*k) for r,a,k in((1,1,16),(1.51,.6,20),(2.4,.4,28)))*.35)
def zabumba(open_=True,d=.45): t=T(d); return fades(sat(np.sin(phase((62 if open_ else 150)*(1+.8*np.exp(-t*40))))*np.exp(-t*(8 if open_ else 26))+.3*filt(noise(d),None,1400)*np.exp(-t*60),1.7))
# ---------- pitched
def sub808(m,d,glide=None):
    t=T(d); f=np.full(len(t),m2f(m))
    if glide is not None: f=m2f(m)+(m2f(glide)-m2f(m))*np.clip((t-d*.55)/.09,0,1)
    return fades(sat(np.sin(phase(f*(1+1.4*np.exp(-t*45)))),2.4)*np.exp(-t*1.5/d),.002,.03)
def brass(ms,d,br=2600,k=2.2):
    t=T(d); out=np.zeros((2,len(t)))
    for m in ms:
        for j,dt in enumerate((-14,-5,6,13)): x=saw(m2f(m),d,dt); out[j%2]+=x; out[1-j%2]+=x*.35
    lo=filt(out,None,420); hi=filt(out,None,br); e=np.minimum(1,t/.018)*np.exp(-k*t/d); be=np.minimum(1,t/.05)*np.exp(-3.2*t/d); return fades(sat((lo*(1-be*.5)+hi*be)*.16*e,1.7),.004,.03)
def pad(ms,d,cut=900,a=1.2):
    t=T(d); out=np.zeros((2,len(t)))
    for m in ms:
        for j,dt in enumerate((-9,8,-3,4)): out[j%2]+=saw(m2f(m),d,dt+3*np.sin(j))
    return filt(out,60,cut)*np.minimum(1,t/min(a,d*.4))*np.minimum(1,(d-t)/min(1.,d*.3))*.06
def bell(m,d=2.2,g=1.): t=T(d); f=m2f(m); return fades(sum(a*np.sin(2*np.pi*f*r*t)*np.exp(-t*k) for r,a,k in((1,1,2.2),(2.01,.45,3.4),(3.98,.35,6),(6.7,.18,11),(9.2,.08,18)))*g*.4,.002,.05)
def marimba(m,d=.5): t=T(d); f=m2f(m); return fades(sum(a*np.sin(2*np.pi*f*r*t)*np.exp(-t*k) for r,a,k in((1,1,9),(3.93,.35,24),(9.4,.12,50)))*.55,.001,.03)
def flute(m,d=.4): t=T(d); f=m2f(m)*(1+.006*np.sin(2*np.pi*5.4*t)*np.minimum(1,t/.15)); p=phase(f); return fades((np.sin(p)+.28*np.sin(2*p)+.1*np.sin(3*p)+.10*filt(noise(d),1800,6500))*np.minimum(1,t/.03)*np.minimum(1,(d-t)/.06)*.3,.004,.02)
def pluck(m,d=.22,br=3000): t=T(d); x=saw(m2f(m),d,-6)+saw(m2f(m),d,7)+.6*saw(m2f(m-12),d); a=filt(x,None,br); b=filt(x,None,500); e=np.exp(-t*22); return fades((a*e+b*(1-e))*np.exp(-t*12)*.22)
def choir(ms,d,vow=((600,1),(1040,.5),(2300,.25)),a=.1):
    t=T(d); out=np.zeros((2,len(t)))
    for m in ms:
        for j in range(4): f=m2f(m)*2**((R.random()-.5)*18/1200)*(1+.005*np.sin(2*np.pi*(4.6+j*.4)*t+j*2)); p=np.cumsum(f)/SR%1; out[j%2]+=2*p-1
    return sum(g*filt(out,f*.86,f*1.16) for f,g in vow)*np.minimum(1,t/min(a,d*.5))*np.minimum(1,(d-t)/min(.25,d*.4))*.2
# ---------- effects. every maker takes (p,d) = pitch/character and length; None = default
def boom(p=None,d=None): p=p or 42; d=max(d or 1.6,.3); t=T(d); return fades(sat(np.sin(phase(p+110*np.exp(-t*16)))*np.exp(-t*3.4*1.6/d)*1.2+.7*filt(noise(d),None,700)*np.exp(-t*9),2.2),.001,.1)
def impact(p=None,d=None): d=d or 1.9; t=T(d); return fades(sat(boom(p,d)+.55*filt(noise(d),None,3500)*np.exp(-t*11)+.35*filt(noise(d),2500)*np.exp(-t*26),1.5),.001,.2)
def debris(p=None,d=None):
    d=d or .9; k=p or 1.; n=int(46*d+8); lo,hi=300*k,min(3800*k,14000); x=np.zeros(int(SR*(d+.3)))
    for _ in range(n):
        l=.03+.07*R.random(); c=lo*(hi/lo)**R.random(); g=filt(noise(l),c*.7,min(c*1.4,20000)); g=g*np.minimum(1,T(l)/.001)*np.exp(-6*T(l)/l); i=int((R.random()**1.8)*d*SR); x[i:i+len(g)]+=g*(1-.8*i/(d*SR))*(.4+R.random())
    return x*.7
def whoosh(p=None,d=None,pk=.6):
    d=max(d or .5,.12); lo,hi=(300,6000) if not p else (p,min(p*20,14000)); t=T(d); n=noise(d); u=t/d; e=np.where(u<pk,(u/pk)**2.2,((1-u)/(1-pk))**1.5); c=lo*(hi/lo)**e; out=np.zeros(len(t))
    for b in np.geomspace(lo,hi,7): out+=filt(n,b*.75,min(b*1.35,21000))*np.exp(-((np.log2(c/b))**2)*1.1)
    return fades(out*e*1.3)
def riser(p=None,d=None):
    d=max(d or 1.5,.2); lo,hi=p or 200,9000; t=T(d); u=t/d; n=noise(d); out=np.zeros(len(t)); c=lo*(hi/lo)**u
    for b in np.geomspace(lo,hi,9): out+=filt(n,b*.75,min(b*1.35,21000))*np.exp(-((np.log2(c/b))**2))
    return fades((out*.55+(np.sin(phase(110*2**(u*2.2)))+.5*np.sin(phase(110.9*2**(u*2.2+1))))*.18)*u**1.7,.01,.006)
def zap(p=None,d=None): d=d or .35; t=T(d); gate=np.repeat(R.random(int(d*90)+3),SR//90)[:len(t)]; gate=(gate>.38)*(.4+gate); return fades(sat((saw(p or 97,d)*.5+filt(noise(d),2200)*.9)*gate*np.exp(-t*4/d),2)*.55)
def laser(p=None,d=None): d=max(d or .24,.19); t=T(d); q=phase(240+((p or 2600)-240)*np.exp(-t*17)); return fades(sat((np.sin(q)+.5*np.sin(2.01*q))*np.exp(-t*11)+.4*filt(noise(d),3000)*np.exp(-t*60),1.8)+.9*np.pad(kick(.18,240,70),(0,len(t)-int(.18*SR))))*.7
def growl(p=None,d=None,br=1.2,form=((430,1),(900,.8),(1900,.45)),sweep=.35):
    d=d or .9; f=p or 85; t=T(d); u=t/d; n=filt(R.standard_normal(len(t)),None,28)*9; f0=f*(1+sweep*np.sin(np.pi*np.minimum(1,u*1.15)))*(1+.10*n); q=np.cumsum(f0)/SR%1
    src=(2*q-1)+.8*np.sign(np.sin(np.pi*2*np.cumsum(f0*.5)/SR)); src*=1+.6*np.sin(2*np.pi*27*t+3*n); src+=br*R.standard_normal(len(t))*.8
    y=sum(g*filt(src,c*.7,c*1.35) for c,g in form)+.35*filt(src,None,240); return fades(sat(y*np.minimum(1,t/(.09*d+.01))*np.minimum(1,((1-u)/.4))**1.3,1.9)*.7)
def scream(p=None,d=None): d=d or 1.05; f=p or 128; return growl(f,d,1.7,((620,1),(1350,.9),(2700,.5)),.55)+.6*growl(f/2,d,1.)
def roar(p=None,d=None): d=max(d or 1.75,.6); f=p or 58; return 1.0*growl(f,d,1.5,((330,1),(760,.9),(1700,.6),(3200,.25)),.6)+.6*growl(f*1.5,d,1.6,((520,1),(1250,.9),(2500,.5)),.5)
def clunk(p=None,d=None): d=d or .5; f=p or 90; t=T(d); return fades(sat(np.sin(phase(f+120*np.exp(-t*50)))*np.exp(-t*12)+.5*filt(noise(d),700,3200)*np.exp(-t*55),2))
def click(p=None,d=None): d=d or .05; t=T(d); return filt(noise(d),1800,8000)*np.exp(-t*160)
def metal(p=None,d=None): d=d or .6; f=p or 310; t=T(d); return fades(sum(a*np.sin(2*np.pi*f*r*t)*np.exp(-t*k) for r,a,k in((1,1,8),(1.48,.7,10),(2.09,.6,13),(2.9,.45,17),(4.3,.3,24)))*.35+.4*filt(noise(d),1500)*np.exp(-t*50))
def step(p=None,d=None): d=.12; t=T(d); return fades(filt(noise(d),150,1400)*np.exp(-t*45)+.5*np.sin(phase(90+60*np.exp(-t*60)))*np.exp(-t*40))*.5
def stomp(p=None,d=None): return boom(p or 36,d or 1.5)*1.1
def wind(p=None,d=None): d=d or 4.; t=T(d); return fades(filt(noise(d),160,520)*(.6+.4*np.sin(2*np.pi*.33*t))*.13,min(.8,d*.3),min(.4,d*.2))
def ambience(p=None,d=None): d=d or 4.; t=T(d); return fades(filt(noise(d),None,420)*.05+filt(noise(d),2500,6500)*.012*(.5+.5*np.sin(2*np.pi*.7*t)),min(.5,d*.2),min(.4,d*.2))
def sting(p=None,d=None): d=d or 1.; t=T(d); m=p or 74; return fades((saw(m2f(m),d)+saw(m2f(m+1),d)+saw(m2f(m+7),d,4))*np.exp(-t*3)*.12)
def power(p=None,d=None): d=d or .9; t=T(d); f=(p or 110); u=t/d; return fades((np.sin(phase(f+f*3*(1-np.exp(-t*7))))+.5*np.sin(phase(2.01*f+f*6*(1-np.exp(-t*7)))))*np.exp(-t*3.2)*.4+.6*np.pad(zap(None,min(d,.6)),(0,len(t)-int(min(d,.6)*SR))),.004,.1)
def shield(p=None,d=None): d=d or 1.8; f=p or 110; t=T(d); return fades((np.sin(phase(f+f*3*(1-np.exp(-t*4))))+.5*np.sin(phase(2.02*f+f*6*(1-np.exp(-t*4)))))*np.exp(-t*2.2)*.5,.03,.3)
def charge(p=None,d=None): d=max(d or 1.3,.2); t=T(d); return fades(np.sin(phase((p or 180)*2**(t/d*2.8)))*(t/d)**1.5*.35+.4*riser(None,d))
def reverse(p=None,d=None): d=max(d or .5,.1); t=T(d); return fades(filt(noise(d),500,9000)*(t/d)**4)
def hatch(p=None,d=None): d=.7; x=debris(2.2,.4); t=T(d); y=np.zeros(len(t)); y[:min(len(t),len(x))]+=x[:len(t)]; return fades(y+.8*np.sin(phase(300+900*np.minimum(1,t/.12)))*np.exp(-t*14))
def reveal(p=None,d=None):
    d=1.6; x=np.zeros(int(SR*d)); m0=p or 74
    for i,m in enumerate((0,4,7,12,16)): b=bell(m0+m,1.1); k=int(i*.055*SR); x[k:k+len(b)]+=b[:len(x)-k]*.8
    return fades(x)
def pop(p=None,d=None): d=.16; t=T(d); f=p or 420; return fades(np.sin(phase(f+f*1.6*np.minimum(1,t/.05)))*np.exp(-t*26)*.8,.002,.02)
def sparkle(p=None,d=None):
    d=.8; x=np.zeros(int(SR*d))
    for i in range(9): f=3000+5200*R.random(); l=.12; t=T(l); k=int((i*.05+.03*R.random())*SR); g=np.sin(2*np.pi*f*t)*np.exp(-t*38)*.16; x[k:k+len(g)]+=g
    return x
def coin(p=None,d=None): d=.5; t=T(d); f=p or 988; return fades(np.where(t<.07,np.sin(2*np.pi*f*t),np.sin(2*np.pi*f*1.335*t))*np.exp(-np.maximum(0,t-.07)*8)*.35)
# name -> (maker, hall send, room send)
SFX={k:(globals()[k],a,b) for k,a,b in(('boom',.4,.1),('impact',.35,.1),('debris',.2,.15),('whoosh',.2,.05),('riser',.1,0),('zap',.25,.1),('laser',.18,.1),('growl',.4,.1),('scream',.35,.1),('roar',.4,.1),('clunk',.3,.15),('click',.25,.2),('metal',.25,.15),('step',.12,.1),('stomp',.45,.1),('wind',0,0),('ambience',0,0),('sting',.6,0),('power',.35,.1),('shield',.4,.1),('charge',.2,0),('reverse',0,0),('hatch',.25,.15),('reveal',.45,.1),('pop',.2,.15),('sparkle',.4,.1),('coin',.25,.1))}
