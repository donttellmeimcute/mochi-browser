"""From launching a new Python process to first native paint and usable filters."""
from pathlib import Path
import json
import statistics
import subprocess
import sys
import tempfile
import time


def run_child(start, folder):
    sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
    from mochi import Browser, Gtk, GLib
    app = Browser(folder/"profile", folder/"cache")
    data = {}

    def elapsed():
        return round((time.monotonic_ns()-start)/1_000_000,1)

    def painted(clock):
        if app.search.get_mapped() and app.stack.get_visible_child_name() == "home":
            data.setdefault("first_paint_ms", elapsed())

    def poll():
        if app.filters.ready:
            data.setdefault("rules_ready_ms", elapsed())
        if app.filters.error or elapsed() > 60000 or len(data) == 2:
            app.destroy()
            return False
        return True

    clock = app.get_frame_clock()
    clock.connect_after("after-paint", painted)
    GLib.timeout_add(8, poll)
    Gtk.main()
    if len(data) != 2:
        raise RuntimeError("Missing startup milestone")
    print(json.dumps(data))


def benchmark():
    readings = []
    with tempfile.TemporaryDirectory(prefix="mochi-start-") as folder:
        for _ in range(8):
            start = time.monotonic_ns()
            output = subprocess.check_output(
                [sys.executable,"-B",__file__,sys.argv[1],str(start),folder], text=True,timeout=70)
            readings.append(json.loads(output))
    results = {
        "first_launch":readings[0],
        "restarts":readings[1:],
        "median_restart_ms":{key: statistics.median(row[key] for row in readings[1:]) for key in readings[0]},
    }
    print("GTK startup", json.dumps(results))
    Path(sys.argv[2]).write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) == 4:
        run_child(int(sys.argv[2]), Path(sys.argv[3]))
    else:
        benchmark()
