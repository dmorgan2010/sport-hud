// Original NBT, standard 6WA windshield layout. No Evo screen or video ABI.
// Field mapping from valinet/nbt-aacp 5901f8ab, src/android_auto/knob/nbt_cluster.cpp.
#pragma once
#include "../src/layouts.hpp"
#include <math.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

namespace f10 {
using namespace sport;

// Wire format between the NBT plugin and its own renderer. Neither app
// reads the other's files. The two endpoints are built together.
struct Sample {
    uint32_t at;
    Frame frame;
    int guidance, parking;
};
struct Feed {
    Reading values[SignalCount];
    uint32_t stamp[SignalCount];
    Feed() {
        for (int i=0; i<SignalCount; ++i) {
            values[i].value=values[i].second=Missing;
            stamp[i]=0;
        }
    }
    void receive(Signal key, const unsigned short *s, uint32_t t) {
        if (unsigned(key)>=SignalCount) return;
        values[key]=reading(key,s);
        stamp[key]=t;
    }
    Sample snapshot(const Settings& options, uint32_t t) const {
        Sample s={t,emptyFrame(options),values[Guidance].value,values[Parking].value};
        // Status and gear are change events. Only periodic sensor readings expire.
        s.frame.gear=values[Gear].value;
        if (t-stamp[Rpm]<=1500) s.frame.rpm=values[Rpm].value;
        if (t-stamp[Torque]<=1500) s.frame.torque=values[Torque].value;
        if (t-stamp[Acceleration]<=1500) {
            s.frame.lateral=values[Acceleration].value;
            s.frame.longitudinal=values[Acceleration].second;
        }
        if (t-stamp[Temperature]<=30000) {
            s.frame.engine=values[Temperature].value;
            s.frame.oil=values[Temperature].second;
        }
        return s;
    }
};

enum State { Ready, Stopped, BadInput, InReverse, ParkingView, GuidanceActive, ParkOnly };
inline State state(const Sample &s, uint32_t now, bool bench) {
    const Frame& f=s.frame;
    if (now-s.at>750 || !valid(f.settings) || !selectable(f.settings.layout)) return BadInput;
    if (s.guidance!=0) return s.guidance==Missing ? BadInput : GuidanceActive;
    if (s.parking!=2) return s.parking==1 ? ParkingView : BadInput;
    if (f.gear==2) return InReverse;
    if (gearLetter(f.gear)=='-' || f.rpm<0 || f.rpm>16000) return BadInput;
    if (bench && f.gear!=3) return ParkOnly;
    return Ready;
}

struct Point { int x,y; };
struct Polygon { int count; Point p[24]; };
struct Page {
    char top[22],number[5],unit[5];
    Polygon shape[6];
    int count;
    void polygon(const Point *p,int n) {
        if (n<3 || n>24 || count>=6) return;
        for (int i=0;i<n;++i)
            if (p[i].x<33 || p[i].x>87 || p[i].y<29 || p[i].y>73) return;
        Polygon& q=shape[count++];
        q.count=n;
        memcpy(q.p,p,n*sizeof(Point));
    }
    void box(int x,int y,int w,int h) {
        if (w<=0 || h<=0) return;
        const Point p[]={{x,y},{x+w,y},{x+w,y+h},{x,y+h}};
        polygon(p,4);
    }
    void arc(int steps) {
        if (!steps) return;
        Point p[24];
        for (int i=0;i<=steps;++i) {
            const double a=3.14159265*(1.0-i/10.0);
            for (int r=0;r<2;++r) {
                const int radius=r?15:20;
                Point& pt=p[r?2*steps+1-i:i];
                pt.x=int(60.5+radius*cos(a));
                pt.y=int(53.5-radius*sin(a));
            }
        }
        polygon(p,2*steps+2);
    }
};
inline void label(char *out,size_t n,const char *format,...) {
    va_list args;
    va_start(args,format);
    const int used=vsnprintf(out,n,format,args);
    va_end(args);
    if (used<0 || size_t(used)>=n) strcpy(out,"--");
}
inline Page compose(const Frame& f) {
    Page p={};
    if (!valid(f.settings) || !selectable(f.settings.layout) || f.rpm<0 || f.rpm>16000) return p;
    const int limit=f.settings.scale.maximum;
    const int rpm=f.rpm>limit ? limit : f.rpm;
    const int width=(rpm*48+limit/2)/limit;
    const bool red=f.rpm>=f.settings.scale.red;
    label(p.number,sizeof p.number,"%c",gearLetter(f.gear));
    label(p.unit,sizeof p.unit,"GEAR");
    label(p.top,sizeof p.top,"%d RPM%s",f.rpm,red?"  SHIFT":"");
    switch (f.settings.layout) {
    case Classic:
        p.arc((rpm*10+limit-1)/limit);
        p.box(39,55,42,1);
        p.box(39,60,(rpm*42)/limit,red?7:3);
        break;
    case GMeter:
        p.box(40,50,40,1); p.box(60,31,1,40);
        if (f.lateral!=Missing && f.longitudinal!=Missing) {
            int x=f.lateral, y=f.longitudinal;
            int m=int(sqrt(double(x)*x+double(y)*y)+0.5);
            p.box(58+meterOffset(x,m)/6,49-meterOffset(y,m)/6,4,4);
            label(p.top,sizeof p.top,"%d.%02d G  %d RPM",m/981,(m%981)*100/981,f.rpm);
        } else strcpy(p.top,"G-METER  --");
        break;
    case Output:
        if (f.torque!=Missing) {
            const int kw=int(double(f.torque)*f.rpm/9549.3);
            label(p.top,sizeof p.top,"%d NM  %d KW",f.torque,kw);
            p.box(36,42,width,5);
            p.box(36,54,f.torque>800?48:f.torque*48/800,5);
        } else strcpy(p.top,"OUTPUT  --");
        break;
    case Warmup:
        if (f.oil!=Missing && f.engine!=Missing) {
            label(p.top,sizeof p.top,"OIL %d  ENG %d C",f.oil,f.engine);
            p.box(36,42,f.oil*48/200,5); p.box(36,54,f.engine*48/200,5);
        } else strcpy(p.top,"OIL --  ENG --");
        break;
    case Shift:
        for (int i=0;i<5;++i) {
            int threshold=(i+1)*f.settings.scale.red/5;
            int h=f.rpm>=threshold ? 18 : 2;
            p.box(37+i*10,60-h,6,h);
        }
        break;
    case MView: {
        const int mark=f.settings.scale.red*48/limit;
        const int x=36+width;
        const Point band[]={{36,59},{36,53},{x,53-width/4},{x,59}};
        if (width) p.polygon(band,4);
        p.box(36+mark,36,2,26); p.box(36,64,48,1);
        label(p.top,sizeof p.top,"%d / %d%s",f.rpm,limit,red?" SHIFT":" RPM");
        break;
    }
    }
    return p;
}
} // namespace f10
