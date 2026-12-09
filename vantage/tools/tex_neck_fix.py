#!/usr/bin/env python3
"""Tira as riscas esticadas do pescoço de uma personagem do Meshy: pinta a pele do pescoço (faixa de altura dada, em
fração da altura) com o tom da cara um pouco mais escuro e aplana o mapa de normais nesses texels.
Uso: tex_neck_fix.py <modelo.glb> <albedo.png> <saida.png> <y_min> <y_max> [<normal.png> <saida_normal.png>]"""
import json,struct,sys
from PIL import Image, ImageDraw, ImageFilter
from glbpos import load
path, tex, out = sys.argv[1], sys.argv[2], sys.argv[3]
b,j,bo=load(path)
pr=j['meshes'][0]['primitives'][0]
def acc(i, fmt, n):
    a=j['accessors'][i]; v=j['bufferViews'][a['bufferView']]
    off=bo+v.get('byteOffset',0)+a.get('byteOffset',0); sz=struct.calcsize('<'+fmt)
    st=v.get('byteStride', sz)
    return [struct.unpack_from('<'+fmt,b,off+k*st) for k in range(a['count'])]
P=acc(pr['attributes']['POSITION'],'3f',3); UV=acc(pr['attributes']['TEXCOORD_0'],'2f',2)
ia=j['accessors'][pr['indices']]; ct={5123:'H',5125:'I'}[ia['componentType']]
I=[x[0] for x in acc(pr['indices'],ct,1)]
ys=[p[1] for p in P]; y0=min(ys); H=max(ys)-y0
lo,hi=y0+float(sys.argv[4])*H, y0+float(sys.argv[5])*H
im=Image.open(tex).convert('RGB'); W,Ht=im.size
px=im.load()
sel=[]
for t in range(0,len(I),3):
    a,b_,c=I[t:t+3]
    cy=(P[a][1]+P[b_][1]+P[c][1])/3; cx=(P[a][0]+P[b_][0]+P[c][0])/3; cz=(P[a][2]+P[b_][2]+P[c][2])/3
    if lo<=cy<=hi and abs(cx)<0.075:
        sel.append((a,b_,c))
# skin reference: median colour of selected tris' texels that look like skin
mask=Image.new('L',im.size,0); d=ImageDraw.Draw(mask)
for a,b_,c in sel:
    pts=[(UV[k][0]*W, UV[k][1]*Ht) for k in (a,b_,c)]
    d.polygon(pts, fill=255)
mask=mask.filter(ImageFilter.MaxFilter(5))
cols=[px[x,y] for y in range(Ht) for x in range(W) if mask.getpixel((x,y))>0]
print('tris',len(sel),'texels',len(cols))
cols.sort(key=lambda c:sum(c)); med=cols[len(cols)//2]; print('median',med)
mask.save('/tmp/neckmask.png')
# face skin reference
fm=Image.new('L',im.size,0); fd=ImageDraw.Draw(fm)
for t in range(0,len(I),3):
    a,b_,c=I[t:t+3]
    cy=(P[a][1]+P[b_][1]+P[c][1])/3; cz=(P[a][2]+P[b_][2]+P[c][2])/3; cx=(P[a][0]+P[b_][0]+P[c][0])/3
    if y0+0.885*H<=cy<=y0+0.915*H and cz>0.085 and abs(cx)<0.05:
        fd.polygon([(UV[k][0]*W, UV[k][1]*Ht) for k in (a,b_,c)], fill=255)
fc=[px[x,y] for y in range(Ht) for x in range(W) if fm.getpixel((x,y))>0 and px[x,y][0]>px[x,y][1]+15]
fc.sort(key=lambda c:sum(c)); skin=fc[len(fc)//2] if fc else (200,160,140); print('face skin',skin,len(fc))
neck=tuple(int(v*0.82) for v in skin)
n=0
out_im=im.copy(); op=out_im.load()
for y in range(Ht):
    for x in range(W):
        if mask.getpixel((x,y))==0: continue
        r,g,b2=px[x,y]
        if r>95 and (r>g+12 or (r>150 and g>140 and b2>130)):   # pele ou riscas claras
            op[x,y]=neck; n+=1
print('repainted',n,'neck',neck)
# soften: blur only repainted region
bl=out_im.filter(ImageFilter.GaussianBlur(1.2))
rm=Image.new('L',im.size,0); rp=rm.load()
for y in range(Ht):
    for x in range(W):
        if op[x,y]==neck: rp[x,y]=255
out_im.paste(bl,(0,0),rm.filter(ImageFilter.MaxFilter(3)))
out_im.save(out)
if len(sys.argv) > 7:
    nm=Image.open(sys.argv[6]).convert('RGB')
    if nm.size!=im.size: nm=nm.resize(im.size)
    flat=Image.new('RGB',im.size,(128,128,255))
    nm.paste(flat,(0,0),rm.filter(ImageFilter.MaxFilter(5)))
    nm.save(sys.argv[7]); print('normal flattened')
