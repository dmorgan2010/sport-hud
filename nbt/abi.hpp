// Original NBT x86 PluginApp. Declarations based on valinet/nbt-aacp
// 5901f8ab src/idrive/{aa_entry_plugin.cpp,nbt_image_abi.hpp}.
// Required Notice: Copyright (c) 2026 the NBT Android Auto contributors
#pragma once
#include <stdint.h>
namespace bmw {
class IDispatcher;
class Bundle;
class Parcel;
class IPluginApp;
class Runnable {
public:
    virtual ~Runnable() {}
    virtual void run()=0;
};
template<class T> class BasicString {
    T *data_;
public:
    BasicString(const T*);
    BasicString(const BasicString&);
    ~BasicString();
    const T* raw() const { return data_; }
};
template<class R,class Arg,class B,class C,class D> struct Delegate {
    void *object;
    R (*stub)(void*,Arg);
};
typedef Delegate<bool,const Parcel&,void,void,void> Action;
typedef Delegate<bool,const BasicString<unsigned short>&,void,void,void> Cds;
class PluginApp {
    // Reserved for the BMW constructor. The plugin must never access this storage.
    uint32_t opaque_[1024] __attribute__((unused));
public:
    PluginApp(IDispatcher&,BasicString<char>,const Bundle&,const Bundle&);
    ~PluginApp();
    void post(Runnable*,unsigned);
    void updateModel(unsigned,const char*);
    void addHandler(unsigned,const Action&);
    bool start();
    void stop();
    void cdsAddPropertyChangedEventHandler(BasicString<char>&,unsigned,const Cds&);
    void cdsRemovePropertyChangedEventHandler(BasicString<char>&);
};
struct Descriptor {
    uint16_t major,minor;
    const char *name,*vendor;
    IPluginApp* (*create)(IDispatcher&,const char*,const Bundle&,const Bundle&);
    void (*destroy)(IPluginApp*);
};
#ifdef __QNXNTO__
typedef char CheckDescriptor[sizeof(Descriptor)==20?1:-1];
#endif
}
