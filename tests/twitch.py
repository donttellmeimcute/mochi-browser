"""Opt-in public live-stream QA with a new InPrivate profile and one tab."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

base = Path(__file__).resolve().parents[1]
options = argparse.ArgumentParser(description=__doc__)
options.add_argument("--exe", type=Path, default=base / "build/qa/MochiQA.exe")
options.add_argument("--count", type=int, default=10)
options.add_argument("--simulate-label", action="store_true",
                     help="After each complete observation, add a temporary local test label to the rendered player.")
options.add_argument("--seconds", type=int, default=30, help="30 to 600 one-second samples after playback starts")
options.add_argument("--channels", default=(
    "crittervision,wildlifecam,birdgardensofnaples,californiabirbs,theworldbirdsanctuary,"
    "wolfconservationcenter,dalscone,hoothouselivestream,alveus,city_cat_tv,"
    "hula_n_hoopsplace,furball_farm,kare4kittens,snakediscovery,shrimps247"))
args = options.parse_args()
if not 30 <= args.seconds <= 600:
    options.error("Expected between 30 and 600 seconds.")
names = list(dict.fromkeys(args.channels.lower().split(",")))
if not 1 <= args.count <= len(names) <= 24 or any(not re.fullmatch(r"[a-z0-9_]{3,25}",x) for x in names):
    options.error("Use 1–24 channel names, without URLs, and a valid count.")
exe = args.exe.resolve()
folder = Path(tempfile.mkdtemp(prefix="mochi-twitch-", dir=base / "build"))
print(folder, flush=True)
extra = ["simular-rotulo"] if args.simulate_label else []
result = subprocess.run([str(exe), str(folder), "0", "twitch", ",".join(names), str(args.count), str(args.seconds), *extra],
                        cwd=exe.parent, timeout=180+len(names)*(270+args.seconds))
if not (folder / "twitch.json").exists():
    print((folder/"qa.log").read_text(encoding="utf8",errors="replace"))
    sys.exit("No diagnostic result.")
reports = json.loads((folder / "twitch.json").read_text(encoding="utf8"))
for r in reports:
    print(f"{r['channel']}: {r['liveMarker'] or 'unverified'}, {r['advances']} advances, "
          f"{r['width']}x{r['height']}, {r['adSamples']} possible ad samples, "
          f"{r['protectedSamples']} covered and silent, {r['exposedSamples']} exposed, "
          f"{r['ads']} ad requests, {r['trackers']} tracker requests, "
          f"first live at {r['firstLive']} s, longest gap {r['maxSampleGap']} s. {r['error']}")
complete = [r for r in reports if r["complete"] and r["live"]]
if (len(complete) < args.count or len({r["tab"] for r in complete}) != 1 or
        any(r["exposedSamples"] or r["unexpectedCovers"] or r["protectedSamples"]!=r["adSamples"] or
            (r["live"] or r["adSamples"]) and not r["complete"] for r in reports)):
    sys.exit("Incomplete playback or possible ads. See the per-channel report.")
print(f"PASS: {len(complete)} live streams in one tab. "
      f"Protected ad samples: {sum(r['protectedSamples'] for r in reports)}. Exposed: 0.")
if args.simulate_label:
    for i in range(1, len(complete)+1):
        path = folder/f"probe-{i}.json"
        if not path.is_file():
            sys.exit(f"Missing synthetic label result {i}. See qa.log.")
        sample = json.loads(path.read_bytes())
        assert sample["synthetic"] and sample["ok"] and sample["checkedSamples"]>=10
        assert sample["directHits"]>=sample["checkedSamples"]
        assert sample["directHits"]+sample["dialogHits"] == sample["checkedSamples"]*5
        assert sample["frames"]>0 and sample["originallyMuted"]==sample["restoredMuted"]
        print(f"PASS: synthetic label {i}, separately from real ad counts",sample)
sys.exit(result.returncode)
