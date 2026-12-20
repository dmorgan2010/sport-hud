"""Assemble the two QNX executables and verify the signed package with NBT Manager."""

import argparse
import csv
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def settings(definition: Path) -> list[str]:
    """The bridge and signed manifest must agree on every choice, including order."""
    result = []
    for line in definition.read_text(encoding="ascii").splitlines():
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        if not (line.startswith("OPTION(") and line.endswith(")")):
            raise ValueError(f"Unknown settings declaration: {line}")
        fields = next(csv.reader([line[7:-1]], skipinitialspace=True, strict=True))
        if len(fields) != 4 or any("|" in field for field in fields):
            raise ValueError(f"Invalid setting: {line}")
        result.append("--setting=" + "|".join(fields))
    if not result:
        raise ValueError("Missing settings")
    return result


def signing_key(path: Path) -> Path:
    key = path.expanduser().resolve(strict=True)
    if not key.is_file() or key.is_relative_to(ROOT) or key.stat().st_mode & 0o077:
        raise ValueError("Use a private key outside this checkout with mode 0600 or 0400")
    return key


def stage_assets(binaries: Path, assets: Path):
    # Don't include the SDK, probe, font or any other files from the build directory.
    assets.mkdir()
    for source in (binaries / "sport-hud", ROOT / "LICENSE.md", ROOT / "NOTICE.md"):
        target = assets / source.name
        shutil.copyfile(source, target)
        target.chmod(0o755 if source.name == "sport-hud" else 0o644)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True)
    parser.add_argument("--sequence", required=True, type=int)
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--public-key", type=Path, default=ROOT / "release/SportHUD-G30.pem")
    parser.add_argument("--manager", type=Path, required=True)
    parser.add_argument("--bin-dir", type=Path, default=ROOT / "build/qnx")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", args.version) or args.sequence < 1:
        parser.error("Use a three-part numeric version and a positive sequence")
    try:
        private = signing_key(args.key)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    manager = args.manager.resolve()
    binaries = args.bin_dir.resolve()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    package = out / f"SportHUD-G30-{args.version}.nbt"
    if package.exists():
        parser.error(f"Refusing to overwrite {package}")
    with tempfile.TemporaryDirectory(dir=out) as folder:
        assets = Path(folder) / "assets"
        stage_assets(binaries, assets)
        signed = Path(folder) / package.name
        command = [
            sys.executable,
            manager / "tools/package.py",
            "@release/package.args",
            "--version",
            args.version,
            "--sequence",
            str(args.sequence),
            "--key",
            private,
            "--output",
            signed,
            "--assets",
            assets,
            *settings(ROOT / "src/settings.inc"),
            binaries / "app",
        ]
        subprocess.run(command, cwd=ROOT, check=True)
        subprocess.run(
            [
                manager / "build/nbt-verify",
                signed,
                args.public_key.resolve(),
                "sport-hud",
                "g30-2111-b28",
            ],
            check=True,
        )
        package.hardlink_to(signed)
    print(package)


if __name__ == "__main__":
    main()
