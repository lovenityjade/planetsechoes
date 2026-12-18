#!/bin/sh
# Build a static interpreter for the reference disc writer on Cell PPU.
set -eu
export PATH="$PS3DEV/bin:$PS3DEV/ppu/bin:$PATH"
D=$PWD/.tmp/ps3
mkdir -p "$D"
cd "$D"
archive=Python-3.14.6.tar.xz
test -f "$archive" || curl -fsSL https://www.python.org/ftp/python/3.14.6/$archive -o "$archive"
echo "143b1dddefaec3bd2e21e3b839b34a2b7fb9842272883c576420d605e9f30c63  $archive" | sha256sum -c -
test -d Python-3.14.6 || tar xf "$archive"
cd Python-3.14.6
if ! grep -q 'ac_sys_system=PS3' configure; then
    sed -i '4133i\        powerpc64-ps3-elf*) ac_sys_system=PS3 ;;
4637i\        powerpc64-ps3-elf*) _host_ident=powerpc64 ;;' configure
fi
mkdir -p ../pyppu
cd ../pyppu
if [ ! -e Makefile ]; then
    export CC=ppu-gcc AR=ppu-ar RANLIB=ppu-ranlib READELF=ppu-readelf
    export CFLAGS="-Os -mcpu=cell -ffunction-sections -fdata-sections"
    export CPPFLAGS="-I$PS3DEV/ppu/include -I$PS3DEV/portlibs/ppu/include"
    export LDFLAGS="-L$PS3DEV/ppu/lib -L$PS3DEV/portlibs/ppu/lib" LIBS="-lpthread -llv2 -lm"
    export ac_cv_file__dev_ptmx=no ac_cv_file__dev_ptc=no ac_cv_buggy_getaddrinfo=no
    export PKG_CONFIG_LIBDIR=$PS3DEV/portlibs/ppu/lib/pkgconfig
    ../Python-3.14.6/configure --host=powerpc64-ps3-elf --build="$(sh ../Python-3.14.6/config.guess)" \
        --with-build-python="$(command -v python)" --disable-shared --without-ensurepip --disable-ipv6 --without-pymalloc --without-doc-strings
fi
# The writer runs on a single PPU thread. Use CPython's single-threaded
# backend instead of mixing Newlib pthread types with the SDK's 16-byte handle.
if ! grep -q '^#define HAVE_PTHREAD_STUBS ' pyconfig.h; then
    sed -i '/^#define HAVE_PTHREAD_/d; /^#define SIZEOF_PTHREAD_/d' pyconfig.h
    cat >>pyconfig.h <<'EOF'
#define HAVE_PTHREAD_STUBS 1
#define SIZEOF_PTHREAD_T 4
#define SIZEOF_PTHREAD_KEY_T 4
#define PTHREAD_KEY_T_IS_COMPATIBLE_WITH_INT 1
EOF
fi
if grep -q '^#define WITH_MIMALLOC' pyconfig.h; then
    sed -i -E '/^#define (WITH_MIMALLOC|HAVE_SSIZE_T|HAVE_SYS_RESOURCE_H|HAVE_GETRUSAGE) /d' pyconfig.h
    cat >>pyconfig.h <<'EOF'
#include <sys/types.h>
#include <sys/time.h>
EOF
    sed -i 's/-std=c11/-std=gnu11/g;s/-Os /-O2 /g' Makefile
fi
src=../Python-3.14.6
if grep -q '^#define HAVE_SCHED_H' pyconfig.h; then
    sed -i -E '/^#define (HAVE_SCHED_[A-Z_]+|HAVE_KILL|HAVE_SYMLINK|HAVE_LINK|HAVE_TZNAME) /d' pyconfig.h
    # Newlib already supplies the scalar thread and mutex types.
    if grep -q 'typedef unsigned pthread_t;' "$src/Include/cpython/pthread_stubs.h"; then
        sed -i '49,55d' "$src/Include/cpython/pthread_stubs.h"
    fi
    sed -i 's/lstat(narrow/stat(narrow/' "$src/Modules/getpath.c"
    sed -i 's/#  define _Py_timezone timezone/#  define _Py_timezone _timezone/;s/#  define _Py_daylight daylight/#  define _Py_daylight _daylight/' "$src/Modules/timemodule.c"
    # Linux perf maps are unavailable on LV2. Fail before touching the filesystem.
    sed -i 's/| O_NOFOLLOW;/; return -1;/' "$src/Python/sysmodule.c"
    cat >>pyconfig.h <<'EOF'
#define HAVE_CLOCK_GETTIME 1
#define HAVE_NANOSLEEP 1
#define CLOCK_MONOTONIC 1
#define CLOCK_REALTIME 0
#include <time.h>
int clock_gettime(clockid_t,struct timespec *);
int clock_getres(clockid_t,struct timespec *);
int nanosleep(const struct timespec *,struct timespec *);
EOF
fi
if grep -q 'define LSTAT lstat' "$src/Modules/posixmodule.c"; then
    sed -i 's/int clk_id = PyLong_AsInt(obj)/long clk_id = PyLong_AsLong(obj)/' "$src/Modules/timemodule.c"
    sed -i 's/define LSTAT lstat/define LSTAT stat/' "$src/Modules/posixmodule.c"
    sed -i 's@Py_ARRAY_LENGTH(faulthandler_handlers)@sizeof(faulthandler_handlers)/sizeof(faulthandler_handlers[0])@' "$src/Modules/faulthandler.c"
fi
# LV2 has no fork/exec and newlib rejects F_GETFD. Descriptors always
# belong to this process. Explicit requests for inheritance remain errors.
if ! grep -q 'PE_LV2_FD' "$src/Python/fileutils.c"; then
    sed -i '/^get_inheritable(int fd, int raise)$/ {n;a\    return 0; /* PE_LV2_FD */
}
    /^set_inheritable(int fd, int inheritable,/ {n;a\    if (!inheritable) return 0;
}' "$src/Python/fileutils.c"
fi
make -k -j3 libpython3.14.a
