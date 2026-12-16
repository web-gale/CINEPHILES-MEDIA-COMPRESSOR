#!/bin/sh
# Ejecutar desde Termux con: sh instalar-android.sh
set -eu
cd "$(dirname "$0")"
command -v pkg >/dev/null || { echo "Abre este script desde Termux."; exit 1; }
command -v python3 >/dev/null || pkg install python
if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null; then
    pkg install ffmpeg
fi
if [ ! -d "$HOME/storage/shared" ]; then
    echo "Para elegir vídeos del teléfono, permite el acceso al almacenamiento."
    termux-setup-storage
fi
echo "Para iniciar en otra ocasión usa sh iniciar.sh"
exec sh iniciar.sh
