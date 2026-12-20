# Sport HUD

Sport HUD shows engine speed and gear on the windshield display of an equipped BMW with NBT Evo. It runs in the background under [NBT Manager](https://github.com/NBTFoundry/manager). Choose one of six layouts in iDrive.

**Sport HUD 1.0.2** checks the navigation video interface at runtime. The reference car is a G30 with factory HUD, NBT Evo `007.039.008` and `ID5_2111-540-2142A Build 28`. The G01 X3 remains unverified. Cars with a different video interface, including MGU head units, are outside this build's scope.

[Download 1.0.2](https://github.com/ryseek/sport-hud/releases/tag/v1.0.2) · [Manual installation](release/Install.txt) · [Build and test](docs/BUILD.md)

## Check a new vehicle

Park in P, keep iDrive powered, enable navigation display in the HUD, cancel active guidance and disconnect Android Auto. Keep the legacy Media/Radio plugin stopped. This is experimental software. Head unit changes can require professional recovery. Use the factory instruments as your reference.

1. With Sport HUD stopped in App Manager, highlight the app and choose **OPTION → Start mode → self-test**. Leave automatic start off.
2. Start the app. Read the status beside Sport HUD in App Manager. For details, open **Apps → Sport HUD → Show log** on the paired phone. Look for `HUD_CHECK`, `DISPLAY`, `SINK` and `REFUSE` lines.
3. **Stop** the app when finished. The result stays visible until Stop. Changing Start mode takes effect on the next launch.
4. Only after a successful check, choose **Start mode → display**, restart while parked, compare the gear and idle RPM with the instruments and verify **Stop** clears the image. Stop if anything looks wrong.

| Status | Meaning |
| --- | --- |
| HUD link OK 277x160 | The expected HUD video output responded, the Screen checks passed and the supervisor reported clean shutdown. |
| Select HUD navigation | The car selected the instrument cluster. Check BMW's HUD navigation setting. |
| HUD format unsupported | The reported size or destination differs. Read the SINK line in the log. |
| Test requires Park / HUD busy | Park in P or release the active display user before retrying. |
| No gear, parking or guidance data | Check Manager's car data service and the app log. |
| HUD cleanup failed | Leave Sport HUD stopped and investigate the log before any further use. |

Self-test checks the car data needed for handoff, the secondary 800 × 480 display and the 277 × 160 HUD connection. It temporarily takes the display lease, uses a network alias and exchanges display messages. It opens no display window, sends no Guidance commands and draws no frames. A pass cannot verify the projected image, sensor accuracy or handoff on a particular vehicle.

Display is the default mode, including on upgrade. Both modes repeat the checks on each launch. Firmware is logged for diagnosis. The package keeps the original compatibility ID so existing installations can update.

## Layouts

These previews use the app's renderer with simulated readings in fourth gear at 4,650 RPM.

| Classic | G-Meter | Output |
| :---: | :---: | :---: |
| ![Classic rev arc and gear](docs/classic.png) | ![G-Meter with lateral and longitudinal acceleration](docs/g-meter.png) | ![Torque and estimated power](docs/output.png) |
| **Warm-up** | **Shift** | **M View** |
| ![Oil and engine temperatures](docs/warm-up.png) | ![Shift lights and gear](docs/shift.png) | ![Numbered tachometer with a large gear indicator](docs/m-view.png) |

In **App Manager**, highlight Sport HUD and press **OPTION → HUD layout**. You can also change the accent, brightness, RPM scale, red band and automatic resume after an interruption. The red band defaults to 5,000 RPM on a 6,000 RPM scale and cannot exceed the scale maximum.

## Updating a published version in NBT Garage

Keep Sport HUD installed and keep its developer key. The [custom repositories branch](https://github.com/ryseek/mobile-app/tree/codex/custom-repositories) reads the signed `.nbt` directly from GitHub Releases.

1. Park in P. Stop Sport HUD in App Manager. Leave the older Media/Radio plugin stopped, disconnect Android Auto and cancel guidance.
2. On the phone, open **More → Repositories**, refresh `ryseek/sport-hud` or enter it and tap **Check and add**.
3. Select the paired car and refresh its installed apps. Under **Apps**, open `sport-hud` and tap **Download** while the phone has internet access.
4. With the phone connected to the car, choose **Update to 1.0.2** and confirm in iDrive. Keep the head unit powered.
5. On an unfamiliar vehicle, follow the self-test instructions above before starting display mode with 1.0.2.

When upgrading from 1.0.0, if you had **Gauges**, **Sprint** or **Afterburner** selected, the first start uses Classic. Choose your preferred layout once. Classic, Shift and M View carry over, along with the other settings.

### First installation or manual update

Follow [Install.txt](release/Install.txt) using the matching phone ZIP or the signed package and public key. For a first installation, compare the public developer key fingerprint on the phone and in iDrive before approval.

```text
47df a308 cf2f 1c97
```

Trusting a developer key lets the car accept other packages signed with that key, subject to your approval. The phone verifies the download against the release metadata and NBT Manager verifies the package signature.

## How it works

The controller in [src](src) reads car data through the Manager bridge and sends frames to the [renderer](renderer) over a private shared memory channel. The renderer uses the factory navigation video channel and a temporary network alias. Guidance, reverse, parking sensors and other display users can interrupt output. If the readings or handoff look wrong, stop Sport HUD and save its log from the phone.

## License and credits

[PolyForm Noncommercial 1.0.0](LICENSE.md) · [Third-party notices](NOTICE.md)

The G30 display code comes from [NBT-AAD](https://github.com/ryseek/Supra-iDrive6-Android-Auto/tree/677208b11b5cf64c9446bffa412dcadb91da8e8a/milestone-7/src/cluster).

Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)
