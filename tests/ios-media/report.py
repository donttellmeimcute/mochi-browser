"""Summarize the fixed, anonymous iPhone playback sample."""
import json
import os
from pathlib import Path
import sys


EXPECTED = {"youtube": 5, "twitch": 10}


def validate(rows, scope="both"):
    if scope not in ("both", *EXPECTED):
        raise ValueError("Serie desconocida")
    if not rows or len(rows) > 15 or len({r["tab"] for r in rows}) != 1:
        raise ValueError("El informe no corresponde a una sola sesión de prueba")
    if len({(r["service"], r["key"]) for r in rows}) != len(rows):
        raise ValueError("Muestra repetida")
    counts = {k: 0 for k in EXPECTED if scope in ("both", k)}
    for row in rows:
        if row["service"] not in counts:
            raise ValueError("Servicio fuera de la serie seleccionada")
        if row["result"] != "complete":
            continue
        if (row["width"] <= 0 or row["videoSamples"] < 2 or row["maxStall"] >= 5
                or max(row["frames"], row["presented"], row.get("decoded", 0)) < 2):
            raise ValueError("Faltan muestras de vídeo en una reproducción completa")
        if row["service"] == "youtube":
            if (not row["ended"] or row["maxInterval"] >= 3 or row["duration"] <= 0
                    or row["progress"] < row["duration"] * 0.85):
                raise ValueError("Falta el final del vídeo o no se pudo medir su avance")
        else:
            if "firstProgressAt" in row and (not 0 <= row["playerAt"] <= row["firstProgressAt"]
                                              or row["frameIncreases"] < 2):
                raise ValueError("No se pudo comprobar el arranque del reproductor")
            sliding = row["edgeUpdates"] >= 2 and 12 <= row["edgeAdvance"] <= 50 + row["liveSeconds"]
            stream = row["indefiniteSamples"] >= 10 and (sliding or row["currentSamples"] >= 10)
            if (not row["live"] or row["ended"] or row["maxInterval"] >= 4 or row["maxStall"] >= 5
                    or row["liveSeconds"] < 30 or row["liveProgress"] < 30
                    or row["liveSignals"] < 2 or row["liveFrameUpdates"] < 2
                    or row["leadProgress"] < 0 or row["timeToSignal"] < 0
                    or abs(row["leadProgress"] + row["liveProgress"] - row["progress"]) > 0.003
                    or (row["labelSamples"] < 2 and not stream)):
                raise ValueError("No se pudo confirmar el directo")
        counts[row["service"]] += 1
    return counts


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if not path.is_file():
        sys.exit("No se recibió el informe de reproducción del simulador")
    rows = json.loads(path.read_text(encoding="utf-8"))
    counts = validate(rows, os.environ.get("MOCHI_MEDIA_SCOPE", "both"))
    totals = [f"{n}/{EXPECTED[k]} en {k}" for k, n in counts.items()]
    summary = [
        "## Comprobación pública de vídeo en iPhone",
        "Reproducciones verificadas · " + " · ".join(totals),
        "",
        "| Servicio | ID público | Resultado | Avance total (s) | Después de confirmar el directo (s) | Muestras |",
        "| --- | --- | --- | ---: | ---: | ---: |",
    ]
    for row in rows:
        live = f"{row['liveProgress']:.2f}" if row["service"] == "twitch" else "—"
        summary.append(f"| {row['service']} | {row['key']} | {row['result']} | "
                       f"{row['progress']:.2f} | {live} | {row['videoSamples']} |")
    summary.extend(["", "Una muestra sin reproducción queda sin verificar. La observación de la interfaz "
                    "no detecta necesariamente los anuncios que forman parte de la propia señal."])
    print("\n".join(summary))
    if output := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(output, "a", encoding="utf-8") as f:
            f.write("\n".join(summary) + "\n")
    if any(count != EXPECTED[service] for service, count in counts.items()):
        sys.exit("No se pudo verificar la serie completa de reproducciones")
