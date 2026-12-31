"""Integration tests of the actual native Blood ABI. All inputs stay local."""
import argparse
import csv
import ctypes as c
import json
from pathlib import Path
import random

PROJECT = Path(__file__).resolve().parents[1]
U64 = c.c_uint64
PTR = c.c_char_p


class Engine:
    def __init__(self, dll):
        self.lib = c.CDLL(str(dll.resolve()))
        functions = {
            "open": (U64, PTR, U64),
            "close": (c.c_bool, U64),
            "third_party": (c.c_bool, U64, PTR, U64, PTR, U64),
            "web_url": (c.c_bool, PTR, U64),
            "load": (U64, U64, PTR, U64, U64),
            "decide": (U64, U64, PTR, U64, PTR, U64, U64, U64),
            "request": (U64, U64, U64, PTR, U64, U64),
            "config": (U64, U64, PTR, U64),
            "dispatch": (U64, U64, PTR, U64),
            "preferences": (U64, U64),
            "event": (U64, U64, PTR, U64, U64, PTR, U64),
            "read": (U64, U64, c.c_void_p, U64),
            "entities": (U64, U64, PTR, U64),
            "reader": (U64, U64, PTR, U64),
        }
        for name, (result, *params) in functions.items():
            func = getattr(self.lib, "mochi_" + name)
            func.restype, func.argtypes = result, params
            func.errcheck = self.check
            if name != "event":
                setattr(self, name, func)
        self.lib.blood_last_trap_msg.restype = PTR
        self.assets = PROJECT / "assets"
        self.handle = self.open(*buf((self.assets / "lists/suffixes.dat").read_bytes()))
        assert self.handle
        self.count = 0
        for name, kind in (("easylist", 1), ("easyprivacy", 2), ("mochi-ads", 1), ("mochi-privacy", 2)):
            data = (self.assets / "lists" / (name + ".txt")).read_bytes()
            added = self.load(self.handle, *buf(data), kind)
            assert added > 0
            self.count += added
        assert self.entities(self.handle, *buf((self.assets / "html_entity_names.csv").read_bytes())) == 2231

    def check(self, result, func, args):
        if self.lib.blood_last_trap_code():
            raise RuntimeError(func.__name__, self.lib.blood_last_trap_msg())
        return result

    def take(self, n):
        assert 0 < n < 16777216
        data = c.create_string_buffer(n)
        assert self.read(self.handle, data, n) == n
        return json.loads(data.raw)

    def event(self, cmd, value="", tab=0):
        data = json.dumps(dict(cmd=cmd, id=tab, value=value), ensure_ascii=False)
        return self.take(self.dispatch(self.handle, *buf(data)))

    def article(self, html):
        return self.take(self.reader(self.handle, *buf(html)))


def buf(text):
    data = text if isinstance(text, bytes) else text.encode("utf8")
    return data, len(data)


def check_snapshot(e):
    """Compare every UTF-8 M1 field with the JSON reference for the same state."""
    handle = e.handle
    for cmd, value in (("sync",""), ("panel","privacy"), ("panel","settings"),
                       ("panel","history"), ("panel","bookmarks"), ("panel","")):
        e.event(cmd, value)
        message = e.event("sync")
        state, action, sheet = (message[k] for k in ("state", "action", "sheet"))
        assert e.take(e.preferences(handle)) == state["prefs"]
        expected = ["M1"]
        def fields(record, keys):
            expected.extend(record[key] for key in keys.split())
        fields(action, "effect id value save")
        fields(state, "active panel notice ads trackers rules can_restore")
        expected.append(len(state["tabs"]))
        for tab in state["tabs"]:
            fields(tab, "id title address host video home loading back forward zoom error ads trackers")
        expected.append(len(state["history"]))
        prefs = state["prefs"]
        fields(prefs, "ads trackers fingerprint aggressive provider")
        expected.append(len(prefs["paused"]))
        expected.extend(prefs["paused"])
        expected.append(len(prefs["bookmarks"]))
        for link in prefs["bookmarks"]:
            fields(link, "title address")
        fields(sheet, "name title icon")
        expected.append(len(sheet["rows"]))
        for row in sheet["rows"]:
            fields(row, "style icon title detail cmd value checked")
        def netstring(item):
            text = str(int(item) if isinstance(item, bool) else item).encode("utf8")
            return str(len(text)).encode("ascii") + b":" + text + b","
        n = e.lib.mochi_event(handle, *buf("sync"), 0, *buf(""))
        assert 0 < n < 16777216
        data = c.create_string_buffer(n)
        assert e.read(handle, data, n) == n
        assert data.raw == b"".join(map(netstring, expected)), value
    assert e.lib.mochi_event(handle, *buf("x"*33), 0, *buf("")) == 0
    assert e.lib.mochi_event(handle, *buf("go"), 0, *buf("a"*65537)) == 0
    print("PASS complete native state, preferences and sheets match the JSON API")


