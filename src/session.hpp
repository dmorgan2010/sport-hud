#pragma once
#include "telemetry.hpp"

namespace sport {
// Factory guidance takes ownership of the navigation graph. A parking view
// asks us to close our own session. Both need an explicit release to resume.
enum Intervention { Clear = 0, Factory = 1, ParkingView = 2, OtherApp = 3, AndroidMap = 4 };
struct Session {
    bool requested, automatic;
    bool route, pdc, reverse;
    Intervention blocked;
    unsigned retries;
    uint32_t readyAt;

    void start(uint32_t now, bool resume) {
        requested = true;
        automatic = resume;
        retries = 0;
        blocked = Clear;
        // Allow the initial CDS snapshots to arrive before claiming the HUD.
        readyAt = now + 800;
    }
    void observe(Signal signal, int value) {
        if (value == Missing) return;
        if (signal == Guidance) route = value != 0;
        if (signal == Parking) pdc = value == 1;
        if (signal == Gear) reverse = value == 2;
    }
    Intervention priority(Intervention external) const {
        if (route) return Factory;
        if (reverse || pdc) return ParkingView;
        return external;
    }
    void update(Intervention reason, uint32_t now) {
        if (reason == blocked) return;
        blocked = reason;
        if (reason == Clear)
            readyAt = now + 1800;
        else if (!automatic)
            requested = false;
    }
    bool ready(uint32_t now) const { return requested && blocked == Clear && int32_t(now - readyAt) >= 0; }
    bool retry(int rc, uint32_t now) {
        // Only retry clean transient transport failures or acquisition races.
        // Never bypass an uncertain release, foreign address or wrong sink.
        if (!requested || !automatic || retries >= 3 || (rc != 1 && rc != 21 && rc != 91)) {
            requested = false;
            return false;
        }
        readyAt = now + (2000u << retries++);
        return true;
    }
};
} // namespace sport
