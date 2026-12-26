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

def strip_pixels(cells, width=d.STRIP_WIDTH):
    pixels=bytearray()
    for half in (0,1):
        scan=bytearray()
        for i in range(width//3):
            cell=cells[2*i+half+1]
            # Re-encode the Lua state in the previous release's strip palette.
            green=round(cell.green*255)
            if green in (60,122):
                hi=(round(cell.red*255)-(151 if green==122 else 81))//8
                lo=(round(cell.blue*255)-(76 if green==122 else 32))//8
                bgra=bytes((24,16*(lo+1),16*(hi+1),255))
            else:
                bgra=bytes(4)
            scan.extend(bgra*3)
        pixels.extend(scan*3)
    return pixels

def grille_pixels(cells):
    pixels=bytearray(d.GRILLE_BYTES)
    for i in range(1,len(cells)+1):
        cell=cells[i]
        if cell.shown is False or not isinstance(cell.red,(float,int)): continue
        colour=bytes(round(c*255) for c in (cell.blue,cell.green,cell.red,1))
        for y in range(int(cell.y),int(cell.y+cell.height)):
            offset=4*(y*d.GRILLE_WIDTH+int(cell.x))
            pixels[offset:offset+4*int(cell.width)]=colour*int(cell.width)
    return pixels

class DraftTests(unittest.TestCase):
    def test_recording_light_keeps_the_bevel_readable_and_only_repaints_on_change(self):
        from desktop_ui import MicIndicator
        indicator=MicIndicator.__new__(MicIndicator)
        indicator.canvas,indicator.window=Mock(),Mock()
        indicator.hwnd,indicator.circle,indicator.view=321,1,None
        def client_rect(hwnd,out):
            rect=C.cast(out,C.POINTER(W.RECT)).contents
            rect.right,rect.bottom=1920,1080
            return True
        with patch.object(d,"_grille_hwnd",123),patch.object(d,"_grille_position",(500,400)), \
                patch("desktop_ui.foreground",return_value=123) as fg,patch("desktop_ui.set_dpi",return_value=None), \
                patch("desktop_ui.get_client_rect",side_effect=client_rect),patch("desktop_ui.client_to_screen",return_value=True), \
                patch("desktop_ui.set_window_pos") as move:
            button=(123,(490,390,54))
            for color in ("red","red","gold"):
                indicator.update(button,color)
            x,y,size,color=indicator.view
            self.assertEqual(color,"gold")
            self.assertTrue(506<=x and x+size<=536 and 406<=y and y+size<=436)
            indicator.canvas.coords.assert_called_once()
            self.assertEqual([call.kwargs["fill"] for call in indicator.canvas.itemconfigure.call_args_list
                              if "fill" in call.kwargs],["red","gold"])
            indicator.window.deiconify.assert_called_once()
            move.assert_called_once()
            fg.return_value=999
            indicator.update(button,"gold")
            indicator.window.withdraw.assert_called_once()
            self.assertIsNone(indicator.view)

    def app(self, phrases=(), draft=None):
        app=App.__new__(App)
        app.cfg={**settings.DEFAULT,"ui":"it"}
        app.session=Mock(drafts=deque(phrases),stream=None,pending=0,ready=True,release_at=None)
        app.session.cancel.side_effect=app.session.drafts.clear
        app.clip=Mock()
        app.reset_delivery()
        app.game_hwnd=123
        app.active_draft=draft
        app.continuous=True
        app.source="game"
        app.mic_cursor=None
        app.gamepad_cursor=None
        app.next_companion_check=0
        app.choosing_destination=False
        return app

    def tick(self,app):
        app.next_attempt=0
        app.watch_chat(True)
        app.fill_draft(True)

    def test_auto_send_preserves_existing_text_for_manual_review(self):
        for kind in ("hold","always"):
            typed=replace(ORIGIN,used=4,room=251,flags=7,destination=41,fingerprint=100)
            app=self.app()
            app.cfg.update(ptt_auto_send=True,continuous_auto_send=True)
            after=replace(typed,revision=3,used=7,room=248,flags=6,
                          fingerprint=d.signature_after(typed," hi"))
            with patch("app.foreground",return_value=123),patch("app.read_badge",return_value=typed) as read, \
                 patch("app.paste_text",return_value=True) as paste,patch("app.submit_draft") as submit:
                app.toggle(kind)
                app.session.drafts.append("hi")
                app.fill_draft(True)
                paste.assert_called_once_with(typed," hi",app.clip)
                read.return_value=after
                self.tick(app)
                self.tick(app)
                self.assertIsNone(app.send_receipt)
                submit.assert_not_called()
                self.assertTrue(app.review_prefix)
                if kind=="always":
                    read.side_effect=lambda h,decoder=d.decode: (after.route,41,7,after.fingerprint) if decoder is d.closed_send else None
                    app.watch_chat(True)
                    self.assertEqual(app.repeat_destination,41)
                    self.assertFalse(app.review_prefix)
                    self.assertTrue(app.auto_send)

    def test_late_chat_never_inherits_a_pending_phrase(self):
        for auto in (False,True):
            app=self.app(["not for this whisper"])
            app.auto_send=auto
            with patch("app.read_badge",return_value=replace(ORIGIN,destination=3,fingerprint=0)), \
                 patch("app.request_chat") as request,patch("app.paste_text") as paste,patch("app.submit_draft") as submit:
                app.fill_draft(True)
                request.assert_not_called()
                paste.assert_not_called()
                submit.assert_not_called()
                app.session.cancel.assert_called_once()

    def test_open_receipt_releases_translated_text_without_retry_delay(self):
        from speech import Engine
        from types import SimpleNamespace
        engine=Engine(Path("."),Path("."))
        engine.model=Mock()
        engine.model.transcribe.return_value=[SimpleNamespace(text="Sono pronto",probability=.98)]
        engine.mt_pair="it-en"
        engine.translate=Mock(return_value="I'm ready")
        phrase=engine.recognize(bytes(32000),dict(language="it",target="en"),lambda:False)
        engine.translate.assert_called_once_with("Sono pronto","it","en")
        app=self.app([phrase])
        app.auto_send=True
        draft=replace(ORIGIN,flags=17,destination=42,fingerprint=0)
        after=replace(draft,revision=3,flags=22,used=9,room=246,fingerprint=d.signature_after(draft,phrase))
        with patch("app.time.monotonic",return_value=100) as clock,patch("app.read_badge") as read, \
             patch("app.request_chat",return_value=True),patch("app.paste_text",return_value=True) as paste, \
             patch("app.submit_draft",return_value=True) as submit:
            read.return_value=None
            app.fill_draft(True)
            clock.return_value=100.03
            read.return_value=draft
            app.watch_chat(True)
            app.fill_draft(True)
            paste.assert_called_once_with(draft,"I'm ready",app.clip)
            read.return_value=after
            app.fill_draft(True)
            app.watch_chat(True)
            app.watch_chat(True)
            submit.assert_called_once_with(after)

    def test_bounded_retries_and_utf8_room(self):
        for room,phrase in ((255,"hello"),(3,"a/b")):
            draft=replace(ORIGIN,destination=8,fingerprint=0,room=room)
            app=self.app([phrase],draft)
            with patch("app.read_badge",return_value=draft),patch("app.paste_text",return_value=None) as paste, \
                 patch("app.move_to_end") as end,patch("app.time.monotonic",return_value=1) as clock:
                app.fill_draft(True)
                clock.return_value=10
                app.fill_draft(True)
                self.assertEqual(paste.call_count,int(room==255))
                end.assert_not_called()
                app.session.cancel.assert_called_once()

    def test_idle_capture_loses_open_binding(self):
        app=self.app()
        app.session.stream=True
        with patch("app.read_badge",return_value=None),patch("app.time.monotonic",return_value=2) as clock:
            app.watch_chat(True)
            app.session.cancel.assert_not_called()
            clock.return_value=3
            app.watch_chat(True)
            app.session.cancel.assert_called_once()

    def test_picker_does_not_extend_hard_deadline(self):
        app=self.app(["hello"])
        app.choosing_destination=True
        with patch("app.time.monotonic",return_value=5) as clock,patch("app.read_badge",return_value=None), \
             patch("app.request_chat",return_value=True):
            app.fill_draft(True)
            app.gamepad_session="always"
            app.watch_chat(True)
            clock.return_value=36
            app.watch_chat(True)
            app.session.cancel.assert_called_once()

    def test_f7_during_last_pause_frame_keeps_next_voice(self):
        from speech import Segmenter
        s=Session.__new__(Session)
        s.audio=queue.Queue()
        s.stream=True
        s.trigger="always"
        s.seg=Segmenter()
        s.discard_quiet=s.release_at=None
        s.seg.has_voice=lambda frame:frame==b"voice"
        s.submit=Mock()
        for frame in [b"voice"]*7+[b"quiet"]*(s.seg.pause-1): s.audio.put(frame)
        s.drain()
        s.audio.put(b"quiet")
        s.audio.put(b"voice")
        self.assertTrue(s.discard_phrase())
        s.submit.assert_not_called()
        s.drain()
        self.assertEqual(s.seg.voiced,1)

    def test_native_and_sdl_toggle_same_tick(self):
        app=self.app()
        app.exiting=True
        app.fg=Mock()
        app.fg.check.return_value=True
        app.was_game=True
        app.events=queue.SimpleQueue()
        app.inputs=Mock()
        app.prev={}
        app.inputs.poll.return_value=({"always":True,"ptt":False,"cancel":False},[{"A"}],False)
        app.learn=app.dialog=None
        app.navigate=app.render=Mock()
        app.session.start.side_effect=lambda mode:setattr(app.session,"stream",True)
        app.session.error=app.session.notice=""
        app.gamepad_cursor=(123,1,d.GamepadSignal(0,0,2),1.)
        signal=d.MicSignal(1,1,0,False,gamepad=d.GamepadSignal(1,3,3))
        def read(hwnd,decoder=d.decode):
            if decoder is d.decode_mic: return signal
            if decoder is d.opening_key: return 12
        with patch("app.foreground",return_value=123),patch("app.time.monotonic",return_value=1.1), \
             patch("app.read_badge",side_effect=read):
            app.tick()
            self.assertFalse(app.session.error)
            app.session.start.assert_called_once_with("always")
            app.session.release.assert_not_called()
            self.assertEqual(app.gamepad_session,"always")

    def test_lua_locator_and_bounded_reads_after_drag_resize_and_corruption(self):
        from lupa.lua51 import LuaRuntime
        runtime=LuaRuntime()
        runtime.execute("""
            ns={companionReady=true,activeChatBox=function() return true end,
                fakeStatus=function() return 7,1,0,255,1,42,0 end}
            function GetTime() return 1 end
            function InCombatLockdown() return false end
            width,height,scale=3840,2160,.5
            x,y=3180,1970
            function GetPhysicalScreenSize() return width,height end
            UIParent={GetWidth=function() return width*scale end,GetLeft=function() return 0 end,
                      GetTop=function() return height*scale end}
            cells={} marker={}
            function CreateFrame(_,_,parent)
                local f=setmetatable({},{__index=function() return function() end end})
                if not badge then badge=f end
                function f:GetLeft() return x*scale end
                function f:GetTop() return (height-y)*scale end
                function f:CreateTexture()
                    local t=setmetatable({},{__index=function() return function() end end})
                    function t:SetColorTexture(r,g,b) self.red,self.green,self.blue=r,g,b end
                    function t:SetSize(w,h) self.width,self.height=w/scale,h/scale end
                    function t:SetPoint(_,_,_,dx,dy) self.x,self.y=dx/scale,-dy/scale end
                    if f==badge then table.insert(cells,t) else table.insert(marker,t) end
                    return t
                end
                function f:SetScript(k,fn) if k=="OnUpdate" then update=fn end end
                return f
            end
        """)
        src=Path(__file__).resolve().parents[1]/"TalkingForever"/"VoiceDraft.lua"
        runtime.eval("assert(loadstring(...))",src.read_text("utf8"))("TalkingForever",runtime.globals().ns)
        runtime.execute("ns.draftStatus=ns.fakeStatus; ns.initVoiceDraft()")
        for width,height,x,y,scale in [(3840,2160,3180,1970,.5),(3840,2160,100,50,.5),
                                       (1920,1080,1878,1038,1),(1920,1080,0,0,1)]:
            runtime.execute(f"width,height,x,y,scale={width},{height},{x},{y},{scale}; update(nil,.13)")
            marker=bytearray(24*6*4)
            tiles=runtime.globals().marker
            self.assertEqual(len(tiles),16)
            for i in range(1,17):
                tile=tiles[i]
                color=bytes(round(c*255) for c in (tile.blue,tile.green,tile.red,1))
                for row in range(int(tile.y),int(tile.y)+3):
                    pos=4*(row*24+int(tile.x))
                    marker[pos:pos+12]=color*3
            badge=grille_pixels(runtime.globals().cells)
            calls=[]
            def capture(left,top,w,h):
                calls.append((left,top,w,h))
                self.assertTrue(0<=left<=width-w and 0<=top<=height-h and w<=48 and h<=48)
                if (left,top,w,h)==(12,12,24,6): return marker
                pixels=bytearray(w*h*4)
                for r in range(42):
                    start=4*((y-top+r)*w+x-left)
                    pixels[start:start+168]=badge[r*168:(r+1)*168]
                return pixels
            self.assertEqual(d._locate_badge(capture,width,height),(x,y))
            self.assertEqual(len(calls),2)
            marker[0:24*4*3]=bytes(24*4*3)
            self.assertIsNone(d._locate_badge(capture,width,height))
            self.assertEqual(len(calls),3)

    def test_worker_processes_overlapping_phrases_in_order(self):
        started=threading.Event()
        release=threading.Event()
        engine=Mock()
        def translate(phrase,cfg,cancelled):
            if phrase==b"prima":
                started.set()
                if not release.wait(2): raise TimeoutError()
            return {b"prima":"first",b"seconda":"second"}[phrase]
        engine.recognize.side_effect=translate
        session=Session(settings.DEFAULT.copy(),engine)
        self.addCleanup(session.close)
        self.addCleanup(release.set)
        session.submit(b"prima")
        self.assertTrue(started.wait(2))
        session.submit(b"seconda")
        self.assertEqual(session.pending,2)
        release.set()
        session.pool.submit(lambda:None).result(timeout=2)
        self.assertTrue(session.update())
        self.assertEqual(list(session.drafts),["first","second"])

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
            ns.activeChatBox=ChatFrameUtil.GetActiveWindow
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
                    function tile:SetPoint(_,parent,anchor,x,y) self.x,self.y=x,-y end
                    function tile:SetSize(w,h) self.width,self.height=w,h end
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
        runtime.execute("ns.companionReady=true; ns.draftStatus=function() return 0x123456,2,0,255,1,33,0 end; ns.initVoiceDraft(); update()")
        cells=runtime.globals().cells
        pixels=strip_pixels(cells)
        state=d.decode(123,grille_pixels(cells))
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

    def test_cleared_pad_box_closes_after_wow_resets_the_route(self):
        sent=replace(ORIGIN,used=4,flags=6,fingerprint=123,destination=33)
        rows=[218,0x12,0x34,0x56,2,0,0,33]
        rows.append(sum(i*v for i,v in enumerate(rows,1))%251)
        pixels=bytearray()
        for row in rows:
            scan=b"".join(bytes([255*((row>>i)&1)])*12 for i in range(7,-1,-1))
            pixels.extend(scan*3)
        self.assertIsNone(d.decode(123,pixels))
        self.assertEqual(d.cleared_pad_send(123,pixels),(sent.route,sent.revision,sent.destination))
        a=self.app(draft=sent)
        a.gamepad_session="hold"
        a.continuous=False
        a.send_receipt=sent
        a.sent_until=12
        with patch("app.read_badge",return_value=None),patch("delivery.foreground",return_value=123),patch("delivery.key_state",return_value=0),patch("delivery.read_badge",side_effect=lambda h,decoder:decoder(h,pixels)),patch("delivery.send_input",return_value=2) as keys:
            self.assertFalse(d.close_empty_pad_draft(replace(sent,destination=34),sent=True))
            a.finish_send(11)
            keys.assert_called_once()
            self.assertEqual([e.payload.keyboard.vk for e in keys.call_args.args[1]],[27,27])
            self.assertIsNone(a.send_receipt)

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
                 GetTop=function() return 560 end, GetWidth=function() return 40 end,
                 GetFrameStrata=function() return "LOW" end, GetFrameLevel=function() return 1 end}
            ns.choosingDestination=function() return choosing end
            ChatFrameUtil={GetActiveWindow=function() return nil end}
            ns.activeChatBox=ChatFrameUtil.GetActiveWindow
            UIParent={GetWidth=function() return 1920 end, GetLeft=function() return 0 end,
                      GetTop=function() return 1080 end}
            function GetPhysicalScreenSize() return 1920,1080 end
            function InCombatLockdown() return false end
            function GetCurrentKeyBoardFocus() return nil end
            actions={["CTRL-SHIFT-F6"]="EXISTING",["CTRL-SHIFT-F12"]="EXISTING"}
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
                    function tile:SetPoint(_,parent,anchor,x,y) self.x,self.y=x,-y end
                    function tile:SetSize(w,h) self.width,self.height=w,h end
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
            ns.initVoiceDraft(mic,nil,function() confirmations=(confirmations or 0)+1 end); bind(); update()
            assert(GetBindingAction('CTRL-SHIFT-F6',true)=='EXISTING')
            assert(GetBindingAction('CTRL-SHIFT-F5',true)=='TALKINGFOREVER_COMPANION')
        """)
        cells=lua.globals().cells
        def pixels():
            return strip_pixels(cells)
        grille=grille_pixels(cells)
        self.assertEqual(d.companion_key(123,grille),5)
        # The original microphone artwork occupies the centre, clear of all data pixels.
        for point,_ in d._BEVEL_SAMPLES:
            y,x=divmod(point//4,d.GRILLE_WIDTH)
            self.assertFalse(6<=x<36 and 6<=y<36)
        for x,y in ((4,6),(5,7),(0,0)):
            desktop=bytearray(100*60*4)
            for row in range(d.GRILLE_HEIGHT):
                pos=((y+row)*100+x)*4
                width=d.GRILLE_WIDTH*4
                desktop[pos:pos+width]=grille[row*width:(row+1)*width]
            gx,gy=d._find_grille(desktop,100,60)
            located=b"".join(desktop[((gy+r)*100+gx)*4:((gy+r)*100+gx)*4+width] for r in range(d.GRILLE_HEIGHT))
            self.assertEqual(d.companion_key(123,located),5)
        self.assertEqual(d.companion_key(123,pixels()),5)
        self.assertIsNone(d.opening_key(123,pixels()))
        self.assertIsNone(d.decode_mic(123,pixels()))

        def confirm(count,events,size):
            self.assertEqual([event.payload.keyboard.vk for event in events],[17,16,0x74,0x74,16,17])
            lua.execute("TalkingForever_ConfirmCompanion(); TalkingForever_ConfirmCompanion(); update(nil,.12)")
            return count

        def signal(hwnd,decoder):
            return decoder(hwnd,pixels())

        with patch("delivery.foreground",return_value=123),patch("delivery.read_badge",side_effect=signal),patch("delivery.key_state",return_value=0) as keys,patch("delivery.send_input",side_effect=confirm) as send:
            keys.side_effect=lambda vk:0x8000 if vk==17 else 0
            self.assertFalse(d.confirm_companion(123))
            keys.side_effect=None
            self.assertTrue(d.confirm_companion(123))
            self.assertFalse(d.confirm_companion(123))
            send.assert_called_once()
        self.assertIsNone(d.companion_key(123,pixels()))
        self.assertEqual(d.opening_key(123,pixels()),11)
        lua.execute("""
            assert(confirmations==1 and GetBindingAction('CTRL-SHIFT-F5',true)=='')
            assert(GetBindingAction('CTRL-SHIFT-F12',true)=='EXISTING')
            assert(GetBindingAction('CTRL-SHIFT-F11',true)=='TALKINGFOREVER_DRAFT')
        """)
        self.assertEqual(d.repeat_key(123,pixels()),10)
        lua.execute("""
            GetTime=function() return 1 end
            ns.padMode=function() return false end
            local yes=function() return true end
            local no=function() return false end
            local four=function() return 4 end
            local limit=function() return 255 end
            local box={chatFrame={},IsVisible=yes,HasFocus=yes,IsPassword=no,IsSecureText=no,
                       IsInIMECompositionMode=no,GetText=function() return 'ciao' end,
                       GetCursorPosition=four,GetNumLetters=four,GetMaxBytes=limit,GetMaxLetters=limit,
                       HookScript=function(self,key,fn) self[key]=fn end}
            ns.activeChatBox=function() return box end
            ns.context=function() return {kind='SAY'} end
            ns.available=yes
            sentRoute,_,_,_,_,sentDest,sentHash=ns.draftStatus()
            ns.noteChatSend(box)
            box:OnHide()
            ns.activeChatBox=function() end
            update(nil,.13)
        """)
        self.assertEqual(d.closed_send(123,grille_pixels(cells)),
                         (lua.globals().sentRoute,lua.globals().sentDest,4,lua.globals().sentHash))
        lua.execute("""
            local now=1
            GetTime=function() return now end
            ns.padMode=function() return true end
            ns.queuePadChat({HasFocus=function() return false end},{kind='SAY'})
            update(nil,.13)
            advance=function() now=5; update(nil,.13) end
        """)
        self.assertEqual(d.native_chat_key(123,pixels()),9)
        self.assertIsNone(d.opening_key(123,pixels()))
        lua.execute("advance()")
        self.assertIsNone(d.native_chat_key(123,pixels()))
        self.assertEqual(d.opening_key(123,pixels()),11)
        a=self.app()
        def read(hwnd, decoder=d.decode):
            return None if decoder is d.decode else decoder(hwnd,pixels())
        with patch("app.foreground",return_value=123),patch("app.read_badge",side_effect=read),patch("delivery.foreground",return_value=123),patch("delivery.read_badge",side_effect=read),patch("delivery.key_state",return_value=0),patch("delivery.send_input",return_value=6) as send:
            a.poll_mic(True)
            self.assertEqual(a.mic_bounds,(123,(1810,520,40)))
            lua.execute("ns.micAction(1)")
            a.poll_mic(True)
            a.poll_mic(True)
            a.session.start.assert_called_once_with("always")
            send.assert_not_called()
            a.session.drafts.append("ready")
            a.fill_draft(True)
            self.assertTrue(a.opening_until)
            events=send.call_args.args[1]
            self.assertEqual([(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in events],[(17,0),(16,0),(122,0),(122,2),(16,2),(17,2)])
            a.session.stream=True
            callbacks=Mock()
            a.session.release=callbacks.release
            a.cancel_phrase=callbacks.cancel
            lua.execute("ns.micAction(1); ns.micAction(3)")
            a.poll_mic(True)
            a.poll_mic(True)
            self.assertEqual([item[0] for item in callbacks.mock_calls],["release","cancel"])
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

    def test_gamepad_release_and_disconnect_use_the_visible_signal(self):
        from lupa.lua51 import LuaRuntime
        lua=LuaRuntime()
        lua.execute("""
            ns={db={enabled=true},companionReady=true}
            ns.activeChatBox=function() return nil end
            ns.draftStatus=function() return nil end
            ns.gamepadStatus=function() return true end
            UIParent={GetWidth=function() return 1920 end}
            function GetPhysicalScreenSize() return 1920,1080 end
            function InCombatLockdown() return false end
            now=3
            function GetTime() return now end
            cells={}
            function CreateFrame()
                local f=setmetatable({},{__index=function() return function() end end})
                function f:CreateTexture()
                    local tile=CreateFrame()
                    function tile:SetColorTexture(r,g,b) self.red,self.green,self.blue=r,g,b end
                    function tile:SetPoint(_,parent,anchor,x,y) self.x,self.y=x,-y end
                    function tile:SetSize(w,h) self.width,self.height=w,h end
                    function tile:SetShown(v) self.shown=v end
                    function tile:Hide() self.shown=false end
                    table.insert(cells,tile)
                    return tile
                end
                function f:SetScript(k,cb) if k=="OnUpdate" then update=cb end end
                return f
            end
        """)
        source=Path(__file__).resolve().parents[1]/"TalkingForever"/"VoiceDraft.lua"
        lua.eval("assert(loadstring(...))",source.read_text("utf8"))("TalkingForever",lua.globals().ns)
        lua.execute("ns.initVoiceDraft(); update(nil,.13)")
        def image():
            return strip_pixels(lua.globals().cells,d.GAMEPAD_STRIP_WIDTH)
        signal=d.decode_mic(123,image())
        grille=grille_pixels(lua.globals().cells)
        self.assertEqual(d.decode_mic(123,grille),signal)
        # A softened edge can preserve the microphone checksum and lose only the pad packet.
        first_pad,_=d._BEVEL_SAMPLES[68]
        grille[first_pad:first_pad+3]=bytes(3)
        self.assertIsNone(d.decode_mic(123,grille).gamepad)
        side=d.GRILLE_WIDTH+4
        screen=bytearray(side*side*4)
        for row in range(d.GRILLE_HEIGHT):
            pos=4*((row+2)*side+2)
            source=4*row*d.GRILLE_WIDTH
            screen[pos:pos+4*d.GRILLE_WIDTH]=grille[source:source+4*d.GRILLE_WIDTH]
        x,y=d._find_grille(screen,side,side)
        located=b"".join(screen[4*((y+r)*side+x):4*((y+r)*side+x+d.GRILLE_WIDTH)] for r in range(d.GRILLE_HEIGHT))
        self.assertEqual(d.decode_mic(123,located),signal)
        self.assertIsNone(signal.bounds)
        self.assertEqual(signal.gamepad,d.GamepadSignal(0,0,12))
        damaged=image()
        for row in range(3):
            checksum=(d.GAMEPAD_STRIP_WIDTH*row+3*39+1)*4
            damaged[checksum:checksum+3]=b"\x80"*3
        self.assertIsNone(d.decode_mic(123,damaged).gamepad)

        app=self.app()
        app.session.start.side_effect=lambda _:setattr(app.session,"stream",True)
        with patch("app.foreground",return_value=123),patch("app.time.monotonic",side_effect=lambda:lua.globals().now),patch("app.read_badge") as read:
            read.side_effect=lambda hwnd,decoder=d.decode: 12 if decoder is d.opening_key else decoder(hwnd,image())
            app.poll_mic(True)
            lua.execute("ns.gamepadAction(1)")
            app.poll_mic(True)
            app.poll_mic(True)
            app.session.start.assert_called_once_with("hold")
            app.session.release.assert_not_called()
            lua.execute("now=3.3; ns.gamepadAction(2)")
            app.poll_mic(True)
            app.poll_mic(True)
            app.session.release.assert_called_once()
            lua.execute("ns.gamepadAction(5); update(nil,.13)")
            app.poll_mic(True)
            app.session.cancel.assert_called_once()
            app.session.stream=None
            lua.execute("ns.gamepadAction(1); update(nil,.13)")
            app.poll_mic(True)
            self.assertEqual(app.gamepad_session,"hold")
            lua.execute("now=4.2")
            app.poll_mic(True)
            self.assertIsNone(app.gamepad_session)
            self.assertEqual(app.session.cancel.call_count,2)
            self.assertEqual(app.session.release.call_count,1)
            lua.execute("ns.gamepadAction(2); update(nil,.13)")
            app.poll_mic(True)
            app.session.release.assert_called_once()

    def test_native_click_history_wraps_without_replaying_after_reload_or_capture_gap(self):
        a=self.app()
        a.toggle=Mock()
        a.cancel_phrase=Mock()
        with patch("app.foreground",return_value=123),patch("app.read_badge") as read,patch("app.time.monotonic") as clock:
            clock.return_value=10
            read.return_value=d.MicSignal(1,254,0,False)
            a.poll_mic(True)
            read.return_value=d.MicSignal(1,0,7,False)
            a.poll_mic(True)
            a.toggle.assert_called_once_with("manual")
            a.cancel_phrase.assert_called_once_with()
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
        a.opening_until=1.2
        a.choosing_destination=True
        with patch("app.foreground",return_value=123),patch("app.read_badge",return_value=None),patch("app.time.monotonic") as clock:
            for now in (1,1.3,1.6,1.9,2.2):
                clock.return_value=now
                a.watch_chat(True)
                self.assertTrue(a.opening_until)
            a.choosing_destination=False
            clock.return_value=2.7
            a.watch_chat(True)
            self.assertFalse(a.opening_until)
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
        a=self.app(["città","due"],first)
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

    def test_lost_paste_retries_only_if_game_continues_showing_identical_text(self):
        origin=replace(ORIGIN,destination=10,fingerprint=0,heartbeat=2)
        for interrupted in (True,False):
            a=self.app(["uno","due"],origin)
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
        a=self.app(["città più","già"],origin)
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
            a.fill_draft(True)
        with patch("app.time.monotonic",side_effect=lambda:now[0]),patch("app.read_badge",side_effect=lambda hwnd:read),patch("app.paste_text",side_effect=paste):
            step(.2);step(.2);step(2);step(.2);step(2);step(.2)
            self.assertEqual(list(a.session.drafts),["già"])
            step(.2);step(.2)
            self.assertEqual(pasted,["città più"," più","ù"," già"])
            self.assertEqual(buffer,"città più già")
            self.assertEqual(len(a.session.drafts),0)

    def test_wrong_prefix_never_gets_a_suffix(self):
        origin=replace(ORIGIN,destination=10,fingerprint=42)
        state=replace(origin,revision=3,flags=6,used=3,room=252,fingerprint=d.signature_after(origin,"per"))
        self.assertIsNone(d.missing_suffix(origin,state,"prova"))
        self.assertIsNone(d.missing_suffix(origin,replace(state,fingerprint=d.signature_after(origin,"pro"),room=1),"prova"))

    def test_changed_chat_or_full_input_stops_delivery(self):
        owned=replace(ORIGIN,revision=3,used=3,room=252,flags=6)
        for changed in (replace(owned,route=100),replace(owned,room=1)):
            a=self.app(["due"],owned)
            with patch("app.read_badge",return_value=changed),patch("app.paste_text") as write:
                self.tick(a)
                write.assert_not_called()
                self.assertFalse(a.session.drafts)
                self.assertIsNone(a.active_draft)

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

    def test_pad_native_open_is_sent_once(self):
        a=self.app()
        a.opening_until=10
        with patch("app.read_badge",side_effect=lambda hwnd,decoder=d.decode: 9 if decoder is d.native_chat_key else None),patch("app.request_binding",return_value=True) as send,patch("app.time.monotonic",return_value=1):
            a.watch_chat(True)
            a.watch_chat(True)
            send.assert_called_once_with(123,d.native_chat_key)

    def test_pad_escape_only_closes_verified_empty_focused_box(self):
        empty=replace(ORIGIN,used=0,flags=1,fingerprint=0)
        with patch("delivery.foreground",return_value=empty.hwnd),patch("delivery.read_badge",return_value=empty) as read,patch("delivery.key_state",return_value=0),patch("delivery.send_input",return_value=2) as send:
            for other in (replace(empty,used=1),replace(empty,flags=8),replace(empty,route=999)):
                self.assertFalse(d.close_empty_pad_draft(other))
            send.assert_not_called()
            self.assertTrue(d.close_empty_pad_draft(empty))
            self.assertEqual([(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in send.call_args.args[1]],[(27,0),(27,2)])

    def test_manual_pad_send_releases_chat_and_preserves_continuous_listening(self):
        sent=replace(ORIGIN,used=4,destination=33)
        app=self.app(draft=sent)
        app.gamepad_session="always"
        app.auto_send=False
        with patch("app.read_badge",return_value=None),patch("app.close_empty_pad_draft",return_value=True) as close:
            app.watch_chat(True)
            close.assert_called_once_with(sent,sent=True)
        self.assertIsNone(app.active_draft)
        self.assertEqual(app.repeat_destination,33)
        self.assertTrue(app.continuous)

    def test_manual_enter_before_paste_receipt_reopens_for_next_phrase(self):
        origin=replace(ORIGIN,destination=33,fingerprint=0)
        signature=d.signature_after(origin,"prima")
        for gamepad in (False,True):
            with self.subTest(gamepad=gamepad):
                app=self.app(["prima","seconda"],origin)
                app.gamepad_session="always" if gamepad else None
                app.awaiting=(origin,5,signature,10)
                rows=[213,58,12,243,147,11,244,0x12,0x34,0x56,0,0,33,5,*signature.to_bytes(2,"big")]
                rows.append(sum(i*v for i,v in enumerate(rows,1))%251)
                pixels=b"".join(b"".join(bytes([255*((v>>i)&1)])*12 for i in range(7,-1,-1))*3 for v in rows)
                with patch("app.read_badge",side_effect=lambda hwnd,decoder=d.decode:decoder(hwnd,pixels)),patch("app.close_empty_pad_draft",return_value=False),patch("app.request_chat",return_value=True) as request:
                    self.tick(app)
                    self.assertEqual(list(app.session.drafts),["seconda"])
                    request.assert_called_once_with(123,repeat=True)
                    app.session.cancel.assert_not_called()
                    app.session.release.assert_not_called()

    def test_escape_without_send_receipt_ends_the_session(self):
        app=self.app(["pending"],replace(ORIGIN,used=4,destination=33))
        with patch("app.foreground",return_value=123),patch("app.read_badge",side_effect=lambda hwnd,decoder=d.decode:12 if decoder is d.opening_key else None):
            self.tick(app)
        app.session.cancel.assert_called_once()

    def test_end_moves_caret_only_in_verified_draft_without_modifiers(self):
        state=replace(ORIGIN,used=7,room=248,flags=2)
        with patch("delivery.foreground",return_value=state.hwnd),patch("delivery.read_badge",return_value=state),patch("delivery.key_state",return_value=0) as keys,patch("delivery.send_input",return_value=2) as send:
            self.assertTrue(d.move_to_end(state))
            self.assertEqual([(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in send.call_args.args[1]],[(0x23,0),(0x23,2)])
            keys.return_value=0x8000
            self.assertFalse(d.move_to_end(state))
            send.assert_called_once()

    def test_auto_send_can_keep_the_same_verified_whisper_open(self):
        receipt=replace(ORIGIN,flags=6,revision=3,used=4,room=251,destination=21,fingerprint=123)
        empty=replace(receipt,flags=1,revision=4,used=0,room=255,fingerprint=0)
        app=self.app(["next phrase"],receipt)
        app.send_receipt=receipt
        with patch("app.read_badge",return_value=receipt) as read,patch("app.submit_draft",return_value=True) as send:
            app.finish_send(10)
            read.return_value=empty
            app.finish_send(11)
            send.assert_called_once_with(receipt)
        self.assertEqual(app.active_draft,empty)
        self.assertEqual(app.repeat_destination,receipt.destination)
        self.assertIsNone(app.send_receipt)
        self.assertEqual(list(app.session.drafts),["next phrase"])

    def test_dictation_routes_one_shot_and_continuous_messages(self):
        for mode,auto,gamepad in product(("hold","always"),(False,True),(False,True)):
            with self.subTest(mode=mode,auto=auto,gamepad=gamepad):
                app=self.app()
                app.cfg.update(ptt_auto_send=auto if mode=="hold" else not auto,
                               continuous_auto_send=auto if mode=="always" else not auto)
                app.session.start.side_effect=lambda _:setattr(app.session,"stream",True)
                live=None
                opens=[]
                sent=[]
                pasted=[]
                now=[10.]
                def read(hwnd,decoder=d.decode):
                    if decoder is d.closed_send and sent:
                        last=sent[-1]
                        return last.route,last.destination,last.used,last.fingerprint
                    return live if decoder is d.decode else (12 if live is None else None)
                def request(hwnd,repeat=False):
                    opens.append(repeat)
                    return True
                def paste(draft,text,clipboard):
                    nonlocal live
                    self.assertEqual(draft,live)
                    pasted.append(text)
                    used=draft.used+len(text.encode("utf8"))
                    live=replace(draft,used=used,room=255-used,revision=draft.revision+1,
                                 fingerprint=d.signature_after(draft,text),flags=6)
                    return True
                def send(draft):
                    nonlocal live
                    self.assertEqual(draft,live)
                    sent.append(draft)
                    live=None
                    return True
                def step():
                    now[0]+=.15
                    self.tick(app)
                with patch("app.foreground",return_value=123),patch("app.read_badge",side_effect=read),patch("app.request_chat",side_effect=request),patch("app.paste_text",side_effect=paste),patch("app.submit_draft",side_effect=send),patch("app.time.monotonic",side_effect=lambda:now[0]):
                    if gamepad:
                        app.gamepad_action(1 if mode=="hold" else 3)
                    else:
                        app.toggle(mode)
                    app.session.start.assert_called_once_with(mode)
                    step()
                    self.assertFalse(opens)
                    app.session.drafts.append("prima")
                    if mode=="hold":
                        step()
                        self.assertFalse(opens)
                        if gamepad:
                            app.gamepad_action(2)
                            app.session.release.assert_called_once()
                        app.session.stream=None
                    step()
                    self.assertEqual(opens,[False])
                    live=replace(ORIGIN,flags=17,destination=33,fingerprint=0)
                    step()
                    if mode=="always" and auto:
                        app.session.drafts.append("seconda")
                    step()
                    self.assertFalse(sent)
                    step()
                    self.assertEqual(len(sent),int(auto))
                    self.assertEqual(pasted,["prima"])
                    if mode=="always":
                        if not auto: app.session.drafts.append("seconda")
                        step()
                        if auto:
                            self.assertEqual(opens,[False,True])
                            live=replace(ORIGIN,route=ORIGIN.route+1,flags=17,destination=33,fingerprint=0)
                            step(); step(); step()
                            self.assertEqual([receipt.used for receipt in sent],[5,7])
                            self.assertEqual(pasted,["prima","seconda"])
                            app.session.cancel.assert_not_called()
                            self.assertTrue(app.session.stream)
                        else:
                            self.assertEqual(opens,[False])
                            self.assertEqual(pasted,["prima"," seconda"])
                            self.assertFalse(sent)
                        if gamepad:
                            app.gamepad_action(4)
                            app.session.release.assert_called_once()

    def test_repeat_to_a_different_destination_is_discarded(self):
        app=self.app(["wrong recipient"])
        app.auto_send=True
        app.repeat_destination=33
        app.opening_until=time.monotonic()+10
        wrong=replace(ORIGIN,flags=17,destination=44,fingerprint=0)
        with patch("app.read_badge",return_value=wrong),patch("app.paste_text") as paste,patch("app.submit_draft") as send:
            self.tick(app)
            paste.assert_not_called()
            send.assert_not_called()
            self.assertFalse(app.session.drafts)

    def test_switching_away_discards_unprocessed_phrases(self):
        app=self.app(["pending"])
        app.suspend_capture()
        app.watch_chat(False)
        self.assertFalse(app.session.drafts)
        app.session.cancel.assert_called_once()

if __name__=="__main__":
    unittest.main(verbosity=2)
