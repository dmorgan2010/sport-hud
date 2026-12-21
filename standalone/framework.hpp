// Minimal BMW PluginApp declarations shared by the project's RHMI examples.
// Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD
// (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)
#pragma once
#include <stdint.h>
namespace bmw {
class IDispatcher;
class Parcel;
class Bundle;
class Runnable;
enum RHMIInterfaceVersion { Interface1 = 1 };
template <typename T> class BasicString {
    T* data;

  public:
    BasicString(const T*);
    ~BasicString();
    const T* raw() const { return data; }
};
template <typename R, typename A, typename B, typename C, typename D> struct Delegate {
    void* object;
    R (*stub)(void*, A);
};
typedef Delegate<bool, const Parcel&, void, void, void> Action;
typedef Delegate<bool, const BasicString<unsigned short>&, void, void, void> Cds;
class PluginApp {
    char storage[0x200];

  public:
    PluginApp(IDispatcher&, BasicString<char>, unsigned, unsigned, RHMIInterfaceVersion, const Bundle&,
              const Bundle&);
    bool onInit();
    void onFinalize();
    void addHandler(unsigned, const Action&);
    void updateModel(unsigned, const BasicString<char>&);
    void cdsGetPropertyAsync(BasicString<char>&, const Cds&);
    void cdsAddPropertyChangedEventHandler(BasicString<char>&, unsigned, const Cds&);
    void post(Runnable*, unsigned);
};
} // namespace bmw
