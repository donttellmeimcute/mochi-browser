"""Offline integration fixture for independent clients. Serves loopback only."""
from base64 import b64decode
from pathlib import Path
import os
import re
import json
from collections import Counter
from threading import Lock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

live = None
if os.environ.get("MOCHI_STREAM_DIR"):
    from live_stream import Feed
    live = Feed(os.environ["MOCHI_STREAM_DIR"])

PORT = 18756
PIXEL = b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")


class Handler(BaseHTTPRequestHandler):
    hits = Counter()
    mutex = Lock()

    def clip(self, head=False):
        # Safari typically starts with a two-byte probe before requesting playable data.
        self.media(Path(__file__).with_name("clip.mp4").read_bytes(),"video/mp4",head)

    def media(self, data, mime, head=False):
        n = len(data)
        start, end = 0, n-1
        partial = self.headers.get("Range")
        if partial:
            match = re.fullmatch(r"bytes=(\d+)-(\d*)", partial.strip())
            if not match or int(match[1]) >= n or (match[2] and int(match[1]) > int(match[2])):
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{n}")
                self.end_headers()
                return
            start = int(match[1])
            end = min(end, int(match[2])) if match[2] else end
        self.send_response(206 if partial else 200)
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{n}")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(end-start+1))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not head:
            self.wfile.write(data[start:end+1])

    def do_HEAD(self):
        if live and live.serve(self,head=True):
            return
        if self.path.startswith("/video/clip.mp4"):
            self.clip(head=True)
        else:
            self.send_error(404)

    def do_GET(self):
        if live and live.serve(self):
            return
        table = {
            "/ok.js": ("application/javascript", b"window.control = true;"),
            "/ads/creative.js": ("application/javascript", b"window.promo = true;"),
            "/tracking/pixel.gif": ("image/gif", PIXEL)
        }
        name = self.path.split("?")[0]
        if name == "/checks":
            with self.mutex:
                record = json.dumps(self.hits).encode("ascii")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(record)))
            self.end_headers()
            self.wfile.write(record)
            return
        if name in table:
            with self.mutex:
                self.hits[name] += 1
                if "?attempt=" in self.path:
                    self.hits["attempts_served"] += 1
        if name == "/video/clip.mp4":
            self.clip()
            return
        if name == "/to-meter":
            self.send_response(302)
            self.send_header("Location", f"http://localhost:{self.server.server_port}/meter")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if name == "/twitch-break":
            content = "text/html; charset=utf-8"
            data = Path(__file__).with_name("twitch-break.html").read_bytes()
            if self.path == "/twitch-break?manual":
                # A loopback fixture only. The shipped app never allows a local
                # page to masquerade as Twitch, including in debug builds.
                policy = (Path(__file__).resolve().parents[2]/"desktop/video.js").read_text(encoding="utf-8")
                policy = policy.replace("__COSMETIC_HOSTS__", '["www.twitch.tv","m.twitch.tv"]')
                data = re.sub(b"<header>.*?</header>",
                    b'<header><button type="button" style="font:18px system-ui;padding:12px">Probar pausa</button></header>',
                    data,count=1)
                startup = """<script>
                  const button = document.querySelector("header button");
                  button.onclick=()=>{
                    button.disabled=true;
                    window.testBreak(location=>{\n""" + policy + """\n});
                  };
                </script>"""
                data = data.replace(b"</html>",startup.encode()+b"</html>")
        elif name == "/eme":
            content = "text/html; charset=utf-8"
            data = Path(__file__).with_name("eme.html").read_bytes()
        elif name == "/silence.wav":
            import wave
            from io import BytesIO
            wave_data = BytesIO()
            with wave.open(wave_data, "wb") as sound:
                sound.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
                sound.writeframes(bytes(32000))
            content, data = "audio/wav", wave_data.getvalue()
        elif name == "/redirect-test":
            page = """<!doctype html><html lang="es"><meta charset="utf-8">
            <meta name="viewport" content="width=device-width,initial-scale=1">
            <title>Cambiar de sitio</title>
            <p style="margin:15%;font:18px system-ui"><a href="/to-meter">Cambiar de sitio</a></p></html>"""
            content, data = "text/html; charset=utf-8", page.encode()
        elif name == "/graphics":
            content, data = "text/html; charset=utf-8", Path(__file__).with_name("graphics.html").read_bytes()
        elif name == "/meter":
            # Request resources from JS explicitly to separate parser preloading
            # from a single attempt and from an intentional retry of one placement.
            page = f"""<!doctype html><html lang="es"><meta charset="utf-8">
            <meta name="viewport" content="width=device-width,initial-scale=1">
            <title>Contador</title><script src="/ok.js"></script>
            <style>body{{font:18px system-ui;margin:10%}}button{{font-size:18px;padding:12px}}</style>
            <p id="state">Midiendo</p><button id="again" disabled>Repetir solicitud</button>
            <script>
            const test = (kind, url) => new Promise(resolve => {{
              const item = document.createElement(kind);
              item.onload = () => resolve('loaded');
              item.onerror = () => resolve('blocked');
              // Keep both requests third-party after crossing the local 302.
              const peer = location.hostname === "localhost" ? "127.0.0.1" : "localhost";
              item.src = 'http://'+peer+':{self.server.server_port}'+url;
              document.body.appendChild(item);
            }});
            const ad = n => test('script','/ads/creative.js?attempt='+n);
            const report = text => document.getElementById('state').textContent = document.title = text;
            const button = document.getElementById('again');
            async function start() {{
              const one = await ad(1);
              const tracker = await test('img','/tracking/pixel.gif?attempt=1');
              if (window.control && !window.promo && one==='blocked' && tracker==='blocked') {{
                report('Primer intento bloqueado');
                button.disabled = false;
              }} else report('Se recibió un recurso');
            }}
            button.onclick = async () => {{
              button.disabled = true;
              const two = await ad(2);
              report(two==='blocked' && !window.promo ? 'Segundo intento bloqueado' : 'Se recibió el anuncio');
            }};
            window.addEventListener('load', start);
            </script></html>"""
            content, data = "text/html; charset=utf-8", page.encode()
        elif name == "/player":
            page = f"""<!doctype html><html lang="es"><meta charset="utf-8">
            <meta name="viewport" content="width=device-width,initial-scale=1">
            <title>Prueba multimedia</title>
            <script src="/ok.js"></script><script src="http://localhost:{self.server.server_port}/ads/creative.js"></script>
            <style>body{{margin:18px auto;text-align:center;max-width:600px;background:#fff6f9;color:#572f40;font:17px system-ui}}
            button{{padding:14px 22px;font-size:18px;background:#c92763;color:white;border:none;border-radius:28px}}
            video{{display:block;margin:25px auto;width:88%;border-radius:18px}}</style>
            <h1>Reproducción local</h1>
            <video muted playsinline preload="auto" id="test" src="/video/clip.mp4"></video>
            <button id="go">Reproducir prueba</button>
            <img id="pixel" alt="" src="http://localhost:{self.server.server_port}/tracking/pixel.gif">
            <p id="result">Listo para reproducir</p>
            <script>
            const video = document.getElementById('test'), result = document.getElementById('result');
            const show = value => result.textContent = document.title = value;
            function play() {{ video.muted = true; video.play().catch(() => show('Esperando interacción')); }}
            document.getElementById('go').onclick = play;
            video.addEventListener('error',() => show('Error de vídeo'));
            video.addEventListener('timeupdate',() => {{
              if (video.currentTime > .5 && video.videoWidth === 160 && video.videoHeight === 90) {{
                const canvas = document.createElement('canvas');
                canvas.width = 32; canvas.height = 18;
                const ctx = canvas.getContext('2d');
                ctx.drawImage(video,0,0,32,18);
                const pixels = ctx.getImageData(0,0,32,18).data;
                let red = 0, green = 0;
                for (let i=0;i<pixels.length;i+=4) {{
                  if (pixels[i] - pixels[i+1] > 90) red++;
                  if (pixels[i+1] - pixels[i] > 90) green++;
                }}
                if (red < 8 || green < 8) {{ show('Fotograma vacío'); return; }}
                const protectedVideo = window.control && !window.promo && !document.getElementById('pixel').naturalWidth;
                show(protectedVideo ? 'Vídeo activo' : 'Fallo de filtro');
              }}
            }});
            </script></html>"""
            content, data = "text/html; charset=utf-8", page.encode()
        elif name in ("/home", "/two"):
            page = f"""<!doctype html><html lang="es"><meta charset="utf-8">
            <meta name="viewport" content="width=device-width,initial-scale=1">
            <title>Fresa</title><style>body{{background:#fff9fa;color:#59273b;margin:10%;font:18px system-ui}}</style>
            <script src="/ok.js"></script>
            <article><h1>Un jardín de fresas</h1><p>Prueba de lectura de Mochi. 🍓</p>
            <p>Las plantas de fresa se pueden cultivar en macetas. La primera flor blanca da paso a una pequeña fruta verde.</p>
              </article>
              <script>window.addEventListener('load',async () => {{
                // On older WebViews the speculative loader may request a
                // parser-inserted script twice. Issue exactly one of each after
                // parsing and require both observable success/error callbacks.
                const request = (tag, url) => new Promise(resolve => {{
                  const item = document.createElement(tag);
                  item.onload = () => resolve(true);
                  item.onerror = () => resolve(false);
                  item.src = "http://localhost:{self.server.server_port}"+url;
                  document.body.appendChild(item);
                }});
                const creative = await request("script","/ads/creative.js");
                const pixel = await request("img","/tracking/pixel.gif");
                const ok = window.control && !window.promo && !creative && !pixel;
                const paused = window.control && window.promo && creative && pixel;
              document.title = ok ? 'Filtro activo' : paused ? 'Filtro en pausa' : 'Filtro incompleto';
              const result = document.createElement('p');
              result.textContent = document.title;
              document.body.appendChild(result);
              const meter = document.createElement('a');
              meter.href='/meter'; meter.textContent='Contar solicitudes'; document.body.appendChild(meter);
              const check = document.createElement('p');
              const graphics = document.createElement('a');
              graphics.href='/graphics'; graphics.textContent='Comprobar Canvas';
              check.appendChild(graphics); document.body.appendChild(check);
            }})</script></html>"""
            content, data = "text/html; charset=utf-8", page.encode()
        elif name in table:
            content, data = table[name]
        else:
            self.send_error(404)
            return
        if os.environ.get("MOCHI_DISPOSABLE_AVD")=="1" and name in (
                "/home","/meter","/redirect-test","/player","/twitch-break"):
            # On some emulator runs accessibility exposes the document title
            # but no descendants. Give the single test action a stable hit box
            # within the local viewport. The control still gets a real tap.
            style = b"""<style>
                body{padding-top:18vw!important}
                a[href='/meter'],a[href='/to-meter'],#again,#go,header button{
                  position:fixed!important;box-sizing:border-box!important;display:block!important;
                  left:5vw!important;top:3vw!important;width:90vw!important;height:14vw!important;
                  padding:0!important;margin:0!important;line-height:14vw!important;text-align:center;
                  background:#fff0f7;border:1px solid #ef9bbc;border-radius:1rem;z-index:20;
                }
                </style>"""
            data = data.replace(b"<title>",style+b"<title>",1)
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", content)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        server.serve_forever()
