"""Publish the verified GitHub addon asset to the Talking Forever project."""
import hashlib
import http.client
import io
import json
import os
import re
import secrets
import subprocess
import sys
import zipfile

REPO = "trevonerd/talking-forever"
PROJECT = 1841404
FOREVER = 88568
TAG = re.compile(r"v((?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*))(?:-(alpha|beta)\.[1-9][0-9]*)?")
FILES = {"TalkingForever.toc", "Locale.lua", "Draft.lua", "VoiceDraft.lua", "PadDestination.lua",
         "Interface.lua", "Bindings.xml", "Microphone.tga", "MicrophoneGlyph.tga", "LICENSE"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def channel(tag):
    match = TAG.fullmatch(tag)
    require(match, "Expected vX.Y.Z, vX.Y.Z-alpha.N or vX.Y.Z-beta.N")
    require(tuple(map(int, match[1].split("."))) > (1, 0, 10), "Refusing historical releases")
    return match[2] or "release"


def addon_asset(tag, release):
    kind = channel(tag)
    require(release["tag_name"] == tag and release["draft"] is False and release["published_at"],
            "Expected a published release for this tag")
    require(release["prerelease"] is (kind != "release"), "Tag and GitHub prerelease flag disagree")
    base = "TalkingForever-" + tag[1:]
    assets = [a for a in release["assets"] if a["state"] == "uploaded"]
    for suffix in ("-windows-x64.zip", "-setup-windows-x64.exe", "-addon.zip"):
        matches = [a for a in assets if a["name"] == base + suffix]
        require(len(matches) == 1 and matches[0]["size"] > 0, "Missing or ambiguous asset " + suffix)
    return matches[0]


def verify(tag, asset, data):
    require(len(data) == asset["size"] <= 8_000_000, "Unexpected ZIP size")
    require("sha256:" + hashlib.sha256(data).hexdigest() == asset["digest"], "ZIP digest mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(len(archive.infolist()) == len(FILES) and
                set(archive.namelist()) == {"TalkingForever/" + name for name in FILES},
                "Unexpected addon contents")
        require(all((f.external_attr >> 16) & 0o170000 in (0, 0o100000) for f in archive.infolist()),
                "Unexpected archive entry type")
        require(sum(f.file_size for f in archive.infolist()) <= 16_000_000 and not archive.testzip(),
                "Oversized or corrupt archive")
        toc = archive.read("TalkingForever/TalkingForever.toc").decode("utf-8-sig").splitlines()
        for key, value in (("Version", tag[1:]), ("Interface", "16001")):
            prefix = "## " + key + ":"
            require([line[len(prefix):].strip() for line in toc if line.startswith(prefix)] == [value],
                    "Wrong addon " + key)


def notes(tag, changelog):
    version = tag[1:]
    sections = re.split(r"(?m)^## +", changelog.replace("\r\n", "\n"))[1:]
    changes = [s.split("\n", 1)[1].strip() for s in sections if s.startswith(version + "\n")]
    require(len(changes) == 1 and changes[0] and not re.search(r"https?://|www\.", changes[0], re.I),
            "Expected a versioned CHANGELOG.md section without download links")
    return (f"Requires Talking Forever for Windows {version}. Use the matching companion from "
            f"the project's GitHub release {tag}.\n\n" + changes[0])


def game_id(versions):
    ids = [v["id"] for v in versions if v["gameVersionTypeID"] == FOREVER and v["name"] == "1.60.1"]
    require(len(ids) == 1 and type(ids[0]) is int and ids[0] > 0, "Expected exactly one Forever 1.60.1 ID")
    return ids[0]


class Rejected(ValueError):
    """The service explicitly rejected the request."""


def curseforge(method, path, token, body=None, headers=None):
    # No redirect following, credential in query strings or automatic POST retries.
    conn = http.client.HTTPSConnection("wow.curseforge.com", timeout=40)
    try:
        conn.request(method, "/api/" + path, body, {"X-Api-Token": token, **(headers or {})})
        response = conn.getresponse()
        if response.status in (400, 401, 403, 404, 413, 415, 422, 429):
            raise Rejected(f"CurseForge rejected the request (HTTP {response.status})")
        require(200 <= response.status < 300, f"CurseForge returned HTTP {response.status}")
        return json.loads(response.read())
    finally:
        conn.close()


def upload(token, tag, changes, data, version_id):
    metadata = dict(displayName=f"Talking Forever {tag[1:]} · Forever", releaseType=channel(tag),
                    gameVersions=[version_id], changelog=changes, changelogType="text")
    boundary = secrets.token_hex(24)
    name = f"TalkingForever-{tag[1:]}-addon.zip"
    head = (f'--{boundary}\r\nContent-Disposition: form-data; name="metadata"\r\n\r\n'
            f'{json.dumps(metadata)}\r\n--{boundary}\r\n'
            f'Content-Disposition: form-data; name="file"; filename="{name}"\r\n'
            'Content-Type: application/zip\r\n\r\n')
    body = head.encode() + data + f"\r\n--{boundary}--\r\n".encode()
    result = curseforge("POST", f"projects/{PROJECT}/upload-file", token, body,
                        {"Content-Type": f"multipart/form-data; boundary={boundary}"})
    require(type(result.get("id")) is int and result["id"] > 0, "No CurseForge file ID returned")
    return result["id"]


def github(path, *args, raw=False):
    data = subprocess.check_output(["gh", "api", f"repos/{REPO}/{path}", *args])
    return data if raw else json.loads(data)


def publish_once(tag, sha, token, changes, data, version_id):
    # A per-tag commit status persists across manual retries and workflow triggers.
    context = f"curseforge/{tag}"
    pages = github(f"commits/{sha}/statuses?per_page=100", "--paginate", "--slurp")
    history = [s for page in pages for s in page if s["context"] == context]
    if any(s["state"] == "success" for s in history):
        print(f"Skipping {tag}, already submitted.")
        return
    require(not history or history[0]["state"] != "pending",
            "Submission outcome unknown. Check the author dashboard before retrying.")

    def status(state, message):
        github(f"statuses/{sha}", "-f", "context=" + context, "-f", "state=" + state,
               "-f", "description=" + message)

    status("pending", "Submitting addon to CurseForge")
    try:
        file_id = upload(token, tag, changes, data, version_id)
    except Rejected:
        status("failure", "CurseForge rejected the upload")
        raise
    print(f"CurseForge accepted file {file_id}. Check the author dashboard for moderation.")
    status("success", f"CurseForge file {file_id} submitted")


def run(tag, publish, token):
    kind = channel(tag)
    release = github(f"releases/tags/{tag}")
    asset = addon_asset(tag, release)
    sha = github(f"commits/{tag}")["sha"]
    require(re.fullmatch("[a-f0-9]{40}", sha), "Invalid release commit")
    require(type(asset["id"]) is int and asset["size"] <= 8_000_000, "Invalid release asset")
    data = github(f"releases/assets/{asset['id']}", "-H", "Accept: application/octet-stream", raw=True)
    verify(tag, asset, data)
    changes = notes(tag, github(f"contents/CHANGELOG.md?ref={sha}", "-H",
                                "Accept: application/vnd.github.raw+json", raw=True).decode("utf8"))
    print(f"Verified {asset['name']} ({asset['digest']}) -> {PROJECT}, Forever 1.60.1, {kind}")
    if token:
        version_id = game_id(curseforge("GET", "game/wow/versions", token))
        print(f"Verified CurseForge game version ID {version_id}")
    else:
        require(not publish, "Configure CURSEFORGE_TOKEN in the repository's Actions secrets")
        print("::warning::CURSEFORGE_TOKEN is missing. Skipping the live version lookup.")
    if not publish:
        print("Dry run complete. Nothing submitted.")
        return
    if kind == "release":
        require(github("releases/latest")["tag_name"] == tag, "Only the latest stable can be submitted")
    publish_once(tag, sha, token, changes, data, version_id)


if __name__ == "__main__":
    try:
        # Child processes only need GitHub credentials.
        run(os.environ["RELEASE_TAG"], os.environ.get("PUBLISH") == "true",
            os.environ.pop("CURSEFORGE_TOKEN", "").strip())
    except (ValueError, KeyError, zipfile.BadZipFile, OSError, subprocess.CalledProcessError) as error:
        sys.exit(f"Publication stopped. {error}")
