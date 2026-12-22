"""Generate the offline layout viewer from the host renderer."""
import json
import subprocess
from pathlib import Path

out = Path("build/f10")
pages = {}
for line in subprocess.check_output(["build/f10-test", "preview"], text=True).splitlines():
    layout, rpm, top, gear, unit, *shapes = line.split("|")
    pages.setdefault(layout, []).append([top, gear, unit, shapes])
assert len(pages) == 6 and all(len(seq) == 61 for seq in pages.values())
html = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>F10 • Sport HUD preview</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#0c1016;color:white;font:16px/1.5 system-ui,sans-serif}
main{width:min(860px,93%);margin:4vh auto}small{letter-spacing:2px;color:#88cef7;font-size:12px}
h1{font-size:clamp(27px,5vw,44px);letter-spacing:-.04em;margin:4px 0 16px}
nav{display:flex;gap:7px;flex-wrap:wrap;margin:18px 0}
button{border:1px solid #38475d;border-radius:7px;padding:9px 14px;color:#d6e3f1;background:#161f2b;font:inherit}
button:hover{cursor:pointer;border-color:#93cfff}button[aria-pressed=true]{background:#a0dafa;color:#081322}
section{border-radius:14px;background:radial-gradient(ellipse at 50% 44%,#0d1c23,#000 76%);padding:8% 2%;border:1px solid #233142}
#display{width:95%;max-width:510px;margin:auto;text-align:center;color:#f1fff7;filter:drop-shadow(0 0 4px #cbfbe646);font:600 clamp(17px,4vw,30px)/1.5 monospace}
#fields{display:flex;align-items:center;justify-content:center;gap:9%}svg{width:41%;fill:currentColor}
#gear{font:600 clamp(58px,10vw,100px)/1 sans-serif}#unit{font-size:48%;letter-spacing:.1em}
label{display:flex;justify-content:space-between;margin-top:23px}output{color:#90d5ff;font-weight:650;font-variant-numeric:tabular-nums}
input{width:100%;accent-color:#90d5ff;margin:15px 0}p{color:#bac8d8}footer{font-size:14px;color:#9baabb;border-top:1px solid #273446;padding-top:14px}
</style>
<main><small>BMW F10 &nbsp; / &nbsp; ORIGINAL NBT &nbsp; / &nbsp; 6WA</small><h1>Sport HUD preview</h1>
<nav id="layouts" aria-label="Layouts"></nav>
<section><div id="display"><div id="topline"></div><div id="fields"><svg viewBox="31 26 58 50" id="art" role="img" aria-label="Gauge"></svg><div><div id="gear"></div><div id="unit"></div></div></div></div></section>
<label for="rpm">Engine speed <output id="speed"></output></label>
<input id="rpm" type="range" min="0" max="6000" value="4600" step="100">
<button id="toggle">Stop preview</button>
<p id="caption"></p>
<footer>Offline simulation from the C++ renderer. Gear and sensor readings are examples. The red band starts at 5,000 RPM. The BMW font, spacing, palette and gear codes still need confirmation on the F10. The native bench target only permits Park. No vehicle connection.</footer>
</main>
<script>
const pages=DATA, get=id=>document.getElementById(id);
const tips=['Arc and bar show progress toward 6,000 RPM.','The dot uses example lateral and longitudinal acceleration.','Upper bar shows RPM. Lower bar shows torque. Power is estimated.','Oil is the upper bar and engine temperature is the lower bar.','Each bar marks a fifth of the configured red band threshold.','The vertical marker shows the start of the red band.'];
let layout='Classic',active=true;
for(const name of Object.keys(pages)){
 const button=document.createElement('button');button.textContent=name;
 button.onclick=()=>{layout=name;draw()}; get('layouts').append(button);
}
function draw(){
 const rpm=Number(get('rpm').value), [top,number,unit,shapes]=pages[layout][rpm/100];
 for (const b of get('layouts').children) b.setAttribute('aria-pressed',b.textContent===layout);
 get('display').style.visibility=active?'visible':'hidden';
 get('toggle').textContent=active?'Stop preview':'Start preview';
 get('speed').textContent=rpm.toLocaleString('en-US')+' RPM';
 get('topline').textContent=top;get('gear').textContent=number;get('unit').textContent=unit;
 get('art').replaceChildren();
 for (const points of shapes) {
  const polygon=document.createElementNS('http://www.w3.org/2000/svg','polygon');
  polygon.setAttribute('points',points);get('art').append(polygon);
 }
 get('caption').textContent=tips[Object.keys(pages).indexOf(layout)];
}
get('toggle').onclick=()=>{active=!active;draw()};
get('rpm').oninput=draw;draw();
</script></html>"""
(out / "preview.html").write_text(html.replace("DATA",json.dumps(pages)),encoding="utf-8")
