"""Prepare local assets for the native clients. Do not fetch rules at runtime."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]
LISTS = ROOT / "assets/lists"
# Restrict compilation to anchored, ASCII, host-only ABP rules. More complex
# patterns stay in the Blood engine on Windows and Android.
HOST = re.compile(r"\|\|([a-z0-9][a-z0-9.-]*\.[a-z0-9-]+)\^(?:\$(third-party|3p))?", re.ASCII)
EXCEPT = re.compile(r"@@\|\|([a-z0-9][a-z0-9.-]*\.[a-z0-9-]+)", re.ASCII)
SAFE = ("youtube.com", "youtube-nocookie.com", "googlevideo.com", "ytimg.com",
        "youtubei.googleapis.com", "twitch.tv", "twitchcdn.net", "ttvnw.net", "live-video.net")
TYPES = ["script","image","style-sheet","font","raw"]
YOUTUBE = ["www.youtube.com","youtube.com","m.youtube.com"]
COSMETIC = YOUTUBE + ["www.youtube-nocookie.com","youtube-nocookie.com","www.twitch.tv",
                       "twitch.tv","m.twitch.tv","player.twitch.tv"]
THIRD = '"load-type":["third-party"],'
CHUNK = 14000


def suffixes(host):
    parts = host.split(".")
    return [".".join(parts[i:]) for i in range(len(parts)-1)]


def allowed_hosts():
    # A restricted exception in the original list might invalidate a simple
    # domain block. Omit the affected host and its parents rather than overblock.
    hosts = set()
    for source in ("easylist", "easyprivacy"):
        for line in (LISTS/f"{source}.txt").read_text(encoding="utf-8").splitlines():
            match = EXCEPT.match(line.lower())
            if match:
                hosts.update(suffixes(match[1].rstrip(".")))
    return hosts


def domains(name, exclusions):
    plain, third = set(), set()
    for line in (LISTS/f"{name}.txt").read_text(encoding="utf-8").splitlines():
        match = HOST.fullmatch(line.lower())
        if not match:
            continue
        host = match[1]
        if host in exclusions or any(x in SAFE for x in suffixes(host)) or ".." in host:
            continue
        (third if match[2] else plain).add(host)
    # Avoid redundant subdomain rules. Preserve a first-party block even if a
    # parent is third-party only.
    combined = plain | third
    return (sorted(h for h in plain if not plain.intersection(suffixes(h)[1:])),
            sorted(h for h in third-plain if not combined.intersection(suffixes(h)[1:])))


def rule(host, path="[:/]", third=True, resources=TYPES):
    assert re.fullmatch("[a-z0-9.-]+", host)
    pattern = r"^https?://([^/:]+\.)?" + host.replace(".",r"\.") + path
    trigger = {"url-filter":pattern}
    if third:
        trigger["load-type"] = ["third-party"]
    trigger["resource-type"] = resources
    return {"trigger":trigger, "action":{"type":"block"}}


def primary(kind):
    family = "mochi-ads" if kind == "ads" else "mochi-privacy"
    trusted = [rule(h,third=True) for h in sum(domains(family,set()),[])]
    if kind == "ads":
        trusted.append({"trigger":{"url-filter":r"/ads/[^?]*\.js([?].*)?$", "load-type":["third-party"],
                                   "resource-type":["script"]}, "action":{"type":"block"}})
        trusted.extend(rule(h,third=False) for h in ("ads.twitch.tv","ads.twitchcdn.net"))
        for host in ("youtube.com","youtube-nocookie.com"):
            trusted.extend(rule(host,path,False) for path in ("/pagead/",r"/youtubei/v1/player/ad_break([?/].*)?$",
                                                              r"/get_midroll_info([?/].*)?$"))
        trusted.append(rule("youtubei.googleapis.com",r"/youtubei/v1/player/ad_break([?/].*)?$",False))
    else:
        trusted.append({"trigger":{"url-filter":r"/tracking/pixel\.gif([?].*)?$", "load-type":["third-party"],
                                   "resource-type":["image"]}, "action":{"type":"block"}})
        trusted.extend([rule("connect.facebook.net",r"/.*/fbevents\.js"),
                        rule("facebook.com","/tr/"), rule("clarity.ms","/tag/")])
    return trusted


def write_filters(out):
    exclusions = allowed_hosts()
    manifest = []
    def put(bucket, rules, extra=False):
        name = f"{bucket}-{len(manifest)}"
        contents = json.dumps(rules, separators=(",",":")).encode("ascii")
        (out/(name+".json")).write_bytes(contents)
        manifest.append(dict(name=name, kind=bucket, count=len(rules), extra=extra,
                             checksum=hashlib.sha256(contents).hexdigest()[:20]))
    for bucket in ("ads", "trackers"):
        put(bucket, primary(bucket))
    for bucket, source in (("ads","easylist"),("trackers","easyprivacy")):
        always, third_only = domains(source, exclusions)
        for items, adjustable in ((third_only,False),(always,True)):
            for i in range(0, len(items), CHUNK):
                put(bucket, [rule(h) for h in items[i:i+CHUNK]], adjustable)
    (out/"filters.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print(f"WebKit: {sum(entry['count'] for entry in manifest)} rules in {len(manifest)} groups.")


def android_network_list(content):
    # Match only the cosmetic syntax that Index.add in src/filter/rules.blood
    # rejects unconditionally. Keep comments, licence notices, network
    # exceptions and the exact order and bytes of surviving rules.
    markers = (b"##", b"#@#", b"#?#", b"#$#", b"#%#", b"#@?#", b"#@$#")
    return b"\n".join(line for line in content.split(b"\n")
                      if line.lstrip().startswith(b"!") or not any(m in line for m in markers))


def assets(out, android=False):
    out.mkdir(parents=True, exist_ok=True)
    if not android:  # Android packages both images once as native drawables.
        for name in ("mascot.png","icon.png"):
            shutil.copyfile(ROOT/"platforms/common"/name, out/name)
    for name in ("privacy.js","video.js","placements.js"):
        shutil.copyfile(ROOT/"desktop"/name, out/name)
    (out/"hosts.json").write_text(json.dumps({"cosmetic":COSMETIC,"video":YOUTUBE}),encoding="utf8")
    shutil.copyfile(ROOT/"assets/html_entity_names.csv",out/"html_entity_names.csv")
    shutil.copyfile(LISTS/"suffixes.dat",out/"suffixes.dat")
    if android:
        for name in ("easylist","easyprivacy","mochi-ads","mochi-privacy"):
            filename = name + ".txt"
            (out / filename).write_bytes(android_network_list((LISTS / filename).read_bytes()))
    else:
        write_filters(out)
    licenses = out/"licenses"
    shutil.copytree(ROOT/"licenses",licenses,dirs_exist_ok=True)
    for name in ("LICENSE","THIRD_PARTY.md","assets/BLINK-LICENSE.txt"):
        shutil.copyfile(ROOT/name,licenses/Path(name).name)
    attribution = ("Mochi • Reglas locales CC BY-SA 3.0\n"
                   "EasyList y EasyPrivacy © The EasyList authors\n"
                   "https://easylist.to/pages/licence.html\n"
                   "https://creativecommons.org/licenses/by-sa/3.0/\n"
                   "Los clientes WebKit usan un subconjunto convertido a reglas declarativas.\n"
                   "https://github.com/donttellmeimcute/mochi-browser\n")
    if android:
        attribution += "En Android se omiten las reglas visuales incompatibles con el filtro de red.\n"
    for name in ("easylist","easyprivacy"):
        with (LISTS/(name+".txt")).open(encoding="utf8") as f:
            attribution += "\n"+"".join(next(f) for _ in range(6))
    (licenses/"FILTROS.txt").write_text(attribution,encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("android","webkit"))
    parser.add_argument("output", type=Path)
    ns = parser.parse_args()
    assets(ns.output, ns.target=="android")
