#!/bin/sh
# Compile only RGB storage, Lanczos and palette routines from Pillow.
set -eu
export PATH="$PS3DEV/bin:$PS3DEV/ppu/bin:$PATH"
D=$PWD/.tmp/ps3
python ps3/prepare_imaging.py
lib=$D/pillow-13.0.0/src/libImaging
set -- -O2 -ffp-contract=off -DNDEBUG -Dqsort=pe_sort -I"$lib" ps3/imaging.c
for src in Storage Mode Copy Palette Quant QuantHash QuantHeap QuantOctree Resample; do
    set -- "$@" "$lib/$src.c"
done
if [ "${HOST_TEST:-0}" = 1 ]; then
    cc -fPIC -shared -I"$(python -c 'import sysconfig;print(sysconfig.get_path("include"))')" "$@" -o "$D/_peimage.so"
else
    ppu-gcc -r -mcpu=cell -ffunction-sections -fdata-sections -std=gnu11 \
        -I"$D/pyppu" -I"$D/Python-3.14.6/Include" -I"$PS3DEV/ppu/include" "$@" -o "$D/imaging.o"
fi
