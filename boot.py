import socket,struct,time,sys,subprocess,os,json
A=("127.0.0.1",45987)
_real=time
class _Clock:
    """Stands in for the time module in all game code: sleeps are in game time, so they shrink when the game runs fast and
    stretch when a busy PC slows it down. time() stays real."""
    speed=1.0; at=0.0
    time=staticmethod(_real.time)
    def sleep(self,x):
        if _real.time()-self.at>1.5:
            self.at=_real.time(); p=perf(); self.at=_real.time()
            if p and .05<p[8]<20: self.speed=min(6.0,max(.3,p[8]))
        _real.sleep(max(.004,x/self.speed) if x>0 else 0)
time=_Clock()
s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.settimeout(1.0)
s.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,1<<22)
n=[1]; silent=[0]                    # requests in a row that got no answer at all
def rq(t,data=b"",to=1.0,tries=3):
    for _ in range(tries):
        n[0]+=1; s.settimeout(to)
        try:
            s.sendto(struct.pack("<4I",2,n[0],t,len(data))+data,A)
            while True:
                r,_a=s.recvfrom(40000)
                if struct.unpack_from("<I",r,4)[0]==n[0]: silent[0]=0; return r[16:]
        except (socket.timeout,ConnectionResetError,OSError): _real.sleep(.05)
    silent[0]+=1; return None
def rd(a,z):
    """Reads memory. A long stretch goes out as many requests at once: the emulator answers all that wait in one go."""
    if z<=32768: return rq(1,struct.pack("<2I",a,z)) or None
    out=bytearray(z); todo=list(range(0,z,32768)); wait={}; miss=0
    if gate: gate()
    while todo or wait:
        while todo and len(wait)<DEPTH:
            o=todo.pop(); n[0]+=1; wait[n[0]]=o; s.sendto(struct.pack("<4I",2,n[0],1,8)+struct.pack("<2I",a+o,min(32768,z-o)),A)
        s.settimeout(.6)
        try: r,_a=s.recvfrom(40000)
        except (socket.timeout,ConnectionResetError,OSError):
            miss+=1; todo+=wait.values(); wait={}
            if miss>4: silent[0]+=1; return None
            continue
        silent[0]=0; o=wait.pop(struct.unpack_from("<I",r,4)[0],None)
        if o is None: continue
        if len(r)-16!=min(32768,z-o): return None           # not mapped
        out[o:o+len(r)-16]=r[16:]
    return bytes(out)
DEPTH=16; gate=None
B=dict(A=0,B=1,SELECT=2,START=3,RIGHT=4,LEFT=5,UP=6,DOWN=7,R=8,L=9,X=10,Y=11)
def inp(btn=(),touch=None,cp=None):
    b=sum(1<<B[x] for x in btn); f=(4 if touch else 0)|(8 if cp else 0)
    return rq(11,struct.pack("<2I2H2h",b,f,*(touch or (0,0)),*(cp or (0,0))))
def press(x,h=.1): inp([x]); time.sleep(h); inp()
def shot(p,scale=1):
    t=time.time(); r=rq(5,struct.pack("<2I",scale,0),to=12,tries=1)
    if not r: return None
    res,w,h,z=struct.unpack("<4I",r)
    if res: return res
    d=b""
    while len(d)<z:
        c=rq(6,struct.pack("<2I",len(d),min(32768,z-len(d))))
        if not c: break
        d+=c
    open(p,"wb").write(d); return (w,h,z,round(time.time()-t,3))
