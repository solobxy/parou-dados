# screens of every device: python3 dev2.py name|WxH|touch|js ...
import asyncio,sys
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox','--autoplay-policy=no-user-gesture-required'])
        for a in sys.argv[1:]:
            n,sz,t,js=a.split('|',3);w,h=map(int,sz.split('x'));ctx=await b.new_context(viewport={'width':w,'height':h},has_touch=t=='1',is_mobile=t=='1');pg=await ctx.new_page();er=[]
            pg.on('console',lambda m:er.append(m.text[:300]) if m.type=='error' else None);pg.on('pageerror',lambda e:er.append('PE '+str(e)[:500]))
            await pg.goto('http://127.0.0.1:8123/game/index.html')
            try:
                await pg.wait_for_function("window.GAME&&GAME.st=='menu'",timeout=90000)
                await pg.wait_for_timeout(900)
                if js:await pg.evaluate(js);await pg.wait_for_timeout(1500)
            except Exception as e:er.append(str(e)[:300])
            await pg.screenshot(path=f'/home/claude/build/out/{n}.png');print(n,er);await ctx.close()
        await b.close()
asyncio.run(main())
