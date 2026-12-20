# Building Sport HUD

Run commands from the repository root. The host tests work on macOS and Linux with Make, a C++11 compiler and Python 3.10 or later.

```sh
make test
```

This compiles the headless controller and checks the settings reader, old settings probe, car data parsing, stale samples, HUD handoff and packaging rules. A fresh checkout needs no car, private keys or firmware for these tests.

## Verify the published package

The reference verifier is [NBT Manager v0.48.0](https://github.com/NBTFoundry/manager/tree/v0.48.0). Install OpenSSL development headers, zlib, zstd, Python and a C/C++ toolchain first. Manager pins zstd as a submodule. The following uses HTTPS for that checkout.

```sh
git clone --branch v0.48.0 --depth 1 https://github.com/NBTFoundry/manager.git ../manager
git -C ../manager -c submodule.third_party/zstd.url=https://github.com/facebook/zstd.git submodule update --init third_party/zstd
make -C ../manager build/nbt-verify
mkdir -p dist
curl -fL https://github.com/ryseek/sport-hud/releases/download/v1.0.2/SportHUD-1.0.2.nbt -o dist/SportHUD-1.0.2.nbt
make check-package MANAGER=../manager
```

The check verifies the signature, bridge capabilities, default settings and extracted files. Add `PREVIOUS=/path/to/SportHUD-G30-1.0.0.nbt` to exercise the 18 combinations of layout and gauge values from 1.0.0. Repeat with `PREVIOUS=/path/to/SportHUD-G30-1.0.1.nbt` for the six single-selector layouts. To check the phone import, use Node 24 and a local checkout of the [official NBT Manager mobile app](https://github.com/NBTFoundry/mobile-app/tree/f75d83d5575636c34718590b6f3bb1b3cdc9e6f3) with its dependencies installed.

```sh
make check-phone PHONE=../mobile-app
```

## Rebuild the ARMv7 executables

You need your own QNX SDP 6.5 toolchain with the `gcc_ntoarmv7le_cpp` target, the target's ARM `libscreen.so.1` and `BMWTARG.ttf`. The SDK and those files are outside this repository. Only use inputs you have permission to use. Keep the staging directory local.

```sh
git clone https://github.com/ryseek/Supra-iDrive6-Android-Auto.git ../supra
python3 -m venv .venv
.venv/bin/python -m pip install Pillow==13.0.0
.venv/bin/python tools/prepare.py --supra ../supra \
    --font /path/to/BMWTARG.ttf --screen /path/to/libscreen.so.1
```

Preparation exports the required cluster sources from commit `677208b11b5cf64c9446bffa412dcadb91da8e8a`, applies the local sink diagnostic patch to that temporary copy, generates the dial tables and stages the two programs in `build/qnx`. Move a previous staging directory aside before preparing again. With ImageMagick 7 installed, `make previews` regenerates the six README images on the host.

In an activated QNX SDK shell, run the following from the prepared directory.

```sh
sh build.sh
```

Return `app` (Manager controller) and `sport-hud` (display helper) to `build/qnx` on the host if you used a separate build machine. The optional `sh build.sh --probe` also builds an emulator-only harness. It is never included in the package.

```sh
make check-package MANAGER=../manager COMPARE=build/qnx
```

This compares both stripped executables byte for byte with the signed release. Compiler, library and font versions can affect the result.

## Package a development build

The private release key is kept outside the project. A package signed with your own RSA-3072 key cannot update an installation that trusts the original developer key. For isolated tests use your own key pair, restrict the private file to mode `0600` and write to a separate directory.

```sh
python3 tools/package.py --manager ../manager --version 1.0.2 --sequence 3 \
    --key /private/path/test-key.pem --public-key /private/path/test-public.pem \
    --out build/test-packages
```

The packager reads [the app declaration](../release/package.args) and [the shared settings](../src/settings.inc), adds only the renderer, notices, name and icon to the application assets, and runs Manager's verifier before publishing the local file. A fresh package gets a random package ID. Compare extracted executables when checking a rebuild. For future releases, increment both version and sequence, keep the same app ID and developer key, and attach the signed `.nbt` directly to the GitHub release.
