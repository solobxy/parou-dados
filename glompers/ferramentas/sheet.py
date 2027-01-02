import asyncio,base64,sys
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox']);pg=await b.new_page();pg.on('pageerror',lambda e:print(e))
        await pg.goto('http://127.0.0.1:8123/build/atlas.html?'+sys.argv[1]);await pg.wait_for_function("document.title=='ready'",timeout=90000)
        d=await pg.evaluate('ATLAS');open('/home/claude/build/out/sheet.webp','wb').write(base64.b64decode(d.split(',')[1]));await b.close()
asyncio.run(main())
from PIL import Image
i=Image.open('/home/claude/build/out/sheet.webp').convert('RGBA');w=Image.new('RGBA',i.size,(206,226,240,255));w.alpha_composite(i);w.convert('RGB').save('/home/claude/build/out/sheet.png')
