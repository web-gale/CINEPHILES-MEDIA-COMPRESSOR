"""Host regression for the APK's Python entry points and file boundaries."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time

SRC = Path(__file__).resolve().parents[1] / 'android' / 'app' / 'src'
sys.path.insert(0, str(SRC / 'main' / 'python'))
import mobile


def request(route, **payload):
    return json.loads(mobile.request(route, json.dumps(payload)))


def check(home):
    native = home / 'native'
    native.mkdir()
    for name in ('ffmpeg', 'ffprobe'):
        (native / f'libcm_{name}.so').symlink_to(shutil.which(name))
    mobile.init(home, native, '{}')
    fixture = SRC / 'androidTest/assets/sample.mp4'
    try:
        mobile.register(fixture)
    except ValueError:
        pass
    else:
        raise AssertionError('Se admitió una ruta de importación externa')
    target = home / 'Cine' / 'Importados' / 'película 🎬.mp4'
    target.parent.mkdir(exist_ok=True)
    shutil.copyfile(fixture, target)
    key = mobile.register(target)
    assert mobile.media_path(key) == str(target)
    state = request('state')
    profile = state['cfg']['profiles']['HD']
    profile.update(tool='video',sample=0,height=90,speed='fast')
    for encoder in ('libx264','libx265'):
        profile.update(encoder=encoder)
        request('enqueue', ids=[key], config=profile)
        request('action', op='start')
        start = time.monotonic()
        while mobile.status():
            assert time.monotonic() - start < 90
            time.sleep(.2)
        state = request('state')
        job = state['jobs'][-1]
        assert job['status']=='done', job
        path = Path(mobile.media_path(job['outputs'][0]))
        assert path.is_file() and path != target
        assert target.read_bytes() == fixture.read_bytes()
        print(encoder, path.name, path.stat().st_size)
    assert state['jobs'][-1]['outputs'] != state['jobs'][-2]['outputs']
    cfg = state['cfg']
    cfg['output'] = str(home.parent)
    request('settings',cfg=cfg)
    assert Path(request('state')['cfg']['output']) == home / 'Cine' / 'Salidas'
    mobile._app.s.db.close()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp))
