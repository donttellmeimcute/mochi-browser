"""Compare both sets of lists with the same host build of the Blood library."""
import argparse
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]
from core_api import Engine, buf, check_media
from portable_assets import LISTS, android_network_list


def compare(dll):
    e = Engine(dll)
    original = e.handle
    reduced = e.open(*buf((LISTS / "suffixes.dat").read_bytes()))
    assert reduced and reduced != original
    count = saved = requests = 0
    domains = []
    try:
        for name, kind in (("easylist", 1), ("easyprivacy", 2), ("mochi-ads", 1), ("mochi-privacy", 2)):
            full = (LISTS / (name + ".txt")).read_bytes()
            data = android_network_list(full)
            saved += len(full) - len(data)
            count += e.load(reduced, *buf(data), kind)
            domains.extend(re.findall(rb"(?m)^\|\|([a-z0-9.-]+)\^(?:\$(?:third-party|3p))?\r?$",full))
        assert count == e.count and saved > 0 and domains
        for host in domains:
            params = (*buf(b"video.example.org"), *buf(b"https://" + host + b"/file"), 6, 11)
            assert e.decide(original, *params) == e.decide(reduced, *params), host
            requests += 1
        for handle in (original, reduced):
            e.handle = handle
            check_media(e)
        print(f"PASS {count} rules, {requests} local domain checks, {saved} fewer uncompressed bytes")
    finally:
        e.close(reduced)
        e.close(original)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dll", type=Path, default=ROOT / "build/mochi_core.dll")
    compare(parser.parse_args().dll)
