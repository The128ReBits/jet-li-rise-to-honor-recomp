import sys, struct, os
SEC=2048
def read_dir(f, lba, size):
    out=[]; f.seek(lba*SEC); data=f.read(size); i=0
    while i < len(data):
        l=data[i]
        if l==0:
            i=((i//SEC)+1)*SEC; continue
        rec=data[i:i+l]
        elba=struct.unpack_from('<I',rec,2)[0]; esz=struct.unpack_from('<I',rec,10)[0]
        flags=rec[25]; nl=rec[32]; name=rec[33:33+nl]
        if name not in (b'\x00',b'\x01'):
            out.append((name.decode('latin1').split(';')[0], elba, esz, bool(flags&2)))
        i+=l
    return out
def walk(f, lba, size, path, res):
    for n,l,s,d in read_dir(f,lba,size):
        p=path+'/'+n
        res.append((p,l,s,d))
        if d: walk(f,l,s,p,res)
def main():
    iso=sys.argv[1]; cmd=sys.argv[2]
    with open(iso,'rb') as f:
        f.seek(16*SEC); pvd=f.read(SEC)
        root=pvd[156:156+34]
        rlba=struct.unpack_from('<I',root,2)[0]; rsz=struct.unpack_from('<I',root,10)[0]
        vol=pvd[40:72].decode('latin1').strip()
        if cmd=='list':
            print('VOLUME:',vol)
            res=[]; walk(f,rlba,rsz,'',res)
            for p,l,s,d in res:
                print(('D ' if d else 'F ')+f'{s:>12} lba={l:<8} {p}')
        elif cmd=='extract':
            target=sys.argv[3].upper(); outdir=sys.argv[4]
            res=[]; walk(f,rlba,rsz,'',res)
            for p,l,s,d in res:
                if not d and p.upper()==target:
                    os.makedirs(outdir,exist_ok=True)
                    f.seek(l*SEC); open(os.path.join(outdir,p.split('/')[-1]),'wb').write(f.read(s))
                    print('extracted',p,s); return
            print('not found',target)
main()
