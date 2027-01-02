import os,json,glob
d='/home/claude/game/sfx/';out=bytearray();idx={}
for f in sorted(glob.glob(d+'*.mp3')):
    n=os.path.basename(f)[:-4]
    if n.startswith('music'):continue
    b=open(f,'rb').read();idx[n]=[len(out),len(b)];out+=b
os.makedirs('/home/claude/game/data',exist_ok=True)
open('/home/claude/game/data/sounds.bin','wb').write(out)
open('/home/claude/game/js/soundlist.js','w').write('// Where each sound sits in data/sounds.bin: [start, length]\nexport const SND='+json.dumps(idx,separators=(',',':'))+';\n')
print(len(idx),len(out)//1024,'KB')
