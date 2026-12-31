"""Compare the Blood executable with Chromium's own URL fixtures, including failures."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

PROJECT = Path(__file__).resolve().parents[1]
RESOURCES = "third_party/blink/web_tests/external/wpt/url/resources"


def fixture_dir(chromium):
    tree = chromium / RESOURCES
    directory = tree if tree.is_dir() else PROJECT / "tests/fixtures/url/resources"
    print(f"WPT fixtures: {directory}")
    return directory


def batch(exe, records, command="url-batch"):
    payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    p = subprocess.run([str(exe.resolve()), command], input=payload.encode(),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
    if p.returncode:
        sys.exit(f"{command} exited {p.returncode}\n{p.stderr.decode(errors='replace')}")
    rows = [json.loads(row) for row in p.stdout.split(b"\n") if row.strip()]
    if len(rows) != len(records):
        sys.exit(f"Expected {len(records)} records, got {len(rows)}")
    return rows


def usv(text):
    """Apply the Web IDL USVString boundary before passing scalar UTF-8 to Blood."""
    return text.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def extra_fixtures(args, resources):
    total_failed = 0
    for name in ("toascii.json", "IdnaTestV2.json", "IdnaTestV2-removed.json"):
        data = json.loads((resources / name).read_text(encoding="utf-8"))
        # IdnaTestV2.any.js omits empty input, which cannot be a host in a URL constructor.
        items = [c for c in data if isinstance(c, dict) and (name != "IdnaTestV2.json" or c["input"])]
        cases = []
        for i, item in enumerate(items):
            host = usv(item["input"])
            cases.append((i, dict(input="https://" + host + "/x"), item["output"]))
            if name == "toascii.json":
                for field in ("host", "hostname"):
                    cases.append((i, dict(input="https://x/x", field=field, value=host),
                                  "x" if item["output"] is None else item["output"]))
        results = batch(args.exe, [request for _, request, _ in cases])
        bad = 0
        for (index, request, output), got in zip(cases, results, strict=True):
            if output is None:
                passed = got is None
            else:
                passed = got and got["host"] == got["hostname"] == output and (
                    got["pathname"] == "/x" and got["href"] == f"https://{output}/x")
            if not passed:
                if bad < args.limit:
                    print(f"{name} {index} {ascii(request)}: expected {ascii(output)}, "
                          f"got {ascii((got or {}).get('hostname'))}")
                bad += 1
        print(f"{name}: {len(cases)-bad}/{len(cases)} passed, {bad} failed")
        total_failed += bad

    for name in ("urltestdata-javascript-only.json", "percent-encoding.json"):
        data = json.loads((resources / name).read_text(encoding="utf-8"))
        items = [c for c in data if isinstance(c, dict)]
        if name == "percent-encoding.json":
            # These vectors also cover other encodings in HTML. This port uses UTF-8.
            items = [dict(input="https://x/?" + c["input"], href="https://x/?" + c["output"]["utf-8"])
                     for c in items if "utf-8" in c["output"]]
        requests = [dict(input=usv(c["input"]), base=usv(c.get("base") or "")) for c in items]
        bad = 0
        for i, (c, got) in enumerate(zip(items, batch(args.exe, requests), strict=True)):
            ok = got is None if c.get("failure") else got and all(
                got[k] == c[k] for k in got if k in c)
            if not ok:
                if bad < args.limit:
                    print(f"{name} {i}: expected {ascii(c)}, got {ascii(got)}")
                bad += 1
        print(f"{name} (UTF-8): {len(items)-bad}/{len(items)} passed, {bad} failed")
        total_failed += bad
    return total_failed


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", type=Path, default=PROJECT / "out/Mochi/cb.exe")
    ap.add_argument("--chromium", type=Path, default=PROJECT.parent / "chromium")
    ap.add_argument("--limit", type=int, default=20)
    args = ap.parse_args()
    resources = fixture_dir(args.chromium)
    items = json.loads((resources / "urltestdata.json").read_text(encoding="utf-8"))
    cases = [(i, item) for i, item in enumerate(items) if isinstance(item, dict)]
    assert cases
    records = [dict(input=c["input"], base=c.get("base") or "") for _, c in cases]
    responses = batch(args.exe, records)
    failed = 0
    for (i, c), got in zip(cases, responses, strict=True):
        if c.get("failure"):
            differences = {} if got is None else {"href": (None, got["href"])}
        elif got is None:
            differences = {"href": (c["href"], None)}
        else:
            differences = {k: (c[k], got.get(k)) for k in (
                "href", "origin", "protocol", "username", "password", "host",
                "hostname", "port", "pathname", "search", "hash"
            ) if k in c and c[k] != got.get(k)}
        if differences:
            if failed < args.limit:
                print(f'{i} {ascii(c["input"])} base={ascii(c.get("base"))}: '
                      f'expected/actual {ascii(differences)}')
            failed += 1
    print(f"urltestdata.json: {len(cases) - failed}/{len(cases)} passed, {failed} failed")
    items = json.loads((resources / "setters_tests.json").read_text(encoding="utf-8"))
    setters = [(k, i, c) for k, tests in items.items() if k != "comment"
               for i, c in enumerate(tests) if isinstance(c, dict)]
    assert setters
    records = [dict(input=c["href"], field=k, value=c["new_value"]) for k, i, c in setters]
    failed_setters = 0
    for (field, i, c), got in zip(setters, batch(args.exe, records), strict=True):
        differences = {k: (v, (got or {}).get(k)) for k, v in c["expected"].items()
                       if (got or {}).get(k) != v}
        if differences:
            if failed_setters < args.limit:
                print(f'{field}[{i}] {ascii(c["href"])} value={ascii(c["new_value"])} '
                      f'expected/actual {ascii(differences)}')
            failed_setters += 1
    print(f"setters_tests.json: {len(setters) - failed_setters}/{len(setters)} passed, {failed_setters} failed")
    return int(failed + failed_setters + extra_fixtures(args, resources) != 0)


if __name__ == "__main__":
    sys.exit(main())
