"""Desktop integration test for the Android JS adapter. Does not replace an APK test."""
import json
import os
import re
import shutil
from pathlib import Path
import tempfile
from playwright.sync_api import sync_playwright

from cinephiles.server import App, WEB

SRC = WEB.parents[1] / 'android' / 'app' / 'src'
BASE = 'https://appassets.androidplatform.net/'


def assets(route):
    name = route.request.url.removeprefix(BASE)
    if name == 'index.html':
        html = (WEB / name).read_text().replace('<script src="icons.js">',
                                                '<script src="android.js"></script><script src="icons.js">')
        java = (SRC / "main/java/com/cinephiles/compressor/MainActivity.java").read_text()
        policy = re.search(r'headers.put\("Content-Security-Policy","([^"]+)"',java)[1]
        route.fulfill(content_type='text/html', headers={'Content-Security-Policy':policy}, body=html)
    elif name == 'android.js':
        route.fulfill(path=SRC / 'main' / 'assets' / name)
    elif name in ('reel.webp','style.css','app.js','icons.js','icon.svg'):
        route.fulfill(path=WEB / name)
    else:
        route.abort()


def exercise(app, page):
    errors=[]
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("dialog", lambda d: d.accept())
    page.route("**/*", assets)
    # Model the Java boundary explicitly, using the production Python API.
    page.expose_function('dispatch', lambda path, data: app.api(path,json.loads(data)))
    page.add_init_script("""
        window.CineAndroid = {
          request: async (id, route, data) => {
            try { androidReply(id,null,await window.dispatch(route,data)) }
            catch(err) { androidReply(id,String(err),null) }
          },
          destination: () => 'Elegir al exportar',
          ready: () => {window.panelReady = true},
          save: id => {window.saved = id}
        }
    """)
    page.goto(BASE+'index.html')
    page.wait_for_selector(".hero button")
    assert page.evaluate('window.panelReady')
    if os.environ.get('CINE_SCREENSHOT'):
        page.screenshot(path=os.environ['CINE_SCREENSHOT'],animations='disabled',full_page=True)
    video = SRC/'androidTest/assets/sample.mp4'
    data = app.api('import', {'paths':[str(video)]})
    page.evaluate('r=>androidImported(r)', data)
    page.wait_for_selector('#estimate h3')
    name = page.locator('input[name=outputName]')
    name.fill('../fuera')
    page.locator('#estimate .warning').filter(has_text='sin rutas').wait_for()
    name.fill("Mi película 🎬.mp4")
    page.locator('select[name=profile]').select_option('Rápido')
    page.locator('#estimate strong').filter(has_text='Mi película 🎬.mkv').wait_for()
    name.fill("Mi película 🎬")
    page.get_by_text("Insertar dato en el nombre").click()
    page.locator('button[data-act=nameField][data-v="{codec}"]').click()
    page.locator('#estimate strong').filter(has_text='Mi película 🎬 H.264.mkv').wait_for()
    page.get_by_text("Insertar dato en el nombre").click()
    page.locator("#estimate").filter(has_text="CPU · x264").wait_for()
    assert page.locator('select[name=encoder]').input_value() == 'h264_auto'
    assert page.locator('select[name=speed]').input_value() == 'veryfast'
    assert not page.locator('[name=crf]').count()
    if os.environ.get('CINE_QUICK_SCREEN'):
        page.screenshot(path=os.environ['CINE_QUICK_SCREEN'],animations='disabled',full_page=True)
    page.locator('button[data-act=start]').click()
    page.wait_for_selector('button[data-act=results]', timeout=60000)
    page.locator('button[data-act=results]').click()
    page.locator('button[data-act=exportMedia]').click()
    assert page.evaluate("window.saved===S.jobs[0].outputs[0]")
    assert page.evaluate('lookup(window.saved).name') == 'Mi película 🎬 H.264.mkv'
    page.evaluate("androidBack()")
    for key in page.evaluate('Object.keys(pages)'):
        page.evaluate('k=>go(k)',key)
        assert page.evaluate('document.documentElement.scrollWidth')<=390,key
    assert not errors,errors
    print('Android JS / Chromium · 11 pantallas y ruta de exportación verificadas')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        application = App(tmp)
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            exercise(application,browser.new_page(viewport={'width':390,'height':844}))
        finally:
            browser.close()
            application.s.db.close()
