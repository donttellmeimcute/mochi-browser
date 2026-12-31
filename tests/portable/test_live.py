"""Regression tests for the MP4 and HLS server. Only loopback, no codecs needed."""
from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import json
import unittest

import fixture
from live_stream import Feed


class TestHandler(fixture.Handler):
    def log_message(self, *args):
        pass


class LocalStream(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.feed = Feed(self.temp.name)
        TestHandler.hits = Counter()
        self.server = fixture.ThreadingHTTPServer(("127.0.0.1",0),TestHandler)
        self.worker = Thread(target=self.server.serve_forever,kwargs={"poll_interval":.025},daemon=True)
        self.worker.start()
        self.base = "http://127.0.0.1:%d" % self.server.server_port

    def tearDown(self):
        self.server.shutdown()
        self.worker.join(timeout=2)
        self.server.server_close()

    def get(self, path, method="GET", headers=None):
        req = Request(self.base+path,method=method,headers=headers or {})
        with urlopen(req,timeout=5) as r:
            return r.status,r.headers,r.read()

    def test_regular_mp4(self):
        with patch.object(fixture,"live",None):
            self.assertIn(b"clip.mp4", self.get("/player")[2])
            path = "/video/clip.mp4"
            payload = Path(__file__).with_name("clip.mp4").read_bytes()
            status,meta,body = self.get(path,"HEAD")
            self.assertEqual((status,int(meta["Content-Length"]),body),(200,len(payload),b""))
            status,meta,body = self.get(path,headers={"Range":"bytes=5-10"})
            self.assertEqual((status,body),(206,payload[5:11]))
            self.assertEqual(meta["Content-Range"],f"bytes 5-10/{len(payload)}")
            with self.assertRaises(HTTPError) as caught:
                self.get(path,headers={"Range":f"bytes={len(payload)}-"})
            with caught.exception as error:
                self.assertEqual(error.code,416)

    def test_window(self):
        first = self.feed.playlist(45)
        self.assertNotIn(b"#EXT-X-ENDLIST",first)
        self.assertNotIn(b"segment005.ts",first)
        self.assertEqual(first,self.feed.playlist(46.9))
        new = self.feed.playlist(47.0)
        self.assertNotIn(b"segment000.ts",new)
        self.assertIn(b"segment005.ts",new)
        self.assertIn(b"#EXT-X-MEDIA-SEQUENCE:1",new)
        self.assertEqual(new.count(b"#EXTINF:"),5)

    def test_require_independent_server_evidence(self):
        def accepted(ms=4600,green=12):
            _,_,payload = self.get(f"/evidence?played_ms={ms}&red=15&green={green}")
            return json.loads(payload)["ok"]
        with patch.object(fixture,"live",self.feed),redirect_stdout(StringIO()):
            self.assertIn(b"/video/live.m3u8",self.get("/player")[2])
            self.get("/ok.js")
            self.assertFalse(accepted())
            self.feed.playlist(10)
            for i in range(3):
                path = f"segment{i:03d}.ts"
                (Path(self.temp.name)/path).write_bytes(b"synthetic")
                _,headers,body = self.get("/video/"+path,headers={"Range":"bytes=0-2"})
                self.assertEqual(headers["Content-Type"],"video/mp2t")
                self.assertEqual(body,b"syn")
            self.assertFalse(accepted())
            self.feed.playlist(12)
            self.assertFalse(accepted(ms=4499))
            self.assertFalse(accepted(green=7))
            self.assertTrue(accepted())
            self.get("/tracking/pixel.gif?attempt=live")
            self.assertFalse(accepted())


if __name__ == "__main__":
    unittest.main()
