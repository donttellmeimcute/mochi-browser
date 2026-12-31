"""Chromium's URLSearchParams.sort vectors and deterministic form round trips."""
import argparse
import json
from pathlib import Path
import random
import re
from urllib.parse import quote_plus, unquote_plus

from wpt_url import batch, fixture_dir, PROJECT


def encode(fields):
    def escape(s):
        return quote_plus(s, safe="*").replace("~", "%7E")
    return "&".join(escape(a) + "=" + escape(b) for a, b in fields)


def reference(record):
    fields = []
    for field in record["input"].removeprefix("?").split("&"):
        if field:
            name, _, value = field.partition("=")
            fields.append([unquote_plus(name), unquote_plus(value)])
    cmd, name, value = record["field"], record["base"], record["value"]
    if cmd == "sort":
        fields.sort(key=lambda pair: pair[0].encode("utf-16-be"))
    elif cmd == "remove":
        fields = [p for p in fields if p[0] != name]
    elif cmd == "append":
        fields.append([name, value])
    elif cmd == "set":
        at = next((i for i, p in enumerate(fields) if p[0] == name), len(fields))
        fields = [p for p in fields if p[0] != name]
        fields.insert(at, [name, value])
    return encode(fields)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", type=Path, default=PROJECT / "out/Mochi/cb.exe")
    ap.add_argument("--chromium", type=Path, default=PROJECT.parent / "chromium")
    args = ap.parse_args()
    path = fixture_dir(args.chromium).parent / "urlsearchparams-sort.any.js"
    raw = path.read_text(encoding="utf8").split("].forEach", 1)[0] + "]"
    vectors = json.loads(re.sub(r"\s+//[^\n]*", "", raw))
    seed = random.Random(271828)
    records = [{"input": v["input"], "field": "sort"} for v in vectors]
    expected = [encode(v["output"]) for v in vectors]
    pieces = list("abc%+&=&??~:; ñ焦🍓*><") + [
        "%00", "%0A", "%FF", "%E2%80", "%C3%B1", "%7e", "%20", "\ue000", "%2B", "%26", "%G1"]
    for i in range(1000):
        record = {
            "input": "".join(seed.choices(pieces, k=seed.randrange(141))),
            "field": seed.choice(["sort","set","append","remove",""]),
            "base": seed.choice(["a","b","ñ","🍓","", "a b", "ab"]),
            "value": "".join(seed.choices(pieces, k=seed.randrange(8))),
        }
        records.append(record)
        expected.append(reference(record))
    results = batch(args.exe, records, "params-batch")
    for i, (actual, wanted) in enumerate(zip(results, expected, strict=True)):
        assert actual == wanted, (i, ascii(records[i]), ascii(actual), ascii(wanted))
    print(f"PASS: {len(vectors)} Chromium sort vectors and 1000 seeded URLSearchParams operations")


if __name__ == "__main__":
    main()
