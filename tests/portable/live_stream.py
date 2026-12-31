"""Synthetic sliding-window HLS feed. Assets come only from the local silent test chart."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
import threading
import time
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).parent
SEGMENTS = 48
WINDOW = 5


def generate(executable, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    subprocess.run([
        executable, "-nostdin", "-v", "error", "-stream_loop", str(SEGMENTS-1),
        "-i", str(ROOT/"clip.mp4"), "-map", "0:v", "-an", "-c:v", "copy",
        "-hls_segment_filename", str(folder/"segment%03d.ts"), "-hls_time", "2",
        "-hls_list_size", "0", "-f", "hls", str(folder/"chart.m3u8")
    ], check=True, timeout=45)
    data = (folder/"chart.m3u8").read_text(encoding="utf-8")
    durations = re.findall(r"#EXTINF:([0-9.]+),", data)
    if len(durations) != SEGMENTS or any(abs(float(d)-2)>.01 for d in durations):
        raise ValueError(durations)
    print("Generated",len(durations),"two-second MPEG transport stream segments")


class Feed:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.started = None
        self.library = None
        if (self.folder/"hls.min.js").is_file():
            from hls_player import load_player
            self.library = load_player(self.folder)
        self.lock = threading.Lock()
        self.playlists = set()
        self.segments = set()
        self.result = None

    def playlist(self, now):
        if self.started is None:
            self.started = now
        index = min(SEGMENTS-WINDOW, int((now-self.started)/2))
        self.playlists.add(index)
        lines = ["#EXTM3U","#EXT-X-VERSION:3","#EXT-X-TARGETDURATION:2",
                 f"#EXT-X-MEDIA-SEQUENCE:{index}"]
        for i in range(index,index+WINDOW):
            lines.extend(["#EXTINF:2.000,",f"segment{i:03d}.ts"])
        return ("\n".join(lines)+"\n").encode()

    def serve(self, handler, head=False):
        url = urlsplit(handler.path)
        path = url.path
        if path == "/player":
            html = (ROOT/"live.html").read_text(encoding="utf-8")
            if self.library:
                html = html.replace("<!-- HLS_PLAYER -->",'<script src="/hls.min.js"></script>')
            payload = html.replace("PORT_NUMBER",str(handler.server.server_port)).encode()
            kind = "text/html; charset=utf-8"
        elif path == "/hls.min.js" and self.library:
            payload = self.library
            kind = "application/javascript"
        elif path == "/video/live.m3u8":
            with self.lock:
                payload = self.playlist(time.monotonic())
            kind = "application/vnd.apple.mpegurl"
        elif match := re.fullmatch(r"/video/segment([0-9]{3})\.ts",path):
            i = int(match[1])
            if i >= SEGMENTS:
                handler.send_error(404)
                return True
            payload = (self.folder/f"segment{i:03d}.ts").read_bytes()
            if not head:
                with self.lock:
                    self.segments.add(i)
            kind = "video/mp2t"
        elif path == "/evidence":
            params = parse_qs(url.query)
            measured = {}
            for key in ("played_ms","red","green"):
                value = params.get(key, [""])[0]
                measured[key] = int(value) if re.fullmatch(r"[0-9]{1,7}",value) else 0
            with self.lock:
                snapshot = dict(measured,playlist_starts=sorted(self.playlists),
                                segments=sorted(self.segments))
            with handler.mutex:
                snapshot["leaks"] = handler.hits["attempts_served"]
                snapshot["control"] = handler.hits["/ok.js"]
            ok = (len(snapshot["playlist_starts"])>=2 and len(snapshot["segments"])>=3
                  and snapshot["leaks"]==0 and snapshot["control"]>0
                  and measured["played_ms"]>=4500 and min(measured["red"],measured["green"])>=8)
            snapshot["player"] = "hls.js" if self.library else "native"
            if ok:
                self.result = snapshot
            print("HLS",json.dumps(snapshot),flush=True)
            payload = json.dumps({"ok":ok}).encode()
            kind = "application/json"
        else:
            return False
        handler.media(payload,kind,head)
        return True


if __name__=="__main__":
    generate(sys.argv[1] if len(sys.argv)>1 else "ffmpeg",os.environ["MOCHI_STREAM_DIR"])
