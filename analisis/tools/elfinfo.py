import sys,struct
d=open(sys.argv[1],'rb').read()
e=struct.unpack_from('<16sHHIIIIIHHHHHH',d,0)
print('type',e[1],'machine',e[2],'entry',hex(e[4]),'flags',hex(e[7]))
shoff,shentsize,shnum,shstrndx=e[6],e[11],e[12],e[13]
phoff,phnum=e[5],e[10]
for i in range(phnum):
    p=struct.unpack_from('<IIIIIIII',d,phoff+i*32); print(' PH type',p[0],'vaddr',hex(p[2]),'filesz',hex(p[4]),'memsz',hex(p[5]))
secs=[struct.unpack_from('<IIIIIIIIII',d,shoff+i*shentsize) for i in range(shnum)] if shoff else []
if secs:
    so=secs[shstrndx][4]
    nm=lambda o:d[so+o:d.index(b'\0',so+o)].decode()
    for s in secs: print(f' SEC {nm(s[0]):<20} type={s[1]:<3} addr={s[3]:#010x} size={s[5]:#x}')
    sym=[s for s in secs if s[1]==2]
    for s in sym:
        n=s[5]//16; print('SYMTAB entries',n)
        st=secs[s[6]][4]
        names=[]
        for i in range(n):
            nmo,val,sz,info,oth,shn=struct.unpack_from('<IIIBBH',d,s[4]+i*16)
            if info&0xf==2: names.append((val,d[st+nmo:d.index(b'\0',st+nmo)].decode('latin1')))
        print('FUNC symbols',len(names)); print([x[1] for x in names[:25]])
