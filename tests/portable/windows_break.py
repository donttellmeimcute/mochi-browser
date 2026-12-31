"""Check a simulated ad break with local video and silence only, in Mochi's QA build."""
from pathlib import Path
from http.server import ThreadingHTTPServer
import json
import subprocess
import sys
import tempfile
import threading

from fixture import Handler

BASE = Path(__file__).resolve().parents[2]


def main(executable):
    exe = Path(executable).resolve(strict=True)
    if exe.name != "MochiQA.exe":
        sys.exit("Build with tools/desktop.ps1 -QA")
    folder = Path(tempfile.mkdtemp(prefix="mochi-break-",dir=BASE/"build"))
    print(folder.relative_to(BASE),flush=True)
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        worker = threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        try:
            run = subprocess.run([str(exe),str(folder),str(server.server_port),"local-break"],
                                 cwd=exe.parent,timeout=145)
        finally:
            server.shutdown()
            worker.join(timeout=5)
            log = folder/"qa.log"
            print(log.read_text(encoding="utf-8") if log.exists() else "Missing result")
    report = json.loads((folder/"break.json").read_text(encoding="utf8"))
    assert not run.returncode and report["ok"] and report["framesDuringBreak"]>0
    assert len(report["checks"])>=34 and len(report["checks"])==len(set(report["checks"]))
    assert "native Twitch live picture enlarged" in report["checks"]
    for name in ("pausa.png","secundario.png","directo.png"):
        assert (folder/name).stat().st_size>1024
    eme = json.loads((folder/"eme.json").read_text(encoding="utf8"))
    assert isinstance(eme["api"],bool)
    for key in ("hardware","standard"):
        assert eme[key] in ("compatible","no ofrecido","sin API","sin confirmar")
    print("PASS",len(report["checks"]),"Twitch checks with a local simulated break")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv)>1 else BASE/"build/qa/MochiQA.exe")
