"""Small, single-threaded adapter to Mochi's native Blood engine."""
import ctypes as c
import json
import os
from pathlib import Path
import secrets
import tempfile

U = c.c_uint64
P = c.c_char_p
BASE = Path(__file__).resolve().parent
DATA = BASE / "resources"


def data(value):
    raw = value if isinstance(value, bytes) else value.encode("utf8")
    return raw, len(raw)


class Engine:
    def __init__(self, profile):
        self.directory = Path(profile)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.pref = self.directory / "preferencias.json"
        lib = self.lib = c.CDLL(str(BASE/"libmochi_core.so"))
        for name, (result,*argtypes) in {
            "open": (U,P,U), "close": (c.c_bool,U), "config": (U,U,P,U),
            "dispatch": (U,U,P,U), "read": (U,U,c.c_void_p,U),
            "reader": (U,U,P,U), "entities": (U,U,P,U), "web_url": (c.c_bool,P,U),
        }.items():
            f = getattr(lib,"mochi_"+name)
            f.restype, f.argtypes = result, argtypes
            f.errcheck = self.check
        self.handle = lib.mochi_open(*data((DATA/"suffixes.dat").read_bytes()))
        if not self.handle:
            raise RuntimeError("No se pudo iniciar el núcleo de Mochi.")
        if lib.mochi_entities(self.handle,*data((DATA/"html_entity_names.csv").read_bytes())) != 2231:
            raise ValueError("Faltan datos del lector.")
        if self.pref.is_file() and self.pref.stat().st_size <= 2_097_152:
            lib.mochi_config(self.handle,*data(self.pref.read_bytes()))
        self.scripts = {key:(DATA/(key+".js")).read_text(encoding="utf-8")
                        for key in ("privacy","placements","video")}
        self.hosts = json.loads((DATA/"hosts.json").read_text(encoding="utf-8"))
        self.seed = ",".join(str(secrets.randbits(32)) for _ in range(4))

    def check(self, result, func, arguments):
        if self.lib.blood_last_trap_code():
            raise RuntimeError("Fallo en " + func.__name__)
        return result

    def allowed(self, url):
        return bool(url) and len(url) <= 8192 and self.lib.mochi_web_url(*data(url))

    def take(self, n):
        if not 0 < n <= 16_777_216:
            raise ValueError("La respuesta del núcleo de Mochi no es válida.")
        raw = c.create_string_buffer(n)
        if self.lib.mochi_read(self.handle, raw, n) != n:
            raise RuntimeError("Respuesta incompleta de Mochi.")
        return json.loads(raw.raw)

    def event(self, cmd, value="", ident=0):
        request = json.dumps(dict(cmd=cmd, value=value or "", id=ident),ensure_ascii=False)
        return self.take(self.lib.mochi_dispatch(self.handle,*data(request)))

    def save(self, prefs):
        # The core sends preferences separately from history and tab state.
        raw = json.dumps(prefs,ensure_ascii=False).encode("utf8")
        if len(raw)>2_097_152:
            raise ValueError("Se alcanzó el límite del archivo de preferencias.")
        with tempfile.NamedTemporaryFile(dir=self.directory, delete=False) as temp:
            temp.write(raw)
            temp.flush()
            os.fsync(temp.fileno())
        os.replace(temp.name,self.pref)

    def read_article(self, markup):
        return self.take(self.lib.mochi_reader(self.handle,*data(markup[:1_000_000])))

    def script(self, prefs):
        pieces = []
        if prefs["fingerprint"]:
            pieces.append(self.scripts["privacy"].replace("__SESSION_WORDS__",self.seed))
        if prefs["ads"]:
            for script, names, key in (("placements","video","__VIDEO_HOSTS__"),
                                       ("video","cosmetic","__COSMETIC_HOSTS__")):
                hosts = [h for h in self.hosts[names] if h not in prefs["paused"]]
                pieces.append(self.scripts[script].replace(key, json.dumps(hosts)))
        return "\n".join(pieces)

    def close(self):
        if self.handle:
            self.lib.mochi_close(self.handle)
            self.handle = 0
