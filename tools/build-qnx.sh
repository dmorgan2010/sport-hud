#!/bin/sh
# Run in the prepared directory, with QNX SDP 6.5 activated in the shell.
set -eu
flags="-O2 -Wall -D_QNX_SOURCE -Wc,-std=gnu++0x -march=armv7-a -mfpu=vfpv3 -mfloat-abi=softfp -fno-rtti"
qcc -Vgcc_ntoarmv7le_cpp $flags -fno-exceptions -Wl,-E main.cpp -lang-c++ -o app
ntoarm-strip app
ntoarm-nm -D app | grep ' T kdMain'
qcc -Vgcc_ntoarmv7le_cpp $flags -Isrc -I. -DNBT_CLUSTER_PROFILE_G30 \
    player.cpp render.cpp src/cluster/video/supervisor.cpp \
    -Llib -lscreen -lsocket -lang-c++ -lm -Wl,-rpath,/lib:/usr/lib -o sport-hud
ntoarm-strip sport-hud

# Optional offline test executable embeds the exact adapter built above.
if [ "${1:-}" = "--probe" ]; then
    qcc -Vgcc_ntoarmv7le_cpp $flags -fno-exceptions probe.cpp -lang-c++ -o probe
    ntoarm-strip probe
fi
