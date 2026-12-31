"""Launch the complete Linux client with disposable profiles in Xvfb."""
from pathlib import Path
import sys
import tempfile
from http.server import ThreadingHTTPServer
from fixture import Handler, live
import threading
import traceback
import time

sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from mochi import Browser, Gtk, Gdk, GLib, WK
from protected_media import MediaAccess


class Fixture(Handler):
    visits = []

    def do_GET(self):
        self.visits.append(self.path)
        if self.path != '/page':
            return super().do_GET()
        self.send_response(200)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write("<title>Fresa</title><article><h1>Mochi</h1><p>Prueba de lectura</p></article>".encode())


class Scenario:
    failed = True
    def __init__(self,folder,port):
        self.home = Path(folder)
        self.server = f"http://127.0.0.1:{port}/page"
        self.target = Path(sys.argv[2]).resolve()
        self.target.mkdir(exist_ok=True,parents=True)
        self.start = time.monotonic()
        self.app = Browser(self.home/"profile", self.home/"cache")
        self.actions = self.check()
        # PyGObject otherwise only logs exceptions from event handlers.
        def failed(exc_type, value, stack):
            traceback.print_exception(exc_type, value, stack)
            self.failed=True
            Gtk.main_quit()
        sys.excepthook=failed
        GLib.timeout_add(120,self.step)

    def step(self):
        try:
            if time.monotonic()-self.start>110:
                raise TimeoutError("The UI scenario did not finish")
            next(self.actions)
            return True
        except StopIteration:
            self.failed = False
        except Exception:
            traceback.print_exc()
        self.app.destroy()
        return False

    def snap(self, name):
        win = self.app.get_window()
        Gdk.pixbuf_get_from_window(win,0,0,win.get_width(),win.get_height()).savev(
            str(self.target/(name+".png")),"png",[],[])

    def check(self):
        app = self.app
        assert app.stack.get_visible_child_name()=="home" and app.search.get_visible() and app.context.is_ephemeral()
        print("Interactive home after creating native window",round(time.monotonic()-self.start,3),flush=True)
        yield
        app.send("new")
        yield
        assert app.active==2
        app.search.set_text(self.server)
        app.search.emit("activate")
        yield
        print("Waiting for first load",flush=True)
        while app.tab["loading"]:
            if app.filters.error:
                raise ValueError(app.filters.error)
            yield
        assert app.tab["address"]==self.server and app.active in app.views
        assert app.context.is_ephemeral() and app.filters.ready and "/page" in Fixture.visits
        assert app.views[app.active].get_title()=="Fresa"
        app.send("switch",ident=1)
        yield
        assert "reglas" in app.summary.get_label()
        self.snap("inicio")
        app.send("switch",ident=2)
        app.send("star")
        assert len(app.prefs["bookmarks"])==1
        app.send("panel","privacy")
        while app.toast.get_visible(): yield
        yield
        self.snap("proteccion")
        app.send("toggle","site")
        assert app.prefs["paused"]==["127.0.0.1"]
        yield
        app.send("toggle","site")
        yield
        assert app.prefs["paused"]==[]
        app.send("panel")
        while app.tab["loading"]: yield
        print("Opening reader",flush=True)
        app.send("read")
        while app.sheet["name"]!="reader": yield
        assert any("Prueba" in b["text"] for b in app.article)
        while app.toast.get_visible(): yield
        yield
        self.snap("lectura")
        app.send("close")
        assert app.active==1
        print("Reopening tab",flush=True)
        app.send("restore")
        while app.tab["loading"]: yield
        assert app.active==3 and app.tab["address"]==self.server
        app.send("panel","settings")
        app.send("provider","brave")
        assert app.prefs["provider"]=="brave"
        app.send("panel","history")
        assert len(app.state["history"])==1
        app.send("new")
        app.resize(770,570)
        for _ in range(3): yield
        while app.toast.get_visible(): yield
        self.snap("compacta")
        assert app.stack.get_visible_child_name()=="home"
        print("PASS Linux UI: private tab, filter startup, menu, persistence, history, reader and restore")
        page = self.server.replace("/page", "/player")
        app.send("go",page)
        web = app.views[app.active]
        while app.tab["loading"] or not web.get_title(): yield
        assert web.get_title()=="Prueba multimedia",web.get_title()
        web.evaluate_javascript("document.getElementById('go').click(); true",-1,None,None,None,None)
        end = time.monotonic()+20
        while web.get_title()!="Vídeo activo" and time.monotonic()<end: yield
        assert web.get_title()=="Vídeo activo", (web.get_title(),Fixture.visits[-8:])
        if live:
            assert "/video/live.m3u8" in Fixture.visits and len(live.playlists)>=2
            assert len(live.segments)>=3, live.segments
            print("PASS HLS: moving window, decoded video and requests")
        else:
            assert "/video/clip.mp4" in Fixture.visits
        assert "/ok.js" in Fixture.visits
        assert "/ads/creative.js" not in Fixture.visits and "/tracking/pixel.gif" not in Fixture.visits
        print("PASS video progressed >0.5s with decoded pixels while filtering requests")
        if live:
            return
        app.resize(980,820)
        app.send("go",self.server.replace("/page","/twitch-break?manual"))
        web = app.views[app.active]
        while app.tab["loading"] or web.get_title()!="Pausa local": yield
        web.evaluate_javascript("document.querySelector('header button').click(); true",-1,None,None,None,None)
        end = time.monotonic()+32
        while web.get_title() not in ("Directo protegido","Error de pausa") and time.monotonic()<end: yield
        if web.get_title()!="Directo protegido":
            web.evaluate_javascript("document.title='Diagnóstico · '+document.getElementById('state').textContent; true",
                                    -1,None,None,None,None)
            for _ in range(4): yield
        self.snap("pausa-twitch")
        assert web.get_title()=="Directo protegido", (web.get_title(),Fixture.visits[-8:])
        print("PASS Twitch simulated breaks, audio and video restored",flush=True)
        # Exercise real GTK settings with a synthetic origin, then revoke it.
        # No origin, certificate, module, key or license is installed.
        other = WK.Settings.new()
        policy = MediaAccess(other)
        site = "https://video.example.org"
        supports = policy.choose(site,site+"/v")
        assert policy.scope == (site if supports else None)
        assert not web.media_access.scope and not web.media_access.committed
        policy.navigate(self.server)
        assert not policy.scope
        assert not web.media_access.choose(site,self.server)
        print("PASS temporary media switch isolated, HTTP origin rejected",flush=True)
        print("WebKitGTK EME setting",supports,"key system request",
              hasattr(WK,"MediaKeySystemPermissionRequest"),"name getter",
              hasattr(WK,"media_key_system_permission_get_name") or
              hasattr(getattr(WK,"MediaKeySystemPermissionRequest",None),"get_name"),flush=True)
        # For the loopback EME capability probe, expose the API if compiled in.
        # The app still denies CDM access for HTTP. The real permission handler
        # remains installed and the probe refuses identifiers and persistence.
        if supports:
            web.get_settings().set_enable_encrypted_media(True)
        app.send("go",self.server.replace("/page","/eme"))
        web = app.views[app.active]
        while app.tab["loading"] or web.get_title()!="EME completado": yield
        for _ in range(3): yield
        self.snap("eme")
        assert not web.media_access.scope
        web.media_access.reset()
        print("PASS WebKitGTK EME capabilities queried without keys or licenses")


with tempfile.TemporaryDirectory(prefix="mochi-ui-") as folder:
    with ThreadingHTTPServer(("127.0.0.1",0),Fixture) as local:
        threading.Thread(target=local.serve_forever,daemon=True).start()
        try:
            run=Scenario(folder,local.server_port)
            Gtk.main()
            if run.failed:
                sys.exit("Scenario failed")
        finally:
            local.shutdown()
