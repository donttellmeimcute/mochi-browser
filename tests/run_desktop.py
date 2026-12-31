"""Start an isolated, loopback-only WebView2 test. No configured user profile is opened."""
from collections import defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parents[1]
HTML = """<!doctype html><html lang="es"><head><meta charset="utf-8"><title>_PAGE_</title></head>
<body><nav>omitir este menú</nav>
<article><h1>Flores de primavera</h1>
<p>La mañana empieza con una taza de té, pan de leche &amp; fresas.</p>
<p>Al abrir la ventana, los pétalos del jardín llenan el aire de color.</p>
<blockquote>Un paseo entre las flores</blockquote>
<ol><li>Elegir un sendero</li><li>Escuchar a los pájaros</li></ol>
<script src="/ordinary.js?v=_VISIT_"></script>
<script src="http://_OTHER_/ads/creative.js?v=_VISIT_"></script>
<img src="http://_OTHER_/tracking/pixel.gif?v=_VISIT_" alt="">
<script>
function snapshot(){
  const c=document.createElement('canvas'); c.width=110; c.height=43;
  const g=c.getContext('2d'); g.fillStyle='rgb(180,80,101)'; g.fillRect(0,0,110,43);
  const a=g.getImageData(0,0,110,43).data;
  let bits=0, touched=0;
  for (let i=0;i<a.length;i+=4) {
    if (a[i]!==180||a[i+1]!==80||a[i+2]!==101) touched++;
    bits=(Math.imul(bits,31)+a[i]+a[i+1]*2+a[i+2]*3)|0;
  }
  return {bits,touched,length:c.toDataURL().length};
}
</script></article></body></html>"""

class Fixture(BaseHTTPRequestHandler):
    visits = []
    resources = defaultdict(list)

    def log_message(self, *args):
        pass

    def do_GET(self):
        p = urlsplit(self.path)
        content = b""
        mime = "text/plain"
        if p.path == "/watch":
            content = b"""<!doctype html><meta charset='utf-8'><title>Local player</title>
            <script>window.ytInitialPlayerResponse = {
              videoDetails:{videoId:'sample'}, playabilityStatus:{status:location.search.includes('restricted')?'ERROR':'OK'},
              adPlacements:[1], playerAds:[2], adSlots:[3], captions:['cc'], streamingData:{formats:['hd']}
            }</script><p>Local example only</p>"""
            mime = "text/html"
        elif p.path == "/signals":
            content = b"""<!doctype html><meta charset='utf-8'><title>Controls</title>
            <main>
              <div id=movie_player class=ad-showing><div class=ytp-ad-badge>Advertisement</div></div>
              <div role=dialog>Ad blockers can prevent playback</div>
              <ytd-ad-slot-renderer>Sponsored</ytd-ad-slot-renderer>
              <div data-a-target=video-player>
                <div data-a-target=video-ad-countdown>Ad 1 of 2</div>
              </div>
              <div data-a-target=stream-display-ad>Sidebar</div>
              <div data-a-target=channel-offline-content>Offline</div>
            </main>"""
            mime = "text/html"
        elif p.path in ("/first", "/second"):
            self.visits.append(p.path)
            other = "localhost" if self.headers["Host"].startswith("127.0.0.1") else "127.0.0.1"
            content = HTML.replace("_OTHER_", f"{other}:{self.server.server_port}").replace("_VISIT_", str(len(self.visits))).replace(
                "_PAGE_", "Fresa" if p.path == "/first" else "Durazno").encode()
            mime = "text/html"
        else:
            if p.query.startswith("v="):
                self.resources[int(p.query[2:])].append(p.path)
            if p.path == "/ordinary.js":
                content, mime = b"window.ordinary = true;", "application/javascript"
            elif p.path == "/ads/creative.js":
                content, mime = b"/* test asset */", "application/javascript"
            elif p.path.endswith(".gif"):
                mime = "image/gif"
        self.send_response(200)
        self.send_header("Content-Type", mime+"; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def main():
    exe = (BASE / "build" / "qa" / "MochiQA.exe") if len(sys.argv) == 1 else Path(sys.argv[1]).resolve()
    directory = Path(tempfile.mkdtemp(prefix="mochi-qa-", dir=BASE / "build"))
    print("QA", directory, flush=True)
    log = directory / "qa.log"
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            command = [str(exe), str(directory), str(server.server_port)]
            run = subprocess.run(command, cwd=exe.parent, timeout=420)
            if run.returncode == 0 and log.exists() and "DONE" in log.read_text(encoding="utf8"):
                run = subprocess.run(command + ["relaunch"], cwd=exe.parent, timeout=180)
        finally:
            server.shutdown()
            if log.exists():
                print(log.read_text(encoding="utf8"), flush=True)
            print("Origin requests", dict(Fixture.resources), flush=True)
    if run.returncode or not log.exists() or "RELAUNCHED" not in log.read_text(encoding="utf8"):
        sys.exit(f"Browser QA failed: {run.returncode}")
    control = "/ordinary.js"
    blocked = {"/ads/creative.js", "/tracking/pixel.gif"}
    for visit in [1, 3, len(Fixture.visits)]:
        assert control in Fixture.resources[visit], "missing control request"
        assert blocked.isdisjoint(Fixture.resources[visit]), "blocked request reached origin"
    assert blocked.issubset(Fixture.resources[2]), "allow switch did not work"
    fingerprint = json.loads((directory / "session.txt").read_text(encoding="utf8"))
    assert 0 < fingerprint["touched"] < 110*43//2
    next_session = json.loads((directory / "next.txt").read_text(encoding="utf8"))
    assert 0 < next_session["touched"] < 110*43//2 and next_session["bits"] != fingerprint["bits"]
    print("PASS: network filtering, exception, private profile, reader, restart and session controls")


if __name__ == "__main__":
    main()
