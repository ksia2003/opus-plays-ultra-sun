"""textdump.py archive... : every text of the game's text archives (/a/0/3/2 interface, /a/0/4/2 story; English), one line each as file:line<TAB>text. Take the archives out with romls.py first."""
import sys
import struct,re
def garc(d):
    hs=struct.unpack_from("<I",d,4)[0]; hs=struct.unpack_from("<H",d,4)[0] if hs>0x100 else hs
    fato=hs; fatb=fato+struct.unpack_from("<I",d,fato+4)[0]; data=struct.unpack_from("<I",d,0x10)[0]; n=struct.unpack_from("<I",d,fatb+8)[0]; o=fatb+12; r=[]
    for _ in range(n):
        bits=struct.unpack_from("<I",d,o)[0]; o+=4
        for b in range(32):
            if bits>>b&1: s,e,z=struct.unpack_from("<3I",d,o); o+=12; r.append(d[data+s:data+s+z])
    return r
def text(b):
    sec,n=struct.unpack_from("<HH",b,0); so=struct.unpack_from("<I",b,12)[0]; out=[]; key=0x7C89
    for i in range(n):
        o,l=struct.unpack_from("<IH",b,so+4+8*i); k=key; key=(key+0x2983)&0xffff; c=[]
        for j in range(l):
            v=struct.unpack_from("<H",b,so+o+2*j)[0]^k; k=((k<<3)|(k>>13))&0xffff; c.append(v)
        s="";j=0
        while j<len(c):
            v=c[j]; j+=1
            if v==0: break
            if v==0x10:
                m=c[j]; s+="{"+" ".join("%X"%x for x in c[j+1:j+1+m])+"}"; j+=1+m
            else: s+="|" if v==10 else {0xE07F:" ",0xE08D:"…",0xE08E:"♂",0xE08F:"♀"}.get(v,chr(v))
        out.append(s)
    return out
for a in sys.argv[1:]:
    for i, b in enumerate(garc(open(a, "rb").read())):
        try:
            for j, t in enumerate(text(b)): print(f"{i}:{j}\t{t}")
        except Exception as e: print(f"{i}:?\t{e}")
