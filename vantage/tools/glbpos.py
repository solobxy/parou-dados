import json,struct,sys
def load(path):
    b=bytearray(open(path,'rb').read()); jl=struct.unpack_from('<I',b,12)[0]; j=json.loads(b[20:20+jl]); bo=20+jl+8
    return b,j,bo
def positions(b,j,bo):
    out=[]
    for m in j['meshes']:
        for p in m['primitives']:
            a=j['accessors'][p['attributes']['POSITION']]; v=j['bufferViews'][a['bufferView']]
            off=bo+v.get('byteOffset',0)+a.get('byteOffset',0); st=v.get('byteStride',12)
            out+= [struct.unpack_from('<3f',b,off+i*st) for i in range(a['count'])]
    return out
if __name__=='__main__':
    b,j,bo=load(sys.argv[1]); P=positions(b,j,bo)
    print(len(P), 'nodes', [n.get('name') for n in j['nodes']][:12])
    import collections
    # per z slice: min x, max x, min y, max y
    zs=sorted(p[2] for p in P); z0,z1=zs[0],zs[-1]
    N=28
    for k in range(N):
        a=z0+(z1-z0)*k/N; c=z0+(z1-z0)*(k+1)/N
        S=[p for p in P if a<=p[2]<c]
        if not S: continue
        print('z %.3f..%.3f n%5d  x %.3f..%.3f  y %.3f..%.3f'%(a,c,len(S),min(p[0] for p in S),max(p[0] for p in S),min(p[1] for p in S),max(p[1] for p in S)))
