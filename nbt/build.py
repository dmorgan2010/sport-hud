"""Build the F10 resources on the host, or the bench kit in a licensed QNX environment."""
import argparse
import os
import shutil
import struct
import subprocess
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "standalone"
APP = "F10SportHUD"
BUILD = ROOT / "build" / "f10"
REF = "5901f8ab0b8003be440c535c5c7e2a608d59cdee"
LIBS = ("libAppFramework.A.so", "libCoreFramework.A.so")
HANDLERS = {21, 22, 23, 24, 25, 26, 29, 60, 62, 63, 64, 65, 67, 68, 69}


def resources(out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = ET.parse(BASE / "SportHUD.manifest")
    manifest.find("name").text = APP
    manifest.find("file").text = "{pluginDir}/lib" + APP + ".so"
    for tag in manifest.find("config/parameters"):
        tag.text = tag.text.replace("SportHUD", APP)
    manifest.write(out / (APP + ".manifest"), encoding="UTF-8", xml_declaration=True)
    xml = ET.parse(BASE / "SportHUD.xml")
    app = xml.find("pluginApp")
    app.attrib = dict(applicationType="Multimedia", applicationWeight="200", text="Sport HUD")
    entry = app.find("entryButton")
    entry.attrib.pop("imageModel")
    for node in list(entry):
        entry.remove(node)
    for parent in app.iter():
        for node in list(parent):
            # No per-app RGB or dimming control verified on the NBT palette.
            if node.get("id") in {"4","27","28","82","83","117","118"} or node.tag in {"synonyms","comment"}:
                parent.remove(node)
    for node in app.iter("textIdModel"):
        node.set("preinst", "false")
    for node in app.iter("raDataModel"):
        node.attrib.pop("modelType", None)
    for page in app.iter("hmiState"):
        if page.get("id") != "10":
            page.set("parentId", "10")
    app.find(".//button[@id='17']").set("text", "Check car data")
    app.find(".//button[@id='12']").set("text", "Start HUD (Park)")
    ids = [x.get("id") for x in app.iter() if "id" in x.attrib]
    if len(ids) != len(set(ids)) or {int(x.get("id")) for x in app.iter("raAction")} != HANDLERS:
        raise ValueError("Action list or duplicate model ID")
    for node in app.iter():
        for key in ("target","action","model","textModel","parentId"):
            if key in node.attrib and node.get(key) not in ids:
                raise ValueError("Unresolved reference: " + key)
    xml.write(out / (APP + ".xml"), encoding="UTF-8", xml_declaration=True)
    english = dict(line.split("=",1) for line in (BASE/"en-US.txt").read_text().splitlines() if "=" in line)
    english.update({"2":"Start HUD (Park)", "11":"Classic", "16":"Shift", "22":"M View", "23":"Check car data"})
    keys = sorted({int(x.get("textId")) for x in app.iter("textIdModel")})
    with zipfile.ZipFile(out/(APP+"_ALL_Texts.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        for language in ("de","de-DE","en-US","en-UK","es-US","es-ES","fr-FR","fr-CA","it","pt","ru"):
            z.writestr(language+".txt", "100000="+language+"\n"+"".join(f"{k}={english[str(k)]}\n" for k in keys))
    with zipfile.ZipFile(out/(APP+"_ALL_Images.zip"), "w"):
        pass


def verify_x86(path, kind):
    header = path.read_bytes()[:20]
    if len(header)!=20 or header[:6]!=b"\x7fELF\x01\x01" or struct.unpack_from("<HH",header,16)!=(kind,3):
        raise ValueError(f"Expected 32-bit little endian x86 ELF type {kind} at {path}")


def build(args):
    ref = args.reference.resolve()
    files = ["src/android_auto/knob/ref", "NOTICE.md", "LICENSE", "LICENSE-GPL-3.0.txt"]
    # Export pristine transport sources only. Never compile a modified checkout.
    vendor = BUILD / "vendor"
    vendor.mkdir(parents=True, exist_ok=True)
    archive = BUILD / "transport.zip"
    subprocess.run(["git","-C",str(ref),"archive","--format=zip","-o",str(archive),REF,*files],check=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(vendor)
    transport = vendor / files[0]
    if args.link_check:
        subprocess.run([os.getenv("CXX","c++"),"-std=gnu++11","-DF10_MOST","-I"+str(transport),
                        "nbt/worker.cpp",str(transport/"dsi_client.cpp"),str(transport/"most/client.cpp"),
                        "-pthread","-ldl","-o",str(BUILD/"link-check")],check=True,cwd=ROOT)
        return
    libs = args.hmi.resolve()
    for lib in LIBS:
        verify_x86(libs/lib,3)
    qcc = shutil.which("qcc")
    if not qcc:
        raise SystemExit("Run in a licensed QNX 6.5 SDP shell with qcc on PATH.")
    plugin = BUILD/("lib"+APP+".so")
    worker = BUILD/"f10-display"
    common = ["-O1","-Wall","-D_QNX_SOURCE","-Wc,-std=gnu++0x"]
    subprocess.run([qcc,"-V4.4.2,gcc_ntox86_cpp-ne",*common,"-shared","-fPIC","-fno-rtti","-fno-exceptions",
                    "-Wl,-z,defs","nbt/plugin.cpp","-L"+str(libs),"-lAppFramework.A","-lCoreFramework.A",
                    "-o",str(plugin)],check=True,cwd=ROOT)
    subprocess.run([qcc,"-V4.4.2,gcc_ntox86_cpp","-lang-c++",*common,"-DF10_MOST","-I"+str(transport),
                    "nbt/worker.cpp",str(transport/"dsi_client.cpp"),str(transport/"most/client.cpp"),
                    "-lm","-o",str(worker)],check=True,cwd=ROOT)
    verify_x86(plugin,3)
    verify_x86(worker,2)
    symbols = subprocess.check_output(["ntox86-nm","-D",str(plugin)],text=True)
    if " D pluginAppInfo" not in symbols:
        raise ValueError("Missing pluginAppInfo")
    output = ROOT / "dist" / "F10SportHUD-park-bench.zip"
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        for f in [plugin,worker]+[BUILD/(APP+s) for s in (".xml",".manifest","_ALL_Images.zip","_ALL_Texts.zip")]:
            z.write(f,APP+"/"+f.name)
        for name in files[1:]:
            z.write(vendor/name,"notices/transport/"+name)
        for name in ("LICENSE.md","NOTICE.md","nbt/README.md"):
            z.write(ROOT/name,Path(name).name)
    print(output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference",type=Path,default=ROOT.parent/"nbt-aacp")
    parser.add_argument("--hmi",type=Path,help="Original NBT HMI library directory for the parked QNX build")
    parser.add_argument("--link-check",action="store_true",help="Only link the transport on Linux")
    args=parser.parse_args()
    resources(BUILD)
    if args.hmi or args.link_check:
        build(args)
