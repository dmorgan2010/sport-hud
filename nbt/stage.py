"""Prepare an offline, stopped bench image. Never connects to a vehicle."""
import argparse
import hashlib
import os
from pathlib import Path
import tempfile

APP = "F10SportHUD"
BOOT = ("libF10SportHUD.so", "F10SportHUD.manifest")
FILES = ("libF10SportHUDMain.so", "f10-display", "F10SportHUD.xml",
         "F10SportHUD_ALL_Texts.zip", "F10SportHUD_ALL_Images.zip")


def hashes(src):
    return "".join(hashlib.sha256((src/folder/file).read_bytes()).hexdigest()+"  "+folder+"/"+file+"\n"
                   for folder, files in [(APP, BOOT), ("slot", FILES)] for file in files)


def write(path, data, mode=0o644):
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fchmod(stream.fileno(), mode)
        os.fsync(stream.fileno())
    if path.read_bytes() != data:
        raise RuntimeError(f"Read-back mismatch for {path}")


def stage(src, rw):
    if sorted(hashes(src).splitlines()) != sorted((src/"SHA256SUMS").read_text().splitlines()):
        raise ValueError("Package checksum mismatch")
    rw = rw.resolve(strict=True)
    rt, plugins = rw/(APP+"RT"), rw/"Plugins"
    dest = plugins/APP
    active = rt/"active"
    slots = [rt/("slot-"+key) for key in "ab"]
    for path in [rt, plugins, dest, active, *slots]:
        if path.is_symlink():
            raise ValueError(f"Unexpected link at {path}")
    if dest.exists() and (set(x.name for x in dest.iterdir()) != set(BOOT) or
                          any((dest/f).read_bytes() != (src/APP/f).read_bytes() for f in BOOT)):
        raise ValueError("Existing first stage differs. Preserve the image and review it separately.")
    rt.mkdir(exist_ok=True)
    plugins.mkdir(exist_ok=True)
    if active.exists():
        current = [b"a", b"b"].index(active.read_bytes())
        status = (slots[current]/"health").read_bytes()
        if status == b"0":
            if not all((slots[current]/name).is_file() for name in FILES):
                raise ValueError("Incomplete selected slot. Keep the fallback intact for review.")
            index = 1-current
        elif status in (b"N", b"T", b"3"):
            index = current  # Preserve the fallback even if the current trial never started.
        else:
            raise ValueError("Unresolved startup state. Verify the stopped image before staging.")
    elif any(s.exists() for s in slots):
        raise ValueError("Missing selector on existing image")
    else:
        index = 0

    # Validate a complete replacement away from the live slot names.
    pending = Path(tempfile.mkdtemp(dir=rt, prefix="pending-"))
    pending.chmod(0o755)
    for f in FILES:
        write(pending/f, (src/"slot"/f).read_bytes(), 0o755 if f=="f10-display" else 0o644)
    write(pending/"health", b"N", 0o600)
    slot = slots[index]
    if slot.exists():
        saved = Path(tempfile.mkdtemp(dir=rt, prefix="previous-"))/slot.name
        slot.rename(saved)
        print("Preserved displaced files at", saved)
    pending.rename(slot)
    with tempfile.TemporaryDirectory(dir=rt) as tmp:
        selector = Path(tmp)/"active"
        write(selector, b"ab"[index:index+1])
        selector.replace(active)
    if not dest.exists():
        bootstrap = Path(tempfile.mkdtemp(dir=rt, prefix="loader-"))
        bootstrap.chmod(0o755)
        for f in BOOT:
            write(bootstrap/f, (src/APP/f).read_bytes())
        bootstrap.rename(dest)
    print("Staged offline", slot.name, "for the next bench startup")
    return slot


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline-rw", type=Path, required=True, help="writable HMI data directory of stopped bench image")
    stage(Path(__file__).resolve().parent, parser.parse_args().offline_rw)
