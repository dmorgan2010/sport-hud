"""Run real first-stage code in fresh processes with fake BMW methods and clock."""
from pathlib import Path
import shutil
import subprocess
import tempfile
from stage import APP, BOOT, FILES, hashes, stage

BUILD = Path("build").resolve()


def exercise(root):
    src, rw = root/"package", root/"rw"
    rw.mkdir()
    (src/APP).mkdir(parents=True)
    (src/"slot").mkdir()
    for name in BOOT:
        (src/APP/name).write_bytes(b"test")
    for name in FILES:
        (src/"slot"/name).write_bytes(b"test")
    shutil.copyfile(BUILD/"f10-main.so", src/"slot"/FILES[0])
    (src/"SHA256SUMS").write_text(hashes(src))
    rt = rw/(APP+"RT")
    link = rw/"f10-sport-hud-slot"

    def boot(mode, result, slot=None):
        code = subprocess.run([BUILD/"f10-loader", mode], cwd=rw, timeout=5).returncode
        assert code == result, (mode, code, result)
        if slot:
            assert link.resolve()==slot
            assert (link/"f10-display").stat().st_mode & 0o111

    a = stage(src,rw)
    ha = a/"health"
    assert a.name=="slot-a"
    for switch in [rt/"disabled", rw/"usb0/disable_sporthud.txt", rw/"usb1/disable_sporthud.txt"]:
        switch.parent.mkdir(exist_ok=True)
        switch.touch()
        boot("crash",10)
        assert ha.read_bytes()==b"N" and not link.exists()
        switch.unlink()
    (a/"health.tmp").mkdir()
    boot("crash",10)
    (a/"health.tmp").rmdir()
    boot("short",0,a)
    assert ha.read_bytes()==b"N"
    boot("interrupt",43,a)
    assert ha.read_bytes()==b"T"
    boot("crash",10)
    assert stage(src,rw)==a
    boot("prove",0,a)
    assert ha.read_bytes()==b"0"
    b = stage(src,rw)
    hb = b/"health"
    assert b.name=="slot-b"
    boot("crash",42,b)
    assert hb.read_bytes()==b"T"
    boot("prove",0,a)
    assert stage(src,rw)==b and ha.read_bytes()==b"0"
    (b/FILES[0]).write_bytes(b"invalid library")
    boot("crash",10,b)
    assert hb.read_bytes()==b"T"
    boot("prove",0,a)
    stage(src,rw)
    boot("fail",10,b)
    boot("prove",0,a)
    stage(src,rw)
    boot("prove",0,b)
    boot("crash",42,b)
    boot("short",0,b)
    assert hb.read_bytes()==b"1"
    boot("prove",0,b)
    assert hb.read_bytes()==b"0"
    for slot in (b,a):
        for count in b"123":
            boot("crash",42,slot)
            assert (slot/"health").read_bytes()==bytes([count])
    boot("crash",10)
    ha.write_bytes(b"N")
    boot("crash",10)  # Never use an unproven fallback.
    ha.write_bytes(b"0")
    hb.write_bytes(b"bad")
    boot("prove",0,a)
    (a/"f10-display").unlink()
    boot("crash",10)
    (rt/"active").write_bytes(b"z")
    boot("crash",10)
    (src/"slot"/FILES[0]).write_bytes(b"changed")
    try:
        stage(src,rw)
    except ValueError as err:
        assert "checksum" in str(err)
    else:
        raise AssertionError("tampered slot was staged")
    print("PASS F10 recovery: USB, write failure, trial, 120s, crash x3, fallback, bad slots, staging")


with tempfile.TemporaryDirectory() as directory:
    exercise(Path(directory))
