from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"companion"))
import updates


class UpdateTests(unittest.TestCase):
    def response(self, payload, url):
        stream=BytesIO(payload)
        stream.geturl=lambda: url
        return stream

    def release(self, payload, **patch_asset):
        name="TalkingForever-1.10.0-setup-windows-x64.exe"
        asset=dict(name=name, size=len(payload), digest="sha256:"+sha256(payload).hexdigest(), state="uploaded",
                   browser_download_url=f"https://github.com/{updates.REPO}/releases/download/v1.10.0/{name}")
        asset.update(patch_asset)
        return self.response(json.dumps(dict(tag_name="v1.10.0", draft=False, prerelease=False,
                                             assets=[asset])).encode(),updates.LATEST)

    def test_download_cache_and_recheck_before_shell_launch(self):
        setup=b"MZtest setup"
        cdn="https://release-assets.githubusercontent.com/setup"
        with TemporaryDirectory() as cache, patch("updates.urlopen",side_effect=[
            self.release(setup),self.response(setup,cdn),self.release(setup),self.release(setup),
        ]) as fetch, patch("updates.os.startfile") as launch:
            folder=Path(cache)
            update=updates.download_update("1.9.0",folder)
            self.assertEqual(update.version,"1.10.0")
            self.assertEqual(update.path.read_bytes(),setup)
            self.assertEqual(updates.download_update("1.9.0",folder),update)
            self.assertEqual(fetch.call_count,3)
            launch.assert_not_called()
            update.launch()
            launch.assert_called_once_with(str(update.path))
            self.assertIn("ZoneId=3",Path(f"{update.path}:Zone.Identifier").read_text())
            update.path.write_bytes(b"MZchanged!!!")
            with self.assertRaises(ValueError): update.launch()
            launch.assert_called_once()
            self.assertIsNone(updates.download_update("1.10.0",folder))
            self.assertFalse(update.path.exists())

    def test_rejects_wrong_origin_and_incomplete_or_changed_bytes(self):
        setup=b"MZtest setup"
        cdn="https://release-assets.githubusercontent.com/setup"
        with TemporaryDirectory() as cache:
            folder=Path(cache)
            with patch("updates.urlopen",return_value=self.release(setup,browser_download_url="https://example.com")) as fetch:
                with self.assertRaises(ValueError): updates.download_update("1.9.0",folder)
                fetch.assert_called_once()
            for payload,url in ((setup, "https://example.com/file"),(setup[:-1],cdn),(b"MZ"+b"Q"*(len(setup)-2),cdn)):
                with self.subTest(payload=payload,url=url),patch("updates.urlopen",side_effect=[
                    self.release(setup),self.response(payload,url),
                ]):
                    with self.assertRaises(ValueError): updates.download_update("1.9.0",folder)
                    self.assertEqual(list(folder.iterdir()),[])
