"""Check the WebKit projection, including protections for video and chat."""
import json
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
import portable_assets as assets


class AndroidRules(unittest.TestCase):
    def test_network_order_exceptions_and_attribution(self):
        original = b"! Licence ##\r\n[Adblock Plus]\n||ads.tld^\n@@||allow.tld^\n||x.tld^$third-party\n"
        visual = b"".join(b"site.test" + syntax + b"element\n" for syntax in
                          (b"##", b"#@#", b"#?#", b"#$#", b"#%#", b"#@?#", b"#@$#"))
        self.assertEqual(assets.android_network_list(visual + original), original)
        self.assertEqual(assets.android_network_list(b"||ads.tld^\r\n\r\n#single"), b"||ads.tld^\r\n\r\n#single")


class WebKitRules(unittest.TestCase):
    def test_names(self):
        self.assertIn("www.twitch.tv", assets.COSMETIC)
        self.assertIn("m.youtube.com", assets.YOUTUBE)
        self.assertNotIn("www.twitch.tv", assets.YOUTUBE)
        self.assertEqual(assets.suffixes("a.b.co.uk"), ["a.b.co.uk","b.co.uk","co.uk"])

    def test_conversion(self):
        keep = assets.allowed_hosts()
        for name in ["easylist","easyprivacy"]:
            always, third_party = assets.domains(name, keep)
            self.assertGreater(len(always), 40000)
            self.assertFalse(set(always) & set(third_party))
            self.assertFalse(keep & set(always+third_party))
            self.assertFalse(any(part in assets.SAFE for h in always+third_party for part in assets.suffixes(h)))
            trigger = assets.rule(always[0])["trigger"]
            self.assertNotIn("document",trigger["resource-type"])
            self.assertNotIn("media",trigger["resource-type"])
            self.assertIn(assets.THIRD, json.dumps(trigger, separators=(",",":")))

    def test_media_paths(self):
        ad = assets.primary("ads")
        for domain in ("ads.twitch.tv/bid", "edge.ads.twitch.tv/bid", "www.youtube.com/pagead/banner",
                       "www.youtube.com/youtubei/v1/player/ad_break?test=1", "ad.doubleclick.net/creative"):
            self.assertTrue(any(re.search(x["trigger"]["url-filter"],"https://"+domain) for x in ad),domain)
        for domain in ("notads.twitch.tv/a","example.org/?h=ads.twitch.tv","gql.twitch.tv/gql",
                       "usher.ttvnw.net/channel/hls/cam.m3u8","fake.twitch.tv.example.com/asset",
                       "googlevideo.com/videoplayback", "youtube.com/youtubei/v1/player",
                       "youtube.com/youtubei/v1/player/ad_breakfast", "youtube.com/api/timedtext"):
            self.assertFalse(any(re.search(x["trigger"]["url-filter"],"https://"+domain) for x in ad),domain)


if __name__ == "__main__":
    unittest.main()
