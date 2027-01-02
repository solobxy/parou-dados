import asyncio,json,sys
W,H=map(int,(sys.argv[1] if len(sys.argv)>1 else '844x390').split('x'));ROT=H>W
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox','--autoplay-policy=no-user-gesture-required'])
        ctx=await b.new_context(viewport={'width':W,'height':H},has_touch=True,is_mobile=True);pg=await ctx.new_page();errs=[]
        pg.on('console',lambda m:errs.append(m.text[:300]) if m.type in('error','warning') and 'GPU' not in m.text else None);pg.on('pageerror',lambda e:errs.append('PE '+str(e)[:500]))
        async def three(route):await route.fulfill(path='/home/claude/build/three-build/'+route.request.url.split('/')[-1],content_type='text/javascript')
        await pg.route('**/cdn.jsdelivr.net/**',three)
        await pg.goto('http://127.0.0.1:8123/game/index.html');await pg.wait_for_function("window.GAME&&GAME.st=='menu'",timeout=90000)
        await pg.tap('#mins button:nth-child(1)');await pg.tap('#playB');await pg.wait_for_function("GAME.s.phase=='play'",timeout=60000)
        print('sounds', await pg.evaluate("import('./js/audio.js').then(a=>Object.keys(a.buf).length)"))
        c=await ctx.new_cdp_session(pg)
        def P(x,y):return {'x':W-y,'y':x} if ROT else {'x':x,'y':y}
        bx,by=150,(W if ROT else H)-130
        async def drag(dx,dy,sec):
            a=await pg.evaluate("[GAME.s.me.x,GAME.s.me.z,GAME.v.yaw]");await c.send('Input.dispatchTouchEvent',{'type':'touchStart','touchPoints':[P(bx,by)]})
            for i in range(6):await c.send('Input.dispatchTouchEvent',{'type':'touchMove','touchPoints':[P(bx+dx*(i+1)/6,by+dy*(i+1)/6)]})
            await pg.wait_for_timeout(int(sec*1000));await pg.screenshot(path='/home/claude/build/out/touch.png')
            await c.send('Input.dispatchTouchEvent',{'type':'touchEnd','touchPoints':[]});e=await pg.evaluate("[GAME.s.me.x,GAME.s.me.z,GAME.v.yaw,GAME.s.me.D,GAME.s.me.picked,GAME.s.me.score]")
            import math
            X,Z=e[0]-a[0],e[1]-a[1];f=X*math.sin(a[2])+Z*math.cos(a[2]);r=-X*math.cos(a[2])+Z*math.sin(a[2]);print('drag',dx,dy,'forward %.1f right %.1f'%(f,r),'D',e[3],'picked',e[4],'score',e[5])
        await drag(0,-60,5);await drag(60,0,2);await drag(0,60,2);await drag(-50,-40,3)
        await pg.evaluate("GAME.s.me.slot='giant'");await pg.tap('#bDash');await pg.wait_for_timeout(300);print('dash cd',await pg.evaluate('GAME.s.me.dashCd'));await pg.tap('#bPow');await pg.wait_for_timeout(300);print('pow',await pg.evaluate('GAME.s.me.pow'));await pg.wait_for_timeout(900);await pg.tap('#bJump');await pg.wait_for_timeout(200);print('air',await pg.evaluate('!GAME.s.me.ground'))
        await pg.tap('#pauseB');await pg.wait_for_timeout(300);print(await pg.evaluate('GAME.st'));await pg.click('text=Settings');await pg.wait_for_timeout(300);await pg.tap('#backB');await pg.wait_for_timeout(300);await pg.click('text=Keep rolling');await pg.wait_for_timeout(500);print(await pg.evaluate('GAME.st+" "+document.getElementById("hud").hidden+" "+document.getElementById("menu").hidden'))
        await pg.tap('#pauseB');await pg.click('text=Leave round');await pg.wait_for_timeout(600);print(await pg.evaluate('GAME.st+" menu hidden "+document.getElementById("menu").hidden'));print('errors',errs[:5]);await b.close()
asyncio.run(main())
