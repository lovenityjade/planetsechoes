#!/bin/sh
set -eu
dir=.tmp/wasm
src="$dir/zopfli-0.4.3/zopfli/src/zopfli"
mkdir -p "$dir/runtime"
python -m ziglang cc -target wasm32-wasi -mexec-model=reactor -O3 -DNDEBUG -I"$src" \
    -Wl,--export=malloc -Wl,--export=free -Wl,--export=pe_gzip \
    -Wl,--export=pe_init -Wl,--export=pe_fix -Wl,--export=pe_scan \
    -Wl,--export=pe_compress -Wl,--export=pe_decompress \
    psx/lz.c psx/sector.c wasm/codecs.c "$src"/*.c -o "$dir/runtime/codecs.wasm"
