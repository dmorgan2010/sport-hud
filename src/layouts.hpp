#pragma once
#include "telemetry.hpp"

namespace sport {
// Menu order is shared. Keep the original internal IDs for old saved settings.
static const int menuLayouts[] = {Classic, GMeter, Output, Warmup, Shift, MView};
enum { MenuCount = sizeof(menuLayouts) / sizeof(*menuLayouts) };

inline bool selectable(int layout) {
    for (int i = 0; i < MenuCount; ++i)
        if (menuLayouts[i] == layout) return true;
    return false;
}
} // namespace sport
