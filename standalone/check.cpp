// Read-only compatibility check. Uses the head unit's own SHA256 implementation.
// The three matched pairs were exercised in offline framework callback tests.
#include <stddef.h>
#include <stdio.h>
#include <string.h>

extern "C" unsigned char* SHA256(const unsigned char*, size_t, unsigned char*);

namespace {
struct Profile {
    const char* name;
    const char* app;
    const char* core;
};
const Profile profiles[] = {
    {"X20511I", "86afbba9f4b91b6b20c0765bcef1d4f1798ee8cf6bcff7f6765d8fa9e9d6ea2f",
     "3130e897b9809347783f107010c85eb66a8cb348b33d6525fc11a482932b2f32"},
    {"Y21432J", "75aff211cfe29e904cdc8545bf8f4e9174c132dc0469e0a7ef84296391ada69f",
     "235d275fbf7eeebaa955641202f971c260be2e49d9addda1227f5eb0316a2156"},
    {"Y24073J", "ef2488b007d592301d8f21d9aa60771ad552d06b5e97c29e7813e3946644d820",
     "cb0e488d1ebe2e30de87bb56f0e93d6a2d76b44309b0b47fef5b0b7cec048973"},
};
const char screenDigest[] = "74bdea9a85f97c4b4e6f121b90435a969ba91f0dc0f9450f92881a9021f6dcd6";

bool digest(const char* root, const char* name, char (&hex)[65]) {
    char path[1024];
    int n = snprintf(path, sizeof(path), "%s%s", root, name);
    if (n <= 0 || n >= int(sizeof(path))) return false;
    FILE* file = fopen(path, "rb");
    if (!file) {
        perror(name);
        return false;
    }
    static unsigned char data[128 * 1024];
    size_t count = fread(data, 1, sizeof(data), file);
    bool ok = count > 0 && feof(file) && !ferror(file);
    unsigned char hash[32];
    if (fclose(file) || !ok || !SHA256(data, count, hash)) return false;
    for (unsigned i = 0; i < sizeof(hash); ++i) snprintf(hex + 2 * i, 3, "%02x", unsigned(hash[i]));
    return true;
}
} // namespace

int main(int argc, char** argv) {
#ifdef __QNXNTO__
    // Only the offline host test accepts a fixture directory.
    (void)argv;
    if (argc != 1) return 2;
    const char* root = "";
#else
    if (argc != 2) return 2;
    const char* root = argv[1];
#endif
    char app[65], core[65], screen[65];
    if (!digest(root, "/opt/hmi/ID5/lib/libAppFramework.A.so", app) ||
        !digest(root, "/opt/hmi/ID5/lib/libCoreFramework.A.so", core) ||
        !digest(root, "/lib/libscreen.so.1", screen)) {
        puts("Cannot read NBT Evo display libraries.");
        return 2;
    }
    for (unsigned i = 0; i < sizeof(profiles) / sizeof(*profiles); ++i) {
        if (!strcmp(app, profiles[i].app) && !strcmp(core, profiles[i].core) &&
            !strcmp(screen, screenDigest)) {
            printf("Matched %s framework and Screen libraries. HUD link test still required.\n",
                   profiles[i].name);
            return 0;
        }
    }
    printf("Unverified library combination (app %.12s, core %.12s, screen %.12s).\n", app, core, screen);
    return 1;
}
