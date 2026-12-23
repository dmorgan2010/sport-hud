// Original NBT first stage. No BMW or C++ runtime imports. Keep all menu
// constructors behind the persisted startup guard, even on the first boot.
#include "abi.hpp"
#include <dlfcn.h>
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
#ifdef F10_HOST_TEST
#define RT "./F10SportHUDRT/"
#define LINK "./f10-sport-hud-slot"
#define USB "./usb"
#else
#define RT "/var/opt/hmi/data/rw/F10SportHUDRT/"
#define LINK "/fs/ram3/f10-sport-hud-slot"
#define USB "/fs/usb"
extern "C" int pathmgr_symlink(const char *, const char *);
extern "C" int pathmgr_unlink(const char *);
#endif

namespace {
using namespace bmw;
Descriptor *mainApp;
IPluginApp *running;
bool attempted, armed, ticking;
uint32_t first;
char original, health[128];

char readByte(const char *path) {
    char b[2];
    int fd=open(path,O_RDONLY);
    if (fd<0) return 0;
    int n=read(fd,b,sizeof b);
    return !close(fd) && n==1 ? b[0] : 0;
}

bool record(char value) {
    char tmp[136];
    snprintf(tmp,sizeof tmp,"%s.tmp",health);
    int fd=open(tmp,O_WRONLY|O_CREAT|O_TRUNC,0600);
    if (fd<0) return false;
    bool ok=write(fd,&value,1)==1 && fsync(fd)==0;
    if (close(fd) || !ok || rename(tmp,health)) { unlink(tmp); return false; }
    return readByte(health)==value;
}

// N = staged, T = trial consumed. 0..3 count unfinished starts after proof.
// Only the selected slot may be new. A fallback must have been proven.
bool eligible(char slot,bool selected) {
    snprintf(health,sizeof health,RT "slot-%c/health",slot);
    original=readByte(health);
    if (!(selected && original=='N') && !(original>='0' && original<'3')) return false;
    const char *files[]={"libF10SportHUDMain.so","F10SportHUD.xml","F10SportHUD_ALL_Texts.zip",
                         "F10SportHUD_ALL_Images.zip","f10-display"};
    for (unsigned i=0;i<sizeof files/sizeof files[0];++i) {
        char path[128];
        snprintf(path,sizeof path,RT "slot-%c/%s",slot,files[i]);
        if (access(path,R_OK) || (!strcmp(files[i],"f10-display") && access(path,X_OK))) return false;
    }
    return true;
}

void heartbeat(uint32_t now) {
    if (!running || !armed) return;
    if (!ticking) { first=now; ticking=true; }
    // Unsigned subtraction tolerates a wrapping millisecond clock.
    if (now-first>=120000u) {
        record('0'); // On failure keep the strike. Avoid repeated writes on the HMI thread.
        armed=false;
    }
}

IPluginApp *create(IDispatcher& d,const char *name,const Bundle& p,const Bundle& c) {
    if (attempted || !name || !access(RT "disabled",F_OK) ||
        !access(USB "0/disable_sporthud.txt",F_OK) || !access(USB "1/disable_sporthud.txt",F_OK)) return 0;
    attempted=true;
    char slot=readByte(RT "active");
    if (slot!='a' && slot!='b') return 0;
    if (!eligible(slot,true)) {
        slot=slot=='a'?'b':'a';
        if (!eligible(slot,false)) return 0;
    }
    char dir[96];
    snprintf(dir,sizeof dir,RT "slot-%c",slot);
#ifdef F10_HOST_TEST
    unlink(LINK);
    if (symlink(dir,LINK)) return 0;
#else
    pathmgr_unlink(LINK);
    if (pathmgr_symlink(dir,LINK)) return 0;
#endif
    if (!record(original=='N'?'T':original+1)) return 0;
    void *lib=dlopen(LINK "/libF10SportHUDMain.so",RTLD_NOW|RTLD_LOCAL);
    if (!lib) return 0;
    typedef void (*Bind)(void (*)(uint32_t));
    Bind bind=reinterpret_cast<Bind>(dlsym(lib,"f10BindHeartbeatV1"));
    mainApp=static_cast<Descriptor*>(dlsym(lib,"pluginAppInfo"));
    if (!bind || !mainApp || mainApp->major!=1 || mainApp->minor!=0 ||
        !mainApp->name || strcmp(mainApp->name,"F10SportHUD") ||
        !mainApp->create || mainApp->create==create || !mainApp->destroy) return 0;
    bind(heartbeat);
    armed=true;
    running=mainApp->create(d,name,p,c);
    return running;
}

void destroy(IPluginApp *app) {
    if (!running || app!=running) return;
    mainApp->destroy(app);
    running=0;
    if (armed) record(original); // Orderly short sessions neither count nor prove a slot.
    armed=false;
    // Keep the library resident for any queued callbacks. Retry only on HMI restart.
}
}
extern "C" {
bmw::Descriptor pluginAppInfo={1,0,"F10SportHUD","Sport HUD",create,destroy};
}
