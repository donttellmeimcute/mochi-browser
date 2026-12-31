"""Exercise the native Widevine permission policy without a CDM or network."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"platforms/linux"))
from protected_media import MediaAccess, https_origin


class Settings:
    active = True

    def set_enable_encrypted_media(self, value):
        self.active = value

    def get_enable_encrypted_media(self):
        return self.active


class Request:
    def __init__(self, system="com.widevine.alpha"):
        self.system = system


class WebKit:
    MediaKeySystemPermissionRequest = Request

    @staticmethod
    def media_key_system_permission_get_name(request):
        return request.system


class MethodRequest(Request):
    def get_name(self):
        return self.system


class TestMediaAccess(unittest.TestCase):
    site = "https://video.example.org"
    url = site + "/movie?part=one"

    def setUp(self):
        self.settings = Settings()
        self.access = MediaAccess(self.settings)
        self.assertFalse(self.settings.active)

    def allowed(self, request=None, url=None, visible=True):
        return self.access.allows(WebKit,request or Request(),url or self.url,visible=visible)

    def enable(self):
        self.assertFalse(self.allowed())
        self.assertTrue(self.access.choose(self.site,self.url))
        self.assertFalse(self.allowed())
        self.access.navigate(self.url, start=True)
        self.assertFalse(self.allowed())
        self.access.navigate(self.url, commit=True)
        self.assertTrue(self.allowed())

    def test_origin(self):
        self.assertEqual(https_origin("https://VIDEO.EXAMPLE.ORG:443/tv"),self.site)
        self.assertEqual(https_origin(self.site+":8080/tv"),self.site+":8080")
        for bad in (None, "", "http://localhost", "about:blank", "data:,", "https:video",
                    "https://user:password@video.example.org", "https://video.example.org@evil.test/",
                    self.site+":0", self.site+":65536", self.site+":-1", self.site+":", self.site+"\\x",
                    "https://vid\neo.example.org", "https://.video", "https://a..b", " https://example.org",
                    "https://video%40example.org", "https://example.org\u202e.com"):
            with self.subTest(url=bad):
                self.assertIsNone(https_origin(bad))
                self.assertFalse(self.access.choose(self.site,bad))

    def test_grant(self):
        self.enable()
        self.assertTrue(self.allowed(MethodRequest()))
        self.assertTrue(self.allowed(url=self.site+"/two"))
        self.assertFalse(self.allowed(visible=False))
        self.assertFalse(self.allowed(object()))
        self.assertFalse(self.allowed(MethodRequest("org.w3.clearkey")))
        self.assertFalse(self.allowed(Request("com.widevine.alpha.extra")))
        self.assertFalse(self.access.allows(object(),Request(),self.url,visible=True))
        self.assertFalse(self.access.allows(type("Old",(),{"MediaKeySystemPermissionRequest":Request}),
                                           Request(),self.url,visible=True))
        self.assertFalse(MediaAccess(Settings()).allows(WebKit,Request(),self.url,visible=True))
        self.settings.active = False
        self.assertFalse(self.allowed())

    def test_navigation(self):
        for url in (self.site+":7443",self.site+".evil.test","https://example.org","about:blank",None):
            self.enable()
            self.assertFalse(self.access.allows(WebKit,Request(),url,visible=True))
            self.access.navigate(url)
            self.assertFalse(self.settings.active)
            self.access.navigate(self.url,commit=True)
            self.assertFalse(self.allowed())
        self.enable()
        self.access.navigate(self.site+"/two",start=True)
        self.assertFalse(self.allowed())
        self.access.navigate(self.site+"/two",commit=True)
        self.assertTrue(self.allowed())
        self.access.reset()
        self.assertFalse(self.settings.active)
        self.assertFalse(self.allowed())

    def test_stale_button_or_unsupported_engine(self):
        self.enable()
        self.assertFalse(self.access.choose(self.site,"https://new.example.org"))
        self.assertFalse(self.allowed())
        self.assertFalse(MediaAccess(object()).choose(self.site,self.url))
        class Unsupported(Settings):
            def get_enable_encrypted_media(self):
                return False
        self.assertFalse(MediaAccess(Unsupported()).choose(self.site,self.url))


if __name__ == "__main__":
    unittest.main()
