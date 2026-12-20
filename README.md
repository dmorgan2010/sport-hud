# Sport HUD

Sport HUD shows engine speed and gear on the windshield display of a BMW G30. It runs in the background under [NBT Manager](https://github.com/NBTFoundry/manager). Choose one of six layouts in iDrive.

**Target** · G30 with factory HUD, NBT Evo `007.039.008` and `ID5_2111-540-2142A Build 28`. The app checks the firmware at startup. This is an experimental, independent project. Head unit changes can require professional recovery. Test in Park and use the factory instruments as your reference.

[Download 1.0.1](https://github.com/ryseek/sport-hud/releases/tag/v1.0.1) · [Manual installation](release/Install.txt) · [Build and test](docs/BUILD.md)

## Layouts

These previews use the app's renderer with simulated readings in fourth gear at 4,650 RPM.

| Classic | G-Meter | Output |
| :---: | :---: | :---: |
| ![Classic rev arc and gear](docs/classic.png) | ![G-Meter with lateral and longitudinal acceleration](docs/g-meter.png) | ![Torque and estimated power](docs/output.png) |
| **Warm-up** | **Shift** | **M View** |
| ![Oil and engine temperatures](docs/warm-up.png) | ![Shift lights and gear](docs/shift.png) | ![Numbered tachometer with a large gear indicator](docs/m-view.png) |

In **App Manager**, highlight Sport HUD and press **OPTION → HUD layout**. You can also change the accent, brightness, RPM scale, red band and automatic resume after an interruption. The red band defaults to 5,000 RPM on a 6,000 RPM scale and cannot exceed the scale maximum.

## Update from 1.0.0 in NBT Garage

Keep Sport HUD installed and keep its developer key. The [custom repositories branch](https://github.com/ryseek/mobile-app/tree/codex/custom-repositories) reads the signed `.nbt` directly from GitHub Releases.

1. Park in P. Stop Sport HUD in App Manager. Leave the older Media/Radio plugin stopped, disconnect Android Auto and cancel guidance.
2. On the phone, open **More → Repositories**, enter `ryseek/sport-hud` and tap **Check and add**.
3. Select the paired car and refresh its installed apps. Under **Apps**, open `sport-hud` and tap **Download** while the phone has internet access.
4. With the phone connected to the car, choose **Update to 1.0.1** and confirm in iDrive. Keep the head unit powered.
5. Enable navigation display on the HUD. Start Sport HUD in App Manager. Check the gear and idle RPM, then test **Stop** before enabling automatic start.

If you had **Gauges**, **Sprint** or **Afterburner** selected, the first start uses Classic. Choose your preferred layout once. Classic, Shift and M View carry over, along with the other settings.

### First installation or manual update

Follow [Install.txt](release/Install.txt) using the **SportHUD-G30-Phone-1.0.1.zip** release asset. For a first installation, compare the public developer key fingerprint on the phone and in iDrive before approval.

```text
47df a308 cf2f 1c97
```

Trusting a developer key lets the car accept other packages signed with that key, subject to your approval. The phone verifies the download against the release metadata and NBT Manager verifies the package signature.

## How it works

The controller in [src](src) reads car data through the Manager bridge and sends frames to the [renderer](renderer) over a private shared memory channel. The renderer uses the G30 navigation video channel and a temporary network alias. Guidance, reverse, parking sensors and other display users can interrupt output. If the readings or handoff look wrong, stop Sport HUD and save its log from the phone.

## License and credits

[PolyForm Noncommercial 1.0.0](LICENSE.md) · [Third-party notices](NOTICE.md)

The G30 display code comes from [NBT-AAD](https://github.com/ryseek/Supra-iDrive6-Android-Auto/tree/677208b11b5cf64c9446bffa412dcadb91da8e8a/milestone-7/src/cluster).

Required Notice: Copyright (c) 2026 nanaisu - NBT-AAD (https://github.com/Sq00ky/Supra-iDrive6-Android-Auto)
