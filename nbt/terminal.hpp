// Small, bounded subset of HUDTerminal for the standard 6WA windshield.
// No speed, gear, steering, vehicle coding or navigation status commands.
#pragma once
#include "display.hpp"
namespace f10 {
struct Command {
    unsigned fn, size;
    uint8_t data[102];
    Command(unsigned f,int id):fn(f),size(0) { word(id); }
    void byte(unsigned n) { data[size++]=uint8_t(n); }
    void word(unsigned n) { byte(n>>8); byte(n); }
};
struct Sink {
    virtual bool send(const Command& c)=0;
    virtual ~Sink() {}
};
class Terminal {
    Sink& dst;
    unsigned front;
    bool active;
    Page previous;
    bool visible(int field,bool on) {
        Command c(0x204,field); c.byte(on?1:0); return dst.send(c);
    }
    bool text(int field,const char *s) {
        Command c(0x210,field);
        c.byte(1);
        while (*s) c.byte(*s++);
        c.byte(0);
        return dst.send(c);
    }
public:
    explicit Terminal(Sink& to):dst(to),front(8),active(false),previous() {}
    bool show(const Page& p) {
        if (p.count<0 || p.count>6 || !memchr(p.top,0,sizeof p.top) ||
            !memchr(p.number,0,sizeof p.number) || !memchr(p.unit,0,sizeof p.unit)) return false;
        for (int i=0;i<p.count;++i)
            if (p.shape[i].count<3 || p.shape[i].count>24) return false;
        if (!active || p.count!=previous.count || memcmp(previous.shape,p.shape,sizeof p.shape)) {
            const unsigned next=front==8?7:8;
            Command white(0x21B,next); white.byte(2);
            if (!dst.send(Command(0x220,next)) || !dst.send(white)) return false;
            for (int i=0;i<p.count;++i) {
                const Polygon& q=p.shape[i];
                Command poly(0x21D,next);
                poly.word(i); poly.byte(3); poly.byte(q.count);
                for (int j=0;j<q.count;++j) {
                    poly.word(q.p[j].x); poly.word(q.p[j].y);
                }
                if (!dst.send(poly)) return false;
            }
            Command swap(0x20E,front); swap.word(next);
            if (!dst.send(swap)) return false;
            front=next;
        }
        if ((!active || strcmp(previous.top,p.top)) && !text(12,p.top)) return false;
        if ((!active || strcmp(previous.number,p.number)) && !text(16,p.number)) return false;
        if ((!active || strcmp(previous.unit,p.unit)) && !text(13,p.unit)) return false;
        if (!active) {
            active=true;
            if (!(visible(12,true) && visible(16,true) && visible(13,true) && visible(1,true))) {
                clear();
                return false;
            }
        }
        previous=p;
        active=true;
        return true;
    }
    // On factory takeover do not even send a clear.
    void yield() { active=false; front=8; }
    bool clear() {
        if (!active) return true;
        bool ok=dst.send(Command(0x220,front));
        if (!visible(12,false)) ok=false;
        if (!visible(16,false)) ok=false;
        if (!visible(13,false)) ok=false;
        if (!visible(1,false)) ok=false;
        yield();
        return ok;
    }
};
} // namespace f10
