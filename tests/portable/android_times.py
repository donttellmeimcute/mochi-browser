"""One-off A/B timing in a newly created Google emulator. No phone access."""
import json
import os
import re
from statistics import median
import time


def elapsed(text):
    m = re.fullmatch(r"\+(?:(\d+)m)?(?:(\d+)s)?(?:(\d+)ms)?", text)
    if not m or text == "+":
        return None
    minutes, seconds, millis = (int(x or 0) for x in m.groups())
    return minutes * 60000 + seconds * 1000 + millis


def timing(adb, hierarchy, out):
    if not (os.environ.get("MOCHI_DISPOSABLE_AVD") == "1" and
            os.environ.get("GITHUB_ACTIONS") == "true" and
            os.environ.get("ANDROID_SERIAL") == "emulator-5582" and
            any(adb("shell","getprop",prop) == "1" for prop in ("ro.kernel.qemu","ro.boot.qemu"))):
        raise RuntimeError("Only for a disposable Actions emulator")
    origin = "io.github.donttellmeimcute.mochi"
    packages = {"stock":origin, "trial":origin+".trial"}
    records = []

    def full_time(package):
        # Android's ActivityMetricsLogger uses Log.i, which writes to main.
        log = adb("logcat","-b","main","-b","system","-d","-v","epoch","-e","Fully drawn")
        return next((line for line in reversed(log.splitlines()) if "Fully drawn " + package + "/" in line), "")

    def run(index, mode):
        package = packages[mode]
        adb("shell","am","force-stop",package)
        time.sleep(1)
        last = full_time(package)
        begin = time.monotonic()
        report = adb("shell","am","start","-W","-n",package+"/"+origin+".BrowserActivity")
        assert "Status: ok" in report and "Warning: Activity not started" not in report
        fields = dict(re.findall(r"^(\w+):\s*(\S+)", report, flags=re.M))
        assert fields.get("LaunchState","COLD") == "COLD", fields
        # Independently verify the label. UI polling is an upper bound only.
        for _ in range(24):
            if any(n.get("package") == package and "reglas locales" in n.get("text","")
                   for n in hierarchy().iter("node")):
                break
            time.sleep(.25)
        else:
            raise AssertionError("No se pudo confirmar la preparación de las reglas")
        observed = round((time.monotonic()-begin)*1000)
        line = full_time(package)
        drawn = elapsed(line.split()[-1]) if line and line != last else None
        record = {"iteration":index,"mode":mode,"total_ms":int(fields["TotalTime"]),
                  "wait_ms":int(fields["WaitTime"]),"fully_drawn_ms":drawn,"observed_upper_ms":observed}
        print("Timing",json.dumps(record),flush=True)
        records.append(record)
        (out/"comparison.json").write_text(json.dumps(records,indent=2)+"\n",encoding="utf8")

    for i in range(9):
        for mode in (["stock","trial"] if i%2 == 0 else ["trial","stock"]):
            run(i,mode)
    for mode in packages:
        rows = [r for r in records if r["mode"] == mode and r["iteration"] > 0]
        for key in ["total_ms","fully_drawn_ms"]:
            values = [r[key] for r in rows if r[key] is not None]
            print("Median",mode,key,median(values) if values else "unavailable",len(values),flush=True)
