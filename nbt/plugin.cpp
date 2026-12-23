// Original NBT only. Keep display transport out of the HMI dispatcher.
#include "abi.hpp"
#include "controller.hpp"
#include "clock.hpp"
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <signal.h>
#include <sys/wait.h>
#ifdef __QNXNTO__
#include <spawn.h>
#endif

namespace {
using namespace bmw;
using namespace f10;
#ifdef F10_HOST_TEST
const char prefs[]="build/f10/mock.conf";
const char temp[]="build/f10/mock.conf.tmp";
#else
const char prefs[]="/var/opt/hmi/data/rw/F10SportHUD.conf";
const char temp[]="/var/opt/hmi/data/rw/F10SportHUD.conf.tmp";
#endif
unsigned ids[sizeof actions/sizeof actions[0]];
unsigned keys[SignalCount];
void (*heartbeat)(uint32_t);

struct Menu: public Runnable {
    PluginApp *app;
    Feed feed;
    Controls controls;
    int input,output;
    pid_t child;
    bool subscribed,stopping;
    int rawGear;
    char previous[144];
    Menu():app(0),input(-1),output(-1),child(-1),subscribed(false),stopping(false) { previous[0]=0; }
    void status(const char *message) {
        if (strcmp(message,previous)) {
            snprintf(previous,sizeof previous,"%s",message);
            app->updateModel(30,previous);
        }
    }
    void describe() {
        char line[96];
        const Settings& s=controls.options;
        snprintf(line,sizeof line,"Maximum %d / Red band %d RPM",s.scale.maximum,s.scale.red);
        app->updateModel(34,line);
        app->updateModel(50,layoutNames[s.layout]);
        app->updateModel(51,s.resume?"Resume after pause: on":"Resume after pause: off");
    }
    void load() {
        FILE* fp=fopen(prefs,"r");
        if (!fp) return;
        char line[80];
        if (fgets(line,sizeof line,fp)) {
            Settings s=parseSettings(line);
            if (selectable(s.layout)) controls.options=s;
        }
        fclose(fp);
    }
    bool save() {
        const Settings& s=controls.options;
        int fd=open(temp,O_CREAT|O_EXCL|O_WRONLY,0600);
        if (fd<0) return false;
        char line[80];
        int n=snprintf(line,sizeof line,"%d %d %d 0 100 %d\n",s.scale.maximum,s.scale.red,s.layout,s.resume);
        bool ok=write(fd,line,n)==n;
        if (close(fd) || !ok || rename(temp,prefs)) { unlink(temp); return false; }
        return true;
    }
    void disconnect() {
        if (output>=0) close(output);
        if (input>=0) close(input);
        output=input=-1;
    }
    bool launch() {
#ifdef __QNXNTO__
        if (child>0) return false;
        int channel[2];
        if (pipe(channel)) return false;
        // Keep the read end until disconnect to prevent SIGPIPE in iDrive.
        input=channel[0]; output=channel[1];
        int nul=open("/dev/null",O_RDWR);
        if (nul<0 || fcntl(output,F_SETFL,O_NONBLOCK)<0 ||
            fcntl(input,F_SETFD,FD_CLOEXEC)<0 || fcntl(output,F_SETFD,FD_CLOEXEC)<0) {
            if (nul>=0) close(nul);
            disconnect(); return false;
        }
        int map[]={input,nul,nul};
        struct inheritance inh;
        memset(&inh,0,sizeof inh);
        inh.flags=SPAWN_SETGROUP|SPAWN_SETSIGDEF|SPAWN_SETSIGMASK;
        inh.pgroup=SPAWN_NEWPGROUP;
        sigfillset(&inh.sigdefault); sigemptyset(&inh.sigmask);
        char path[]="/fs/ram3/f10-sport-hud-slot/f10-display";
        char libs[]="LD_LIBRARY_PATH=/opt/sys/lib:/lib:/usr/lib";
        char *args[]={path,0}, *env[]={libs,0};
        child=spawn(path,3,map,&inh,args,env);
        close(nul);
        if (child<0) disconnect();
        return child>0;
#else
        return false; // No display process is started by host menu tests.
#endif
    }
    void tick() {
        if (child>0) {
            int rc=0;
            int done=waitpid(child,&rc,WNOHANG);
            if (done==child || (done<0 && errno==ECHILD)) {
                child=-1;
                if (output>=0) {
                    disconnect();
                    controls.requested=false;
                    status("Renderer stopped / check bench link");
                    return;
                }
            }
        }
        const uint32_t t=monotonicMs();
        Sample s=feed.snapshot(controls.options,t);
        if (!controls.requested) {
            disconnect();
            if (controls.inspect) {
                char line[128];
                snprintf(line,sizeof line,"RPM %d  Gear %d  PDC %d  Nav %d",s.frame.rpm,rawGear,s.parking,s.guidance);
                status(line);
            }
            return;
        }
        const State reason=state(s,t,true);
        if (reason!=Ready) {
            if (output>=0) {
                // Tell the helper about factory takeover before EOF.
                if (write(output,&s,sizeof s)!=sizeof s) controls.requested=false;
                disconnect();
            }
            if (!controls.options.resume || reason==ParkOnly || reason==InReverse ||
                reason==BadInput) controls.requested=false;
            status(reason==BadInput?"Check CDS signals / press Start again":
                   reason==GuidanceActive?"BMW guidance":reason==ParkingView?"Parking view":"Park only");
            return;
        }
        if (output<0) {
            if (child>0) return;
            if (!launch()) { controls.requested=false; status("Renderer unavailable"); return; }
        }
        if (write(output,&s,sizeof s)!=sizeof s) {
            disconnect(); controls.requested=false; status("Renderer stalled"); return;
        }
        status("Bench preview / Park");
    }
    void run() {
        if (!app || stopping) return;
        if (!subscribed) {
            for (unsigned i=0;i<SignalCount;++i) {
                keys[i]=i;
                BasicString<char> name(property[i]);
                Cds listener={&keys[i],receive};
                app->cdsAddPropertyChangedEventHandler(name,0,listener);
            }
            subscribed=true;
            describe(); status("Stopped / check signals in Park");
        }
        tick();
        if (!stopping) {
            app->post(this,200);
            uint32_t now;
            if (heartbeat && readClock(now)) heartbeat(now);
        }
    }
    static bool receive(void*,const BasicString<unsigned short>&);
    static bool press(void*,const Parcel&);
} menu;
bool Menu::receive(void *p,const BasicString<unsigned short>& value) {
    if (menu.stopping) return true;
    const Signal keyId=Signal(*static_cast<unsigned*>(p));
    const unsigned short *cursor=value.raw();
    if (keyId==Gear) {
        int code;
        menu.rawGear=Missing;
        if (cursor && take(cursor,'{') && key(cursor,"gear") && integer(cursor,code) && take(cursor,'}')) {
            spaces(cursor);
            if (!*cursor) menu.rawGear=code;
        }
    }
    menu.feed.receive(keyId,value.raw(),monotonicMs());
    return true;
}
bool Menu::press(void *p,const Parcel&) {
    if (menu.stopping) return true;
    const unsigned id=*static_cast<unsigned*>(p);
    if (menu.controls.adjust(id)) {
        menu.describe();
        if (!menu.save()) menu.status("Changed for this session only");
    }
    if (id==22 || id==69) {
        menu.disconnect();
        menu.status(id==22?"Stopped":"Reading CDS");
    }
    return true;
}
IPluginApp* create(IDispatcher& dispatcher,const char *name,const Bundle& p,const Bundle& c) {
    if (menu.app || !name) return 0;
    menu.rawGear=Missing; menu.controls=Controls(); menu.feed=Feed(); menu.stopping=false;
    menu.subscribed=false; menu.previous[0]=0; menu.load();
    PluginApp* app=new PluginApp(dispatcher,BasicString<char>(name),p,c);
    menu.app=app;
    for (unsigned i=0;i<sizeof actions/sizeof actions[0];++i) {
        ids[i]=actions[i]; Action a={&ids[i],&Menu::press};
        app->addHandler(ids[i],a);
    }
    if (!app->start()) { menu.app=0; delete app; return 0; }
    app->post(&menu,3000);
    return reinterpret_cast<IPluginApp*>(app);
}
void destroy(IPluginApp* p) {
    if (!menu.app || reinterpret_cast<IPluginApp*>(menu.app)!=p) return;
    menu.stopping=true;
    if (menu.subscribed) for (unsigned i=0;i<SignalCount;++i) {
        BasicString<char> name(property[i]);
        menu.app->cdsRemovePropertyChangedEventHandler(name);
    }
    menu.app->stop();
    menu.disconnect();
    if (menu.child>0) {
        int rc;
        if (waitpid(menu.child,&rc,WNOHANG)==menu.child) menu.child=-1;
    }
    delete menu.app;
    menu.app=0;
}
}
extern "C" {
void f10BindHeartbeatV1(void (*callback)(uint32_t)) { heartbeat=callback; }
bmw::Descriptor pluginAppInfo={1,0,"F10SportHUD","Sport HUD",create,destroy};
}
