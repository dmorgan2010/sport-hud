#pragma once
#include <time.h>
#include <stdint.h>
#ifdef F10_RECOVERY_TEST
bool readClock(uint32_t&);
#else
inline bool readClock(uint32_t& ms) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC,&t)) return false;
    ms=uint32_t(t.tv_sec)*1000u+uint32_t(t.tv_nsec/1000000);
    return true;
}
#endif
inline uint32_t monotonicMs() {
    uint32_t ms=0;
    readClock(ms);
    return ms;
}
