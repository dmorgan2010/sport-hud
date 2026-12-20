// Headless NBT Manager app. The original renderer in the signed package runs
// from NBT_ASSETS_DIR and shares the existing G30 video lease with AA.
#include "bridge.hpp"
#include <signal.h>
#include <spawn.h>
#include <sys/wait.h>

namespace {
using namespace sport;
volatile sig_atomic_t stopping;
void stop(int) {
    stopping = 1;
}

bool matches(const char* value, const char* expected) {
    return value && !strcmp(value, expected);
}
void status(const char* message) {
    static char last[25];
    static unsigned sequence;
    if (!strcmp(last, message)) return;
    snprintf(last, sizeof(last), "%.24s", message);
    printf("Sport HUD: %s\n", last);
    fflush(0);
    if (!matches(getenv("NBT_STATUS_FD"), "5")) return;
    char line[48];
    int n = snprintf(line, sizeof(line), "%u %s\n", ++sequence, last);
    if (lseek(5, 0, SEEK_SET) == 0 && write(5, line, n) == n) ftruncate(5, n);
}

bool firmware() {
    char version[96];
    int n = manager::readFile("/opt/hmi/ID5/data/ro/version.txt", version, sizeof(version));
    if (n <= 0) return false;
    while (n && (version[n - 1] == '\n' || version[n - 1] == '\r')) version[--n] = 0;
    return matches(version, "NBTevo_ID5_2111_Release ID5_2111-540-2142A Build 28");
}

Intervention otherProducer(bool own) {
    if ((!own && (!access("/dev/shmem/nbt-aad-kombi-video.active", F_OK) ||
                  !access("/tmp/idriver-kombi-demo.lock", F_OK))) ||
        !access("/dev/shmem/nbt-aad-kombi-nav.shown", F_OK))
        return OtherApp;
    char name[24];
    long pid;
    FILE* state = fopen("/dev/shmem/nbt-aad-state", "r");
    if (!state) return Clear;
    bool connected = fscanf(state, "%23s %ld", name, &pid) == 2 && matches(name, "connected") && pid > 1 &&
                     !kill(pid, 0);
    fclose(state);
    if (!connected) return Clear;
    FILE* pref = fopen("/var/opt/aa/kombi-video", "r");
    if (!pref) return Clear;
    bool enabled = fscanf(pref, "%23s", name) == 1 &&
                   (matches(name, "1") || matches(name, "auto") || matches(name, "g30"));
    fclose(pref);
    return enabled ? AndroidMap : Clear;
}

struct Renderer {
    char name[64];
    Channel* channel;
    pid_t pid;
    uint32_t started;

    void release() {
        if (channel) munmap(channel, sizeof(*channel));
        if (name[0]) shm_unlink(name);
        channel = 0;
        pid = 0;
        name[0] = 0;
    }

    bool launch(char* helper, const Frame& initial, uint32_t t) {
        int fd = createChannel(name);
        if (fd < 0) return false;
        if (!ftruncate(fd, sizeof(Channel))) channel = mapChannel(fd);
        close(fd);
        if (!channel) {
            release();
            return false;
        }
        channel->publish(initial, t);
        char owner[24], action[] = "--supervise";
        snprintf(owner, sizeof(owner), "%ld", long(getpid()));
        char* args[] = {helper, action, owner, name, 0};
        // Keep the Manager lease, heartbeat, status and HMI graphics
        // preloads out of the supervised Screen client.
        char path[] = "PATH=/proc/boot:/bin:/usr/bin";
        char libs[] = "LD_LIBRARY_PATH=/boot/lib:/lib:/usr/lib:/opt/os/lib:/opt/sys/lib:/opt/core/lib:/"
                      "opt/car/lib:/lib/graphics/omap5430";
        char* env[] = {path, libs, 0};
#ifdef __QNXNTO__
        int fds[] = {0, 1, 2};
        struct inheritance inherit = {};
        inherit.flags = SPAWN_SETSIGDEF | SPAWN_SETSIGMASK;
        sigfillset(&inherit.sigdefault);
        sigemptyset(&inherit.sigmask);
        pid = spawn(helper, 3, fds, &inherit, args, env);
#else
        if (posix_spawn(&pid, helper, 0, 0, args, env)) pid = -1;
#endif
        if (pid <= 0) {
            release();
            return false;
        }
        started = t;
        return true;
    }

    void interrupt(Intervention reason) {
        if (!channel) return;
        if (!channel->stopRequested || reason == Factory) channel->intervention = reason;
        barrier();
        if (!channel->stopRequested) {
            channel->stopRequested = 1;
            barrier();
            kill(pid, SIGTERM);
        }
    }

