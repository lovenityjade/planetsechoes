/* Read-only native model. Caller supplies the US savemap and a simulation mask. */
#include "flags.h"
unsigned int pe_tracker_snapshot(const volatile unsigned char *save) {
    unsigned int result = 0;
    for (unsigned i=0; i<sizeof(pe_flags)/sizeof(pe_flags[0]); ++i)
        if (save[pe_flags[i][0]] & pe_flags[i][1]) result |= 1u << i;
    return result;
}
unsigned int pe_tracker_preview(unsigned int actual, unsigned int toggled) {
    return actual ^ toggled;
}
