import asyncio,base64
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox']);pg=await b.new_page();pg.on('pageerror',lambda e:print(e))
        await pg.goto('http://127.0.0.1:8123/build/atlas.html');await pg.wait_for_function("document.title=='ready'",timeout=90000)
        d=await pg.evaluate('ATLAS');open('/home/claude/game/data/icons.webp','wb').write(base64.b64decode(d.split(',')[1]));await b.close()
asyncio.run(main())
