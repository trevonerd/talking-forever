import hashlib
import io
import json
import unittest
import zipfile
from email.parser import BytesParser
from email.policy import default
from unittest.mock import patch

from tools import curseforge as cf

TAG = "v1.0.11-alpha.1"
SHA = "a" * 40


def archive(tag=TAG, interface="16001", extra=None):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name in cf.FILES:
            text = f"## Version: {tag[1:]}\n## Interface: {interface}\n" if name.endswith(".toc") else ""
            z.writestr("TalkingForever/" + name, text)
        if extra:
            z.writestr(extra, "unexpected")
    return buf.getvalue()


def release(tag=TAG):
    data = archive(tag)
    assets = [dict(name=f"TalkingForever-{tag[1:]}-{filename}", state="uploaded", size=len(data),
                   digest="sha256:" + hashlib.sha256(data).hexdigest(), id=23)
              for filename in ["addon.zip", "setup-windows-x64.exe", "windows-x64.zip"]]
    return dict(tag_name=tag, published_at="2026-12-27", draft=False,
                prerelease="-" in tag, assets=assets)


class Routing(unittest.TestCase):
    def setUp(self):
        output = patch("builtins.print")
        output.start()
        self.addCleanup(output.stop)

    def test_channels(self):
        for tag, kind in [(TAG, "alpha"), ("v1.0.11-beta.2", "beta"), ("v1.0.11", "release")]:
            self.assertEqual(cf.channel(tag), kind)
            self.assertTrue(cf.addon_asset(tag, release(tag))["name"].endswith("-addon.zip"))

    def test_bad_tags_never_fall_back_to_stable(self):
        for tag in ["v1.0.10", "v1.0.11-rc.2", "v1.0.11-alpha", "v01.0.11", "v1.0.11\n", "../other"]:
            with self.assertRaises(ValueError):
                cf.channel(tag)

    def test_release_flags(self):
        for change in [dict(draft=True), dict(prerelease=False), dict(published_at=None),
                       dict(tag_name="v1.0.11")]:
            with self.assertRaises(ValueError):
                cf.addon_asset(TAG, release() | change)
        with self.assertRaises(ValueError):
            cf.addon_asset("v1.0.11", release("v1.0.11") | dict(prerelease=True))

    def test_requires_matching_companion_and_one_addon(self):
        for assets in [release()["assets"][:2], release()["assets"] * 2]:
            with self.assertRaises(ValueError):
                cf.addon_asset(TAG, release() | dict(assets=assets))

    def test_archive(self):
        data = archive()
        asset = cf.addon_asset(TAG, release())
        asset.update(digest="sha256:" + hashlib.sha256(data).hexdigest(), size=len(data))
        cf.verify(TAG, asset, data)
        with self.assertRaises(ValueError):
            cf.verify(TAG, asset, data[:-1] + b"X")
        for bad in [archive("v1.0.11"), archive(interface="120000"), archive(extra="../app.exe")]:
            with self.assertRaises(ValueError):
                cf.verify(TAG, dict(size=len(bad), digest="sha256:" + hashlib.sha256(bad).hexdigest()), bad)

    def test_notes_are_specific_to_this_release(self):
        text = cf.notes(TAG, "## 1.0.11-alpha.1\r\n\r\n- Fix\r\n## 1.0.10\r\nOld")
        self.assertIn("- Fix", text)
        self.assertIn(TAG, text)
        self.assertNotIn("Old", text)
        for notes in ["## Old\n- Fix", "## 1.0.11-alpha.1\nhttps://example.com/file.exe"]:
            with self.assertRaises(ValueError):
                cf.notes(TAG, notes)

    def test_no_game_version_fallback(self):
        wrong = dict(id=10, gameVersionTypeID=517, name="1.60.1")
        right = dict(id=20, gameVersionTypeID=88568, name="1.60.1")
        self.assertEqual(cf.game_id([wrong, right]), 20)
        for options in [[wrong], [right, right], [right | dict(name="1.60.2")]]:
            with self.assertRaises(ValueError):
                cf.game_id(options)

    @patch.object(cf, "curseforge", return_value={"id": 789})
    def test_multipart(self, api):
        data = archive()
        self.assertEqual(cf.upload("dummy", TAG, "Changes", data, 42), 789)
        method, path, _, body, headers = api.call_args.args
        self.assertEqual((method, path), ("POST", "projects/1841404/upload-file"))
        parsed = BytesParser(policy=default).parsebytes(
            ("Content-Type: " + headers["Content-Type"] + "\r\n\r\n").encode() + body)
        metadata, file = parsed.iter_parts()
        fields = json.loads(metadata.get_payload())
        self.assertEqual(fields["gameVersions"], [42])
        self.assertEqual(fields["releaseType"], "alpha")
        self.assertEqual(file.get_filename(), "TalkingForever-1.0.11-alpha.1-addon.zip")
        self.assertEqual(file.get_payload(decode=True), data)

    @patch.object(cf, "upload")
    @patch.object(cf, "github")
    def test_deduplicate_and_stop_on_uncertain_result(self, github, upload):
        def send():
            cf.publish_once(TAG, SHA, "dummy", "Changes", b"data", 42)
        github.return_value = [[dict(context="curseforge/" + TAG, state="success")]]
        send()
        github.return_value = [[dict(context="curseforge/" + TAG, state="pending")]]
        with self.assertRaises(ValueError):
            send()
        upload.assert_not_called()
        github.return_value = [[]]
        upload.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            send()
        self.assertIn("state=pending", github.call_args.args)
        upload.side_effect = cf.Rejected()
        with self.assertRaises(cf.Rejected):
            send()
        self.assertIn("state=failure", github.call_args.args)
        upload.side_effect = None
        upload.return_value = 123
        send()
        self.assertIn("state=success", github.call_args.args)

    @patch.object(cf, "publish_once")
    @patch.object(cf, "curseforge")
    @patch.object(cf, "github")
    def test_dry_runs_and_stable_guard(self, github, api, submit):
        for tag, publish, token in [(TAG, False, ""), (TAG, False, "dummy"), (TAG, True, ""),
                                    ("v1.0.11", True, "dummy")]:
            data = archive(tag)
            info = release(tag)
            info["assets"][0]["digest"] = "sha256:" + hashlib.sha256(data).hexdigest()
            github.side_effect = [info, dict(sha=SHA), data, f"## {tag[1:]}\nChanges".encode(),
                                  dict(tag_name="v1.0.12")]
            api.return_value = [dict(gameVersionTypeID=88568, name="1.60.1", id=42)]
            if publish:
                with self.assertRaises(ValueError):
                    cf.run(tag, publish, token)
            else:
                cf.run(tag, publish, token)
        submit.assert_not_called()

    @patch.object(cf, "publish_once")
    @patch.object(cf, "curseforge")
    @patch.object(cf, "github")
    def test_submit_matching_release(self, github, api, submit):
        for tag in [TAG, "v1.0.11-beta.1", "v1.0.11"]:
            data = archive(tag)
            info = release(tag)
            info["assets"][0]["digest"] = "sha256:" + hashlib.sha256(data).hexdigest()
            github.side_effect = [info, dict(sha=SHA), data, f"## {tag[1:]}\nChanges".encode(),
                                  dict(tag_name=tag)]
            api.return_value = [dict(gameVersionTypeID=88568, name="1.60.1", id=42)]
            cf.run(tag, True, "dummy")
            submit.assert_called_once_with(tag, SHA, "dummy", cf.notes(tag, f"## {tag[1:]}\nChanges"),
                                           data, 42)
            submit.reset_mock()
