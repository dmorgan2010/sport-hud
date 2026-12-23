// Exercise the actual plugin callbacks on the host without BMW libraries.
#include "abi.hpp"
#ifdef F10_RECOVERY_TEST
#include <unistd.h>
#include <string.h>
static uint32_t now=0xffff0000u;
bool readClock(uint32_t& ms) { ms=now; return true; }
static const char *scenario;
#endif
#include <assert.h>
#include <stdio.h>
#include <map>
#include <string>
using namespace bmw;
#ifdef F10_RECOVERY_TEST
extern "C" Descriptor pluginAppInfo;
#else
extern "C" Descriptor f10MenuV1;
#endif
static std::map<unsigned,Action> actions;
static std::map<unsigned,std::string> labels;
static std::map<std::string,Cds> cds;
static Runnable *pending;
namespace bmw {
class IDispatcher {};
class Parcel {};
class Bundle {};
template<class T> BasicString<T>::BasicString(const T *s):data_(const_cast<T*>(s)) {}
template<class T> BasicString<T>::BasicString(const BasicString<T>& src):data_(src.data_) {}
template<class T> BasicString<T>::~BasicString() {}
template class BasicString<char>;
template class BasicString<unsigned short>;
PluginApp::PluginApp(IDispatcher&,BasicString<char>,const Bundle&,const Bundle&) {}
PluginApp::~PluginApp() {}
bool PluginApp::start() {
#ifdef F10_RECOVERY_TEST
    if (!strcmp(scenario,"crash")) _exit(42);
    if (!strcmp(scenario,"fail")) return false;
#endif
    return true;
}
void PluginApp::post(Runnable *r,unsigned) { pending=r; }
void PluginApp::stop() { pending=0; actions.clear(); }
void PluginApp::updateModel(unsigned id,const char* s) { labels[id]=s; }
void PluginApp::addHandler(unsigned id,const Action& a) { actions[id]=a; }
void PluginApp::cdsAddPropertyChangedEventHandler(BasicString<char>& name,unsigned,const Cds& a) {
    cds[name.raw()]=a;
}
void PluginApp::cdsRemovePropertyChangedEventHandler(BasicString<char>& name) {
    cds.erase(name.raw());
}
}
#ifdef F10_RECOVERY_TEST
int main(int argc,char **argv) {
    assert(argc==2);
    scenario=argv[1];
    IDispatcher d; Bundle p;
    IPluginApp *app=pluginAppInfo.create(d,"F10SportHUD",p,p);
    if (!app) return 10;
    assert(pending && !pluginAppInfo.create(d,"F10SportHUD",p,p));
    pending->run();
    now+=119999;
    pending->run();
    if (!strcmp(scenario,"interrupt")) _exit(43);
    if (!strcmp(scenario,"prove")) {
        ++now;
        pending->run();
        _exit(0); // Proof must already be on disk without a clean shutdown.
    }
    pluginAppInfo.destroy(app);
    return 0;
}
#else
static void tap(int id) {
    Action a=actions.at(id);
    assert(a.stub(a.object,Parcel()));
    pending->run();
}
static void value(const char *signal,const char *text) {
    unsigned short data[128]={};
    for (unsigned i=0;text[i];++i) { assert(i<127); data[i]=text[i]; }
    Cds a=cds.at(signal);
    assert(a.stub(a.object,BasicString<unsigned short>(data)));
}
int main() {
    IDispatcher d; Bundle p;
    IPluginApp *app=f10MenuV1.create(d,"F10SportHUD",p,p);
    assert(app && pending);
    pending->run();
    assert(cds.size()==8 && actions.size()==15);
    tap(68); tap(67);
    assert(labels[50]=="M View");
    tap(24); tap(26);
    assert(labels[34]=="Maximum 6500 / Red band 5250 RPM");
    tap(69);
    value("driving.gear","{\"gear\":15}");
    value("sensors.PDCStatus","{\"PDCStatus\":2}");
    value("navigation.guidanceStatus","{\"guidanceStatus\":0}");
    value("engine.RPMSpeed","{\"RPMSpeed\":730}");
    pending->run();
    assert(labels[30]=="RPM 730  Gear 15  PDC 2  Nav 0");
    tap(21); assert(labels[30].find("Check CDS")==0);
    value("driving.gear","{\"gear\":8}");
    tap(21); assert(labels[30]=="Park only");
    value("driving.gear","{\"gear\":3}");
    tap(21); assert(labels[30]=="Renderer unavailable");
    tap(22); assert(labels[30]=="Stopped");
    f10MenuV1.destroy(app);
    assert(!pending && cds.empty());
    app=f10MenuV1.create(d,"F10SportHUD",p,p);
    pending->run();
    assert(labels[50]=="M View" && labels[30].find("Stopped")==0);
    f10MenuV1.destroy(app);
    puts("PASS F10 menu callbacks, raw CDS inspection, settings persistence and stopped after restart");
}
#endif
