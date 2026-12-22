#pragma once
#include <time.h>
#include <stdint.h>
inline uint32_t monotonicMs() {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC,&t);
    return uint32_t(t.tv_sec)*1000u+uint32_t(t.tv_nsec/1000000);
}
