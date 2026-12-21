"""Verify the standalone menu and distribution boundary without BMW files."""

import io
from pathlib import Path
import tempfile
import unittest
from xml.etree import ElementTree
import zipfile

from tools import package, standalone


class StandaloneTest(unittest.TestCase):
    def test_six_layouts_and_commands(self):
        files = standalone.resources()
        app = ElementTree.fromstring(files["SportHUD/SportHUD.xml"])
        manifest = ElementTree.fromstring(files["SportHUD/SportHUD.manifest"])
        self.assertEqual(manifest.findtext(".//pluginAppConnector/id"), "221")
        self.assertEqual(app.find("pluginApp").get("entryButtonFocusID"), "32759")
        actions = {node.get("id") for node in app.findall(".//raAction")}
        self.assertEqual(actions, set("21 22 23 24 25 26 27 28 29 60 62 63 64 65 67 68 69".split()))
        self.assertEqual(app.find(".//button[@action='69']").get("text"), "Test HUD link")
        buttons = app.findall(".//hmiState[@id='70']/components/button")
        choices = package.settings(package.ROOT / "src/settings.inc")[0].split("|")[-1].split(",")
        names = [button.get("text") for button in buttons]
        self.assertEqual([name.lower().replace(" ", "-") for name in names], choices)
        self.assertEqual([int(b.get("action")) for b in buttons], [60, 62, 63, 64, 65, 67])
        models = {n.get("id"): n.get("textId") for n in app.findall(".//textIdModel")}
        with zipfile.ZipFile(io.BytesIO(files["SportHUD/SportHUD_ALL_Texts.zip"])) as z:
            self.assertEqual(sorted(z.namelist()), ["de-DE.txt", "en-UK.txt", "en-US.txt"])
            for name in z.namelist():
                lines = z.read(name).decode().splitlines()
                text = dict(line.split("=", 1) for line in lines)
                self.assertEqual(len(lines), len(text))
                self.assertEqual(set(text), set(models.values()) | {"100000"})
                self.assertEqual(
                    [text[models[b.get("model")]].split("/")[0].strip() for b in buttons], names
                )

    def test_kit_excludes_local_material(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            for name, kind, marker in [
                ("sport-hud", 2, b"HUD_CHECK"),
                ("hud-check", 2, b"libcrypto.so.2"),
                ("libSportHUD.so", 3, b"pluginAppInfo"),
            ]:
                data = bytearray(64)
                data[:6] = b"\x7fELF\x01\x01"
                data[16:20] = bytes([kind, 0, 40, 0])
                (folder / name).write_bytes(data + marker)
            for name in ("app", "probe", "support.log", "libscreen.so", "test.pem", "settings"):
                (folder / name).write_text("local")
            kit = standalone.package(folder, folder, "1.0.2")
            with zipfile.ZipFile(kit) as z:
                self.assertEqual(
                    set(z.namelist()),
                    set(standalone.resources())
                    | standalone.EXECUTABLES
                    | {"LICENSE.md", "README.md", "NOTICE.md"},
                )
                for f in z.infolist():
                    self.assertFalse(f.extra or f.comment)
                    self.assertEqual(
                        bool((f.external_attr >> 16) & 0o100), f.filename in standalone.EXECUTABLES
                    )
            with self.assertRaises(FileExistsError):
                standalone.package(folder, folder, "1.0.2")
            (folder / "sport-hud").write_bytes(b"bad")
            with self.assertRaises(ValueError):
                standalone.package(folder, folder, "1.0.3")
