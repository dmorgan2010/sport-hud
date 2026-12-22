// Runs in its own process. Only the explicitly built parked bench target
// links to DSI. On the host, stdout is a plain-text command trace.
#include "terminal.hpp"
#include "clock.hpp"
#include <errno.h>
#include <unistd.h>
#include <poll.h>
#ifdef F10_MOST
#include "most/client.hpp"
#endif
namespace {
using namespace f10;
#ifdef F10_MOST
class OutputSink: public Sink {
    nbt::most::Client client;
    static void observe(const nbt::most::View&,nbt::most::MsgClass,void*) {}
public:
    bool start() {
        if (!client.setTap(observe,0) || !client.start("F10_SPORT_HUD")) return false;
        for (int i=0;i<50;++i) {
            if (client.state()==nbt::most::kUp) return true;
            usleep(100000);
        }
        return false;
    }
    bool send(const Command& c) {
        if (client.state()!=nbt::most::kUp) return false;
        nbt::most::Msg m;
        m.txType=4; m.varTag=1; m.varVal=0;
        m.dst=0x0101; m.src=0; m.fblock=0x82; m.inst=0;
        m.fkt=c.fn; m.opType=6; m.hdrTag=0xffff;
        m.data.assign(c.data,c.data+c.size);
        return client.send(m);
    }
};
#else
class OutputSink: public Sink {
public:
    bool start() { return true; }
    bool send(const Command& c) {
        printf("%03X ",c.fn);
        for (unsigned i=0;i<c.size;++i) printf("%02X",c.data[i]);
        puts(""); return true;
    }
};
#endif
int loop() {
    // Do not destruct a running MOST client while DSI callbacks are in flight.
    static OutputSink out;
    if (!out.start()) return 2;
    Terminal display(out);
    struct pollfd in={STDIN_FILENO,POLLIN,0};
    bool first=true;
    for (;;) {
        int rc=poll(&in,1,first?2000:750);
        if (rc<0 && errno==EINTR) continue;
        if (rc<=0) break;
        Sample s;
        ssize_t n=read(STDIN_FILENO,&s,sizeof s);
        if (n==0) break;
        if (n!=sizeof s) { display.clear(); return 3; }
        // Skip queued frames during DSI startup. Never replay old readings.
        if (s.guidance!=0) { display.yield(); break; }
        if (poll(&in,1,0)>0 && (in.revents&POLLIN)) continue;
        if (in.revents&POLLHUP) break;
        if (state(s,monotonicMs(),true)!=Ready) break;
        first=false;
        if (!display.show(compose(s.frame))) { display.clear(); return 4; }
    }
    return display.clear()?0:5;
}
}
int main() {
    int result=loop();
    fflush(stdout);
    _exit(result);
}
