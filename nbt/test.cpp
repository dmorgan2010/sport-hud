#include "controller.hpp"
#include "terminal.hpp"
#include "clock.hpp"
#include <assert.h>
#include <unistd.h>
#include <vector>

using namespace f10;
static void readCds(Feed& input,Signal signal,const char *text,uint32_t now) {
    unsigned short wide[128]={};
    assert(strlen(text)<128);
    for (size_t i=0;text[i];++i) wide[i]=text[i];
    input.receive(signal,wide,now);
}
struct Recorder: Sink {
    std::vector<Command> commands;
    int refuse;
    Recorder():refuse(-1) {}
    bool send(const Command& c) {
        assert(c.size<=sizeof c.data && c.data[0]==0);
        const int id=c.data[1];
        assert(id==1 || id==7 || id==8 || id==12 || id==13 || id==16);
        if (c.fn==0x21D) {
            assert((id==7 || id==8) && c.data[4]==3 && c.size==6u+4u*c.data[5]);
            for (unsigned i=6;i<c.size;i+=4) {
                assert(!c.data[i] && c.data[i+1]>=33 && c.data[i+1]<=87);
                assert(!c.data[i+2] && c.data[i+3]>=29 && c.data[i+3]<=73);
            }
        }
        if (c.fn==0x210) assert(c.data[2]==1 && c.data[c.size-1]==0);
        if (int(commands.size())==refuse) return false;
        commands.push_back(c);
        return true;
    }
};
static Sample fixture() {
    Feed f;
    readCds(f,Rpm,"{\"RPMSpeed\":850}",100);
    readCds(f,Gear,"{\"gear\":3}",100);
    readCds(f,Guidance,"{\"guidanceStatus\":0}",100);
    readCds(f,Parking,"{\"PDCStatus\":2}",100);
    readCds(f,Temperature,"{\"temperature\":{\"engine\":92,\"oil\":89}}",100);
    readCds(f,Torque,"{\"torque\":340}",100);
    readCds(f,Acceleration,"{\"acceleration\":{\"lateral\":4.24,\"longitudinal\":-2.91}}",100);
    Sample s=f.snapshot(diesel(),101);
    assert(state(s,101,true)==Ready && s.frame.lateral==424 && s.frame.longitudinal==-291);
    assert(s.frame.oil==89 && s.frame.engine==92 && s.frame.torque==340);
    assert(state(f.snapshot(diesel(),1601),1601,true)==BadInput);
    readCds(f,Gear,"{\"gear\":15}",101);
    assert(state(f.snapshot(diesel(),102),102,true)==BadInput);
    readCds(f,Rpm,"{\"RPMSpeed\":65535}",103);
    assert(f.snapshot(diesel(),103).frame.rpm==Missing);
    return s;
}
int main(int argc,char **argv) {
    Sample s=fixture();
    if (argc==2 && !strcmp(argv[1],"pipe")) {
        s.at=monotonicMs();
        assert(write(1,&s,sizeof s)==sizeof s);
        usleep(300000);
        return 0;
    }
    if (argc==2 && !strcmp(argv[1],"preview")) {
        for (int i=0;i<MenuCount;++i) for (int r=0;r<=6000;r+=100) {
            s.frame.settings.layout=menuLayouts[i];
            s.frame.rpm=r;
            s.frame.gear=8;
            Page p=compose(s.frame);
            printf("%s|%d|%s|%s|%s",layoutNames[menuLayouts[i]],r,p.top,p.number,p.unit);
            for (int j=0;j<p.count;++j) {
                putchar('|');
                for (int k=0;k<p.shape[j].count;++k) printf("%d,%d ",p.shape[j].p[k].x,p.shape[j].p[k].y);
            }
            puts("");
        }
        return 0;
    }
    assert(state(s,852,true)==BadInput);
    s.at=0xfffffff0u;
    assert(state(s,10,true)==Ready);
    s.at=100;
    s.parking=1; assert(state(s,100,true)==ParkingView);
    s.parking=2; s.guidance=1; assert(state(s,100,true)==GuidanceActive);
    s.guidance=0; s.frame.gear=2; assert(state(s,100,true)==InReverse);
    s.frame.gear=8; assert(state(s,100,true)==ParkOnly && state(s,100,false)==Ready);
    assert(!strcmp(compose(s.frame).number,"4"));
    Controls controls;
    assert(!controls.requested);
    controls.adjust(21); assert(controls.requested);
    controls.adjust(69); assert(!controls.requested && controls.inspect);
    controls.adjust(22); assert(!controls.requested && !controls.inspect);
    for (int i=0;i<50;++i) controls.adjust(23);
    assert(controls.options.scale.maximum==3000 && controls.options.scale.red==3000);
    for (int i=0;i<50;++i) controls.adjust(25);
    assert(controls.options.scale.red==1500);
    assert(controls.adjust(68) && controls.adjust(29) && !controls.options.resume);
    for (int i=0;i<MenuCount;++i) {
        assert(controls.adjust(60+menuLayouts[i]));
        s.frame.settings=controls.options;
        for (int rpm=0;rpm<=16000;rpm+=25) {
            s.frame.rpm=rpm;
            Page p=compose(s.frame);
            assert(strlen(p.top)<=21 && p.count>0 && p.count<=6);
            Recorder out;
            Terminal display(out);
            assert(display.show(p));
            assert(out.commands.size()<=16);
            size_t before=out.commands.size();
            assert(display.show(p) && before==out.commands.size());
            assert(display.clear() && out.commands.size()==before+5);
            assert(display.clear() && out.commands.size()==before+5);
        }
    }
    Recorder out;
    Terminal display(out);
    Page p=compose(fixture().frame);
    assert(display.show(p));
    assert(out.commands.front().data[1]==7);
    out.commands.clear();
    s.frame.rpm=5000;
    assert(display.show(compose(s.frame)) && out.commands.front().data[1]==8);
    out.commands.clear();
    display.yield();
    assert(display.clear() && out.commands.empty());
    out.refuse=1;
    assert(!display.show(p));
    p.count=7; assert(!display.show(p));
    puts("PASS F10 signal validation, menu, parked mode, 3846 frames, field bounds, swap, deduplication and release");
}
