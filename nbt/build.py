"""Build the F10 resources on the host, or a parked bench kit with NBTFoundry or QNX SDP."""
import argparse
import hashlib
import os
import re
import shutil
import struct
import sys
import subprocess
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "standalone"
APP = "F10SportHUD"
BUILD = ROOT / "build" / "f10"
REF = "5901f8ab0b8003be440c535c5c7e2a608d59cdee"
FOUNDRY_REF = "caadfcc544a709521a93025c240606fb6064f2c4"
LIBS = ("libAppFramework.A.so", "libCoreFramework.A.so")
HANDLERS = {21, 22, 23, 24, 25, 26, 29, 60, 62, 63, 64, 65, 67, 68, 69}


def resources(out):
    out.mkdir(parents=True, exist_ok=True)
    manifest = ET.parse(BASE / "SportHUD.manifest")
    manifest.find("name").text = APP
    manifest.find("file").text = "{pluginDir}/lib" + APP + ".so"
    for tag in manifest.find("config/parameters"):
        tag.text = tag.text.replace("{pluginDir}", "/fs/ram3/f10-sport-hud-slot").replace("SportHUD", APP)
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


def foundry(vendor, transport, loader, plugin, worker):
    # Imported only from the pinned git archive, never a moving branch.
    sys.path.insert(0, str(vendor / "scripts"))
    from foundry.target import HMI, SHARED, Target
    target = Target(os.environ["NBT_TOOLCHAIN"], BUILD / "stubs")
    cxx = [target.bin/"clang++", *target.cxx, "-O1", "-Wall", "-std=gnu++11",
           "-fno-exceptions", "-fno-rtti", "-I" + str(transport)]

    def compile_cpp(src, name, *flags):
        obj = BUILD / (name + ".o")
        subprocess.run([*cxx, *flags, "-c", src, "-o", obj], check=True)
        return obj

    bootstrap = compile_cpp(ROOT/"nbt/loader.cpp", "loader", "-fPIC")
    subprocess.run([target.bin/"ld.lld", *SHARED, "-z", "defs", bootstrap,
                    "-L"+str(target.qnx/"lib"), "-lc", "-o", loader], check=True)
    menu = compile_cpp(ROOT/"nbt/plugin.cpp", "plugin")
    subprocess.run(target.plugin_link(menu, plugin), check=True)
    objects = [compile_cpp(ROOT/"nbt/worker.cpp", "worker", "-DF10_MOST"),
               compile_cpp(transport/"dsi_client.cpp", "dsi"),
               compile_cpp(transport/"most/client.cpp", "most")]
    subprocess.run([target.bin/"ld.lld", *target.ld, *objects, "-lm", *target.libs, "-o", worker], check=True)
    # Only the first stage exports BMW's entry point. The private menu
    # descriptor has the same ABI and a distinct symbol to avoid interposition.
    for lib, name, deps in [(loader,"pluginAppInfo",["libc.so.3"]), (plugin,"f10MenuV1",HMI)]:
        target.verify(lib)
        dynamic = subprocess.check_output(["readelf","-Wd",lib],text=True)
        if re.findall(r"NEEDED.*?\[(.*?)\]", dynamic) != deps:
            raise ValueError("Unexpected dependencies for "+lib.name)
        syms = subprocess.check_output(["readelf","-W","--dyn-syms",lib],text=True)
        if not re.search(r"\s20\s+OBJECT\s+GLOBAL\s+DEFAULT\s+\d+\s+"+name+"$", syms, re.M):
            raise ValueError("Bad descriptor for "+lib.name)
    target.verify(worker)
    return target


