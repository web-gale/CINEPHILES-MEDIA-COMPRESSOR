"""Prueba de integración opcional con Playwright y un Chromium ya instalado."""
from pathlib import Path
import shutil
import tempfile
import threading
from playwright.sync_api import sync_playwright
from cinephiles.server import App, Handler, ThreadingHTTPServer
from cinephiles.media import BASE, run


def workflow(p, video):
    errors = []
    p.on('pageerror', lambda err: errors.append(str(err)))
    p.on('dialog', lambda d: d.accept())
    p.set_default_timeout(15000)
    p.wait_for_selector('.hero')

    def click(a, v=None):
        p.locator('[data-act="' + a + '"]' + ('[data-v="' + v + '"]' if v else '')).first.click()

    def go(k):
        click('go', k)
    click('import')
    p.fill('#path', str(video.parent))
    click('path')
    p.check('[data-path="' + str(video) + '"]')
    click('paths')
    p.wait_for_selector('#estimate h3')
    click('start')
    p.wait_for_selector('[data-act=results]', timeout=40000)
    click('results')
    click('compare')
    click('frame')
    p.wait_for_selector('#viewb img')
    click('metrics')
    p.get_by_text("SSIM", exact=False).wait_for()
    print(p.locator('#score').inner_text())
    go('gift')
    p.fill('[name=author]', 'QA')
    p.fill('[name=title]', 'Colección')
    click('create')
    for op in ['png', 'txt']:
        with p.expect_download() as d:
            click(op)
        data = d.value.path().read_bytes()
        assert data.startswith(b'\x89PNG') if op == 'png' else 'APORTE PROPIO' in data.decode()
    click('deliver')
    p.wait_for_selector('text=Entregado')
    go('settings')
    p.select_option('[name=theme]', 'light')
    p.wait_for_selector('body.light')
    for key in [
        'home',
        'compress',
        'convert',
        'audio',
        'queue',
        'compare',
        'folder',
        'gift',
        'chart',
        'settings',
            'info']:
        go(key)
        p.set_viewport_size(dict(width=390, height=844))
        p.wait_for_timeout(300)
        assert p.evaluate("document.documentElement.scrollWidth") <= 390, key
        p.set_viewport_size(dict(width=1440, height=950))
    assert not errors, errors
    print('Navegación, exportaciones, tema y 11 vistas móviles correctas')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        video = Path(temp) / "Ejemplo.mp4"
        run(BASE + ["-f", "lavfi", "-i", "testsrc2=s=320x180:d=3", "-f",
            "lavfi", "-i", "sine=d=3", "-c:v", "libx264", "-c:a", "aac", video])
        server.app = App(temp)
        server.host = "127.0.0.1:" + str(server.server_port)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
                page = browser.new_page(viewport=dict(width=1440, height=950))
                page.goto("http://" + server.host)
                workflow(page, video)
                browser.close()
        finally:
            server.shutdown()
            server.app.s.db.close()