    void reap(Session& s, uint32_t t) {
        if (!channel) return;
        int code = 0;
        pid_t done = waitpid(pid, &code, WNOHANG);
        if (done == 0 || (done < 0 && errno == EINTR)) return;
        barrier();
        int rc = channel->resultPlusOne           ? int(channel->resultPlusOne) - 1
                 : done == pid && WIFEXITED(code) ? WEXITSTATUS(code)
                                                  : -1;
        bool yielded = channel->intervention != Clear;
        if (yielded && done == pid && WIFSIGNALED(code) && WTERMSIG(code) == SIGTERM) rc = 130;
        release();
        printf("Sport HUD: supervisor exit %d\n", rc);
        if (yielded && (rc == 0 || rc == 130 || rc == 22 || rc == 23 || rc == 1)) return;
        if (s.retry(rc, t))
            status("Retrying HUD");
        else if (rc == 20)
            status("Select HUD navigation");
        else if (rc == 3 || rc == 96)
            status("Cleanup failed");
        else
            status("HUD unavailable");
    }
};

struct App {
    manager::Telemetry data;
    Settings settings;
    Session session;
    Renderer worker;
    uint32_t began, lastPoll, lastSettings;
    Intervention external;
    bool acquiredData;

    void start(const char* dir, uint32_t t) {
        began = t;
        lastPoll = lastSettings = t - 1000;
        // Shared files can outlive an app. Both are resampled once a
        // second by Manager. Require a new sequence before first use.
        data.update(dir, Gear, t - 3001);
        data.update(dir, Parking, t - 3001);
        session.start(t, settings.resume);
        status("Waiting for car data");
    }

    void tick(char* helper, const char* dir, const char* file, uint32_t t) {
        worker.reap(session, t);
        if (t - lastSettings >= 500) {
            manager::readSettings(file, settings);
            session.automatic = settings.resume;
            lastSettings = t;
        }
        data.update(dir, Rpm, t);
        if (t - lastPoll >= 100) {
            for (int i = Gear; i < SignalCount; ++i) data.update(dir, Signal(i), t);
            external = otherProducer(worker.pid > 0);
            lastPoll = t;
        }
        bool known = data.observe(session, t);
        Intervention why = session.priority(external);
        if (!known && why == Clear)
            why = data.samples[Guidance].get(t, true).value == Missing ? OtherApp : ParkingView;
        if (stopping || !session.requested) {
            worker.interrupt(why);
            return;
        }
        // The plugin rescans requests each second. Wait through the first
        // scan and its next refresh before accepting shared snapshots.
        if (!acquiredData) {
            if (!known || t - began < 2200) return;
            acquiredData = true;
        }
        session.update(why, t);
        if (why != Clear) {
            worker.interrupt(why);
            status(!known               ? "Waiting for car data"
                   : why == Factory     ? "BMW guidance"
                   : why == ParkingView ? "Parking view"
                   : why == AndroidMap  ? "Android Auto map"
                                        : "HUD busy");
            return;
        }
        Frame frame = data.snapshot(t, settings);
        if (!worker.channel) {
            if (!session.ready(t)) return;
            if (!worker.launch(helper, frame, t)) {
                session.requested = false;
                status("Renderer start failed");
            } else
                status("Connecting to HUD");
        } else if (!worker.channel->stopRequested) {
            worker.channel->publish(frame, t);
            if (worker.channel->posted) {
                status(layoutNames[settings.layout]);
                if (t - worker.started >= 30000) session.retries = 0;
            } else if (t - worker.started >= 20000) {
                session.requested = false;
                worker.interrupt(Clear);
                status("HUD start timed out");
            }
        }
    }
};

int run(int argc, char** argv) {
    if (argc != 5 || !matches(argv[1], "--ready-fd") || !matches(argv[2], "3") ||
        !matches(argv[3], "--lease-fd") || !matches(argv[4], "4"))
        return 2;
    const bool check = matches(getenv("NBT_LAUNCH"), "check");
    const char* dir = getenv("NBT_CDS_DIR");
    const char* file = getenv("NBT_SETTINGS_FILE");
    const char* assets = getenv("NBT_ASSETS_DIR");
    if (!assets || !file || (!check && (!matches(getenv("NBT_LAUNCH"), "user") || !dir))) return 2;
    signal(SIGTERM, stop);
    signal(SIGINT, stop);
    signal(SIGHUP, stop);
    signal(SIGPIPE, SIG_IGN);
    struct flock lease = {};
    lease.l_type = F_RDLCK;
    lease.l_whence = SEEK_SET;
    if (fcntl(4, F_SETLK, &lease)) return 3;
    for (int fd = 3; fd <= 5; ++fd) fcntl(fd, F_SETFD, FD_CLOEXEC);
    App app = {};
    char helper[512];
    int n = snprintf(helper, sizeof(helper), "%s/sport-hud", assets);
    if (n <= 0 || n >= int(sizeof(helper)) || access(helper, X_OK) ||
        !manager::readSettings(file, app.settings, check)) {
        puts("Sport HUD: missing renderer or invalid Manager settings");
        return 4;
    }
    if (!firmware()) {
        status("Requires G30 Build 28");
        return 5;
    }
    if (!check) app.start(dir, now());
    uint32_t last = now() - 1000;
    do {
        uint32_t t = now();
        if (!stopping && t - last >= 1000) {
            if (write(3, "R", 1) != 1) stopping = 1;
            last = t;
        }
        // An update probe must never claim the display or consume car data.
        if (!check) app.tick(helper, dir, file, t);
        if (!app.worker.pid && (stopping || (!check && !app.session.requested))) break;
        usleep(check ? 100000 : 40000);
    } while (true);
    return 0;
}
} // namespace

extern "C" int kdMain(int argc, char** argv) {
    return run(argc, argv);
}
int main(int argc, char** argv) {
    return run(argc, argv);
}
