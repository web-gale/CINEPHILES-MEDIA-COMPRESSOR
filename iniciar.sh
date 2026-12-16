#!/bin/sh
set -eu
cd "$(dirname "$0")"
for dep in python3 ffmpeg ffprobe; do
    command -v "$dep" >/dev/null || { echo "Falta $dep. Consulta README.md." >&2; exit 1; }
done
exec python3 run.py "$@"
