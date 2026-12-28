import sys,struct,collections
d=open(sys.argv[1],'rb').read()
e=struct.unpack_from('<16sHHIIIIIHHHHHH',d,0); shoff,shentsize,shnum,shstrndx=e[6],e[11],e[12],e[13]
secs=[struct.unpack_from('<IIIIIIIIII',d,shoff+i*shentsize) for i in range(shnum)]
so=secs[shstrndx][4]; nm=lambda o:d[so+o:d.index(b'\0',so+o)].decode()
S={nm(s[0]):s for s in secs}
c=S['.comment']; print('COMMENT:',d[c[4]:c[4]+c[5]])
dbg=S['.debug']; base=dbg[4]; end=base+dbg[5]; p=base
tags=collections.Counter(); cus=[]; funcs=[]; cur=None
while p<end:
    ln=struct.unpack_from('<I',d,p)[0]
    if ln<8: p+=max(ln,4); continue
    tag=struct.unpack_from('<H',d,p+4)[0]; q=p+6; at={}
    while q<p+ln:
        a=struct.unpack_from('<H',d,q)[0]; q+=2; f=a&0xf
        if f==1 or f==2 or f==6: v=struct.unpack_from('<I',d,q)[0]; q+=4
        elif f==5: v=struct.unpack_from('<H',d,q)[0]; q+=2
        elif f==7: v=d[q:q+8]; q+=8
        elif f==3: l=struct.unpack_from('<H',d,q)[0]; v=None; q+=2+l
        elif f==4: l=struct.unpack_from('<I',d,q)[0]; v=None; q+=4+l
        elif f==8: z=d.index(b'\0',q); v=d[q:z].decode('latin1'); q=z+1
        else: break
        at[a>>4]=v
    tags[tag]+=1
    name=at.get(0x3)
    if tag==0x11: cur=name; cus.append(name)
    if tag in (0x6,0x14) and 0x11 in at: funcs.append((at[0x11],at.get(0x12),name,cur))
    p+=ln
print('compile units:',len(cus))
print('tag counts:',dict(tags.most_common(15)))
print('functions with addresses:',len(funcs), ' unique names:',len(set(f[2] for f in funcs)))
import os
dirs=collections.Counter(os.path.dirname(c.replace('\\','/')) for c in cus if c)
print('top source dirs:'); [print('  ',k,v) for k,v in dirs.most_common(20)]
print('sample CUs:',cus[:8])
print('sample funcs:',[(hex(a),n) for a,b,n,c in funcs[:3]]+[(hex(a),n) for a,b,n,c in funcs[1000:1006]])
cov=sum((b-a) for a,b,n,c in funcs if b)
print('bytes covered by funcs: %#x'%cov)
if len(sys.argv)>2:
    with open(sys.argv[2],'w',encoding='utf-8') as o:
        for a,b,n,c in sorted(funcs): o.write(f'{a:08x} {(b or 0):08x} {n} {c}\n')
