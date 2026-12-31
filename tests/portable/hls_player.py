"""Prepare an optional, site-side MSE player for the loopback fixture only."""
from base64 import b64encode
from hashlib import sha512, sha256
from io import BytesIO
from pathlib import Path
import os
import tarfile
from urllib.request import urlopen

URL = "https://registry.npmjs.org/hls.js/-/hls.js-1.7.5.tgz"
INTEGRITY = "QeE7+eC4fQ5LoeUbfg86tf6M5Nr9LMPMtRCRN42SsKM7AAKGjNULFFlWfKlNZDtBbFBmwQ8VM/pKIcx7TvNE5g=="
DIGEST = "99a4302fc2142d36c221ab34a88a0804efe1f4670b4420da8e2a712f4f77d85a"


def load_player(folder):
    data = (folder/"hls.min.js").read_bytes()
    if sha256(data).hexdigest() != DIGEST:
        raise ValueError("Invalid test player")
    return data


def prepare(folder):
    with urlopen(URL,timeout=60) as stream:
        data = stream.read(10_000_000)
    if b64encode(sha512(data).digest()).decode("ascii") != INTEGRITY:
        raise ValueError("Invalid hls.js archive")
    with tarfile.open(fileobj=BytesIO(data),mode="r:gz") as archive:
        for item,target in (("dist/hls.min.js","hls.min.js"),("LICENSE","hls.LICENSE")):
            member = archive.getmember("package/"+item)
            if not member.isfile() or member.size>1000000:
                raise ValueError(item)
            (folder/target).write_bytes(archive.extractfile(member).read())
    load_player(folder)
    print("Verified hls.js 1.7.5 test player")


if __name__ == "__main__":
    prepare(Path(os.environ["MOCHI_STREAM_DIR"]))
