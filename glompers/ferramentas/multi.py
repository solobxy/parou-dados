# phone, tablet and computer in the same town at the same time
import asyncio,sys
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox','--autoplay-policy=no-user-gesture-required','--disable-background-timer-throttling','--disable-renderer-backgrounding','--disable-backgrounding-occluded-windows'])
        D=[('phone',844,390,True),('tablet',1180,820,True),('pc',1440,900,False)];P=[];E=[]
        for n,w,h,t in D:
            c=await b.new_context(viewport={'width':w,'height':h},has_touch=t,is_mobile=t);pg=await c.new_page();er=[];E.append(er)
            pg.on('console',lambda m,er=er:er.append(m.text[:300]) if m.type=='error' else None);pg.on('pageerror',lambda e,er=er:er.append('PE '+str(e)[:600]))
            await pg.goto('http://127.0.0.1:3290/');await pg.wait_for_function("window.GAME&&GAME.st=='menu'",timeout=90000);await pg.evaluate("GAME.v.setTier(0)");P.append(pg)
        for pg in P:
            await pg.click('#playB');await pg.wait_for_function("GAME.st=='play'",timeout=20000)
        print('live',await P[0].evaluate("fetch('srv/saude').then(r=>r.text())"))
        # drive each of them like a person
        for pg in P:await pg.evaluate("""()=>{const ai={t:0,tx:0,tz:0,tar:null,mode:'loot',skill:.9,nerve:.3,stuck:0,av:0,turn:0};setInterval(()=>{const s=GAME.s,m=s.me,v=GAME.v;if(GAME.st!=='play'||!m.alive)return;const a=m.ai;m.ai=ai;s.think(m,1/20);m.ai=a;const sn=Math.sin(v.yaw),c=Math.cos(v.yaw);GAME.inp.x=-m.ix*c+m.iz*sn;GAME.inp.z=m.ix*sn+m.iz*c},50)}""")
        for k in range(3):
            await asyncio.sleep(9);R=[await pg.evaluate("(()=>{const s=GAME.s,m=s.me;return {st:GAME.st,i:s.mi,x:+m.x.toFixed(2),z:+m.z.toFixed(2),D:+m.D.toFixed(2),score:m.score,stuck:m.stuck.length,time:+s.time.toFixed(1),hard:s.stats.hard,err:+s.stats.err.toFixed(3),lead:+(s.lead_*1000).toFixed(0),q:+(s.q_||0).toFixed(1),see:s.balls.map(b=>b.alive?[+b.x.toFixed(1),+b.z.toFixed(1),+b.D.toFixed(2),b.stuck.length]:0)}})()") for pg in P]
            for n,r in zip(D,R):print(n[0],{k:v for k,v in r.items() if k!='see'},'| others see',[x['see'][r['i']] for x in R])
        for n,pg in zip(D,P):await pg.evaluate("GAME.v.setTier(2);GAME.v.ex=null");await asyncio.sleep(2);await pg.screenshot(path=f'/home/claude/build/out/mp_{n[0]}.png')
        print('errors',E);await b.close()
asyncio.run(main())
