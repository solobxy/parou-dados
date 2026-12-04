import numpy as np, subprocess, sys, os, json
SR=44100
def load(p):
    b=subprocess.run(['ffmpeg','-v','error','-i',p,'-ac','2','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout
    return np.frombuffer(b,np.float32).reshape(-1,2).astype(np.float64)
def rms(x): return 20*np.log10(np.sqrt((x**2).mean())+1e-12)
def env(x,ms=50):
    h=int(SR*ms/1000); m=len(x)//h; y=(x[:m*h]**2).mean(1).reshape(m,h).mean(1); return 10*np.log10(y+1e-12)
def write(x,path,lufs):
    tmp='/tmp/_m.raw'; x.astype(np.float32).tofile(tmp)
    # duas passagens do loudnorm do ffmpeg (linear) para não comprimir a dinâmica
    r=subprocess.run(['ffmpeg','-hide_banner','-f','f32le','-ar',str(SR),'-ac','2','-i',tmp,'-af',f'loudnorm=I={lufs}:TP=-1.5:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True).stderr
    j=json.loads(r[r.rfind('{'):r.rfind('}')+1])
    af=f"loudnorm=I={lufs}:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true"
    subprocess.run(['ffmpeg','-v','error','-y','-f','f32le','-ar',str(SR),'-ac','2','-i',tmp,'-af',af,'-ar','44100','-c:a','libvorbis','-q:a','5',path],check=True)
    return j['input_i']
def trim_lead(x, db=-50):
    e=env(x,10); k=int(np.argmax(e>e.max()+db)); return x[max(0,k*441-441):]
def fade_out(x, secs):
    n=min(len(x),int(secs*SR)); x=x.copy(); x[-n:]*=np.linspace(1,0,n)[:,None]**1.5; return x
def loopify(x, xf=2.0):
    """ciclo sem costura: os últimos xf segundos misturam-se (potência igual) com os primeiros"""
    n=int(xf*SR); head=x[:n]; tail=x[-n:]; t=np.linspace(0,1,n)[:,None]
    y=x[:-n].copy(); y[:n]=tail*np.sqrt(1-t)+head*np.sqrt(t); return y
def loop_region(x):
    """parte que dá para repetir: sem a introdução calma nem o fade final (em segundos inteiros)"""
    e=env(x,500); med=np.median(e)
    on=np.where(e>=med-6)[0]
    a=on[0]; b=on[-1]
    # recua até ao fim de um bloco forte antes da descida final
    return x[a*SR//2:(b+1)*SR//2]
def loop_score(x):
    y=loop_region(x); e=env(y,500); return abs(e[:4].mean()-e[-4:].mean()) - len(y)/SR/30
if __name__=='__main__':
    out=sys.argv[1]; os.makedirs(out,exist_ok=True); rep={}
    for name,kind,lufs in [('menu','loop',-18),('select','loop',-18),('match_start','sting',-15),('victory','end',-16),('defeat','end',-17),('round_win','sting',-16),('round_lose','sting',-16)]:
        takes=[load(f'raw/{name}_{i}.mp3') for i in (0,1)]
        if kind=='loop':
            sc=[loop_score(t) for t in takes]; i=int(np.argmin(sc))
            y=loopify(loop_region(takes[i]),2.5)
        else:
            # toque: começa forte (ataque nos primeiros 1,5 s) e acaba limpo
            sc=[]
            for t in takes:
                tt=trim_lead(t); e=env(tt,50); pk=int(np.argmax(e)); sc.append(pk*0.05 + (0 if kind!='sting' else 0))
            i=int(np.argmin(sc)) if kind=='sting' else 0
            y=trim_lead(takes[i]); y=fade_out(y, 0.6 if kind=='sting' else 1.5)
        fn={'menu':'music_menu','select':'music_queue','victory':'music_victory','defeat':'music_defeat','match_start':'music_match_start','round_win':'music_round_win','round_lose':'music_round_lose'}[name]
        li=write(y,f'{out}/{fn}.ogg',lufs); rep[fn]=(i,round(len(y)/SR,1),li,[round(s,2) for s in sc])
    for k,v in rep.items(): print(k,'versão',v[0],'dur',v[1],'s  LUFS original',v[2],' pontuações',v[3])
