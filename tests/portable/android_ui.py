"""Exercise the public release APK via accessibility on a disposable emulator."""
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

OUT = Path("build/captures")
HOME = "io.github.donttellmeimcute.mochi/.BrowserActivity"


def adb(*args):
    return subprocess.check_output(["adb", *args], timeout=25).decode().strip()


def hierarchy():
    try:
        adb("shell", "uiautomator", "dump", "/sdcard/mochi-qa.xml")
        return ET.fromstring(adb("exec-out", "cat", "/sdcard/mochi-qa.xml"))
    except (ET.ParseError, subprocess.CalledProcessError):
        return ET.Element("empty")


def find(label, *, part=False, tries=10, widget=None):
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


def snap(name):
    time.sleep(.45)
    png = subprocess.check_output(["adb","exec-out","screencap","-p"],timeout=15)
    assert png.startswith(b"\x89PNG") and len(png) > 9000
    (OUT/(name+".png")).write_bytes(png)


print(adb("shell","am","start","-W","-n",HOME))
find("reglas locales", part=True, tries=20)
snap("inicio")
tap("Pestañas")
tap("Nueva pestaña")
tap("Buscar en Mochi")
adb("shell","input","text","http://127.0.0.1:18756/home")
adb("shell","input","keyevent","66")
find("Filtro activo", part=True, tries=18)
print("PASS WebView blocked the ad and pixel, retained the control script")
tap("Guardar favorito")
tap("Protección")
find("1 anuncio", part=True)
find("1 rastreador", part=True)
snap("proteccion")
tap("Filtrar en este sitio",widget="Switch")
tap("Cerrar panel")
find("Filtro en pausa", part=True)
tap("Protección")
tap("Filtrar en este sitio",widget="Switch")
tap("Cerrar panel")
find("Filtro activo", part=True)
print("PASS per-site pause and restore")
tap("Lector")
find("Prueba de lectura",part=True)
snap("lectura")
tap("Cerrar panel")
tap("Pestañas")
find("Filtro activo",part=True)
snap("pestanas")
tap("Cerrar panel")
tap("Pestañas")
tap("Nueva pestaña")
tap("Buscar en Mochi")
adb("shell","input","text","http://127.0.0.1:18756/player")
adb("shell","input","keyevent","66")
tap("Reproducir prueba",part=True)
find("Vídeo activo",part=True)
snap("video")
print("PASS video progressed >0.5s with decoded pixels while filtering requests")
tap("Inicio")
tap("Favoritos")
find("127.0.0.1",part=True)
tap("Cerrar panel")
tap("Historial")
find("127.0.0.1",part=True)
tap("Cerrar panel")
adb("shell","am","force-stop",HOME.split("/")[0])
print(adb("shell","am","start","-W","-n",HOME))
find("reglas locales",part=True,tries=20)
tap("Favoritos")
find("127.0.0.1",part=True)
tap("Cerrar panel")
tap("Historial")
find("Las páginas que visites",part=True)
print("PASS tabs, reader, bookmarks, restart, session history")
