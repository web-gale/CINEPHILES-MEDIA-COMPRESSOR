#!/bin/sh
# Run independently of WebView on a dedicated Android test emulator.
set -eu
cd "$(dirname "$0")"
work=$(mktemp -d)
python3 - "$work/commands" <<'PY'
import json,sys,subprocess
abi = subprocess.check_output(["adb","shell","getprop","ro.product.cpu.abi"],text=True).strip()
links=json.load(open("app/runtime/assets/libraries.json"))[abi]
directory={"arm64-v8a":"arm64","x86_64":"x86_64"}[abi]
with open(sys.argv[1],"w") as script:
    print("""set -eu
native=$(pm path com.cinephiles.compressor)
native=${native#package:}
native=${native%/base.apk}/lib/"""+directory+"""
work=$(mktemp -d /data/local/tmp/cine-XXXXXXXX)
cd "$work"
test -x "$native/libcm_ffmpeg.so"
""",file=script)
    for alias,binary in links.items():
        print(f'ln -s "$native/{binary}" "{alias}"',file=script)
    print("""export LD_LIBRARY_PATH="$work:$native"
for codec in libx264 libx265; do
  "$native/libcm_ffmpeg.so" -v error -nostdin -i "$1" -map 0:0 -map 0:1 -threads 1 -c:v "$codec" -preset ultrafast -crf 25 -c:a aac -ac 2 "$codec.mkv"
  "$native/libcm_ffprobe.so" -v error -show_entries stream=codec_name,width,height,channels:format=size,duration "$codec.mkv"
done""",file=script)
PY
dest=$(adb shell mktemp -d /data/local/tmp/cinetest-XXXXXXXX | tr -d '\r')
adb push app/src/androidTest/assets/sample.mp4 "$dest/source.mp4"
adb push "$work/commands" "$dest/run.sh"
adb shell sh "$dest/run.sh" "$dest/source.mp4"
