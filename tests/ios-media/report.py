"""Summarize the fixed, anonymous iPhone playback sample."""
import json
import os
from pathlib import Path
import sys


def validate(rows):
    if not rows or len(rows) > 15 or len({r["tab"] for r in rows}) != 1:
        raise ValueError("El informe no corresponde a una sola sesión de prueba")
    if len({(r["service"], r["key"]) for r in rows}) != len(rows):
        raise ValueError("Muestra repetida")
    counts = {"youtube": 0, "twitch": 0}
    for row in rows:
        if row["result"] != "complete":
            continue
        if row["width"] <= 0 or row["videoSamples"] < 2 or row["maxStall"] >= 5:
            raise ValueError("Faltan muestras de vídeo en una reproducción completa")
        if row["service"] == "youtube":
            if (not row["ended"] or row["maxInterval"] >= 3 or row["duration"] <= 0
                    or row["progress"] < row["duration"] * 0.85):
                raise ValueError("Falta el final del vídeo o no se pudo medir su avance")
        elif not row["live"] or row["progress"] < 25 or row["maxInterval"] >= 4:
            raise ValueError("No se pudo confirmar el directo")
        counts[row["service"]] += 1
    return counts


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if not path.is_file():
        sys.exit("No se recibió el informe de reproducción del simulador")
    rows = json.loads(path.read_text(encoding="utf-8"))
    counts = validate(rows)
    summary = [
        "## Comprobación pública de vídeo en iPhone",
        f"Se verificaron {counts['youtube']}/5 vídeos y {counts['twitch']}/10 directos.",
        "",
        "| Servicio | ID público | Resultado | Avance en segundos | Muestras de vídeo |",
        "| --- | --- | --- | ---: | ---: |",
    ]
    for row in rows:
        summary.append(f"| {row['service']} | {row['key']} | {row['result']} | "
                       f"{row['progress']:.2f} | {row['videoSamples']} |")
    summary.extend(["", "Una muestra sin reproducción queda sin verificar. La observación de la interfaz "
                    "no detecta necesariamente los anuncios que forman parte de la propia señal."])
    print("\n".join(summary))
    if output := os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(output, "a", encoding="utf-8") as f:
            f.write("\n".join(summary) + "\n")
    if counts != {"youtube": 5, "twitch": 10}:
        sys.exit("No se pudo verificar la serie completa de 15 reproducciones")
