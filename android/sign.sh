#!/bin/sh
# Sign with an existing user-controlled key. No passwords appear in command lines.
set -eu
: "${KEYSTORE:?Ruta del almacén de firma}"
: "${PASS_FILE:?Archivo local con la contraseña del almacén y la clave}"
input=${1:-app/build/outputs/apk/release/app-release-unsigned.apk}
output=${2:-app/build/CINEPHILES.apk}
apksigner sign --ks "$KEYSTORE" --ks-key-alias "${KEY_ALIAS:-cinephiles}" --ks-pass "file:$PASS_FILE" --v4-signing-enabled false --out "$output" "$input"
apksigner verify --verbose --print-certs "$output"
zipalign -c -P 16 4 "$output"