def screens():
    """(upper 960x576, lower 320x240). The emulator photographs its window layout: the broadcast one (start.ps1) puts the lower
    screen to the right of the upper; its default one puts it below."""
    from PIL import Image
    for _ in range(3):
        r=rq(5,struct.pack("<2I",1,2),to=12,tries=1)             # 2: plain RGB, no PNG round trip
        if r and struct.unpack_from("<I",r)[0]==0: break
        _real.sleep(.1)
    else: raise RuntimeError("no picture from the emulator")
    _,w,h,z=struct.unpack("<4I",r); d=b""
    while len(d)<z:
        c=rq(6,struct.pack("<2I",len(d),min(32768,z-len(d))))
        if not c: raise RuntimeError("the picture broke off")
        d+=c
    im=Image.frombytes("RGB",(w,h),d)
    if im.size[0]==1280: return im.crop((0,0,960,576)),im.crop((960,0,1280,240))
    if im.size[0]==1920: return im.resize((960,576),Image.BILINEAR,(0,0,1440,864)),im.resize((320,240),Image.BOX,(1440,0,1920,360))
    k=im.size[0]/400; return im.crop((0,0,int(400*k),int(240*k))).resize((960,576)),im.crop((int(40*k),int(240*k),int(360*k),int(480*k))).resize((320,240))
def strip(top,bottom):
    """Rows top to bottom of the upper screen (of 576), 960 wide. In the broadcast's layout only those rows are fetched, for what has to be seen at once."""
    from PIL import Image
    r=rq(5,struct.pack("<2I",1,2),to=12,tries=1); w,h,z=struct.unpack("<3I",r[4:16]) if r and struct.unpack_from("<I",r)[0]==0 else (0,0,0)
    if w!=1920: return screens()[0].crop((0,top,960,bottom))
    a,b=top*3//2,bottom*3//2; at,end=a*w*3,b*w*3; d=b""
    while at+len(d)<end:
        c=rq(6,struct.pack("<2I",at+len(d),min(32768,end-at-len(d))))
        if not c: raise RuntimeError("the picture broke off")
        d+=c
    return Image.frombytes("RGB",(w,b-a),d).resize((960,bottom-top),Image.BILINEAR,(0,0,1440,b-a))
def lower():
    """The lower screen alone, 320x240: in the broadcast's layout a third of the picture's bytes."""
    from PIL import Image
    r=rq(5,struct.pack("<2I",1,2),to=12,tries=1); w,h,z=struct.unpack("<3I",r[4:16]) if r and struct.unpack_from("<I",r)[0]==0 else (0,0,0)
    if w!=1920: return screens()[1]
    end=360*w*3; d=b""
    while len(d)<end:
        c=rq(6,struct.pack("<2I",len(d),min(32768,end-len(d))))
        if not c: raise RuntimeError("the picture broke off")
        d+=c
    return Image.frombytes("RGB",(w,360),d[:end]).resize((320,240),Image.BOX,(1440,0,1920,360))
latest=[0,None]                      # when the meter last asked, and what it heard
def meter(file,every=1.0,stop=lambda:False):
    """Runs in a thread of its own, on a socket of its own: how many frames a second the game draws, for the page, once a second. The emulator starts
    counting anew at each question, so everybody else is given the meter's last answer instead of asking too."""
    q=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); q.settimeout(1.0); k=0
    while not stop():
        _real.sleep(every); k+=1
        try:
            q.sendto(struct.pack("<4I",2,k,7,8)+struct.pack("<2I",1,0),A)
            while True:
                r,_a=q.recvfrom(4096)
                if struct.unpack_from("<I",r,4)[0]==k: break
            p=[round(x,3) for x in struct.unpack_from("<10d",r,16)]; latest[:]=_real.time(),p
            with open(file+".new","w") as f: json.dump(dict(fps=round(p[0]),at=_real.time()),f)
            os.replace(file+".new",file)
        except (OSError,struct.error,ValueError): pass                 # no answer, or the page is reading the file this instant
def perf():
    if latest[1] and _real.time()-latest[0]<1.6: return list(latest[1])
    r=rq(7,struct.pack("<2I",1,0)); return None if not r else [round(x,3) for x in struct.unpack_from("<10d",r)]
def procs():
    r=rq(3,struct.pack("<2I",0,100))
    if not r: return None
    c=struct.unpack_from("<I",r)[0]; return [(p,hex(t),nm.rstrip(b"\0").decode()) for p,t,nm in (struct.unpack_from("<IQ8s",r,4+20*i) for i in range(c))]
