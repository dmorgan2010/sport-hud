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

## Standalone Linux build in GitHub Actions

Every push to `f10/nbt-6wa` runs **foundry** after the offline tests. It uses the NBTFoundry 1.5.0 standalone i686 target, with the release hash checked even for cache hits. The output is `F10SportHUD-foundry-park-bench.zip`. No QNX SDP, vehicle credentials, BMW library copies, NBT Manager or CarPlay installation is required. The transport and build helpers come from a fixed nbt-aacp revision with the same transport code as 5901f8ab. Changes in the CarPlay branch do not flow into this build automatically.

The linker checks the menu against temporary stubs for the expected BMW and C++ imports. Only the plugin, helper, resources and notices ship. A successful build cannot confirm ABI layouts, signal codes or display behavior on the F10. The Park restriction remains active. Use a recoverable bench for validation. There is no automated install or deployment.

## Optional SDP bench build

Use a licensed QNX SDP 6.5 environment for x86, a checkout of dmorgan2010/nbt-aacp containing commit 5901f8ab0b8003be440c535c5c7e2a608d59cdee and private copies of the original NBT libAppFramework.A.so and libCoreFramework.A.so. Keep these inputs outside source control. In the SDP shell run

    python nbt/build.py --reference ../nbt-aacp --hmi /private/path/hmi-libs

The build uses git archive to obtain only the pinned MOST/DSI client sources and notices. It compiles the plugin and display helper separately, checks the x86 ELF headers and plugin export, then stages dist/F10SportHUD-park-bench.zip. The expected plugin directory is /var/opt/hmi/data/rw/Plugins/F10SportHUD. No installer or autodeploy is included. Verify executable permissions on the helper during bench staging. Validate startup and removal, observed CDS codes, data timing, actual surface selection, HUD size, rate limits, stop, shutdown, stale data and BMW takeover on a recoverable bench before any vehicle trial. Keep the factory instruments as the reference.

## GitHub Actions

On f10/nbt-6wa the Original NBT workflow runs the host checks and uploads the preview and sample trace. The separate Windows job named native is opt-in. For licensed Windows runners only, configure the repository variable NBT_NATIVE=true and a protected environment nbt-build restricted to the reviewed branch. The environment supplies VM_ARCHIVE_URL and RES_7Z_PASSWORD as secrets and NBT_ARCHIVE_SHA256 as a variable. The private encrypted 7z archive root contains QNX650/, qnxconfig/ and hmi-libs/. Never include vehicle credentials or private signing keys. On a public fork build artifacts may be publicly accessible. Manual dispatch requires the workflow on the default branch. No release is published.

Based on ryseek/sport-hud and the original NBT PluginApp and HUDTerminal work in [valinet/nbt-aacp](https://github.com/valinet/nbt-aacp/tree/5901f8ab0b8003be440c535c5c7e2a608d59cdee). See NOTICE.md and LICENSE.md.

Required Notice: Copyright (c) 2026 the NBT Android Auto contributors

Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)
