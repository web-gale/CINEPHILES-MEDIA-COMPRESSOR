"""Structural checks on a signed ARM64/x86-64 release."""
import hashlib
import json
from pathlib import Path
import subprocess
import re
import sys
import tempfile
from zipfile import ZipFile

apk = Path(sys.argv[1] if len(sys.argv)>1 else "app/build/CINEPHILES.apk")
subprocess.run(["apksigner", "verify", "--verbose", apk], check=True)
subprocess.run(["zipalign", "-c", "-P", "16", "4", apk], check=True)
manifest = subprocess.check_output(["aapt", "dump", "badging", apk], text=True)
assert "com.cinephiles.compressor.MainActivity" in manifest
assert "android.permission.INTERNET" not in manifest
assert "android.permission.MANAGE_EXTERNAL_STORAGE" not in manifest
with ZipFile(apk) as archive, tempfile.TemporaryDirectory() as tmp:
    assert archive.testzip() is None
    for asset in ("index.html", "app.js", "android.js", "icon.svg", "style.css", "icons.js", "reel.webp","chaquopy/app.imy"):
        assert archive.getinfo("assets/"+asset).file_size
    for abi, links in json.loads(archive.read("assets/libraries.json")).items():
        prefix = "lib/" + abi + "/"
        assert "libffmpeg.so" in links and "libffprobe.so" in links
        assert prefix + "libpython3.12.so" in archive.namelist()
        for alias in links.values():
            assert prefix + alias in archive.namelist()
        exported, needed = set(), set()
        for name in archive.namelist():
            if not name.startswith(prefix) or not name.endswith(".so"):
                continue
            obj = Path(tmp) / "elf"
            obj.write_bytes(archive.read(name))
            if abi == "arm64-v8a":
                headers = subprocess.check_output(["readelf","-lW",obj], text=True)
                for line in headers.splitlines():
                    if line.strip().startswith("LOAD"):
                        assert int(line.split()[-1],16) >= 16384, name
            if name.startswith(prefix+"libcm_"):
                symbols = subprocess.check_output(["readelf","--dyn-syms","-W",obj], text=True)
                for line in symbols.splitlines():
                    symbol = re.search(r"\b((?:WebP|SharpYuv)\w+)$",line)
                    if symbol:
                        (needed if " UND " in line else exported).add(symbol.group(1))
        assert not needed-exported, needed-exported
        print(abi, len(links), "FFmpeg/FFprobe ELF, enlaces y símbolos WebP verificados")
print("SHA-256",hashlib.sha256(apk.read_bytes()).hexdigest())
