#pragma once
#include "display.hpp"
namespace f10 {
static const unsigned actions[]={21,22,23,24,25,26,29,60,62,63,64,65,67,68,69};
struct Controls {
    Settings options;
    bool requested;
    bool inspect;
    Controls():options(diesel()),requested(false),inspect(false) {}
    bool adjust(unsigned id) {
        Settings s=options;
        switch (id) {
        case 21: requested=true; inspect=false; return false;
        case 22: requested=inspect=false; return false;
        case 69: inspect=true; requested=false; return false;
        case 23: s.scale.maximum-=500;
            if (s.scale.red>s.scale.maximum) s.scale.red=s.scale.maximum;
            break;
        case 24: s.scale.maximum+=500; break;
        case 25: s.scale.red-=250; break;
        case 26: s.scale.red+=250; break;
        case 29: s.resume=!s.resume; break;
        case 68: s=diesel(); break;
        default:
            if (id<60 || id>67 || !selectable(int(id-60))) return false;
            s.layout=int(id-60);
        }
        if (!valid(s)) return false;
        options=s;
        return true;
    }
};
} // namespace f10
