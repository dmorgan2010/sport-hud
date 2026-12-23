# Original NBT • F10 6WA bench port

This branch adds a standalone original NBT target. It has **no in-car validation**. The Evo downloads on the upstream release page are incompatible with original NBT. No package here has been tested on a road vehicle. Avoid deploying an unverified plugin on your daily driver. It loads into iDrive and an incompatible build can prevent startup.

## Try it offline

Run `make f10-preview` on Linux with Python 3.10+, Make and a C++11 compiler. Open `build/f10/preview.html` in a browser. Change layouts, move the RPM slider and toggle Start / Stop. The C++ renderer generates the actual polygons and text. The example gear and secondary readings are simulated. Placement and typography are illustrative.

`make f10-test` exercises the menu with an in-process fake BMW dispatcher, checks the 6WA output bounds, tests all six layouts and traces a simulated session to `build/f10/commands.txt`. The trace binary has no MOST client. `make test` also runs the upstream regression tests. For the Linux transport link check, run `python3 nbt/build.py --link-check --reference ../nbt-aacp`. It compiles the real transport without starting it.

## What changed

- The intended entry is **Multimedia → Sport HUD**. A separate original NBT PluginApp uses connector 221, a candidate ID. Confirm that the ID is unused and the resources load before relying on it. The other project uses 211. Settings live in F10SportHUD.conf under the writable HMI data directory. Settings persist across restarts. Start always defaults to off.
- **Check car data** stops the renderer and shows raw gear, RPM, parking and guidance status without requesting projection. A value of −32768 means no usable sample. **Start HUD (Park)** and **Stop HUD** are manual. Adjust the RPM maximum in 500 RPM steps and the red band in 250 RPM steps. Use the actual engine limits. Reset restores the original diesel presets. Automatic resume covers parking or guidance interruptions only.
- Classic, G-Meter, Output, Warm-up, Shift and M View are adapted to the 6WA navigation area. The port uses white polygons and text. The threshold is marked by the SHIFT label on the RPM layouts. Accent and brightness controls are omitted because this terminal's palette and brightness controls are unverified. Missing secondary data shows dashes. The bench build accepts only gear 3 for Park and rejects unknown codes. The preview uses the Evo example of gear code 8 for fourth. Forward gear mapping on this F10 remains unverified.
- The plugin sends snapshots to its own helper over a nonblocking pipe at up to 5 Hz. Only the helper talks to the display. It requires idle guidance, parking status 2, fresh RPM and Park. Expired RPM or a lost heartbeat ends drawing. A factory guidance event yields without sending a clear. The display uses 6WA buffers 07/08, top line 0C, number 10 and unit 0D. The shared guidance container 01 also affects the cluster. This mapping is for the standard 6WA mirror only. It does not cover the alternative layout, 05/06 mirror or 6WB.
- No CarPlay installation, shared state file, coordination service or distance gate is required. For a controlled evaluation, leave BMW navigation display enabled, stop route guidance and turn off phone directions in the CarPlay settings. Keep the two custom overlays mutually exclusive during testing. There is no cross-app collision detection, display acknowledgement check or guarantee of correct warning priority.

## First start and recovery

The F10 package has a small first-stage loader and two independent version directories called slots. It never writes to the CarPlay directory. The Sport HUD menu loads automatically. The display stays off until you request it in Park.

1. Keep a restorable copy of the bench image and verify you can restore it with iDrive down. Confirm original HU_NBT, an unused connector 221, access permissions and space for the new slot. Use a **stopped**, writable POSIX bench image. Unpack both the Actions artifact and its inner ZIP on a Linux or macOS workstation.
2. From the folder containing stage.py, run `python3 stage.py --offline-rw /path/to/bench/var/opt/hmi/data/rw`. Use the existing HMI data directory on the mounted image. This helper has no network or ENET support. It checks package hashes, reads back writes and preserves displaced files in previous-* directories. Check available space between updates. It refuses to replace a different loader or manifest. A previous single-directory prototype requires separate review.
3. Verify that the iDrive account can read the plugin and resources, execute the worker and write in the runtime and slot directories. Preserve the bench image's expected ownership. Safely unmount the image before starting the bench. Confirm the menu appears, leave iDrive running for at least 125 seconds and check for health `0` in the running slot. This confirms an early menu heartbeat only. It says nothing about rendering, car signals or later stability.
4. Test a restart with a FAT32 USB stick containing an empty `disable_sporthud.txt` in the root. It must be mounted as /fs/usb0 or /fs/usb1 before the loader runs. Remove the stick and restart to re-enable. Test the persistent `F10SportHUDRT/disabled` file separately. Neither switch stops a running process. The CarPlay switch is `disable_aacp.txt`. A stick can hold both files.
5. Verify clean shutdown, a failed trial and fallback on the bench before any car test. Confirm the selected slot and the running link separately. For full removal restore the backup on the stopped bench. USB timing, QNX filesystem persistence, loader compatibility and HMI behavior still need hardware tests.

