"""Offline integration fixture for independent clients. Serves loopback only."""
from base64 import b64decode
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 18756
PIXEL = b64decode("R0lGODlhAQABAIAAAAAAAP///ywAAAAAAQABAAACAUwAOw==")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        table = {
            "/ok.js": ("application/javascript", b"window.control = true;"),
            "/ads/creative.js": ("application/javascript", b"window.promo = true;"),
            "/tracking/pixel.gif": ("image/gif", PIXEL)
        }
        name = self.path.split("?")[0]
        if name in ("/home", "/two"):
            page = f"""<!doctype html><html lang="es"><meta charset="utf-8">
            <meta name="viewport" content="width=device-width,initial-scale=1">
            <title>Fresa</title><style>body{{background:#fff9fa;color:#59273b;margin:10%;font:18px system-ui}}</style>
            <script src="/ok.js"></script>
            <script src="http://localhost:{PORT}/ads/creative.js"></script>
            <article><h1>Un jardín de fresas</h1><p>Prueba de lectura de Mochi. 🍓</p>
            <p>Las plantas de fresa se pueden cultivar en macetas. La primera flor blanca da paso a una pequeña fruta verde.</p>
            </article><img id="pixel" alt="" src="http://localhost:{PORT}/tracking/pixel.gif">
            <script>window.addEventListener('load',() => {{
              const ok = window.control && !window.promo && !document.getElementById('pixel').naturalWidth;
              const paused = window.control && window.promo && document.getElementById('pixel').naturalWidth;
              document.title = ok ? 'Filtro activo' : paused ? 'Filtro en pausa' : 'Filtro incompleto';
              const result = document.createElement('p');
              result.textContent = document.title;
              document.body.appendChild(result);
            }})</script></html>"""
            content, data = "text/html; charset=utf-8", page.encode()
        elif name in table:
            content, data = table[name]
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", content)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as server:
        server.serve_forever()
