"""Score generator. Each timeline shot carries a music tag; runs of equal tags become one section with its own downbeat.
Tags: calm tense riser drop half boss charge logo.  Styles: epico sombrio alegre folclore."""
import numpy as np
from synth import *
MIN=[(38,[50,57,62,65]),(34,[46,53,58,62]),(41,[48,53,57,60]),(36,[48,55,60,64])]
MAJ=[(36,[60,64,67,72]),(43,[59,62,67,71]),(45,[60,64,69,72]),(41,[60,65,69,72])]
DOR=[(38,[50,57,62,65]),(43,[50,55,59,62]),(36,[48,55,60,64]),(38,[50,57,62,65])]
ST={'epico':MIN,'sombrio':MIN,'alegre':MAJ,'folclore':DOR}
class Score:
    def __init__(s,n,m): s.drums,s.mus,s.fx,s.hall,s.room=[Bus(n) for _ in range(5)]; s.style=m.get('style','epico') if m.get('style','epico') in ST else 'epico'; s.CH=ST[s.style]; s.q=60/m.get('bpm',120); s.tr=m.get('root',38)-38; s.bar=0
    def ch(s,b): r,c=s.CH[b%4]; return r+s.tr,[x+s.tr for x in c]
    # ---- one bar of groove (4 beats, cut at the section end)
    def groove(s,t0,end,b,half=False,lead=True,fill=False,g=1.):
        q=s.q; root,ch=s.ch(b); D,M=s.drums,s.mus; on=lambda x: t0+x*q<end-.02
        def d(x,at,gg,pan=0.):
            if on(at): D.add(x,t0+at*q,gg*g,pan)
        def m(x,at,gg,pan=0.):
            if on(at): M.add(x,t0+at*q,gg*g,pan)
        if s.style in('epico','sombrio'):
            half=half or s.style=='sombrio'
            for k in([0,.75,2.5] if half else [0,.75,1.5,2.5,3.25]): d(kick(),k,1.)
            for k in([2.] if half else [1.,3.]):
                d(snare(),k,.75); d(clap(),k,.6)
                if on(k): s.room.add(clap(),t0+k*q,.5*g); s.hall.add(snare(),t0+k*q,.16*g)
            for i in range(16):
                for z in([0,1/3,2/3] if i==14 else [0,.5] if i==7 else [0]): d(hat(.09 if i%8==6 else .05,40 if i%8==6 else 80),(i+z)/4,.42 if i%4==2 else .26,.25*np.sin(i))
            m(sub808(root,1.45*q),0,.72); m(sub808(root,1.*q),1.5,.6); m(sub808(root,1.45*q,root+5),2.5,.62)
            for i,x in enumerate([0,2.5] if half else [0,1.5,2.5]):
                m(brass(ch,.55 if x else .75,3200),x,.62)
                if on(x): s.hall.add(brass(ch,.6),t0+x*q,.16*g)
            if lead:
                for i,n in enumerate([0,2,3,2,1,2,3,1,0,2,3,2,3,2,1,3]): m(pluck(ch[n]+12,.2,3800),i/4,.5*(1. if i%4 else 1.3),.55*(-1)**i)
        elif s.style=='alegre':
            for k in range(4): d(kick(.34,190,52,1.3),k,.95)
            for k in(1,3):
                d(clap(),k,.7)
                if on(k): s.room.add(clap(),t0+k*q,.4*g)
            for i in range(8): d(hat(.12 if i%2 else .05,26 if i%2 else 80),i/2,.5 if i%2 else .25,.2*(-1)**i)
            for i in range(16): d(shaker(),i/4,.35 if i%4 else .5,-.3)
            for i in range(8): m(sub808(root+(12 if i%2 else 0),.42*q),i/2,.55 if i%2 else .7)
            for x in(0,.75,1.5,2.5,3.25): m(brass(ch,.32,4200,3.5),x,.42)
            if lead:
                for i,n in enumerate([3,None,2,None,3,2,1,None,2,None,3,None,1,2,3,None]):
                    if n is not None: m(marimba(ch[n]+12),i/4,.75,.3); m(pluck(ch[n]+24,.14,6000),i/4,.22,-.3)
        else: # folclore: baiao groove - zabumba, triangle, agogo, flute
            for x,o in((0,1),(.75,1),(1.5,0),(2,1),(2.75,1),(3.5,0)): d(zabumba(bool(o)),x,1.15 if o else .7)
            for x in(0,2): d(kick(.4,150,44),x,.6)
            for i in range(16): d(triangle(.2 if i%4==2 else .09,12 if i%4==2 else 55),i/4,.62 if i%4==2 else .34,.35)
            for x,h in((0,1),(.75,1),(1.25,0),(2,1),(2.5,0),(3.25,0)): d(agogo(bool(h)),x,.42,-.45)
            for i in range(16): d(shaker(),i/4,.28,-.2)
            for k in(1,3): d(clap(),k,.5)
            for x,l in((0,.7),(.75,.7),(2,.7),(2.75,1.1)): m(sub808(root,l*q),x,.68)
            for x in(0,.75,2,2.75): m(brass(ch,.36,2600,3.2),x,.46)
            for i,n in enumerate([0,2,3,2,1,2,3,1]*2): m(pluck(ch[n],.18,2600),i/4,.34,.5*(-1)**i)
            if lead:
                ph=[(0,3,.7),(.75,2,.5),(1.25,3,.7),(2,1,.45),(2.5,2,.45),(3,3,.9)] if b%2==0 else [(0,2,.7),(.75,1,.5),(1.25,2,.7),(2,0,1.7)]
                for x,n,l in ph:
                    m(flute(ch[n]+12,l*q),x,.95,.15)
                    if on(x): s.hall.add(flute(ch[n]+12,l*q),t0+x*q,.4*g)
        if fill:
            for i in range(8): d(tom([120,120,100,100,82,82,66,66][i],.35),2+i/4,.6,(i-4)/8)
    def section(s,tag,t0,dur,nxt):
        q=s.q; end=t0+dur; M,D,H=s.mus,s.drums,s.hall; root,ch=s.ch(0); bright=s.style in('alegre','folclore'); beats=int(round(dur/q))
        if tag=='calm':
            M.add(pad([root]+ch[:3],dur+.4,1100 if bright else 700,.6),t0,1.1); H.add(pad([c+12 for c in ch[1:]],dur+.4,1700,.8),t0,.5)
            sc=[ch[i]+12 for i in(3,2,1,2,3,2,1,0)]
            for i in range(beats): x=(marimba if s.style=='alegre' else flute if s.style=='folclore' else bell); y=x(sc[i%8],q*.95 if x is not bell else 1.9); M.add(y,t0+i*q,.5 if x is not bell else .24,.25*np.sin(i*2)); H.add(y,t0+i*q,.22)
            if bright:
                for i in range(beats*2): D.add(shaker(),t0+i*q/2,.4,-.2)
        elif tag=='tense':
            t=T(dur+.05); dr=saw(m2f(root-12),dur+.05,-7)+saw(m2f(root-12),dur+.05,6)+.5*saw(m2f(root-5),dur+.05); M.add(fades(filt(dr,30,260)*(.4+.6*t/dur)*.35,.4,.03),t0,1.)
            M.add(choir([62+s.tr,63+s.tr],dur,a=dur*.5),t0,.4)
            for i in range(beats):
                if i%2==0: D.add(tom(52,.4),t0+i*q,.75); D.add(tom(47,.4),t0+i*q+.22,.5)
                D.add(click(),t0+i*q,.16,.5*(-1)**i)
        elif tag=='riser':
            M.add(riser(None,dur),t0,.42); M.add(pad([root]+ch,dur+.1,1500,dur*.8),t0,1.); n=max(4,beats*2)
            for i in range(n): u=i/n; D.add(snare(.2),t0+u*dur,.12+.45*u*u); D.add(tom(60+30*u,.3),t0+u*dur,.25+.35*u)
            for i in range(beats*4): M.add(pluck(ch[i%4]+12,.16,2000+4000*i/(beats*4)),t0+i*q/4,.15+.35*i/(beats*4),.5*(-1)**i)
        elif tag in('drop','half'):
            nb=int(np.ceil(beats/4-1e-6))
            for i in range(nb): s.groove(t0+i*4*q,end,s.bar,half=tag=='half',lead=not(i==0 and nb>1 and s.bar==0),fill=(i==nb-1 and beats%4==0 and nxt!=tag)); s.bar+=1
            for i in range(nb):
                l=min(4*q,end-t0-i*4*q)+.05
                if s.style in('epico','sombrio') and l>.3: M.add(choir([c+12 for c in s.ch(s.bar-nb+i)[1][1:]],l,a=.08),t0+i*4*q,.4)
        elif tag=='boss':
            seq=[[0,7,12],[1,8,13],[0,7,12],[-1,6,11],[-2,5,10]]
            for i in range(int(np.ceil(beats/2))):
                a=t0+i*2*q; l=[38+s.tr+x for x in seq[i%5]]; M.add(brass(l+[l[0]+24],2.1*q,1900,1.3),a,.85); H.add(brass(l,2*q),a,.3); M.add(sub808(l[0]-12 if l[0]-12>=25 else l[0],1.9*q),a,.8)
                D.add(tom(56,.8),a,1.); D.add(tom(74,.5),a+q,.6); D.add(tom(74,.4),a+1.5*q,.6); D.add(snare(),a+q,.35); H.add(tom(60,.6),a,.35)
                for j in range(4): M.add(pluck([50,51,50,56][j]+s.tr,.2,2200),a+j*q/2,.5,.5*(-1)**j)
                if s.style=='folclore':
                    for j,o in((0,1),(.75,1),(1.5,0)): D.add(zabumba(bool(o)),a+j*q,.7)
            M.add(choir([x+s.tr for x in(50,57,62,63)],dur,a=min(.6,dur*.3)),t0,.6)
        elif tag=='charge':
            hold=dur*.817; n=int(hold/(q/2)); up=[62,65,69,74,70,74,77,81,82,86]
            for i in range(n): a=t0+i*q/2; D.add(kick(),a,.6+.04*min(i,9)); M.add(pluck(up[i%10]+s.tr,.24,5000),a,.6); D.add(snare(.2),a+q/4,.16+.05*min(i,9))
            for i in range(16): D.add(snare(.12),t0+hold-1+i*.0625,.12+.022*i)
            M.add(brass([root,50+s.tr,57+s.tr],1.,2600,.8),t0,.8); M.add(brass([34+s.tr,46+s.tr,53+s.tr,58+s.tr],1.,3000,.8),t0+2*q,.8); M.add(choir([x+s.tr for x in(62,65,69,74)],hold,a=hold*.5),t0,.55); s.fx.add(riser(150,hold),t0,.55)
        elif tag=='logo':
            maj=s.style=='alegre'; A=[root,root+12]+[c for c in ch]; M.add(brass([root-12]+A,min(3.2,dur),4200,2.6),t0,1.15); H.add(brass(A,2.),t0,.6); M.add(sub808(root-12 if root-12>=25 else root,min(2.6,dur)),t0,1.); M.add(choir([c+(0 if maj else 12) for c in ch],min(3.4,dur),a=.03),t0,.7); M.add(pad(ch,max(1.,dur-.6),1500,.3),t0+.3,1.2)
            for i,k in((1,3),(2,0)):
                a=t0+i*4*q
                if a<end-1.2: r2,c2=s.ch(k); M.add(brass([r2]+c2,min(2.2,end-a),3400,2.4),a,.6); M.add(sub808(r2,min(1.7,end-a)),a,.55)
            for i in range(int(min(beats,int((dur-1.2)/q)))):
                a=t0+i*q
                if i%4==0: D.add(kick(),a,.9); D.add(tom(56,.9),a,.8)
                if i%4==2: D.add(clap(),a,.35); H.add(clap(),a,.3)
                if i%4==3: D.add(tom(74,.4),a,.35); D.add(tom(66,.4),a+q/2,.4)
                if bright and i>1:
                    for j in range(4): D.add(shaker(),a+j*q/4,.3); D.add(triangle(.1,50),a+j*q/4,.25 if j!=2 else .5,.3)
            mel=[12,15,19,24,22,19,15,17,19,15,12] if not maj else [12,16,19,24,23,19,16,17,19,16,12]
            for i,x in enumerate(mel):
                a=t0+2*q+i*.9*q
                if a<end-1.3: v=(marimba if maj else flute if s.style=='folclore' else bell); y=v(root+24+x,.5 if v is not bell else 1.8); M.add(y,a,.45 if v is not bell else .2,.4*(-1)**i); H.add(y,a,.2)
def compose(n,info):
    s=Score(n,info['music']); sec=[]
    for x in info['shots']:
        if sec and sec[-1][0]==x['music']: sec[-1][2]=x['at']+x['dur']-sec[-1][1]
        else: sec.append([x['music'],x['at'],x['dur']])
    for i,(a,b,c) in enumerate(sec): s.section(a,b,min(c,(sec[i+1][1]-b) if i+1<len(sec) else c),sec[i+1][0] if i+1<len(sec) else None)
    return s,sec