### How a version is selected

Under /var/opt/hmi/data/rw, Plugins/F10SportHUD holds only the loader and manifest. F10SportHUDRT/active contains one byte, `a` or `b`. Each slot-a or slot-b directory holds the menu, resources, worker and a one-byte health file. The runtime link /fs/ram3/f10-sport-hud-slot routes all of them to the same version. Settings are shared between Sport HUD versions.

| Health | Meaning on the next iDrive startup |
|---|---|
| N | This is a new version. Only the selected slot may start as new. |
| T | The first trial was interrupted. Skip this slot until explicitly restaged. |
| 0, 1, 2 | Previously proven. Allow a start and increment the count before loading the menu. |
| 3 | Three starts ended without proof or orderly shutdown. Skip this slot. |

A running menu clears its count after 120 seconds from the first completed menu tick. A clean early plugin shutdown restores the prior marker. An abrupt power loss can count as a failure. An ineligible slot falls back to the other proven version on the next start, leaving the selector unchanged. With no eligible version the loader leaves Sport HUD off. Missing or invalid selectors and failed guard writes also leave it off. A failed library load or menu startup consumes an attempt. There is no forced reboot.

The guard cannot recover a failure before it runs, a broken manifest or loader, a hang that never restarts iDrive, or a failure after the startup window. A worker exit is handled separately by the menu. The host simulations use a fake clock and BMW methods. They cannot establish recovery on your head unit.

## Standalone Linux build in GitHub Actions

Every push to `f10/nbt-6wa` runs **foundry** after the offline tests. It uses the NBTFoundry 1.5.0 standalone i686 target, with the release hash checked even for cache hits. The output is `F10SportHUD-foundry-park-bench.zip`. No QNX SDP, vehicle credentials, BMW library copies, NBT Manager or CarPlay installation is required. The transport and build helpers come from a fixed nbt-aacp revision with the same transport code as 5901f8ab. Changes in the CarPlay branch do not flow into this build automatically.

The linker checks the menu against temporary stubs for the expected BMW and C++ imports. The kit contains the loader, menu, worker, resources, offline staging helper, checksums and notices. A successful build cannot confirm ABI layouts, signal codes or display behavior on the F10. The Park restriction remains active. Use a recoverable bench for validation. There is no automated install or deployment.

## Optional SDP bench build

Use a licensed QNX SDP 6.5 environment for x86, a checkout of dmorgan2010/nbt-aacp containing commit 5901f8ab0b8003be440c535c5c7e2a608d59cdee and private copies of the original NBT libAppFramework.A.so and libCoreFramework.A.so. Keep these inputs outside source control. In the SDP shell run

    python nbt/build.py --reference ../nbt-aacp --hmi /private/path/hmi-libs

The build uses git archive to obtain only the pinned MOST/DSI client sources and notices. It compiles the loader, plugin and display helper separately, checks the x86 ELF headers and plugin export, then stages dist/F10SportHUD-park-bench.zip. The expected plugin directory is /var/opt/hmi/data/rw/Plugins/F10SportHUD. No installer or autodeploy is included. Verify executable permissions on the helper during bench staging. Validate startup and removal, observed CDS codes, data timing, actual surface selection, HUD size, rate limits, stop, shutdown, stale data and BMW takeover on a recoverable bench before any vehicle trial. Keep the factory instruments as the reference.

## GitHub Actions

On f10/nbt-6wa the Original NBT workflow runs the host checks and uploads the preview and sample trace. The separate Windows job named native is opt-in. For licensed Windows runners only, configure the repository variable NBT_NATIVE=true and a protected environment nbt-build restricted to the reviewed branch. The environment supplies VM_ARCHIVE_URL and RES_7Z_PASSWORD as secrets and NBT_ARCHIVE_SHA256 as a variable. The private encrypted 7z archive root contains QNX650/, qnxconfig/ and hmi-libs/. Never include vehicle credentials or private signing keys. On a public fork build artifacts may be publicly accessible. Manual dispatch requires the workflow on the default branch. No release is published.

Based on ryseek/sport-hud and the original NBT PluginApp and HUDTerminal work in [valinet/nbt-aacp](https://github.com/valinet/nbt-aacp/tree/5901f8ab0b8003be440c535c5c7e2a608d59cdee). See NOTICE.md and LICENSE.md.

Required Notice: Copyright (c) 2026 the NBT Android Auto contributors

Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)
