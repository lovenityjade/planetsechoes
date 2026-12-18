/* WASI reactor, isolated linear memory shared only by explicit byte copies. */
#include <stdlib.h>
#include "zopfli.h"

int pe_gzip(const unsigned char *src, size_t length, unsigned char *dst, size_t cap) {
    ZopfliOptions options;
    ZopfliInitOptions(&options);
    options.numiterations = 1;
    options.blocksplitting = 0;
    unsigned char *encoded = NULL;
    size_t size = 0;
    ZopfliCompress(&options, ZOPFLI_FORMAT_GZIP, src, length, &encoded, &size);
    if (size <= cap) __builtin_memcpy(dst, encoded, size);
    free(encoded);
    return size <= cap ? (int)size : -1;
}
