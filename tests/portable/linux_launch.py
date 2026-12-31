"""Exercise the delivered Linux launcher, including its executable bit and paths."""
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

from fixture import Handler


def check(launcher):
    with tempfile.TemporaryDirectory(prefix="mochi launch ") as home:
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            worker = threading.Thread(target=server.serve_forever, daemon=True)
            worker.start()
            url = "http://127.0.0.1:%d/home" % server.server_port
            env = dict(os.environ, XDG_CONFIG_HOME=home+"/config", XDG_CACHE_HOME=home+"/cache",
                       XDG_DATA_HOME=home+"/data")
            process = subprocess.Popen([str(launcher), url], cwd=home, env=env)
            try:
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    if process.poll() is not None:
                        raise RuntimeError("Mochi stopped before displaying its page")
                    windows = subprocess.run(["xdotool", "search", "--all", "--onlyvisible",
                        "--pid", str(process.pid), "--name", "Filtro activo.*Mochi"],
                        capture_output=True, text=True, timeout=5)
                    if windows.returncode == 0 and windows.stdout.strip():
                        break
                    time.sleep(.25)
                else:
                    raise TimeoutError("No window with the expected page title")
                with Handler.mutex:
                    served = dict(Handler.hits)
                if served.get("/ok.js", 0) < 1 or set(served) != {"/ok.js"}:
                    raise AssertionError(served)
                if not (Path(home)/"cache/mochi-browser/rules").is_dir():
                    raise AssertionError("The launcher did not use XDG_CACHE_HOME")
                print("PASS", launcher, "visible, normal script delivered, pixel and ad blocked")
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait(timeout=5)
                server.shutdown()
                worker.join(timeout=5)


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(strict=True))
