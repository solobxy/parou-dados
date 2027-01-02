import asyncio,io
from playwright.async_api import async_playwright
from PIL import Image
async def main():
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox']);pg=await b.new_page(viewport={'width':1400,'height':900},device_scale_factor=1)
        await pg.goto('http://127.0.0.1:3290/');await pg.wait_for_function("window.GAME&&GAME.st=='menu'",timeout=90000);await pg.evaluate("GAME.v.setTier(3);GAME.v.ex=null");await pg.wait_for_timeout(6000);await pg.screenshot(path='/home/claude/build/out/menu_big.png');await pg.evaluate("document.getElementById('ui').style.visibility='hidden'");await pg.wait_for_timeout(1500)
        im=Image.open(io.BytesIO(await pg.screenshot())).convert('RGB');im.save('/home/claude/build/out/icon_src.png');await b.close()
asyncio.run(main())
