"""Exercise the actual installer in a temporary filesystem with simulated QNX commands."""

from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from tools.standalone import PLUGIN, resources


def contents(folder):
    return {f.name: f.read_bytes() for f in folder.iterdir()}


class Upgrade(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.kit = self.root / "kit"
        self.src = self.kit / "SportHUD"
        self.base = self.root / "fs/sda0/opt/hmi/ID5/data/ro"
        self.live = self.base / "Plugins/SportHUD"
        self.aa = self.live.parent / "NbtAad"
        self.prefs = self.root / "var/opt/hmi/data/rw/sport-hud.conf"
        self.legacy = self.root / "var/opt/sport-hud.conf"
        self.marker = self.root / "dev/shmem/nbt-aad-kombi-video.active"
        self.state = self.root / "mounts"
        for p in (self.aa, self.prefs.parent, self.marker.parent, self.root / "tmp"):
            p.mkdir(parents=True)
        (self.aa / "existing").write_text("paired")
        self.src.mkdir(parents=True)
        for name, data in resources().items():
            (self.kit / name).write_bytes(data)
        for name in ["sport-hud", "libSportHUD.so"]:
            (self.src / name).write_bytes(b"fixture")
        self.stub("kit/hud-check", 'exit "${CHECK_RESULT:-0}"')
        shutil.copytree(self.src, self.live)
        # Simulate the previous native plugin with its original connector and menu IDs.
        for name, before, after in [
            ("SportHUD.manifest", "221", "210"),
            ("SportHUD.xml", "32759", "32756"),
        ]:
            p = self.live / name
            p.write_text(p.read_text().replace(before, after))
        for f, size in [
            ("libSportHUD.so", 12668),
            ("sport-hud", 287380),
            ("SportHUD_ALL_Texts.zip", 680),
        ]:
            (self.live / f).write_bytes(b"x" * size)
        self.before = contents(self.live)
        self.shell = os.environ.get("TEST_SHELL", "/bin/sh")
        # Limit the host utilities to the ones present in all three NBT images.
        # Keep test stubs first, without falling back to the host's full PATH.
        utilities = self.root / "bin"
        utilities.mkdir()
        for name in "cat chmod cp date diff grep mkdir mv sed tail wc".split():
            path = shutil.which(name)
            self.assertIsNotNone(path, f"Missing host test utility: {name}")
            (utilities / name).symlink_to(path)
        self.env = dict(os.environ, PATH=f"{self.root}:{utilities}", LOG=str(self.state))
        script = (PLUGIN / "install.sh").read_text()
        for path in ("/fs/sda0", "/var/opt", "/dev/shmem", "/tmp/idriver-kombi-demo.lock"):
            script = script.replace(path, str(self.root) + path)
        self.script = self.kit / "install.sh"
        self.script.write_text(script)
        self.stub("uname", 'case "$1" in -n) echo hu-omap;; -s) echo QNX;; esac')
        self.stub(
            "pidin",
            """case "$1" in
 -p) echo header; echo "$2 hmi 0 0 0";;
 ar) echo "225329 /opt/hmi/bin/zipped/HmiMain3D"; echo "${PLAYER:-}";;
esac""",
        )
        self.stub("mount", 'echo "$1" >> "$LOG"')
        self.stub(
            "df",
            'if [ ! -f "$LOG" ] || [ "$(tail -1 "$LOG")" = -ur ]; then echo rdonly; else echo write; fi',
        )

    def stub(self, name, command):
        p = self.root / name
        p.write_text("#!/bin/sh\n" + command + "\n")
        p.chmod(0o755)

    def invoke(self, *args, ok=True, error=None):
        other_app = contents(self.aa)
        result = subprocess.run(
            [self.shell, str(self.script), *args],
            env=self.env,
            cwd=self.kit,
            text=True,
            capture_output=True,
        )
        self.assertEqual(result.returncode == 0, ok, result.stdout + result.stderr)
        if error is not None:
            self.assertIn(error, result.stderr)
        self.assertEqual(contents(self.aa), other_app)
        if self.state.exists():
            self.assertEqual(self.state.read_text().splitlines()[-1], "-ur")
        match = re.search(r"Recovery ID: ([0-9-]+)", result.stdout)
        return match.group(1) if match else None

    def test_existing_settings_and_rollback(self):
        self.prefs.write_text("6500 4750\n")
        self.legacy.write_text("6000 5000\n")
        self.invoke("preflight")
        self.assertFalse(self.state.exists())
        key = self.invoke("upgrade")
        self.assertEqual(contents(self.live), contents(self.src))
        self.assertEqual(self.prefs.read_text(), "6500 4750\n")
        self.assertEqual(contents(self.base / "SportHUD-backups" / key / "SportHUD"), self.before)
        self.prefs.write_text("6000 5000 7 0 80 1\n")
        self.invoke("rollback", key)
        self.assertEqual(contents(self.live), self.before)
        self.assertEqual(self.prefs.read_text(), "6500 4750\n")
        self.assertEqual(self.legacy.read_text(), "6000 5000\n")

    def test_legacy_only_and_rollback(self):
        self.legacy.write_text("6000 4750\n")
        key = self.invoke("upgrade")
        self.assertEqual(self.prefs.read_bytes(), self.legacy.read_bytes())
        self.invoke("rollback", key)
        self.assertFalse(self.prefs.exists())
        self.assertEqual(self.legacy.read_text(), "6000 4750\n")

    def test_clean_install_and_remove(self):
        key = self.invoke("remove")
        self.assertFalse(self.live.exists())
        self.invoke("install")
        self.assertEqual(contents(self.live), contents(self.src))
        self.invoke("rollback", key)
        self.assertEqual(contents(self.live), self.before)

    def test_active_video_and_old_worker_block_before_write(self):
        for name in (
            "/opt/aa/kombi-player --service",
            "/opt/hmi/ID5/data/ro/Plugins/SportHUD/sport-hud --supervise",
        ):
            self.env["PLAYER"] = "123 " + name
            self.invoke("upgrade", ok=False)
        self.env.pop("PLAYER")
        self.marker.write_text("123")
        self.invoke("upgrade", ok=False)
        self.assertFalse(self.state.exists())
        self.assertEqual(self.marker.read_text(), "123")

    def test_unexpected_files_and_libraries_block_before_write(self):
        self.invoke("install", ok=False)
        self.invoke("rollback", "../Plugins", ok=False)
        (self.live / "unexpected").write_text("keep")
        self.invoke("upgrade", ok=False)
        (self.live / "unexpected").unlink()
        self.env["CHECK_RESULT"] = "1"
        self.invoke("upgrade", ok=False)
        self.assertFalse(self.state.exists())

    def test_failed_stage(self):
        self.stub("cp", 'case "$1" in */sport-hud) exit 2;; esac; exec /bin/cp "$@"')
        self.invoke("upgrade", ok=False)
        self.assertEqual(contents(self.live), self.before)
        self.assertEqual(self.state.read_text().splitlines(), ["-uw", "-ur"])

    def test_interrupted_swap(self):
        self.stub(
            "mv",
            '''case "$1" in */new) kill -TERM "$PPID"; exit 1;; esac
exec /bin/mv "$@"''',
        )
        self.invoke("upgrade", ok=False)
        self.assertEqual(contents(self.live), self.before)
        self.assertEqual(self.state.read_text().splitlines(), ["-uw", "-ur"])

    def test_failed_readback_recovers(self):
        self.stub(
            "diff",
            '''case "$3" in */Plugins/SportHUD/sport-hud) exit 1;; esac
exec /usr/bin/diff "$@"''',
        )
        self.invoke("upgrade", ok=False)
        self.assertEqual(contents(self.live), self.before)
        self.assertEqual(self.state.read_text().splitlines(), ["-uw", "-ur"])

    def test_multiline_connector_without_tr(self):
        self.assertIsNone(shutil.which("tr", path=self.env["PATH"]))
        factory = self.base / "PluginsCoded" / "Example"
        factory.mkdir(parents=True)
        manifest = factory / "Example.manifest"
        template = "<plugin>\r\n  <id>\r\n\t{}  \r\n  </id>\r\n</plugin>"
        manifest.write_text(template.format(200))
        self.invoke("preflight")
        manifest.write_text(template.format(221))
        for action in ("preflight", "upgrade"):
            self.invoke(action, ok=False, error="Connector 221 is in use")
        self.assertFalse(self.state.exists())
        self.assertEqual(contents(self.live), self.before)

    def test_conflict_blocks_before_first_write(self):
        for suffix, conflict in [
            ("manifest", "<id>221</id>"),
            ("xml", '<app entryButtonFocusID="32759"/>'),
        ]:
            path = self.aa / ("NbtAad." + suffix)
            path.write_text(conflict)
            self.invoke("preflight", ok=False)
            self.invoke("upgrade", ok=False)
            self.assertFalse(self.state.exists())
            path.unlink()

    def test_removal_after_firmware_change(self):
        self.env["CHECK_RESULT"] = "1"
        self.invoke("preflight", ok=False)
        self.invoke("remove")
        self.assertFalse(self.live.exists())

    def test_unrelated_manifest_blocked(self):
        f = self.live / "SportHUD.manifest"
        f.write_text(f.read_text().replace("210", "250"))
        self.invoke("upgrade", ok=False)
        self.assertFalse(self.state.exists())

    def test_missing_checker(self):
        (self.kit / "hud-check").unlink()
        self.invoke("preflight", ok=False)
        self.invoke("upgrade", ok=False)
        self.assertFalse(self.state.exists())

    def test_version_label_is_diagnostic_only(self):
        (self.base / "version.txt").write_text("new build with the same checked libraries")
        self.invoke("preflight")
        self.assertFalse(self.state.exists())

    def test_legacy_connector_rollback_refuses_conflict(self):
        (self.aa / "NbtAad.manifest").write_text("<id>210</id>")
        key = self.invoke("upgrade")
        self.assertEqual(contents(self.live), contents(self.src))
        self.invoke("rollback", key, ok=False)
        self.assertEqual(contents(self.live), contents(self.src))
        self.assertEqual(self.state.read_text().splitlines(), ["-uw", "-ur"])
