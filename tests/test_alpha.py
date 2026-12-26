"""Cross-component regression tests for the alpha build, with no live input."""
from collections import deque
from dataclasses import replace
from pathlib import Path
import json
import logging
import os
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"companion"))
from app import App
from delivery import Draft, closed_send
from options import Options
from platform_win import Clipboard, Inputs
import session
import settings
import speech
import updates

class AlphaTests(unittest.TestCase):
    def test_send_cannot_be_confirmed_by_closed_chat_alone(self):
        a=App.__new__(App)
        a.reset_delivery()
        a.cfg=settings.DEFAULT.copy()
        a.session=Mock()
        a.clip=Mock()
        a.continuous=a.auto_send=True
        a.sent_until=10
        a.send_receipt=a.active_draft=Draft(1,2,3,4,251,6,23,123)
        with patch("app.read_badge",side_effect=lambda hwnd,decoder=None: (2,23,4,999) if decoder is closed_send else None):
            a.finish_send(8)
            self.assertIsNotNone(a.send_receipt)
            a.finish_send(11)
            a.session.cancel.assert_called_once()
            self.assertIsNone(a.repeat_destination)

    def test_same_route_different_recipient(self):
        a=App.__new__(App)
        a.active_draft=Draft(1,2,3,4,251,6,23,123)
        self.assertFalse(a.same_input(replace(a.active_draft,destination=24)))

    def test_install_waits_for_draft(self):
        a=App.__new__(App)
        a.reset_delivery()
        a.cfg=settings.DEFAULT.copy()
        a.update=Mock()
        a.update_state="ready"
        a.session=Mock(stream=None,pending=0,drafts=deque(["waiting"]))
        self.assertFalse(a.install_update())
        a.update.launch.assert_not_called()

    def test_clipboard_failure_does_not_forget_ownership(self):
        c=Clipboard(1)
        c.owned=77
        with patch("platform_win.clipboard_open",return_value=True),patch("platform_win.clipboard_close"), \
             patch("platform_win.sequence",return_value=77),patch("platform_win.clipboard_empty",side_effect=[False,True]):
            c.clear()
            self.assertEqual(c.owned,77)
            c.clear()
            self.assertIsNone(c.owned)

    def test_disambiguate_matching_audio_devices(self):
        device=dict(name="Mic",hostapi=0,max_input_channels=1)
        with patch.object(session.sd,"query_devices",return_value=[device,device]), \
             patch.object(session.sd,"query_hostapis",return_value=[dict(name="Audio")]):
            self.assertEqual(set(session.microphones().values()),{0,1})

    def test_invalid_audio_types_keys_and_bridge_bindings(self):
        for extra in [dict(pause_ms="750"),dict(floor_db="-48"),dict(pad_ptt=None),
                      dict(key_cancel="Ctrl+Shift+F12")]:
            with self.assertRaises(ValueError): settings.validate({**settings.DEFAULT,**extra})

    def test_legacy_mute_notifies(self):
        with tempfile.TemporaryDirectory() as td,patch.object(settings,"HOME",Path(td)):
            (Path(td)/"settings.json").write_text(json.dumps({"key_mute":"F12"}))
            notify=Mock()
            cfg,_=settings.load(on_migration=notify)
            notify.assert_called_once_with("key_")
            self.assertEqual(cfg["key_cancel"],"F12")

    def test_change_timing_logging_live(self):
        with tempfile.TemporaryDirectory() as td,patch.object(settings,"HOME",Path(td)):
            try:
                settings.configure_logging(True)
                logging.getLogger("TalkingForever.timings").info("test")
            finally:
                settings.configure_logging(False)
            self.assertEqual((Path(td)/"timings.log").read_text().strip(),"test")

    def test_ambiguous_controller_requires_neutral(self):
        inputs=Inputs.__new__(Inputs)
        inputs.held_talk_key=None
        inputs.pads=Mock(ids=[5],lost_ids=set())
        cfg=dict(settings.DEFAULT,pad_ptt="LB+A",pad_always="RB+A")
        with patch("platform_win.key_state",return_value=0):
            for buttons,held in [({"A","LB","RB"},False),({"LB","A"},False),(set(),False),({"LB","A"},True)]:
                inputs.pads.poll.return_value=([buttons],False)
                states,_,_=inputs.poll(cfg)
                self.assertEqual(states["ptt"],held)
                self.assertFalse(states["always"])
            self.assertEqual(inputs.owners["ptt"],5)

    def test_controller_learning_requires_foreground_and_neutral(self):
        o=Mock()
        o.app.inputs.pads.ids=[11]
        o.app.fg.pid=-1
        o.padvars={"ptt":Mock()}
        Options.learn_pad(o,"ptt")
        for buttons in [set(),{"A"},set()]: o.app.learn([buttons])
        o.app.fg.pid=os.getpid()
        for buttons in [{"A"},set(),{"LB"},set()]: o.app.learn([buttons])
        o.padvars["ptt"].set.assert_called_once_with("LB")

    def test_low_confidence_segment_is_flagged_and_preserved(self):
        engine=speech.Engine(".", ".")
        engine.model=Mock()
        engine.model.transcribe.return_value=[Mock(text="hello",probability=.9),Mock(text="guild",probability=.1)]
        self.assertEqual(engine.recognize(bytes(32000),dict(language="en",target="off"),lambda:False),"hello guild")
        self.assertTrue(engine.uncertain)

    def test_shutdown_skips_new_download(self):
        engine=speech.Engine(".", ".")
        engine.shutdown()
        with patch("urllib.request.urlopen") as get,self.assertRaises(InterruptedError):
            speech.acquire("model",1,"","",Path("."),Path("."),None,engine.stopping)
        get.assert_not_called()

    def test_invalid_release_response(self):
        with patch("updates.urlopen") as fetch:
            response=fetch.return_value.__enter__.return_value
            response.geturl.return_value=updates.LATEST
            response.read.return_value=b'[]'
            with self.assertRaises(ValueError): updates.download_update(updates.VERSION,Path("."))