def check_media(e):
    youtube, twitch = "www.youtube.com", "www.twitch.tv"
    # Public path shapes with made-up parameters. No network access.
    blocked = [(youtube, "www.youtube.com/pagead/interaction"),
               (youtube, "www.youtube.com/youtubei/v1/player/ad_break?key=test"),
               (youtube, "www.youtube.com/get_midroll_info?id=123"),
               (twitch, "edge.ads.twitch.tv/bid"),
               (twitch, "ads.twitch.tv/campaign"),
               (twitch, "ads.twitchcdn.net/creative")]
    allowed = [(youtube, "www.youtube.com/youtubei/v1/player?key=test"),
               (youtube, "www.youtube.com/youtubei/v1/next"),
               (youtube, "www.youtube.com/youtubei/v1/live_chat/get_live_chat"),
               (youtube, "www.youtube.com/api/timedtext"),
               (youtube, "www.youtube.com/s/player/id/player.js"),
               (youtube, "rr4.test.googlevideo.com/videoplayback?ads=1"),
               (youtube, "manifest.googlevideo.com/api/manifest/dash/id"),
               (twitch, "gql.twitch.tv/gql"),
               (twitch, "usher.ttvnw.net/api/channel/hls/example.m3u8"),
               (twitch, "video-edge.example.ttvnw.net/v1/segment/abc.ts"),
               (twitch, "player.twitch.tv/?channel=example"),
               (twitch, "player.twitchcdn.net/player.js"),
               (twitch, "notads.twitch.tv/foo"),
               (twitch, "irc-ws.chat.twitch.tv/")]
    for page, target in blocked + allowed:
        for mode in (11, 3, 2, 0):
            scheme = "wss" if target.startswith("irc-ws.") else "https"
            actual = e.decide(e.handle, *buf(page), *buf(scheme + "://" + target), 8, mode)
            assert actual == int((page, target) in blocked and mode & 1), (page, target, mode, actual)
    print(f"PASS {4*(len(allowed)+len(blocked))} media and advertising decisions in four modes")


def test(engine):
    e, h = engine, engine.handle
    for a, b, expected in [
        ("a.pages.dev", "b.pages.dev", True), ("a.site.co.uk", "b.site.co.uk", False),
        ("a.github.io", "b.github.io", True), ("example.org", "example.org.attacker.test", True),
        ("example.com", "static.example.com", False), ("localhost", "127.0.0.1", True)
    ]:
        assert e.third_party(h, *buf(a), *buf(b)) is expected, (a, b)
    for bad in ("javascript:void(0)", "file:///C:/", "data:,x", "https://x:y@abc.org",
                "https://127.0.0.1:9999999", "http://%00/"):
        assert not e.web_url(*buf(bad)), bad
    assert e.web_url(*buf("https://例え.テスト/"))
    assert e.count > 100000
    check_media(e)
    check_snapshot(e)
    assert e.event("go", "ejemplo.org")["action"]["effect"] == "load"
    vectors = [
        ("https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js", 6, 1),
        ("https://www.google-analytics.com/analytics.js", 6, 2),
        ("https://www.googletagmanager.com/gtm.js?id=abc", 6, 2),
        ("https://a.doubleclick.net/ad", 3, 1),
        ("https://img.doubleclick.net./image", 3, 1),
        ("https://cdn.example.org/ok.js", 6, 0),
        ("https://cdn.example.org/image.png?site=google-analytics.com", 3, 0),
        ("https://notdoubleclick.net/ad", 3, 0),
        ("data:text/plain,hello", 1, 0),
    ]
    for url, context, expected in vectors:
        assert e.request(h, 1, *buf(url), context) == expected, url
    state = e.event("sync")["state"]
    assert (state["ads"], state["trackers"]) == (3, 2)
    assert not any("?" in record["host"] for record in state["tabs"][0]["log"])
    e.event("toggle", "site")
    assert e.request(h, 1, *buf(vectors[0][0]), 6) == 0
    e.event("new")
    e.event("go", "other.org")
    assert e.request(h, 2, *buf(vectors[0][0]), 6) == 1
    e.event("close", tab=2)
    assert e.request(h, 2, *buf(vectors[0][0]), 6) == 0
    assert e.event("sync")["state"]["active"] == 1
    e.event("star")
    check_snapshot(e)
    print(f"PASS native API, {e.count} rules, private suffixes and isolated per-tab counters")
    with (e.assets / "html_entity_names.csv").open(encoding="utf8", newline="") as source:
        rows = list(csv.reader(source))
    # Delimit each entity to disambiguate names without a semicolon.
    expected = "".join("[" + "".join(chr(int(s[2:], 16)) for s in code.split()) + "]" for _, code in rows)
    expected = expected.replace("\n", " ").replace("\t", " ")
    read = e.article("<p>" + "".join("[&" + name + "]" for name, _ in rows) + "</p>")
    assert len(read) == 1 and read[0]["text"] == expected
    print(f"PASS {len(rows)} named references decoded against the Blink CSV")
    # Reproduce failures by using a fixed sequence of malformed markup.
    rng = random.Random(702)
    alphabet = list("a?><b\"\"&;=x!/ ú年❤🍓") + ["<pre>", "</p>", "<!--", "</script>", "\x00", "&#x"]
    for i in range(300):
        html = "".join(rng.choice(alphabet) for _ in range(180))
        blocks = e.article(html)
        assert isinstance(blocks, list)
    print("PASS 300 deterministic malformed HTML inputs")
    assert e.close(h)
    assert not e.close(h)
    assert e.request(h, 1, *buf("https://example.org/"), 6) == 0
    print("PASS stale native handles rejected")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dll", type=Path, default=PROJECT / "build/mochi_core.dll")
    test(Engine(parser.parse_args().dll))
