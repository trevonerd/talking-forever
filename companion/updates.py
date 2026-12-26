"""Fetch the verified Windows setup from the official GitHub release."""
from dataclasses import dataclass
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


REPO = "trevonerd/talking-forever"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
ASSETS = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).parent
VERSION = re.search(r"StringStruct\('ProductVersion', '([^']+)'\)",
                    (ASSETS / "windows_version.txt").read_text(encoding="utf-8"))[1]
VERSION_PATTERN = r"(?:0|[1-9][0-9]{0,3})(?:\.(?:0|[1-9][0-9]{0,3})){2}"
MAX_SETUP = 150 * 1024 * 1024


@dataclass(frozen=True)
class SetupUpdate:
    version: str
    path: Path
    size: int
    sha256: str

    def matches(self, path):
        if not path.is_file() or path.stat().st_size != self.size:
            return False
        with path.open("rb") as source:
            if source.read(2) != b"MZ":
                return False
            source.seek(0)
            return file_digest(source, "sha256").hexdigest() == self.sha256

    def launch(self):
        if not self.matches(self.path):
            raise ValueError("The downloaded setup no longer matches the release")
        # Keep Windows' normal treatment of executables downloaded from the internet.
        Path(f"{self.path}:Zone.Identifier").write_text("[ZoneTransfer]\r\nZoneId=3\r\n", encoding="ascii", newline="")
        os.startfile(str(self.path))


def download_update(current, folder):
    headers = {"User-Agent": f"TalkingForever/{current}", "Accept": "application/vnd.github+json"}
    with urlopen(Request(LATEST, headers=headers), timeout=15) as response:
        if response.geturl() != LATEST:
            raise ValueError("Unexpected release endpoint")
        raw = response.read(512 * 1024 + 1)
    if len(raw) > 512 * 1024:
        raise ValueError("Release response is too large")
    release = json.loads(raw)
    if not isinstance(release,dict) or not isinstance(release.get("assets"),list) or not all(
            isinstance(asset,dict) for asset in release["assets"]):
        raise ValueError("Invalid release metadata")
    tag = release["tag_name"]
    if release["draft"] or release["prerelease"] or not re.fullmatch("v" + VERSION_PATTERN, tag):
        raise ValueError("Expected a stable release tag")
    version = tag[1:]
    path = folder / "TalkingForever-setup.exe"
    base,_,suffix=current.partition("-")
    available,installed=tuple(map(int,version.split("."))),tuple(map(int,base.split(".")))
    if available<installed or (available==installed and not suffix):
        path.unlink(missing_ok=True)
        return None

    filename = f"TalkingForever-{version}-setup-windows-x64.exe"
    url = f"https://github.com/{REPO}/releases/download/{tag}/{filename}"
    matches = [asset for asset in release["assets"] if asset["name"] == filename]
    if len(matches) != 1:
        raise ValueError("Release is missing an unambiguous Windows setup")
    asset = matches[0]
    size, digest = asset["size"], asset["digest"]
    if (asset["state"] != "uploaded" or asset["browser_download_url"] != url
            or type(size) is not int or not 2 <= size <= MAX_SETUP
            or not isinstance(digest, str) or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest)):
        raise ValueError("Windows setup metadata failed validation")
    update = SetupUpdate(version, path, size, digest[7:])
    if update.matches(path):
        return update

    folder.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    part.unlink(missing_ok=True)
    try:
        with urlopen(Request(url, headers={"User-Agent": headers["User-Agent"]}), timeout=30) as response:
            final = urlsplit(response.geturl())
            if final.scheme != "https" or final.hostname not in {"github.com", "release-assets.githubusercontent.com"}:
                raise ValueError("Unexpected setup download endpoint")
            with part.open("xb") as target:
                remaining = size
                while chunk := response.read(min(512 * 1024, remaining + 1)):
                    remaining -= len(chunk)
                    if remaining < 0:
                        raise ValueError("Windows setup exceeds its declared size")
                    target.write(chunk)
        if not update.matches(part):
            raise ValueError("Windows setup checksum mismatch")
        part.replace(path)
        return update
    finally:
        part.unlink(missing_ok=True)
