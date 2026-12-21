"""Package the Media/Radio plugin without a Manager installation or signing key."""

import argparse
import hashlib
import io
from pathlib import Path
import re
import struct
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "standalone"
EXECUTABLES = {"install.sh", "hud-check", "SportHUD/libSportHUD.so", "SportHUD/sport-hud"}


def archive(files: dict[str, bytes]) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (0o100755 if name in EXECUTABLES else 0o100644) << 16
            z.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return stream.getvalue()


def resources() -> dict[str, bytes]:
    english = (PLUGIN / "en-US.txt").read_bytes()
    texts = {
        "en-US.txt": english,
        "en-UK.txt": english.replace(b"English (US)", b"English (UK)"),
        "de-DE.txt": (PLUGIN / "de-DE.txt").read_bytes(),
    }
    return {
        "SportHUD/SportHUD.manifest": (PLUGIN / "SportHUD.manifest").read_bytes(),
        "SportHUD/SportHUD.xml": (PLUGIN / "SportHUD.xml").read_bytes(),
        "SportHUD/SportHUD_ALL_Texts.zip": archive(texts),
        "SportHUD/SportHUD_ALL_Images.zip": archive(
            {"55003.png": (PLUGIN / "icon.png").read_bytes()}
        ),
    }


def binary(folder: Path, name: str, kind: int, marker: bytes) -> bytes:
    path = folder / name
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file at {path}")
    data = path.read_bytes()
    if (
        len(data) < 52
        or data[:6] != b"\x7fELF\x01\x01"
        or struct.unpack_from("<HH", data, 16) != (kind, 40)
        or marker not in data
        or any(s in data for s in (b"/Users/", b"/home/", b"PRIVATE KEY-----"))
    ):
        raise ValueError(f"Unexpected ARM binary or private build data in {name}")
    return data


def package(folder: Path, out: Path, version: str) -> Path:
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("Expected a numeric three-part version")
    # Explicit file list. Never zip the build tree, local libraries or credentials.
    files = {
        "README.md": (PLUGIN / "README.md").read_bytes(),
        "NOTICE.md": (ROOT / "NOTICE.md").read_bytes(),
        "LICENSE.md": (ROOT / "LICENSE.md").read_bytes(),
        "install.sh": (PLUGIN / "install.sh").read_bytes(),
        "hud-check": binary(folder, "hud-check", 2, b"libcrypto.so.2"),
        "SportHUD/libSportHUD.so": binary(folder, "libSportHUD.so", 3, b"pluginAppInfo"),
        "SportHUD/sport-hud": binary(folder, "sport-hud", 2, b"HUD_CHECK"),
        **resources(),
    }
    data = archive(files)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if z.testzip() or any(z.read(name) != content for name, content in files.items()):
            raise ValueError("Standalone ZIP verification failed")
    out.mkdir(exist_ok=True, parents=True)
    target = out / f"SportHUD-Standalone-{version}.zip"
    checksum = target.with_suffix(".zip.sha256")
    if target.exists() or checksum.exists():
        raise FileExistsError(f"Refusing to overwrite an existing build of {target.name}")
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        staged = Path(tmp) / target.name
        staged.write_bytes(data)
        target.hardlink_to(staged)
    with checksum.open("x", encoding="ascii") as f:
        f.write(f"{hashlib.sha256(data).hexdigest()}  {target.name}\n")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--bin-dir", type=Path, default=ROOT / "build/qnx")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    try:
        print(package(args.bin_dir, args.out, args.version))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
