#!/bin/bash
# Rebuild the three 4 KB ARM64 libraries for the 16 KB page-size requirement.
set -euo pipefail
: "${ANDROID_NDK_HOME:?Indica el directorio del NDK r27c}"
target="$(cd "$(dirname "$0")" && pwd)/app/runtime/jniLibs/arm64-v8a"
work="$(dirname "$target")/../../build/webp-arm64"
mkdir -p "$work"
cd "$work"
if [[ -n "${1:-}" ]]; then
    cp "$1" libwebp.tgz
else
    curl -fsSL https://github.com/webmproject/libwebp/archive/refs/tags/v1.6.0.tar.gz -o libwebp.tgz
fi
echo "93a852c2b3efafee3723efd4636de855b46f9fe1efddd607e1f42f60fc8f2136  libwebp.tgz" | sha256sum -c -
tar -xzf libwebp.tgz
cd libwebp-1.6.0
toolchain="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
lib() {
    local name=$1
    shift
    "$toolchain/aarch64-linux-android26-clang" -fPIC -shared -O2 -s -I. -Isrc \
        -DANDROID -DHAVE_MALLOC_H -DHAVE_PTHREAD -DWEBP_USE_THREAD \
        -Wl,-z,max-page-size=16384 -Wl,--no-undefined -Wl,-soname,lib"$name".so \
        -o "lib$name.so" "$@" -L. -lm
}
lib sharpyuv sharpyuv/*.c
lib webp src/{dec,enc,utils,dsp}/*.c -lsharpyuv
lib webpmux src/mux/*.c -lwebp
for name in webp webpmux sharpyuv; do
    cp "lib$name.so" "$target/libcm_$name.so"
done
