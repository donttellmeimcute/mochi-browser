"""Exercise the public release APK via accessibility on a disposable emulator."""
from pathlib import Path
import json
import os
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from urllib.request import urlopen

OUT = Path("build/captures")
timings = []
HOME = "io.github.donttellmeimcute.mochi/.BrowserActivity"


def adb(*args):
    return subprocess.check_output(["adb", *args], timeout=25).decode().strip()


def counts(expect_paused):
    with urlopen("http://127.0.0.1:18756/checks",timeout=5) as r:
        totals = json.load(r)
    assert totals.get("attempts_served",0)==0, totals
    assert totals.get("/ads/creative.js",0) == totals.get("/tracking/pixel.gif",0) == int(expect_paused), totals
    assert totals.get("/ok.js",0) > 0, totals
    print("Server totals", totals, flush=True)


launcher_waits = 0


def hierarchy():
    global launcher_waits
    try:
        adb("shell", "uiautomator", "dump", "/sdcard/mochi-qa.xml")
        tree = ET.fromstring(adb("exec-out", "cat", "/sdcard/mochi-qa.xml"))
        nodes = [node.attrib for node in tree.iter("node") if node.get("package")=="android"]
        # On a freshly booted VM, the launcher can still be starting. Only handle
        # the system's Pixel Launcher prompt, never an error from our application.
        disposable = (os.environ.get("MOCHI_DISPOSABLE_AVD")=="1" and
                      os.environ.get("ANDROID_SERIAL")=="emulator-5582")
        if disposable and launcher_waits < 4 and any(
                n.get("text")=="Pixel Launcher isn't responding" for n in nodes):
            choice = "Wait" if launcher_waits==0 else "Close app"
            for n in nodes:
                if n.get("text")==choice:
                    x,y,w,h = [int(i) for i in re.findall(r"\d+",n["bounds"])]
                    launcher_waits += 1
                    print("Disposable Pixel Launcher prompt",choice,flush=True)
                    adb("shell","input","tap",str((x+w)//2),str((y+h)//2))
                    time.sleep(3)
                    return ET.Element("waiting")
        return tree
    except (ET.ParseError, subprocess.CalledProcessError):
        return ET.Element("empty")


def find(label, *, part=False, tries=10, widget=None, focused=False, exclude_page=False):
    seen = []
    for _ in range(tries):
        seen = []
        for node in hierarchy().iter("node"):
            a = node.attrib
            text, desc = a.get("text", ""), a.get("content-desc", "")
            if desc or text:
                seen.append((desc or text)[:50])
            if widget and not a["class"].endswith(widget):
                continue
            if exclude_page and a["class"] == "android.webkit.WebView":
                continue
            if focused and a.get("focused")!="true":
                continue
            if (part and (label in text or label in desc)) or label in (desc, text):
                coords = [int(n) for n in re.findall(r"\d+", a["bounds"])]
                if len(coords) == 4 and coords[2] > coords[0] and coords[3] > coords[1]:
                    return (coords[0]+coords[2])//2, (coords[1]+coords[3])//2
        time.sleep(.35)
    raise AssertionError((label, seen[:38]))


def tap(label, **kw):
    x,y = find(label, **kw)
    adb("shell","input","tap",str(x),str(y))
    time.sleep(.35)


def tap_fixture(label, path, title):
    try:
        tap(label, part=True, tries=3, exclude_page=True)
        return
    except AssertionError:
        pass
    # The HTML server for this disposable emulator reserves a strip at the
    # top for a single real control. Never target a different page or app.
    assert os.environ.get("MOCHI_DISPOSABLE_AVD")=="1" and os.environ.get("ANDROID_SERIAL")=="emulator-5582"
    root = hierarchy()
    url = "http://127.0.0.1:18756/" + path
    package = HOME.split("/")[0]
    nodes = [n for n in root.iter("node") if n.get("package")==package]
    assert any(n.get("text")==url and n.get("content-desc")=="Dirección" for n in nodes), path
    views = [n for n in nodes if n.get("class")=="android.webkit.WebView"
             and title in (n.get("text"),n.get("content-desc"))]
    assert len(views)==1, (path,title)
    left,top,right,bottom = map(int,re.findall(r"\d+",views[0].get("bounds")))
    assert right-left==1080 and bottom-top>1200
    adb("shell","input","tap",str((left+right)//2),str(top+round(.1*(right-left))))
    print("Used the single visible fixture control at",path,flush=True)
    time.sleep(.35)


def snap(name):
    time.sleep(.45)
    png = subprocess.check_output(["adb","exec-out","screencap","-p"],timeout=15)
    assert png.startswith(b"\x89PNG") and len(png) > 9000
    (OUT/(name+".png")).write_bytes(png)


def exercise_find():
    tap("Ajustes")
    try:
        tap("Buscar en la página",tries=2)
    except AssertionError:
        # The settings sheet scrolls on smaller endpoints.
        bounds = re.findall(r"(\d+)x(\d+)", adb("shell","wm","size"))[-1]
        w, h = map(int,bounds)
        adb("shell","input","swipe",str(w//2),str(h*3//4),str(w//2),str(h*2//5),"550")
        tap("Buscar en la página")
    find("Texto a buscar",widget="EditText",focused=True)
    # Allow the system IME to finish attaching after a modal window closes.
    time.sleep(.5)
    adb("shell","input","text","lectura")
    find("lectura",widget="EditText",focused=True)
    adb("shell","input","keyevent","66")
    find("lectura",widget="EditText")
    tap("Siguiente")
    tap("Anterior")
    tap("Cerrar búsqueda")
    find("Filtro activo",part=True)


def launch(kind):
    output = adb("shell","am","start","-W","-n",HOME)
    print(kind,output,flush=True)
    assert "Status: ok" in output
    def field(name):
        result = re.search(name+r":\s*(\S+)",output)
        return result[1] if result else None
    timings.append({"case": kind, "launch_state":field("LaunchState"),
                    "total_ms":int(field("TotalTime")) if field("TotalTime") else None,
                    "wait_ms":int(field("WaitTime")) if field("WaitTime") else None})
    (OUT/"startup.json").write_text(json.dumps(timings,indent=2)+"\n",encoding="utf-8")


launch("install")
find("reglas locales", part=True, tries=20)
snap("inicio")
if os.environ.get("MOCHI_STREAM_DIR"):
    tap("Buscar en Mochi")
    adb("shell","input","text","http://127.0.0.1:18756/player")
    tap("Ir")
    tap_fixture("Reproducir prueba","player","Prueba multimedia")
    find("Vídeo activo",part=True,tries=14)
    snap("directo")
    counts(False)
    print("PASS HLS: moving window, decoded video and requests")
    raise SystemExit(0)
tap("Pestañas")
tap("Nueva pestaña")
tap("Buscar en Mochi")
adb("shell","input","text","http://127.0.0.1:18756/home")
adb("shell","input","keyevent","66")
find("Filtro activo", part=True, tries=18)
counts(False)
print("PASS WebView blocked the ad and pixel, retained the control script")
tap("Guardar favorito")
tap("Protección")
find("1 anuncio  ·  1 rastreador")
snap("proteccion")
tap("Filtrar en este sitio",widget="Switch")
tap("Cerrar panel")
find("Filtro en pausa", part=True)
counts(True)
tap("Protección")
find("0 anuncios  ·  0 rastreadores")
tap("Filtrar en este sitio",widget="Switch")
tap("Cerrar panel")
find("Filtro activo", part=True)
print("PASS per-site pause and restore")
counts(True)
exercise_find()
exercise_find()
print("PASS find controls opened, submitted and closed twice")
tap("Lector")
find("Prueba de lectura",part=True)
snap("lectura")
tap("Cerrar panel")
tap("Lector")
find("Prueba de lectura",part=True)
tap("Cerrar panel")
print("PASS first and repeated reader usage")
tap("Pestañas")
find("Filtro activo",part=True)
snap("pestanas")
tap("Cerrar panel")
for attempt, action in enumerate(("link", "reload", "link", "reload", "link")):
    if action == "link":
        if attempt:
            tap("Atrás")
            find("Filtro activo", part=True)
        tap_fixture("Contar solicitudes","home","Filtro activo")
    else:
        tap("Recargar")
    find("Primer intento bloqueado",part=True)
    tap("Protección")
    find("1 anuncio  ·  1 rastreador")
    tap("Cerrar panel")
    tap_fixture("Repetir solicitud","meter","Primer intento bloqueado")
    find("Segundo intento bloqueado",part=True)
    tap("Protección")
    find("2 anuncios  ·  1 rastreador")
    tap("Cerrar panel")
    counts(True)
    print("PASS counter", attempt + 1, action, "1 ad then 2, tracker once", flush=True)
print("PASS exactly one initial call and one retry per page, tracker once, no attempts reached the server")
tap("Pestañas")
tap("Nueva pestaña")
tap("Buscar en Mochi")
adb("shell","input","text","http://127.0.0.1:18756/player")
tap("Ir")
tap_fixture("Reproducir prueba","player","Prueba multimedia")
find("Vídeo activo",part=True)
snap("video")
counts(True)
print("PASS video progressed >0.5s with decoded pixels while filtering requests")
tap("Inicio")
tap("Favoritos")
find("127.0.0.1",part=True)
tap("Cerrar panel")
tap("Historial")
find("127.0.0.1",part=True)
tap("Cerrar panel")
adb("shell","am","force-stop",HOME.split("/")[0])
launch("restart")
find("reglas locales",part=True,tries=20)
tap("Favoritos")
find("127.0.0.1",part=True)
tap("Cerrar panel")
tap("Historial")
find("Las páginas que visites",part=True)
tap("Cerrar panel")
print("PASS tabs, reader, bookmarks, restart, session history", flush=True)
for _ in range(3):
    adb("shell","input","keyevent","KEYCODE_HOME")
    time.sleep(1)
    launch("return")
    find("reglas locales",part=True)
for _ in range(2):
    adb("shell","am","force-stop",HOME.split("/")[0])
    time.sleep(1)
    launch("restart")
    find("reglas locales",part=True,tries=20)
print("Android startup", json.dumps(timings))

# Pause the first site. Its local 302 target must still get normal filtering.
tap("Buscar en Mochi")
adb("shell","input","text","http://127.0.0.1:18756/redirect-test")
tap("Ir")
find("Cambiar de sitio", part=True)
tap("Protección")
find("Bloqueos en 127.0.0.1")
tap("Filtrar en este sitio", widget="Switch")
tap("Cerrar panel")
tap_fixture("Cambiar de sitio","redirect-test","Cambiar de sitio")
find("Primer intento bloqueado", part=True)
tap("Protección")
find("Bloqueos en localhost")
find("1 anuncio  ·  1 rastreador")
snap("redireccion")
tap("Cerrar panel")
counts(True)
tap("Atrás")
find("Cambiar de sitio", part=True)
tap("Protección")
find("Bloqueos en 127.0.0.1")
tap("Filtrar en este sitio", widget="Switch")
tap("Cerrar panel")
tap("Inicio")
print("PASS the redirected destination stayed protected despite the first site's exception", flush=True)

# Use opaque, synthetic pixels from a local page. Only the result label
# leaves WebView. The current tab must honor the user's opt-out as well.
provider = adb("shell", "dumpsys", "webviewupdate")
version = re.search(r"Current WebView package .*?: \(([\w.]+), ([\d.]+)\)", provider)
if version:
    print("WebView", version[1], version[2], flush=True)
legacy = bool(version and version[2].split(".")[0]=="83")
enabled_label = "Canvas activo al finalizar" if legacy else "Canvas separado por origen"
disabled_label = "Canvas sin variación al finalizar" if legacy else "Canvas sin variación"
tap("Buscar en Mochi")
adb("shell","input","text","http://127.0.0.1:18756/graphics"+("?legacy" if legacy else ""))
tap("Ir")
find(enabled_label, part=True, tries=15)
snap("canvas")
tap("Protección")
tap("Variar la huella gráfica", widget="Switch")
tap("Cerrar panel")
find(disabled_label, part=True, tries=12)
snap("canvas-desactivado")
tap("Protección")
tap("Variar la huella gráfica", widget="Switch")
tap("Cerrar panel")
find(enabled_label, part=True, tries=15)
counts(True)
if legacy:
    print("LIMITED Canvas on WebView 83, top-level checks after load only", flush=True)
else:
    print("PASS Canvas: repeated pixels, crop, reload, different origins, opt-out and reactivation")

# Keep diagnostics independent from startup timings. A virtual device is not
# evidence of a physical Widevine L1 playback chain.
tap("Inicio")
tap("Ajustes")
tap("Vídeo protegido")
find("Volver a Ajustes")
for _ in range(10):
    levels = [n.get("text","") for n in hierarchy().iter("node")
              if n.get("text","").startswith("Widevine")]
    if levels:
        print("Local Android DRM capability", levels[0], flush=True)
        break
    time.sleep(.5)
else:
    raise AssertionError("The protected media panel did not finish")
snap("widevine")
tap("Volver a Ajustes")
tap("Cerrar panel")
tap("Buscar en Mochi")
adb("shell","input","text","http://127.0.0.1:18756/eme")
tap("Ir")
find("EME completado",part=True,tries=20)
for n in hierarchy().iter("node"):
    if n.get("text","").startswith("EME completado ·"):
        print("WebView probe",n.get("text"),flush=True)
snap("eme")
tap("Inicio")
tap("Buscar en Mochi")
adb("shell","input","text","http://127.0.0.1:18756/twitch-break?manual")
tap("Ir")
tap_fixture("Probar pausa","twitch-break?manual","Pausa local")
find("Directo protegido",part=True,tries=22)
snap("pausa-twitch")
counts(True)
print("PASS Twitch simulated labeled breaks, original audio and playback restored",flush=True)
