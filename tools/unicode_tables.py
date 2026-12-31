"""Regenerate the compact IDNA validation table using Unicode 18.0.0 (Unicode License v3)."""
import argparse
import hashlib
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "DerivedBidiClass": "d9e23222522551348ea1ccfbb4f62efbf98982afb95840f8959c08ed992c5607",
    "DerivedJoiningType": "e2408ff2c92b175b0f7bf62c989bbb54c7b077528fe31f8d69b96fa09e7d61ed",
    "DerivedCombiningClass": "ef6b2611cfb660dba3f6b458b9eb4b05f44ed2417302ee7749d7f0f348793121",
}
URL = "https://www.unicode.org/Public/18.0.0/ucd/extracted/"
BIDI = {
    "L": 0, "Left_To_Right": 0, "R": 1, "Right_To_Left": 1, "AL": 1, "Arabic_Letter": 1,
    "AN": 2, "EN": 3, "NSM": 4, "ES": 5, "CS": 5, "ET": 5, "ON": 5, "BN": 5,
    "European_Terminator": 5,
}
JOIN = {"L": 1, "R": 2, "D": 3, "T": 4}


def properties(directory, name, classify):
    file = directory / (name + ".txt")
    if not file.exists():
        with urlopen(URL + file.name, timeout=60) as response:
            raw = response.read()
    else:
        raw = file.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SOURCES[name]:
        raise ValueError(f"Unexpected checksum for {name}")
    if not file.exists():
        file.write_bytes(raw)
    table = bytearray(0x110000)
    for line in raw.decode("utf-8").splitlines():
        s = line.removeprefix("# @missing: ").partition("#")[0].strip()
        if not s:
            continue
        code, prop = map(str.strip, s.split(";"))
        parts = code.split("..")
        begin, end = int(parts[0], 16), int(parts[-1], 16)+1
        table[begin:end] = bytes([classify(prop)]) * (end-begin)
    return table


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, default=ROOT / "build/unicode")
    args = ap.parse_args()
    args.source.mkdir(parents=True, exist_ok=True)
    bidi = properties(args.source, "DerivedBidiClass", lambda t: BIDI.get(t, 6))
    join = properties(args.source, "DerivedJoiningType", lambda t: JOIN.get(t, 0))
    virama = properties(args.source, "DerivedCombiningClass", lambda t: int(t=="9"))
    words = []
    last = -1
    for cp, (d, j, v) in enumerate(zip(bidi, join, virama, strict=True)):
        value = d | (j<<3) | (v<<6)
        if last != value:
            words.append(f"{cp:06X}{value:02X}")
            last = value
    output = "\n".join([
        "// Generated from the Unicode Character Database 18.0.0. Unicode License v3.",
        "// Regenerate with tools/unicode_tables.py. Each run is a scalar start and a flag byte.",
        "namespace chromium_blood.url", "", 'priv const IDN_RUNS: str = "' + "".join(words) + '"', ""
    ])
    (ROOT / "src/url/unicode_data.blood").write_text(output, encoding="utf-8",newline="\n")
    print(f"Encoded {len(words)} runs in {len(words)*8} bytes.")


if __name__=="__main__":
    main()
