import numpy as np, wave
SR=44100; BPM=106.6667; BEAT=60/BPM; DUR=45.0
N=int(SR*DUR); L=np.zeros(N); R=np.zeros(N)
rng=np.random.default_rng(7)
def mf(m): return 440*2**((m-69)/12)
def add(sig,t0,pan=0.0,g=1.0):
    i=int(t0*SR)
    if i>=N: return
    s=sig[:N-i]*g
    L[i:i+len(s)]+=s*(1-max(pan,0)); R[i:i+len(s)]+=s*(1+min(pan,0))
def tt(d): return np.arange(int(d*SR))/SR
def kick():
    t=tt(0.35); f=45+110*np.exp(-t*28); ph=2*np.pi*np.cumsum(f)/SR
    return np.sin(ph)*np.exp(-t*9)
def clap():
    out=np.zeros(int(.3*SR)); t=tt(.3)
    for d in (0,.012,.024):
        n=rng.standard_normal(len(t)); n=np.diff(n,prepend=0)
        e=np.exp(-np.clip(t-d,0,None)*38)*(t>=d); out+=n*e*.35
    return out
def hat(d=.06):
    t=tt(d); n=rng.standard_normal(len(t)); n=np.diff(n,prepend=0); return n*np.exp(-t*(70 if d<.1 else 18))*.5
def pluck(f,d=.3):
    t=tt(d); s=sum(np.sin(2*np.pi*f*k*t)/k for k in (1,2,3,4,5))*.4
    return s*np.exp(-t*11)*np.minimum(1,t*400)
def bass(f,d):
    t=tt(d); s=np.sin(2*np.pi*f*t)+.35*np.sin(4*np.pi*f*t)+.1*np.sin(6*np.pi*f*t)
    return s*np.minimum(1,t*300)*np.minimum(1,(d-t)*60)
def pad(fs,d):
    t=tt(d); s=sum(np.sin(2*np.pi*f*t)+.5*np.sin(2*np.pi*f*1.003*t) for f in fs)
    return s*np.minimum(1,t*6)*np.minimum(1,(d-t)*6)*.07
def sweep(d):
    t=tt(d); n=rng.standard_normal(len(t)); n=np.diff(n,prepend=0)
    return n*(t/d)**2*.5
CH=[(48,[60,64,67]),(43,[59,62,67]),(45,[60,64,69]),(41,[60,65,69])]   # C G Am F
ARP=[0,1,2,1,2,1,2,1]; S=BEAT/4; bars=int(DUR/(BEAT*4))+1
kick_env=np.zeros(N)
for bar in range(bars):
    t0=bar*BEAT*4; root,ch=CH[bar%4]; sec=bar//2   # sec = slide index
    full = bar>=2; drop = bar>=8
    if t0>=DUR: break
    if full: add(pad([mf(m) for m in ch],BEAT*4),t0,0,1)
    for b in range(4):
        tb=t0+b*BEAT
        if full:
            add(kick(),tb,0,1.0)
            i=int(tb*SR); kick_env[i:i+int(.28*SR)]=np.maximum(kick_env[i:i+int(.28*SR)],np.exp(-tt(.28)[:len(kick_env[i:i+int(.28*SR)])]*8))
        if full and b in (1,3) and sec>=2: add(clap(),tb,0,.7)
        if full: add(hat(.2),tb+BEAT/2,.2,.55)
    for k in range(16):
        tk=t0+k*S
        add(hat(),tk,-.25,.25 if k%2==0 else .18)
        if full and (k%4 in (0,3) or drop and k%2==0):
            add(bass(mf(root),S*1.8),tk,0,.55)
        m=ch[ARP[k%8]%3]+12*((k//8)%2+ (1 if sec>=4 else 0))
        add(pluck(mf(m)),tk,((k%4)-1.5)*.25,.5)
    if bar%2==1: add(sweep(BEAT*2),t0+BEAT*2,0,.5)         # 換頁前的上升掃頻
    if bar%2==0 and bar>0: add(kick()*1.4,t0,0,.6)          # 換頁重音
# sidechain
duck=1-.55*kick_env[:N]; L*=duck**0.6; R*=duck**0.6   # 輕度壓縮
# 短 echo
d=int(BEAT*.75*SR)
for a in (L,R):
    a[d:]+=a[:-d]*.22
m=np.maximum(abs(L).max(),abs(R).max()); L,R=np.tanh(L/m*1.6),np.tanh(R/m*1.6)
fade=np.clip((DUR-np.arange(N)/SR)/1.2,0,1); fi=np.clip(np.arange(N)/SR/.05,0,1)
L*=fade*fi; R*=fade*fi
pk=max(abs(L).max(),abs(R).max()); L*=.89/pk; R*=.89/pk
x=(np.stack([L,R],1)*32767).astype(np.int16)
w=wave.open("out/music.wav","wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(x.tobytes()); w.close()
print("ok",N/SR)
