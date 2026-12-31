"""Temporary Widevine permission for a single WebKitGTK view.

WebKitGTK 4.1 reports the requested key system, not the frame origin. The
native opt-in describes its scope as the page and embedded players. No CDM,
provisioning, identifiers, license requests or content keys are handled here.
"""
from urllib.parse import urlsplit
import re


def https_origin(url):
    if not isinstance(url, str) or not url or ord(url[0])<=32 or "\\" in url or any(c in url for c in "\r\n\t"):
        return None
    try:
        u = urlsplit(url)
        # Use the ASCII serialization from the web view. Reject anything
        # ambiguous instead of reconstructing a user-facing origin from text.
        if u.scheme != "https" or not u.hostname or not u.netloc.isascii():
            return None
        if not re.fullmatch(r"[A-Za-z0-9.-]+(?::[0-9]{1,5})?", u.netloc):
            return None
        if u.port == 0 or ".." in u.hostname or u.hostname.startswith("."):
            return None
        port = "" if u.port in (None,443) else ":" + str(u.port)
        return "https://" + u.hostname + port
    except ValueError:
        return None


class MediaAccess:
    def __init__(self, settings):
        self.settings = settings
        self.scope = None
        self.committed = False
        self.reset()

    def _enable(self, enabled):
        try:
            self.settings.set_enable_encrypted_media(enabled)
            return self.settings.get_enable_encrypted_media() == enabled
        except (AttributeError, RuntimeError, TypeError):
            return False

    def reset(self):
        self.scope = None
        self.committed = False
        self._enable(False)

    def choose(self, shown, current):
        if not shown or shown != https_origin(current):
            self.reset()
            return False
        self.reset()
        if not self._enable(True):
            self.reset()
            return False
        self.scope = shown
        return True

    def navigate(self, url, *, start=False, commit=False):
        if self.scope and https_origin(url) != self.scope:
            self.reset()
        if start:
            self.committed = False
        if commit:
            self.committed = bool(self.scope)

    def allows(self, webkit, request, url, *, visible):
        if not visible or not self.scope or not self.committed or https_origin(url) != self.scope:
            return False
        if not isinstance(request, getattr(webkit, "MediaKeySystemPermissionRequest", ())):
            return False
        try:
            # Different GI releases expose this as a method or a function.
            getter = getattr(request, "get_name", None)
            name = getter() if getter else webkit.media_key_system_permission_get_name(request)
            return name == "com.widevine.alpha" and self.settings.get_enable_encrypted_media()
        except (AttributeError, RuntimeError, TypeError):
            return False
