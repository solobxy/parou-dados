# packs models.bin for the internet: similar numbers side by side, then deflate. 9.4 MB becomes about 2 MB, loss-free.
import base64,json,re,zlib,numpy as np
D='/home/claude/game/data/';b=open(D+'models.bin','rb').read();T=json.loads('['+re.search(r'export const TYPES=\[(.*)\];',open('/home/claude/game/js/types.js').read(),re.S).group(1)+']')
P,N,C,I=[],[],[],[]
for t in T:
    for l in('l0','l1'):
        v,p,n,c,i,x=t[l];a=np.frombuffer(b,np.uint16,v*3,p).reshape(-1,3).astype(np.int32);P.append(np.diff(a,axis=0,prepend=a[:1]*0));N.append(np.frombuffer(b,np.int8,v*4,n).reshape(-1,4));C.append(np.frombuffer(b,np.uint8,v*4,c).reshape(-1,4));I.append(np.diff(np.frombuffer(b,np.uint16,i,x).astype(np.int32),prepend=0))
def zz(d):
    d=((d+32768)&65535)-32768;u=((d<<1)^(d>>31))&65535;return (u&255).astype(np.uint8).tobytes()+(u>>8).astype(np.uint8).tobytes()
P=np.concatenate(P);N=np.concatenate(N);C=np.concatenate(C);I=np.concatenate(I)
raw=b''.join(zz(P[:,k]) for k in range(3))+b''.join(N[:,k].tobytes() for k in range(4))+b''.join(C[:,k].tobytes() for k in range(4))+zz(I)
z=zlib.compress(raw,9);open(D+'town.bin','wb').write(z);t=json.dumps({'b64':base64.b64encode(z).decode(),'n':len(b),'v':len(P),'i':len(I)});open(D+'models.json','w').write(t)
open('/home/claude/game/js/pack.js','w').write(f'// sizes of the packed models, made by build/b64.py\nexport const PACK={{full:{len(b)},verts:{len(P)},index:{len(I)},bin:{len(z)},json:{len(t)}}};\n');print('town.bin',len(z),'json',len(t))
