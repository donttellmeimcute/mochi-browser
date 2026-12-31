"""Run the same loopback HLS test with a private Windows QA profile."""
from pathlib import Path
from http.server import ThreadingHTTPServer
import json
import subprocess
import sys
import tempfile
import threading

from fixture import Handler, live

BASE = Path(__file__).resolve().parents[2]


def main(executable):
    if not live or not live.library:
        sys.exit("Set MOCHI_STREAM_DIR and prepare the HLS segments and hls.js first.")
    exe = Path(executable).resolve(strict=True)
    if exe.name != "MochiQA.exe":
        sys.exit("Use the QA executable built by tools/desktop.ps1 -QA.")
    folder = Path(tempfile.mkdtemp(prefix="mochi-hls-",dir=BASE/"build"))
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        worker = threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            run = subprocess.run([str(exe),str(folder),str(server.server_port),"local-hls"],
                                 cwd=exe.parent,timeout=110)
        finally:
            server.shutdown()
            worker.join(timeout=5)
            path = folder/"qa.log"
            log = path.read_text(encoding="utf-8") if path.exists() else ""
            print(log)
    if run.returncode or not live.result or "HLS PASSED" not in log:
        sys.exit("No proof of HLS playback")
    output = folder/"hls.json"
    output.write_text(json.dumps(live.result,indent=2)+"\n",encoding="utf-8")
    print("PASS local HLS with ad and tracker blocked", output.relative_to(BASE))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv)>1 else BASE/"build/qa/MochiQA.exe")
