import ctypes as C
from ctypes import wintypes as W
from collections import deque
from dataclasses import replace
from itertools import product
from pathlib import Path
import sys
import queue
import time
import threading
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"companion"))
import delivery as d
from platform_win import user, api
from app import App
from session import Session
import settings

ORIGIN=d.Draft(123,0x123456,2,0,255,1)

def badge_pixels():
    rows=[165,0x12,0x34,0x56,2,0,255,1]
    rows.extend((sum(i*v for i,v in enumerate(rows,1))%251,90))
    pixels=bytearray()
    for row in rows:
        scan=b"".join(bytes([255*((row>>i)&1)])*12 for i in range(7,-1,-1))
        pixels.extend(scan*3)
    return pixels

def strip_pixels(cells):
    pixels=bytearray()
    for half in (0,1):
        scan=bytearray()
        for i in range(34):
            cell=cells[2*i+half+1]
            bgra=bytes(round(channel*255) for channel in (cell.blue,cell.green,cell.red,1)) if cell.shown else bytes(4)
            scan.extend(bgra*3)
        pixels.extend(scan*3)
    return pixels

class DraftTests(unittest.TestCase):
    def app(self, rows=()):
        app=App.__new__(App)
        app.cfg={**settings.DEFAULT,"ui":"it"}
        app.session=Mock(drafts=deque(rows))
        app.session.cancel.side_effect=app.session.drafts.clear
        app.active_draft=ORIGIN
        app.hold_submit=False
        app.hold_receipt=None
        app.clear_continuous_send()
        app.deferred_hwnd=app.dialog=None
        app.resume_listening=False
        app.missing_since=None
        app.request_until=0
        app.fg=Mock()
        app.opening_chat=None
        app.mic_cursor=None
        app.choosing_destination=False
        app.awaiting=app.manual_clip=None
        app.copy_requested=False
        app.confirmed=deque(maxlen=32)
        app.clip=Mock()
        app.next_attempt=0
        return app

    def tick(self,app):
        app.next_attempt=0
        app.fill_draft(False,True)

    def test_translation_backlog_drains_in_order_after_a_transient_miss(self):
        started=threading.Event()
        release=threading.Event()
        engine=Mock()
        def translate(phrase,cfg,cancelled):
            if phrase=="prima":
                started.set()
                if not release.wait(2): raise TimeoutError()
            return {"prima":"first","seconda":"second"}[phrase]
        engine.recognize.side_effect=translate
        session=Session(settings.DEFAULT.copy(),engine)
        self.addCleanup(session.close)
        self.addCleanup(release.set)
        origin=replace(ORIGIN,used=1,room=254)
        session.origin=origin
        session.submit("prima")
        self.assertTrue(started.wait(2))
        session.submit("seconda")
        self.assertEqual(session.pending,2)
        release.set()
        session.pool.submit(lambda:None).result(timeout=2)
        self.assertTrue(session.update())
        a=self.app()
        a.session=session
        a.awaiting=None
        a.confirmed=deque()
        with patch("app.read_badge",return_value=origin) as read,patch("app.paste_text",side_effect=[None,True,True]) as write:
            self.tick(a)
            self.assertEqual(session.drafts[0][2],origin)
            self.tick(a)
            read.return_value=replace(origin,used=6,room=249,flags=6,revision=3)
            self.tick(a)
            self.assertEqual([row[0] for row in session.drafts],["second"])
            self.tick(a)
            self.assertEqual(write.call_args.args[1]," second")
            read.return_value=replace(origin,used=13,room=242,flags=6,revision=4)
            self.tick(a)
            self.assertFalse(session.drafts)

    def test_badge_and_checksum(self):
        image=badge_pixels()
        self.assertEqual(d.decode(123,image),ORIGIN)
        image[4*(24+1):4*(24+1)+3]=bytes(3)
        self.assertIsNone(d.decode(123,image))
        self.assertIsNone(d.decode(123,bytes(len(image))))

    def test_changed_or_full_draft(self):
        for current in (None,replace(ORIGIN,route=13),replace(ORIGIN,hwnd=888),replace(ORIGIN,revision=3)):
            self.assertIsNone(d.append_text(ORIGIN,current,"ciao"))
        small=replace(ORIGIN,room=3)
        self.assertIsNone(d.append_text(small,small,"città"))
        prefix=replace(ORIGIN,used=3,room=252,flags=3)
        self.assertEqual(d.append_text(prefix,prefix,"città")," città")
        unprepared=replace(prefix,flags=2)
        self.assertIsNone(d.append_text(unprepared,unprepared,"ciao"))

    def test_companion_decodes_tiles_drawn_by_addon(self):
        from lupa.lua51 import LuaRuntime
        runtime=LuaRuntime()
        runtime.execute("""
            function GetTime() return 3 end
            ns={t=function(en,it) return en end}
            ChatFrameUtil={GetActiveWindow=function() return true end}
            UIParent={GetWidth=function() return 1920 end}
            function GetPhysicalScreenSize() return 1920,1080 end
            EventRegistry={RegisterCallback=function() end}
            cells={}
            function CreateFrame()
                local f=setmetatable({},{__index=function() return function() end end})
                function f:CreateFontString() return CreateFrame() end
                function f:CreateTexture()
                    local tile=CreateFrame()
                    function tile:SetColorTexture(r,g,b,a) self.red,self.green,self.blue=r,g,b end
                    function tile:SetShown(v) self.shown=v end
                    function tile:Hide() self.shown=false end
                    table.insert(cells,tile)
                    return tile
                end
                function f:SetScript(k,cb) update=cb end
                return f
            end
        """)
        source=Path(__file__).resolve().parents[1]/"TalkingForever"/"VoiceDraft.lua"
        runtime.eval("assert(loadstring(...))",source.read_text("utf8"))("TalkingForever",runtime.globals().ns)
        runtime.execute("ns.draftStatus=function() return 0x123456,2,0,255,1,33,0 end; ns.initVoiceDraft(); update()")
        pixels=strip_pixels(runtime.globals().cells)
        state=d.decode(123,pixels)
        self.assertEqual(state,replace(ORIGIN,destination=33,fingerprint=0))
        self.assertEqual(state.heartbeat,12)
        rendered={16:8,32:26,48:44,64:62}
        for y in range(d.STRIP_HEIGHT):
            for x in range(d.STRIP_WIDTH):
                i=4*(d.STRIP_WIDTH*y+x)
                if pixels[i]==24:
                    divisor=4 if y>=4 else 1
                    pixels[i:i+3]=bytes(color//divisor for color in (17,rendered[pixels[i+1]],rendered[pixels[i+2]]))
        self.assertEqual(d.decode(123,pixels),state)

    def test_native_windows_clipboard_and_partial_edit_limits(self):
        import subprocess
        fixture=Path(__file__).with_name("native_clipboard_fixture.py")
        run=subprocess.run([sys.executable,str(fixture)],capture_output=True,timeout=20)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_native_microphone_opens_and_controls_the_confirmed_draft_once(self):
        from lupa.lua51 import LuaRuntime
        lua=LuaRuntime()
        lua.execute("""
            ns={t=function(en,it) return en end,db={enabled=true}}
            mic={IsVisible=function() return true end, GetLeft=function() return 1810 end,
                 GetTop=function() return 560 end, GetWidth=function() return 40 end}
            ns.choosingDestination=function() return choosing end
            ChatFrameUtil={GetActiveWindow=function() return nil end}
            UIParent={GetWidth=function() return 1920 end, GetLeft=function() return 0 end,
                      GetTop=function() return 1080 end}
            function GetPhysicalScreenSize() return 1920,1080 end
            function InCombatLockdown() return false end
            function GetCurrentKeyBoardFocus() return nil end
            actions={["CTRL-SHIFT-F12"]="EXISTING"}
            overrides={}
            function GetBindingAction(chord,override)
                return (override and overrides[chord]) or actions[chord] or ""
            end
            function SetOverrideBinding(frame,priority,chord,command) overrides[chord]=command end
            function ClearOverrideBindings() overrides={} end
            C_Timer={After=function(_,cb) cb() end}
            EventRegistry={RegisterCallback=function() end}
            cells={}
            function CreateFrame()
                local f=setmetatable({},{__index=function() return function() end end})
                function f:CreateFontString() return CreateFrame() end
                function f:CreateTexture()
                    local tile=CreateFrame()
                    function tile:SetColorTexture(r,g,b,a) self.red,self.green,self.blue=r,g,b end
                    function tile:SetShown(v) self.shown=v end
                    function tile:Hide() self.shown=false end
                    table.insert(cells,tile)
                    return tile
                end
                function f:SetScript(k,cb)
                    if k=="OnEvent" then bind=cb elseif k=="OnUpdate" then update=cb end
                end
                return f
            end
        """)
        source=Path(__file__).resolve().parents[1]/"TalkingForever"/"VoiceDraft.lua"
        lua.eval("assert(loadstring(...))",source.read_text("utf8"))("TalkingForever",lua.globals().ns)
        lua.execute("""
            ns.initVoiceDraft(mic); bind(); update()
            assert(GetBindingAction('CTRL-SHIFT-F12',true)=='EXISTING')
            assert(GetBindingAction('CTRL-SHIFT-F11',true)=='TALKINGFOREVER_DRAFT')
        """)
        cells=lua.globals().cells
        def pixels():
            return strip_pixels(cells)
        a=self.app()
        a.active_draft=a.session.release_at=None
        a.session.stream=None
        a.session.ready=True
        draft=None
        def read(hwnd, decoder=d.decode):
            return draft if decoder is d.decode else decoder(hwnd,pixels())
        with patch("app.foreground",return_value=123),patch("app.read_badge",side_effect=read),patch("delivery.foreground",return_value=123),patch("delivery.read_badge",side_effect=read),patch("delivery.key_state",return_value=0),patch("delivery.send_input",return_value=6) as send:
            a.poll_mic(True)
            self.assertEqual(a.mic_bounds,(123,(1810,520,40)))
            lua.execute("ns.micAction(1)")
            a.poll_mic(True)
            a.poll_mic(True)
            self.assertIsNotNone(a.opening_chat)
            a.session.start.assert_not_called()
            a.cfg["mode"]="Always"
            draft=ORIGIN
            lua.execute("choosing=true; update(nil,.12)")
            a.poll_mic(True)
            self.assertTrue(a.choosing_destination)
            a.watch_chat(True)
            a.session.start.assert_not_called()
            draft=replace(ORIGIN,flags=17)
            lua.execute("choosing=false; update(nil,.12)")
            a.poll_mic(True)
            a.watch_chat(True)
            a.session.start.assert_called_once_with("always")
            events=send.call_args.args[1]
            self.assertEqual([(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in events],[(17,0),(16,0),(122,0),(122,2),(16,2),(17,2)])
            a.session.stream=True
            callbacks=Mock()
            a.session.release=callbacks.release
            a.copy=callbacks.copy
            a.cancel_phrase=callbacks.cancel
            lua.execute("ns.micAction(1); ns.micAction(2); ns.micAction(3)")
            a.poll_mic(True)
            a.poll_mic(True)
            self.assertEqual(send.call_count,1)
            self.assertEqual([item[0] for item in callbacks.mock_calls],["release","copy","cancel"])
            a.poll_mic(False)
            lua.execute("ns.micAction(1)")
            a.poll_mic(True)
            callbacks.release.assert_called_once()
            corrupted=pixels()
            for y in range(3):
                checksum_pixel=(y*d.STRIP_WIDTH+3*26+1)*4
                corrupted[checksum_pixel:checksum_pixel+3]=b"\x80"*3
            self.assertIsNone(d.decode_mic(123,corrupted))
            self.assertIsNone(d.decode_mic(123,bytes(d.STRIP_WIDTH*d.STRIP_HEIGHT*4)))
        lua.execute("""
            actions['CTRL-SHIFT-F11']='NEW_BINDING'
            bind(); update(nil,.12)
            assert(GetBindingAction('CTRL-SHIFT-F11',true)=='NEW_BINDING')
            assert(GetBindingAction('CTRL-SHIFT-F10',true)=='TALKINGFOREVER_DRAFT')
        """)

    def test_game_does_not_receive_control_characters(self):
        self.assertEqual(d.append_text(ORIGIN,ORIGIN,"/run\n|Hi"),"／run ¦Hi")
        for raw in ("\n","\r","\t","/run","|Htest","hello\x1b"):
            with self.assertRaises(ValueError):
                d.paste_text(ORIGIN,raw,Mock())

    def test_native_click_history_wraps_without_replaying_after_reload_or_capture_gap(self):
        a=self.app()
        a.toggle=Mock()
        a.copy=Mock()
        a.cancel_phrase=Mock()
        with patch("app.foreground",return_value=123),patch("app.read_badge") as read,patch("app.time.monotonic") as clock:
            clock.return_value=10
            read.return_value=d.MicSignal(1,254,0,False)
            a.poll_mic(True)
            read.return_value=d.MicSignal(1,0,6,False)
            a.poll_mic(True)
            a.toggle.assert_called_once_with("manual")
            a.copy.assert_called_once_with()
            a.cancel_phrase.assert_not_called()
            a.toggle.reset_mock()
            read.return_value=d.MicSignal(2,1,1,False)
            a.poll_mic(True)
            clock.return_value=11
            read.return_value=d.MicSignal(2,2,5,False)
            a.poll_mic(True)
            a.toggle.assert_not_called()

    def test_manual_microphone_waits_for_open_chooser_and_times_out_after_dismissal(self):
        a=self.app()
        a.active_draft=None
        a.opening_chat=(123,1.2)
        a.choosing_destination=True
        with patch("app.foreground",return_value=123),patch("app.read_badge",return_value=None),patch("app.time.monotonic") as clock:
            for now in (1,1.3,1.6,1.9,2.2):
                clock.return_value=now
                a.watch_chat(True)
                self.assertIsNotNone(a.opening_chat)
            a.choosing_destination=False
            clock.return_value=2.7
            a.watch_chat(True)
            self.assertIsNone(a.opening_chat)
            a.session.start.assert_not_called()

    def test_only_paste_chord_and_guard_before_and_after_clipboard(self):
        clip=Mock(owned=11)
        with patch("delivery.foreground",return_value=123),patch("delivery.read_badge",return_value=ORIGIN) as badge,patch("delivery.key_state",return_value=0),patch("delivery.sequence",return_value=11),patch("delivery.send_input",return_value=4) as send:
            self.assertTrue(d.paste_text(ORIGIN,"Città",clip))
            clip.copy.assert_called_once_with("Città")
            count,events,size=send.call_args.args
            self.assertEqual((count,size),(4,40))
            self.assertEqual([(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in events],[(17,0),(86,0),(86,2),(17,2)])
            send.reset_mock()
            badge.side_effect=[ORIGIN,None]
            self.assertIsNone(d.paste_text(ORIGIN,"ciao",clip))
            send.assert_not_called()

    def test_exact_receipt_then_next_in_same_input(self):
        first=replace(ORIGIN,destination=12,fingerprint=0)
        a=self.app([("città",0,first),("due",1,first)])
        with patch("app.read_badge",return_value=first) as read,patch("app.paste_text",return_value=True) as write:
            self.tick(a)
            write.assert_called_once_with(first,"città",a.clip)
            after=replace(first,used=6,room=249,revision=3,flags=6,fingerprint=d.signature_after(first,"città"))
            read.return_value=replace(after,fingerprint=1)
            self.tick(a)
            self.assertEqual(len(a.session.drafts),2)
            read.return_value=after
            self.tick(a)
            self.tick(a)
            write.assert_called_with(after," due",a.clip)
            read.return_value=replace(after,used=10,revision=4,fingerprint=d.signature_after(after," due"))
            self.tick(a)
            self.assertFalse(a.session.drafts)

    def test_manual_copy_waits_for_receipt_and_batches_whole_phrases(self):
        a=self.app([("uno",0,ORIGIN),("due",1,ORIGIN),("x"*250,2,ORIGIN)])
        with patch("app.read_badge",return_value=ORIGIN),patch("app.paste_text",return_value=True) as write:
            self.tick(a)
            a.copy()
            self.assertTrue(a.copy_requested)
            a.awaiting=(*a.awaiting[:-1],time.monotonic()-100)
            self.tick(a)
            self.tick(a)
            self.assertEqual(write.call_count,1)
            a.clip.copy.side_effect=OSError()
            a.copy()
            self.assertEqual(len(a.session.drafts),3)
            a.clip.copy.side_effect=None
            a.copy()
            a.clip.copy.assert_called_with("uno due")
            self.assertEqual([row[0] for row in a.session.drafts],["x"*250])

    def test_lost_paste_retries_only_if_game_continues_showing_identical_text(self):
        origin=replace(ORIGIN,destination=10,fingerprint=0,heartbeat=2)
        for interrupted in (True,False):
            a=self.app([("uno",0,origin),("due",1,origin)])
            with patch("app.read_badge",return_value=origin) as read,patch("app.paste_text",return_value=True) as write:
                self.tick(a)
                if interrupted:
                    read.return_value=None
                    self.tick(a)
                    self.assertFalse(a.session.drafts)
                    self.assertIsNone(a.awaiting)
                    write.assert_called_once()
                    continue
                read.return_value=replace(origin,heartbeat=15)
                a.awaiting=(*a.awaiting[:-1],time.monotonic()-1)
                self.tick(a)
                self.tick(a)
                self.assertEqual(write.call_count,2)
                self.assertEqual(len(a.session.drafts),2)

    def test_partial_unicode_paste_recovers_missing_suffix_then_drains_second_phrase(self):
        origin=replace(ORIGIN,destination=10,fingerprint=0,heartbeat=1)
        a=self.app([("città più",1,origin),("già",2,origin)])
        read=origin
        now=[0.]
        buffer=""
        pasted=[]
        # The first paste loses the last word. The second loses its final accent.
        def paste(state,value,clip):
            nonlocal read,buffer
            self.assertEqual(state,read)
            pasted.append(value)
            accepted=["città"," pi","ù"," già"][len(pasted)-1]
            self.assertTrue(value.startswith(accepted))
            buffer+=accepted
            used=len(buffer.encode("utf8"))
            read=replace(read,used=used,room=255-used,revision=read.revision+1,
                         flags=6,heartbeat=read.heartbeat+1,fingerprint=d.signature_after(origin,buffer))
            return True
        def step(seconds):
            nonlocal read
            now[0]+=seconds
            read=replace(read,heartbeat=(read.heartbeat+1)%256)
            a.fill_draft(False,True)
        with patch("app.time.monotonic",side_effect=lambda:now[0]),patch("app.read_badge",side_effect=lambda hwnd:read),patch("app.paste_text",side_effect=paste):
            step(.2);step(.2);step(2);step(.2);step(2);step(.2)
            self.assertEqual([r[0] for r in a.session.drafts],["già"])
            step(.2);step(.2)
            self.assertEqual(pasted,["città più"," più","ù"," già"])
            self.assertEqual(buffer,"città più già")
            self.assertEqual(len(a.session.drafts),0)

    def test_clear_after_partial_restarts_whole_unconfirmed_phrase(self):
        origin=replace(ORIGIN,destination=12,fingerprint=0,heartbeat=2)
        a=self.app([("prova",0,origin),("ancora",1,origin)])
        with patch("app.read_badge",return_value=origin) as read,patch("app.paste_text",return_value=True) as send:
            self.tick(a)
            read.return_value=replace(origin,revision=3,used=3,room=252,flags=6,fingerprint=d.signature_after(origin,"pro"))
            self.tick(a)
            read.return_value=replace(origin,revision=4,heartbeat=12)
            a.awaiting=(*a.awaiting[:-1],time.monotonic()-1)
            self.tick(a);self.tick(a)
            self.assertEqual([r.args[1] for r in send.call_args_list],["prova","prova"])
            self.assertEqual(len(a.session.drafts),2)

    def test_wrong_prefix_never_gets_a_suffix(self):
        origin=replace(ORIGIN,destination=10,fingerprint=42)
        state=replace(origin,revision=3,flags=6,used=3,room=252,fingerprint=d.signature_after(origin,"per"))
        self.assertIsNone(d.missing_suffix(origin,state,"prova"))
        self.assertIsNone(d.missing_suffix(origin,replace(state,fingerprint=d.signature_after(origin,"pro"),room=1),"prova"))

    def test_insert_cannot_move_fifo_to_reopened_chat(self):
        a=self.app([("uno",0,ORIGIN),("due",1,ORIGIN)])
        a.fg=Mock()
        with patch("app.foreground",return_value=123),patch("app.read_badge",return_value=replace(ORIGIN,route=2)),patch("app.paste_text") as send:
            a.insert_here()
            self.assertFalse(a.session.drafts)
            self.tick(a)
            send.assert_not_called()

    def test_changed_chat_or_full_input_stops_delivery(self):
        owned=replace(ORIGIN,revision=3,used=3,room=252,flags=6)
        for changed in (replace(owned,route=100),replace(owned,room=1)):
            a=self.app([("due",1,owned)])
            a.confirmed.extend([ORIGIN,owned])
            with patch("app.read_badge",return_value=changed),patch("app.paste_text") as write:
                self.tick(a)
                write.assert_not_called()
                self.assertFalse(a.session.drafts)
                self.assertIsNone(a.active_draft)

    def test_resume_appends_to_existing_text_after_focus_returns(self):
        draft=replace(ORIGIN,used=5,room=250,flags=2)
        a=self.app([("mondo",0,draft)])
        a.active_draft=draft
        a.session.trigger="always"
        a.session.release_at=None
        with patch("app.read_badge",return_value=replace(draft,flags=8)) as read,patch("app.move_to_end") as move,patch("app.paste_text") as paste:
            a.watch_chat(True)
            a.session.stop.assert_called_once_with(True)
            a.session.stream=None
            self.tick(a)
            paste.assert_not_called()
            read.return_value=draft
            a.watch_chat(True)
            a.session.start.assert_called_once_with("always")
            self.tick(a)
            move.assert_called_once_with(draft)
            paste.assert_not_called()
            read.return_value=replace(draft,flags=7)
            self.tick(a)
            paste.assert_called_once_with(read.return_value," mondo",a.clip)

    def test_deferred_chat_opens_only_for_completed_audio_and_binds_its_own_draft(self):
        for trigger,recording in (("manual","phrase"),("always","phrase")):
            for marked in (True,False):
                with self.subTest(trigger=trigger,marked=marked):
                    a=self.app()
                    a.active_draft=a.session.stream=a.session.release_at=None
                    a.cfg["open_after"]=True
                    a.session.ready=True
                    state=[None]
                    def read(hwnd,decoder=None):
                        return 11 if decoder is d.opening_key else state[0]
                    with patch("app.foreground",return_value=123),patch("app.read_badge",side_effect=read),patch("app.request_chat",return_value=True) as opening,patch("app.paste_text",return_value=True) as paste:
                        a.toggle(trigger)
                        a.session.start.assert_called_once_with(recording)
                        a.session.pending=1
                        a.watch_chat(True)
                        opening.assert_not_called()
                        a.session.pending=0
                        a.session.drafts.append(("ciao",1,None))
                        a.watch_chat(True)
                        opening.assert_called_once_with(123)
                        state[0]=replace(ORIGIN,flags=17 if marked else 1)
                        a.watch_chat(True)
                        self.tick(a)
                        if marked:
                            paste.assert_called_once_with(state[0],"ciao",a.clip)
                        else:
                            paste.assert_not_called()
                            self.assertFalse(a.session.drafts)

    def test_deferred_silence_and_focus_loss_do_not_open_chat(self):
        for game in (True,False):
            a=self.app()
            a.active_draft=a.session.stream=None
            a.deferred_hwnd=123
            a.session.pending=0
            with patch("app.foreground",return_value=123),patch("app.read_badge",return_value=12),patch("app.request_chat") as opening:
                a.watch_chat(game)
                self.assertIsNone(a.deferred_hwnd)
                opening.assert_not_called()

    def test_enter_requires_the_exact_unchanged_focused_receipt(self):
        receipt=replace(ORIGIN,flags=6,revision=3,used=4,room=251,fingerprint=123)
        with patch("delivery.foreground",return_value=123) as window,patch("delivery.read_badge",return_value=receipt) as read,patch("delivery.key_state",return_value=0) as keys,patch("delivery.send_input",return_value=2) as send:
            for state in (None,replace(receipt,route=42),replace(receipt,fingerprint=124),replace(receipt,flags=8)):
                read.return_value=state
                self.assertFalse(d.submit_draft(receipt))
            read.return_value=receipt
            window.return_value=456
            self.assertFalse(d.submit_draft(receipt))
            window.return_value=123
            keys.return_value=0x8000
            self.assertFalse(d.submit_draft(receipt))
            send.assert_not_called()
            keys.return_value=0
            self.assertTrue(d.submit_draft(receipt))
            self.assertEqual([(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in send.call_args.args[1]],[(13,0),(13,2)])

    def test_mouse5_opens_at_press_and_sends_only_when_enabled_after_receipt(self):
        from platform_win import Inputs
        for auto_send,release_before_open in product((False,True),repeat=2):
            with self.subTest(auto_send=auto_send,release_before_open=release_before_open):
                a=self.app()
                now=[1.]
                a.session=Session(a.cfg,Mock(),lambda:now[0])
                self.addCleanup(a.session.close)
                a.session.pool.submit(lambda:None).result(2)
                a.session.update()
                a.session.engine.recognize.return_value="prova"
                a.cfg.update(key_ptt="Mouse5",open_after=False,ptt_auto_send=auto_send)
                a.session.read_draft=lambda:a.active_draft
                a.active_draft=a.learn=a.source=None
                a.events=queue.SimpleQueue()
                a.prev={}
                a.hold_block=a.was_game=False
                a.exiting=True
                a.render=a.navigate=Mock()
                a.inputs=Inputs.__new__(Inputs)
                a.inputs.pads=Mock()
                a.inputs.pads.poll.return_value=([],False)
                state=[None]
                down=[True]
                def read(hwnd,decoder=None):
                    if decoder is d.decode_mic: return None
                    return 12 if decoder is d.opening_key else state[0]
                with patch("platform_win.key_state",side_effect=lambda vk:0x8000 if down[0] and vk==6 else 0),patch("app.foreground",return_value=123),patch("app.read_badge",side_effect=read),patch("app.request_chat",return_value=True) as opening,patch("session.sd.RawInputStream"),patch("app.paste_text",return_value=True) as paste,patch("app.submit_draft",return_value=True) as enter:
                    a.tick()
                    opening.assert_called_once_with(123)
                    self.assertEqual(a.session.trigger,"deferred_hold")
                    self.assertTrue(a.hold_submit)
                    draft=replace(ORIGIN,flags=17,fingerprint=0)
                    if not release_before_open: state[0]=draft
                    a.tick()
                    a.session.seg.finish=Mock(return_value=b"audio")
                    paste.assert_not_called()
                    down[0]=False
                    a.tick()
                    self.assertIsNotNone(a.session.release_at)
                    now[0]+=1
                    a.tick()
                    a.session.pool.submit(lambda:None).result(2)
                    state[0]=draft
                    a.tick()
                    paste.assert_called_once_with(draft,"prova",a.clip)
                    enter.assert_not_called()
                    state[0]=replace(draft,revision=3,flags=22,used=5,room=250,fingerprint=d.signature_after(draft,"prova"))
                    a.tick()
                    a.tick()
                    self.assertFalse(a.session.drafts)
                    if auto_send:
                        enter.assert_called_once_with(state[0])
                    else:
                        enter.assert_not_called()

    def test_silent_hold_and_cancel_disarm_enter(self):
        a=self.app()
        a.hold_submit=True
        a.session.pending=0
        a.session.stream=None
        with patch("app.submit_draft") as send:
            a.finish_send(True)
            self.assertFalse(a.hold_submit)
            a.hold_submit=True
            a.cancel_phrase()
            self.assertFalse(a.hold_submit)
            send.assert_not_called()

    def test_continuous_send_waits_for_explicit_stop_and_the_final_receipt(self):
        for trigger,enabled in product(("manual","always"),(False,True)):
            with self.subTest(trigger=trigger,enabled=enabled):
                a=self.app()
                a.cfg.update(ptt_auto_send=not enabled,continuous_auto_send=enabled)
                a.session.pending=0
                a.session.release_at=None
                draft=replace(ORIGIN,fingerprint=0)
                a.start_game(draft,trigger)
                a.session.stream=True
                first=replace(draft,revision=3,used=4,room=251,fingerprint=d.signature_after(draft,"ciao"),flags=6)
                final=replace(first,revision=4,used=9,room=246,fingerprint=d.signature_after(first," luna"))
                with patch("app.read_badge",return_value=draft) as read,patch("app.paste_text",return_value=True),patch("app.submit_draft",return_value=True) as enter:
                    a.session.drafts.append(("ciao",0,draft))
                    self.tick(a)
                    read.return_value=first
                    self.tick(a)
                    a.finish_send(True)
                    enter.assert_not_called()
                    a.toggle(trigger)
                    a.session.release.assert_called_once()
                    a.finish_send(True)
                    enter.assert_not_called()
                    a.session.stream=None
                    a.session.pending=1
                    a.finish_send(True)
                    enter.assert_not_called()
                    a.session.pending=0
                    a.session.drafts.append(("luna",1,first))
                    self.tick(a)
                    a.finish_send(True)
                    enter.assert_not_called()
                    read.return_value=final
                    self.tick(a)
                    self.assertFalse(a.session.drafts)
                    a.finish_send(True)
                    a.finish_send(True)
                    if enabled:
                        enter.assert_called_once_with(final)
                    else:
                        enter.assert_not_called()

    def test_silent_continuous_capture_never_sends_a_previous_draft(self):
        a=self.app()
        a.cfg["continuous_auto_send"]=True
        draft=replace(ORIGIN,used=4,room=251,fingerprint=123,flags=6)
        a.confirmed.append(draft)
        a.session.pending=0
        a.session.release_at=None
        a.start_game(draft,"manual")
        a.session.stream=True
        a.toggle("manual")
        a.session.stream=None
        with patch("app.submit_draft") as enter:
            a.finish_send(True)
        enter.assert_not_called()
        self.assertFalse(a.continuous_send_requested)

    def test_alt_tab_preserves_pending_work_only_for_the_same_input(self):
        for state in (ORIGIN, replace(ORIGIN,route=88)):
            a=self.app([("pending",0,ORIGIN)])
            a.session.trigger="always"
            a.session.release_at=None
            a.suspend_capture()
            a.watch_chat(False)
            a.session.cancel.assert_not_called()
            with patch("app.read_badge",return_value=state):
                a.watch_chat(True)
            self.assertEqual(bool(a.session.drafts),state==ORIGIN)
            self.assertEqual(a.session.start.called,state==ORIGIN)

    def test_end_moves_caret_only_in_verified_draft_without_modifiers(self):
        state=replace(ORIGIN,used=7,room=248,flags=2)
        with patch("delivery.foreground",return_value=state.hwnd),patch("delivery.read_badge",return_value=state),patch("delivery.key_state",return_value=0) as keys,patch("delivery.send_input",return_value=2) as send:
            self.assertTrue(d.move_to_end(state))
            self.assertEqual([(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in send.call_args.args[1]],[(0x23,0),(0x23,2)])
            keys.return_value=0x8000
            self.assertFalse(d.move_to_end(state))
            send.assert_called_once()

    def test_closing_input_discards_recording_ready_text_and_inflight_translation(self):
        for next_input in (None, replace(ORIGIN,route=77)):
            with self.subTest(next_input=next_input):
                started,release=threading.Event(),threading.Event()
                engine=Mock()
                def slow_translation(pcm,cfg,cancelled):
                    started.set()
                    release.wait(2)
                    return "late"
                engine.recognize.side_effect=slow_translation
                session=Session(settings.DEFAULT.copy(),engine)
                try:
                    session.pool.submit(lambda:None).result(2)
                    session.update()
                    a=self.app()
                    a.session=session
                    session.read_draft=lambda:a.active_draft
                    with patch("session.sd.RawInputStream") as stream,patch("app.read_badge",return_value=next_input),patch("app.paste_text") as paste:
                        a.start_game(ORIGIN,"always")
                        session.drafts.append(("ready",0,ORIGIN))
                        session.submit(b"in flight")
                        self.assertTrue(started.wait(2))
                        session.submit(b"waiting")
                        a.watch_chat(True)
                        stream.return_value.abort.assert_called_once()
                        self.assertIsNone(session.stream)
                        self.assertFalse(session.drafts)
                        self.assertEqual(session.pending,0)
                        a.start_game(replace(ORIGIN,route=78),"always")
                        release.set()
                        session.pool.submit(lambda:None).result(2)
                        self.assertFalse(session.update())
                        a.fill_draft(False,True)
                        paste.assert_not_called()
                        engine.recognize.assert_called_once()
                finally:
                    release.set()
                    session.close()

if __name__=="__main__":
    unittest.main(verbosity=2)
