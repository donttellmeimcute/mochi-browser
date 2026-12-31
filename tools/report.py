"""Render a local report from the curated, aggregate results in docs/pruebas."""
from html import escape
import json
from pathlib import Path
from statistics import median
from string import Template

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "pruebas"


def rows(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf8"))["results"]


def number(value, places=0):
    return f"{value:,.{places}f}".translate(str.maketrans(".,", ",."))


def total(data, field):
    return sum(row[field] for row in data)


def cell(text, wrap=False):
    return '<td' + (' class="name"' if wrap else '') + '>' + escape(str(text)) + '</td>'


def tr(*items):
    return "<tr>" + "".join(cell(item, i == 0) for i, item in enumerate(items)) + "</tr>\n"


def main():
    streams, repeat = rows("twitch"), rows("twitch-repeticion")[0]
    before, corrected, final = rows("youtube-inicial"), rows("youtube-corregido"), rows("youtube-final")
    starts = rows("inicio-publicado")
    if (len(streams) != 10 or len({r["channel"] for r in streams}) != 10
            or len({r["tab"] for r in streams}) != 1 or
            not all(r["complete"] and r["live"] and r["liveMarker"] and not r["error"] for r in streams)):
        raise ValueError("Review Twitch data before publication")
    if not all(len(group) == 5 and len({r["tab"] for r in group}) == 1 for group in [before, corrected, final]):
        raise ValueError("Incomplete session")
    if any([r["id"] for r in s] != [r["id"] for r in final] for s in [before, corrected]):
        raise ValueError("Different videos")
    if len(starts) < 2 or not all(0 < t["main"] <= t["interactive"] for t in starts):
        raise ValueError("Invalid timing samples")
    stream_rows = "".join(tr(r["channel"], str(r["height"])+"p", number(r["seconds"], 2),
                             r["maxStall"], r["adSamples"], r["ads"], r["trackers"]) for r in streams)
    yt_rows = "".join(tr(r["title"].removesuffix(" - YouTube"), number(r["duration"], 2),
                         "Sí" if r["finished"] else "No", r["samples"], "Sí" if r["sawAd"] else "No",
                         "Sí" if r["warned"] else "No", r["ads"]) for r in final)
    sessions = "".join(tr(name, total(batch, "finished"), number(total(batch,"samples")), total(batch, "sawAd"),
                          total(batch, "warned"), total(batch, "ads"))
                       for name, batch in [("Inicial", before), ("Tras el ajuste", corrected), ("Verificación final", final)])
    times = [s["interactive"] for s in starts]
    scale = max(500, *times)
    start_bars = "".join(
        f'<div class="run"><span>{i:02}</span><div class="track">'
        f'<div class="fill {"slow" if t >= 500 else ""}" style="width:{t*100/scale:.3f}%"></div>'
        f'<i style="left:{50000/scale:.2f}%"></i></div><b>{number(t,1)} ms</b></div>'
        for i, t in enumerate(times, 1))
    parameters = dict(
        stream_rows=stream_rows, streams_seconds=number(total(streams,"seconds"),2),
        streams_samples=total(streams,"samples"), streams_ads=total(streams,"ads"),
        streams_ad_signals=total(streams,"adSamples"), streams_trackers=total(streams,"trackers"),
        repeat_name=escape(repeat["channel"]), repeat_seconds=number(repeat["seconds"],2),
        repeat_frames=number(repeat["frames"]), repeat_dropped=repeat["dropped"],
        repeat_pauses=repeat["pausedSamples"], repeat_buffer=repeat["bufferingSamples"],
        yt_rows=yt_rows, sessions=sessions, yt_complete=total(final,"finished"),
        yt_time=number(total(final,"seconds"),3), yt_samples=number(total(final,"samples")),
        yt_indicators=total(final,"sawAd"), yt_warning=total(final,"warned"),
        start_bars=start_bars, fast=sum(t < 500 for t in times), runs=len(times),
        ms_median=number(median(times[1:]),2), first=number(times[0],2),
        first_main=number(starts[0]["main"],2))
    template = Template((ROOT/"tools/report-template.html").read_text(encoding="utf8"))
    path = ROOT / "docs" / "resultados.html"
    path.write_text(template.substitute(parameters), encoding="utf8", newline="\n")
    print("Report ready:", path)


if __name__ == "__main__":
    main()
