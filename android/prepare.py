"""Prepare FFmpeg CLI and its exact runtime closure from the upstream Android AAR."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import re
import subprocess
import sys
from urllib.request import urlopen
from zipfile import ZipFile

SOURCE = "https://repo.maven.apache.org/maven2/io/github/junkfood02/youtubedl-android/ffmpeg/0.18.1/ffmpeg-0.18.1.aar"
DIGEST = "0a87ffa6cf912b0fe76c1a99b9107f543ee2f247935fae2c71f0822eb7bc5f49"
ROOT = Path(__file__).resolve().parent / "app/runtime"
# These are provided by Android itself. Do not use the build-time NDK stubs.
SYSTEM = set("libandroid.so liblog.so libc.so libm.so libdl.so libz.so libmediandk.so libOpenSLES.so libjnigraphics.so libGLESv2.so libEGL.so libcamera2ndk.so".split())


def prepare(aar, support, abi):
    extra = ZipFile(BytesIO(support.read(f'jni/{abi}/libpython.zip.so')))
    dest = ROOT / "jniLibs" / abi
    dest.mkdir(parents=True, exist_ok=True)
    archive = ZipFile(BytesIO(aar.read(f"jni/{abi}/libffmpeg.zip.so")))
    aliases = {}
    pending = ["libffmpeg.so", "libffprobe.so"]
    while pending:
        name = pending.pop()
        if name in aliases or name in SYSTEM:
            continue
        if name in ("libffmpeg.so", "libffprobe.so"):
            data = aar.read(f"jni/{abi}/{name}")
        else:
            target = name
            for _ in range(6):
                key = "usr/lib/" + target
                data = (archive if key in archive.namelist() else extra).read(key)
                if data.startswith(b"\x7fELF"):
                    break
                target = data.decode().rstrip("\x00")
        if not data.startswith(b"\x7fELF") or not re.fullmatch(r"lib[\w.+-]+", name):
            raise ValueError(name)
        # Android only extracts lib*.so. Keep the binaries unmodified. At runtime
        # create private symlinks for names like libavcodec.so.61.
        actual = "libcm_" + name[3:] + ("" if name.endswith(".so") else ".so")
        aliases[name] = actual
        path = dest / actual
        path.write_bytes(data)
        info = subprocess.check_output(["readelf", "-dW", path], text=True)
        pending.extend(re.findall(r"\(NEEDED\).*?\[(.*?)\]", info))
    print(abi, len(aliases), "ELF")
    return aliases


def main():
    ROOT.mkdir(parents=True, exist_ok=True)
    src = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT / "ffmpeg.aar"
    if not src.is_file():
        with urlopen(SOURCE, timeout=180) as stream:
            src.write_bytes(stream.read())
    if sha256(src.read_bytes()).hexdigest()!=DIGEST:
        raise SystemExit("El SHA-256 del AAR no coincide")
    lib = Path(sys.argv[2]) if len(sys.argv)>2 else ROOT / "support.aar"
    if not lib.is_file():
        with urlopen(SOURCE.replace("ffmpeg","library"), timeout=180) as stream:
            lib.write_bytes(stream.read())
    if sha256(lib.read_bytes()).hexdigest()!="579b5fb480892b1abc2b218c2089699d52759cc8d7ba256bf876453f0365faef":
        raise SystemExit("El SHA-256 de las bibliotecas de soporte no coincide")
    with ZipFile(src) as aar, ZipFile(lib) as support:
        mapping = {abi:prepare(aar, support, abi) for abi in ("arm64-v8a","x86_64")}
    # The program and all its dependencies remain inside the signed APK.
    (ROOT / "assets").mkdir(exist_ok=True)
    (ROOT / "assets" / "libraries.json").write_text(json.dumps(mapping))


if __name__=="__main__":
    main()
