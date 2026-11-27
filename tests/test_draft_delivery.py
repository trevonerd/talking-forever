import ctypes as C
from ctypes import wintypes as W
from collections import deque
from dataclasses import replace
from pathlib import Path
import sys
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

class DraftTests(unittest.TestCase):
    def app(self, rows=()):
        app=App.__new__(App)
        app.cfg={"ui":"it"}
        app.session=Mock(drafts=deque(rows))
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
        with patch("app.read_badge",return_value=None) as read,patch("app.paste_text",side_effect=[None,True,True]) as write:
            self.tick(a)
            write.assert_not_called()
            read.return_value=origin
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
                    function tile:SetColorTexture(r,g,b,a) self.value=r end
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
        cells=runtime.globals().cells
        pixels=bytearray()
        for row in range(18):
            scan=b"".join(bytes([255*cells[row*8+col+1].value])*12 for col in range(8))
            pixels.extend(scan*3)
        state=d.decode(123,pixels)
        self.assertEqual(state,replace(ORIGIN,destination=33,fingerprint=0))
        self.assertEqual(state.heartbeat,12)

    def test_native_windows_clipboard_and_partial_edit_limits(self):
        import subprocess
        fixture=Path(__file__).with_name("native_clipboard_fixture.py")
        run=subprocess.run([sys.executable,str(fixture)],capture_output=True,timeout=20)
        self.assertEqual(run.returncode,0,run.stderr)

    def test_closed_chat_marker_opens_configured_binding_on_single_mic_click(self):
        from lupa.lua51 import LuaRuntime
        lua=LuaRuntime()
        lua.execute("""
            ns={t=function(en,it) return en end,db={enabled=true}}
            ChatFrameUtil={GetActiveWindow=function() return nil end}
            UIParent={GetWidth=function() return 1920 end}
            function GetPhysicalScreenSize() return 1920,1080 end
            function InCombatLockdown() return false end
            function GetCurrentKeyBoardFocus() return nil end
            actions={["CTRL-SHIFT-F12"]="EXISTING"}
            function GetBindingAction(chord) return actions[chord] or "" end
            function SetOverrideBinding(frame,priority,chord,command) actions[chord]=command end
            C_Timer={After=function(_,cb) cb() end}
            EventRegistry={RegisterCallback=function() end}
            cells={}
            function CreateFrame()
                local f=setmetatable({},{__index=function() return function() end end})
                function f:CreateFontString() return CreateFrame() end
                function f:CreateTexture()
                    local tile=CreateFrame()
                    function tile:SetColorTexture(r,g,b,a) self.value=r end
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
        lua.execute('ns.initVoiceDraft(); bind(); update(); assert(actions["CTRL-SHIFT-F12"]=="EXISTING"); assert(actions["CTRL-SHIFT-F11"]=="TALKINGFOREVER_DRAFT")')
        cells=lua.globals().cells
        pixels=bytearray()
        for row in range(5):
            scan=b"".join(bytes([255*cells[row*8+col+1].value])*12 for col in range(8))
            pixels.extend(scan*3)
        a=Mock(drag=None)
        a.session.stream=None
        a.session.ready=True
        with patch("app.foreground",return_value=123),patch("delivery.foreground",return_value=123),patch("delivery.read_badge",side_effect=lambda hwnd,fn:fn(hwnd,pixels)),patch("delivery.key_state",return_value=0),patch("delivery.send_input",return_value=6) as send:
            App.drag_end(a,None)
            a.toggle.assert_called_once_with("manual")
            events=send.call_args.args[1]
            self.assertEqual([(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in events],[(17,0),(16,0),(122,0),(122,2),(16,2),(17,2)])
            a.session.stream=True
            App.drag_end(a,None)
            self.assertEqual(send.call_count,1)
            a.drag=(10,20,30,40,True)
            with patch("app.settings.save"):
                App.drag_end(a,None)
            self.assertEqual(a.toggle.call_count,2)

    def test_game_does_not_receive_control_characters(self):
        self.assertEqual(d.append_text(ORIGIN,ORIGIN,"/run\n|Hi"),"／run ¦Hi")
        for raw in ("\n","\r","\t","/run","|Htest","hello\x1b"):
            with self.assertRaises(ValueError):
                d.paste_text(ORIGIN,raw,Mock())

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

    def test_exact_receipt_then_next_in_reopened_same_destination(self):
        first=replace(ORIGIN,destination=12,fingerprint=0)
        reopened=replace(first,route=77)
        a=self.app([("città",0,first),("due",1,first)])
        with patch("app.read_badge",return_value=replace(reopened,destination=13)) as read,patch("app.paste_text",return_value=True) as write:
            self.tick(a)
            write.assert_not_called()
            read.return_value=reopened
            self.tick(a)
            write.assert_called_once_with(reopened,"città",a.clip)
            after=replace(reopened,used=6,room=249,revision=3,flags=6,fingerprint=d.signature_after(reopened,"città"))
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

    def test_unconfirmed_or_full_head_keeps_order_and_manual_batch_stays_available(self):
        a=self.app([("uno",0,ORIGIN),("due",1,ORIGIN),("x"*250,2,ORIGIN)])
        with patch("app.read_badge",return_value=replace(ORIGIN,room=1)) as read,patch("app.paste_text",return_value=True) as write:
            self.tick(a)
            write.assert_not_called()
            read.return_value=ORIGIN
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
                read.return_value=replace(origin,heartbeat=15)
                a.awaiting=(*a.awaiting[:-1],time.monotonic()-1)
                self.tick(a)
                self.tick(a)
                self.assertEqual(write.call_count,1 if interrupted else 2)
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

    def test_explicit_retarget_resumes_originless_fifo(self):
        a=self.app([("uno",0,None),("due",1,replace(ORIGIN,route=2))])
        a.fg=Mock()
        with patch("app.foreground",return_value=123),patch("app.read_badge",return_value=ORIGIN),patch("app.paste_text",return_value=True) as send:
            self.tick(a)
            send.assert_not_called()
            a.insert_here()
            self.assertTrue(all(item[2]==ORIGIN for item in a.session.drafts))
            self.tick(a)
            send.assert_called_once_with(ORIGIN,"uno",a.clip)

    def test_manual_edit_or_selection_preserves_queue(self):
        owned=replace(ORIGIN,revision=3,used=3,room=252,flags=6)
        for changed in (replace(owned,revision=4),replace(owned,flags=2),replace(owned,route=100)):
            a=self.app([("due",1,owned)])
            a.confirmed.extend([ORIGIN,owned])
            with patch("app.read_badge",return_value=changed),patch("app.paste_text") as write:
                self.tick(a)
                write.assert_not_called()
                self.assertEqual(a.session.drafts[0][2],owned)

if __name__=="__main__":
    unittest.main(verbosity=2)