def build(args):
    ref = args.reference.resolve()
    files = ["src/android_auto/knob/ref", "NOTICE.md", "LICENSE", "LICENSE-GPL-3.0.txt"]
    # Export pristine transport sources only. Never compile a modified checkout.
    vendor = BUILD / "vendor"
    vendor.mkdir(parents=True, exist_ok=True)
    archive = BUILD / "transport.zip"
    revision = FOUNDRY_REF if args.foundry else REF
    extra = ["scripts/foundry"] if args.foundry else []
    subprocess.run(["git","-C",str(ref),"archive","--format=zip","-o",str(archive),revision,*files,*extra],check=True)
    with zipfile.ZipFile(archive) as z:
        z.extractall(vendor)
    transport = vendor / files[0]
    if args.link_check:
        subprocess.run([os.getenv("CXX","c++"),"-std=gnu++11","-DF10_MOST","-I"+str(transport),
                        "nbt/worker.cpp",str(transport/"dsi_client.cpp"),str(transport/"most/client.cpp"),
                        "-pthread","-ldl","-o",str(BUILD/"link-check")],check=True,cwd=ROOT)
        return
    loader = BUILD/("lib"+APP+".so")
    plugin = BUILD/("lib"+APP+"Main.so")
    worker = BUILD/"f10-display"
    target = None
    if args.foundry:
        target = foundry(vendor, transport, loader, plugin, worker)
    else:
        libs = args.hmi.resolve()
        for lib in LIBS:
            verify_x86(libs/lib,3)
        qcc = shutil.which("qcc")
        if not qcc:
            raise SystemExit("Run in a licensed QNX 6.5 SDP shell with qcc on PATH.")
        common = ["-O1","-Wall","-D_QNX_SOURCE","-Wc,-std=gnu++0x"]
        subprocess.run([qcc,"-V4.4.2,gcc_ntox86_cpp-ne",*common,"-shared","-fPIC","-fno-rtti","-fno-exceptions",
                        "-Wl,-z,defs","nbt/loader.cpp","-o",str(loader)],check=True,cwd=ROOT)
        subprocess.run([qcc,"-V4.4.2,gcc_ntox86_cpp-ne",*common,"-shared","-fPIC","-fno-rtti","-fno-exceptions",
                        "-Wl,-z,defs","nbt/plugin.cpp","-L"+str(libs),"-lAppFramework.A","-lCoreFramework.A",
                        "-o",str(plugin)],check=True,cwd=ROOT)
        subprocess.run([qcc,"-V4.4.2,gcc_ntox86_cpp","-lang-c++",*common,"-DF10_MOST","-I"+str(transport),
                        "nbt/worker.cpp",str(transport/"dsi_client.cpp"),str(transport/"most/client.cpp"),
                        "-lm","-o",str(worker)],check=True,cwd=ROOT)
    verify_x86(loader,3)
    verify_x86(plugin,3)
    verify_x86(worker,2)
    for lib in (loader,plugin):
        symbols = subprocess.check_output(["nm" if target else "ntox86-nm","-D",str(lib)],text=True)
        expected = [" D pluginAppInfo"] if lib==loader else [" D f10MenuV1", " T f10BindHeartbeatV1"]
        if not all(symbol in symbols for symbol in expected):
            raise ValueError("Missing recovery export in "+lib.name)
    filename = "F10SportHUD-foundry-park-bench.zip" if target else "F10SportHUD-park-bench.zip"
    output = ROOT / "dist" / filename
    output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        sums = []
        def payload(f, folder):
            name = folder+"/"+f.name
            z.write(f,name)
            sums.append(hashlib.sha256(f.read_bytes()).hexdigest()+"  "+name+"\n")
        for f in [loader, BUILD/(APP+".manifest")]:
            payload(f,APP)
        for f in [plugin,worker]+[BUILD/(APP+s) for s in (".xml","_ALL_Images.zip","_ALL_Texts.zip")]:
            payload(f,"slot")
        z.writestr("SHA256SUMS","".join(sums))
        z.write(ROOT/"nbt/stage.py","stage.py")
        for name in files[1:]:
            z.write(vendor/name,"notices/transport/"+name)
        for name in ("LICENSE.md","NOTICE.md","nbt/README.md"):
            z.write(ROOT/name,Path(name).name)
        if target:
            commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
            target.notices(z, commit)
    with zipfile.ZipFile(output) as z:
        if z.testzip() or {x for x in z.namelist() if ".so" in x} != {APP + "/" + loader.name, "slot/" + plugin.name}:
            raise ValueError("Unexpected package contents")
        if not z.getinfo("slot/" + worker.name).external_attr >> 16 & 0o111:
            raise ValueError("Worker lost executable mode")
        if target:
            with tempfile.TemporaryDirectory() as tmp:
                package, rw = Path(tmp)/"kit", Path(tmp)/"rw"
                z.extractall(package)
                rw.mkdir()
                subprocess.run([sys.executable,package/"stage.py","--offline-rw",rw],check=True)
                slot = rw/(APP+"RT")/"slot-a"
                manifest = ET.parse(rw/"Plugins"/APP/(APP+".manifest"))
                expected = {"/fs/ram3/f10-sport-hud-slot/"+APP+suffix
                            for suffix in (".xml","_ALL_Images.zip","_ALL_Texts.zip")}
                if ({tag.text for tag in manifest.find("config/parameters")} != expected or
                        manifest.findtext("file") != "{pluginDir}/"+loader.name or
                        not os.access(slot/worker.name,os.X_OK) or (slot/"health").read_bytes()!=b"N"):
                    raise ValueError("Invalid staged package")
    print(output)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference",type=Path,default=ROOT.parent/"nbt-aacp")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--foundry", action="store_true", help="Build the standalone x86 package on Linux")
    mode.add_argument("--hmi",type=Path,help="Original NBT HMI library directory for the parked QNX build")
    mode.add_argument("--link-check",action="store_true",help="Only link the transport on Linux")
    args=parser.parse_args()
    resources(BUILD)
    if args.foundry or args.hmi or args.link_check:
        build(args)
