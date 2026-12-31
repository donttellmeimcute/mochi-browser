"""Smoke-test the real WebKitGTK parser, rule cache and a loopback-only session."""
from pathlib import Path
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import time
import sys
import traceback
import gi
gi.require_version("Gtk","3.0")
gi.require_version("WebKit2","4.1")
from gi.repository import Gtk, WebKit2 as WK, GLib

sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
from engine import Engine
from filters import Filters


class Site(BaseHTTPRequestHandler):
    hits = []
    def do_GET(self):
        self.hits.append(self.path)
        if self.path.startswith("/home"):
            port = self.server.server_port
            payload = (f'<title>OK</title><script src="/ok.js"></script>'
                       f'<script src="http://localhost:{port}/ads/creative.js"></script>'
                       f'<img src="http://localhost:{port}/tracking/pixel.gif">')
            content = "text/html"
        else:
            payload, content = "/* test */", "application/javascript"
        self.send_response(200)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Type", content)
        self.end_headers()
        self.wfile.write(payload.encode())


class Test:
    failed = True
    step = 0
    def __init__(self, path, port):
        self.path = path
        self.engine = Engine(path)
        self.prefs = self.engine.event("sync")["state"]["prefs"]
        self.filters = Filters(path/"rules",self.changed)
        self.context = WK.WebContext.new_ephemeral()
        assert self.context.is_ephemeral()
        self.manager = WK.UserContentManager()
        self.web = WK.WebView(web_context=self.context, user_content_manager=self.manager)
        self.win = Gtk.Window()
        self.win.add(self.web)
        self.win.show_all()
        self.address = f"http://127.0.0.1:{port}/home"
        self.web.connect("load-changed",self.loaded)
        self.start = time.monotonic()
        self.filters.request(self.prefs)

    def changed(self):
        f = self.filters
        print("Rules",f.installed, f.total, round(time.monotonic()-self.start,2), flush=True)
        if f.error:
            print("WebKit rejected rules",f.error)
            Gtk.main_quit()
            return
        if not f.ready: return
        if self.step == 2:
            self.failed = False
            Gtk.main_quit()
            return
        self.manager.add_script(WK.UserScript.new(self.engine.script(self.prefs),
            WK.UserContentInjectedFrames.ALL_FRAMES,WK.UserScriptInjectionTime.START,None,None))
        self.navigate()

    def navigate(self):
        self.filters.apply(self.manager,self.step==1)
        Site.hits.clear()
        self.web.load_uri(self.address+f"?page={self.step}")

    def loaded(self, web, event):
        if event!=WK.LoadEvent.FINISHED:
            return
        try:
            assert "/ok.js" in Site.hits, Site.hits
            assert ("/ads/creative.js" in Site.hits) == bool(self.step), Site.hits
            assert ("/tracking/pixel.gif" in Site.hits) == bool(self.step), Site.hits
            self.step += 1
            if self.step == 1:
                self.navigate()
            else:
                print("PASS: localhost ad and tracker requests reached origin only with the exception")
                self.filters = Filters(self.path/"rules",self.changed)
                self.filters.request(self.prefs)
        except Exception:
            traceback.print_exc()
            Gtk.main_quit()

    def run(self):
        GLib.timeout_add_seconds(300,Gtk.main_quit)
        Gtk.main()
        self.win.destroy()
        self.engine.close()
        if self.failed:
            sys.exit("WebKit integration test failed or timed out")
        print("PASS: ephemeral WebKit session, all rule groups and cache")


with tempfile.TemporaryDirectory(prefix="mochi-gtk-") as folder:
    with ThreadingHTTPServer(("127.0.0.1",0),Site) as local:
        threading.Thread(target=local.serve_forever,daemon=True).start()
        try:
            Test(Path(folder), local.server_port).run()
        finally:
            local.shutdown()
