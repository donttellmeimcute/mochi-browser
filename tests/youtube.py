"""Opt-in public YouTube playback smoke test. Never runs in the offline test suite."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

base = Path(__file__).resolve().parents[1]
exe = (base / "build/qa/MochiQA.exe") if len(sys.argv) == 1 else Path(sys.argv[1]).resolve()
folder = Path(tempfile.mkdtemp(prefix="mochi-youtube-", dir=base / "build"))
print(folder, flush=True)
result = subprocess.run([str(exe), str(folder), "0", "youtube"], cwd=exe.parent, timeout=1800)
print((folder / "qa.log").read_text(encoding="utf8", errors="replace"), flush=True)
if not (folder / "video.json").exists():
    sys.exit("No diagnostic result.")
reports = json.loads((folder / "video.json").read_text(encoding="utf8"))
if (len(reports) != 5 or len({r["tab"] for r in reports}) != 1 or
        any(not r["started"] or not r["finished"] or r["warned"] or r["sawAd"] or
            r["consent"] or r["error"] for r in reports)):
    sys.exit("Inconclusive or failed video test. Review the output before claiming success.")
print("PASS: 5 clips completed in one tab without observed ad UI or enforcement prompts")
sys.exit(result.returncode)
