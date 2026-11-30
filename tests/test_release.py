import hashlib
import io
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from xml.etree import ElementTree

import numpy as np
from lupa.lua51 import LuaRuntime
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"companion"))
import platform_win as win
import settings
from speech import Engine, Segmenter, literal, acquire, translation_model
from session import Session
from app import App

class Recognition(unittest.TestCase):
    def test_silence_and_quiet_noise(self):
        s=Segmenter()
        rng=np.random.default_rng(11)
        for _ in range(200):
            self.assertFalse(s.feed(rng.integers(-25,25,480,dtype="int16").tobytes(),True))
        self.assertEqual(s.finish(),b"")
        self.assertLessEqual(len(s.pre),8)

    def test_literal_removes_controls_and_chat_markup(self):
        self.assertEqual(literal(" \u200b/run\r\nfoo |H"),"／run foo ¦H")

    def test_corrupt_download_never_promoted(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            with patch("urllib.request.urlopen",return_value=io.BytesIO(b"bad")):
                with self.assertRaises(ValueError):
                    acquire("x",3,hashlib.sha256(b"yes").hexdigest(),"https://invalid",path,path,lambda *a:None)
            self.assertFalse(list(path.iterdir()))

    def test_offline_cached_model(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)
            (path/"m").write_bytes(b"yes")
            with patch("urllib.request.urlopen",side_effect=AssertionError):
                self.assertEqual(acquire("m",3,hashlib.sha256(b"yes").hexdigest(),"",path,path,None),path/"m")

    def test_precision_keeps_direct_whisper_translation_supported(self):
        engine=Engine(ROOT,ROOT)
        with patch("speech.acquire",return_value=Path("model")) as acquire_model,patch("pywhispercpp.model.Model"):
            cfg={**settings.DEFAULT,"profile":"Precision","language":"fr","target":"en"}
            engine.prepare(cfg,Mock())
            self.assertEqual(acquire_model.call_args.args[0],"ggml-small-q5_1.bin")
            self.assertIsNone(engine.mt_pair)
            engine.prepare({**cfg,"target":"off"},Mock())
            self.assertEqual(acquire_model.call_args.args[0],"ggml-large-v3-turbo-q5_0.bin")

    def test_multilingual_translation_uses_detected_source_and_requested_target(self):
        engine=Engine(ROOT,ROOT)
        engine.mt_pair="m2m100"
        engine.model=Mock()
        engine.model.auto_detect_language.return_value=(("ja",.9),{})
        engine.model.transcribe.return_value=[Mock(text="準備できた。入口で会おう。",probability=.9)]
        translator=Mock()
        translator.translate_batch.return_value=[Mock(hypotheses=[["__fr__","Prêts."]]),Mock(hypotheses=[["__fr__","À l’entrée."]])]
        tokenizer=Mock()
        tokenizer.encode.side_effect=lambda sentence,**_: [sentence]
        tokenizer.decode.side_effect=lambda words: "".join(words)
        engine.mt=(translator,tokenizer,tokenizer)
        cfg={**settings.DEFAULT,"target":"fr"}
        self.assertEqual(engine.recognize(bytes(1600),cfg,lambda:False),"Prêts. À l’entrée.")
        self.assertEqual(engine.model.transcribe.call_args.kwargs["language"],"ja")
        self.assertFalse(engine.model.transcribe.call_args.kwargs["translate"])
        self.assertIn("Orgrimmar",engine.model.transcribe.call_args.kwargs["initial_prompt"])
        self.assertEqual(translator.translate_batch.call_args.args[0],[["__ja__","準備できた。","</s>"],["__ja__","入口で会おう。","</s>"]])
        self.assertEqual(translator.translate_batch.call_args.kwargs["target_prefix"],[["__fr__"],["__fr__"]])
        translator.translate_batch.reset_mock()
        self.assertEqual(engine.recognize(bytes(1600),{**cfg,"target":"ja"},lambda:False),"準備できた。入口で会おう。")
        translator.translate_batch.assert_not_called()

    def test_translation_routes_preserve_dedicated_models_and_validate_languages(self):
        self.assertEqual(translation_model("en","it"),"en-it")
        self.assertEqual(translation_model("it","en"),"it-en")
        self.assertEqual(translation_model("auto","it"),"m2m100")
        self.assertEqual(translation_model("es","de"),"m2m100")
        self.assertIsNone(translation_model("jw","jv"))
        with self.assertRaisesRegex(ValueError,"Translation from HAW is unavailable"):
            translation_model("haw","es")
        with tempfile.TemporaryDirectory() as directory,patch.object(settings,"HOME",Path(directory)):
            settings.save({**settings.DEFAULT,"language":"es","target":"de"})
            saved,repaired=settings.load()
            self.assertEqual((saved["language"],saved["target"],repaired),("es","de",False))

    def test_english_speech_translation_preview_shows_source_before_translation(self):
        engine=Engine(ROOT,ROOT)
        engine.model=Mock()
        engine.model.auto_detect_language.return_value=(("fr",.9),{})
        steps=[]
        def decode(_audio,**kwargs):
            steps.append(kwargs["translate"])
            return [Mock(text="Hello." if kwargs["translate"] else "Bonjour.",probability=.9)]
        engine.model.transcribe.side_effect=decode
        result=engine.recognize(bytes(1600),{**settings.DEFAULT,"target":"en"},lambda:False,
                                preview=lambda language,text:steps.append((language,text)))
        self.assertEqual(steps,[False,("fr","Bonjour."),True])
        self.assertEqual(result,"Hello.")

class Controls(unittest.TestCase):
    def test_invalid_or_overlapping_bindings(self):
        for values in ({"pad_ptt":"LB+RB","pad_cancel":"LB"},{"key_cancel":"Mouse4"},
                       {"key_ptt":"Alt"},{"key_ptt":"F99"},{"pad_ptt":"B0"},{"pause_ms":2}):
            with self.assertRaises(ValueError): settings.validate(dict(settings.DEFAULT,**values))

    def test_corrupt_settings(self):
        with tempfile.TemporaryDirectory() as d,patch.object(settings,"HOME",Path(d)):
            (Path(d)/"settings.json").write_text("[1,2]")
            cfg,repaired=settings.load()
            self.assertTrue(repaired)
            self.assertEqual(cfg["mode"],"Always")

    def test_auto_send_preferences_are_independent_and_default_off(self):
        with tempfile.TemporaryDirectory() as d,patch.object(settings,"HOME",Path(d)):
            path=Path(d)/"settings.json"
            path.write_text('{"mode":"PTT","ptt_auto_send":true}',encoding="utf8")
            cfg,repaired=settings.load()
            self.assertFalse(repaired)
            self.assertEqual(cfg["mode"],"PTT")
            self.assertTrue(cfg["ptt_auto_send"])
            self.assertFalse(cfg["continuous_auto_send"])
            cfg.update(ptt_auto_send=False,continuous_auto_send=True)
            settings.save(cfg)
            cfg,repaired=settings.load()
            self.assertFalse(repaired)
            self.assertFalse(cfg["ptt_auto_send"])
            self.assertTrue(cfg["continuous_auto_send"])

    def test_poll_keyboard_mouse_and_controller(self):
        inputs=win.Inputs.__new__(win.Inputs)
        inputs.pads=Mock()
        cfg=dict(settings.DEFAULT,key_ptt="Ctrl+Mouse4",pad_ptt="LB+RB")
        def poll(pads,keys):
            inputs.pads.poll.return_value=(pads,False)
            with patch.object(win,"key_state",side_effect=lambda v:0x8000 if v in keys else 0):
                return inputs.poll(cfg)[0]["ptt"]
        self.assertFalse(poll([{"LB"},{"RB"}],[]))
        self.assertTrue(poll([{"LB","RB"}],[]))
        self.assertTrue(poll([], [0x11,5]))
        self.assertFalse(poll([], [0x11,5,0x10]))
        self.assertFalse(poll([],[]))

    def test_alt_tab_suspends_capture_and_preserves_queue(self):
        a=Mock()
        a.events.empty.return_value=True
        a.fg.check.return_value=False
        a.was_game=True
        a.inputs.poll.return_value=(dict.fromkeys(win.ACTIONS,False),[],False)
        a.learn=None
        a.cfg=settings.DEFAULT.copy()
        a.copy_requested=False
        a.manual_clip=None
        a.exiting=True
        a.session.update.return_value=False
        a.source="game"
        App.tick(a)
        a.suspend_capture.assert_called_once()
        a.mute.assert_not_called()

    def test_ptt_edges_and_controller_removal(self):
        a=Mock()
        a.events.empty.return_value=True
        a.fg.check.return_value=True
        a.was_game=True
        a.learn=a.dialog=None
        a.cfg=settings.DEFAULT.copy()
        a.copy_requested=False
        a.manual_clip=None
        a.exiting=True
        a.hold_block=False
        a.prev={}
        a.session.update.return_value=False
        a.session.trigger="hold"
        a.session.release_at=None
        for held,lost in ((True,False),(True,False),(False,False),(False,True)):
            a.inputs.poll.return_value=({**dict.fromkeys(win.ACTIONS,False),"ptt":held},[],lost)
            App.tick(a)
        a.toggle.assert_called_once_with("hold")
        a.session.release.assert_called_once_with()
        a.suspend_capture.assert_called_once()
        a.mute.assert_not_called()

    def test_keyboard_shortcut_capture(self):
        import os
        from options import Options
        view=Mock()
        view.app.fg.pid=os.getpid()
        view.app.learn=None
        view.keyvars={"always":Mock()}
        down=set()
        with patch("options.key_state",side_effect=lambda vk:0x8000 if vk in down else 0):
            Options.learn_key(view,"always")
            for keys in ((17,),(17,32),(32,),()):
                down=set(keys)
                view.app.learn([])
        view.keyvars["always"].set.assert_called_once_with("Ctrl+Space")
        self.assertIsNone(view.app.learn)

    def test_clipboard_clears_only_owned_sequence(self):
        clip=win.Clipboard(1)
        with patch.object(win,"clipboard_open",return_value=True),patch.object(win,"clipboard_close"),patch.object(win,"clipboard_empty") as clear,patch.object(win,"sequence",return_value=8):
            clip.owned=7
            clip.clear()
            clear.assert_not_called()
            clip.owned=8
            clip.clear()
            clear.assert_called_once()

class SessionTests(unittest.TestCase):
    def setUp(self):
        self.s=Session(settings.DEFAULT.copy(),Mock())
        self.addCleanup(self.s.close)
        for _ in range(100):
            self.s.update()
            if self.s.ready: break
            time.sleep(.001)

    def result(self,data,tag=None):
        job=object()
        self.s.jobs.add(job)
        result=("result",self.s.epoch if tag is None else tag,(job,data))
        self.s.events.put(result)
        self.s.update()
        return result

    def test_duplicate_and_cancel(self):
        first=self.result("Ciao")
        self.s.events.put(first)
        self.s.update()
        self.assertEqual(len(self.s.drafts),1)
        self.result("Ciao")
        self.assertEqual(len(self.s.drafts),2)
        old=self.s.epoch
        self.s.cancel()
        self.result("late",old)
        self.assertFalse(self.s.drafts)

    def test_release_tail_and_cancel(self):
        clock=[10.]
        self.s.clock=lambda:clock[0]
        with patch("session.sd.RawInputStream") as stream,patch.object(self.s,"submit") as submit:
            self.s.start("hold")
            self.s.seg.vad=Mock()
            self.s.seg.vad.is_speech.return_value=True
            frame=(np.ones(480,dtype="<i2")*3000).tobytes()
            for _ in range(3): self.s.audio.put(frame)
            self.s.release()
            self.s.update()
            self.assertTrue(self.s.stream)
            self.s.audio.put(frame)
            clock[0]+=.37
            self.s.update()
            submit.assert_called_once_with(frame*4)
            stream.return_value.stop.assert_called_once()
            self.s.start("hold")
            self.s.release()
            self.s.cancel()
            self.assertIsNone(self.s.release_at)
            self.assertEqual(submit.call_count,1)

    def test_continuous_mode_splits_at_two_pauses(self):
        self.s.cfg["pause_ms"]=450
        voice=(np.ones(480,dtype="<i2")*3500).tobytes()
        quiet=bytes(960)
        with patch("session.sd.RawInputStream"),patch.object(self.s,"submit") as submit:
            self.s.start("always")
            self.s.seg.vad=Mock()
            self.s.seg.vad.is_speech.side_effect=lambda frame,hz:frame==voice
            for _ in range(2):
                for frame in [voice]*9+[quiet]*15: self.s.audio.put(frame)
                self.s.update()
            self.assertEqual(submit.call_count,2)
            self.assertEqual(self.s.trigger,"always")

    def test_cancel_current_phrase_preserves_queue_and_resumes_after_silence(self):
        self.result("frase precedente")
        self.s.cfg["pause_ms"]=300
        voice=(np.ones(480,dtype="<i2")*3500).tobytes()
        quiet=bytes(960)
        with patch("session.sd.RawInputStream"),patch.object(self.s,"submit") as submit:
            self.s.start("always")
            self.s.seg.vad=Mock()
            self.s.seg.vad.is_speech.side_effect=lambda pcm,hz: pcm==voice
            for _ in range(8): self.s.audio.put(voice)
            self.assertTrue(self.s.discard_phrase())
            for frame in [voice]*8+[quiet]*10: self.s.audio.put(frame)
            self.s.update()
            submit.assert_not_called()
            self.assertEqual(self.s.drafts[0],"frase precedente")
            self.assertEqual(self.s.trigger,"always")
            for frame in [voice]*8+[quiet]*10: self.s.audio.put(frame)
            self.s.update()
            submit.assert_called_once()
            self.s.stop(False)
            self.s.start("hold")
            self.s.release()
            self.assertTrue(self.s.discard_phrase())
            self.assertIsNone(self.s.stream)
            self.assertIsNone(self.s.release_at)
            self.assertEqual(len(self.s.drafts),1)
            submit.assert_called_once()

    def test_restart_unarmed_and_device_error(self):
        self.assertIsNone(self.s.stream)
        self.s.cfg["device"]="unavailable"
        with patch("session.microphones",return_value={}):
            self.s.start("always")
        self.assertIsNone(self.s.stream)
        self.assertIn("disconnected",self.s.error)

    def test_manual_activation_stop(self):
        with patch("session.sd.RawInputStream") as stream:
            self.s.start("manual")
            self.assertEqual(self.s.trigger,"manual")
            self.s.stop(True)
            stream.return_value.close.assert_called_once()
            self.assertIsNone(self.s.trigger)

    def test_desktop_test_previews_speech_and_translation_without_a_game_draft(self):
        app=App.__new__(App)
        app.session=self.s
        app.clip=Mock()
        self.s.cfg.update(language="it",target="en",pause_ms=300,ptt_auto_send=True,continuous_auto_send=True)
        transcript_ready,finish=threading.Event(),threading.Event()
        self.addCleanup(finish.set)
        def recognize(_pcm,_cfg,_cancelled,*,preview):
            preview("it","Ci vediamo a Orgrimmar.")
            transcript_ready.set()
            if not finish.wait(2): raise TimeoutError()
            return "See you in Orgrimmar."
        self.s.engine.recognize.side_effect=recognize
        voice=(np.ones(480,dtype="<i2")*3500).tobytes()
        with patch("session.sd.RawInputStream") as stream:
            app.manual_toggle()
            self.assertEqual(self.s.state(),"testing")
            self.s.seg.has_voice=lambda frame:frame==voice
            callback=stream.call_args.kwargs["callback"]
            for frame in [voice]*8+[bytes(960)]*10:
                callback(frame,480,None,Mock(input_overflow=False))
            self.assertFalse(self.s.update())
            self.assertTrue(self.s.test_heard)
            self.assertTrue(transcript_ready.wait(2))
            self.assertFalse(self.s.update())
            self.assertEqual(self.s.test_preview[:3],("it","Ci vediamo a Orgrimmar.",None))
            finish.set()
            self.s.pool.submit(lambda:None).result(timeout=2)
            self.assertFalse(self.s.update())
            self.assertEqual(self.s.test_preview[:3],("it","Ci vediamo a Orgrimmar.","See you in Orgrimmar."))
            self.assertFalse(self.s.drafts)
            self.assertEqual(self.s.pending,0)
            self.s.engine.recognize.assert_called_once()
            app.manual_toggle()
            stream.return_value.close.assert_called_once()
            self.assertIsNone(app.source)
            self.assertIsNone(self.s.stream)
            self.assertIsNone(self.s.test_preview)

class AddonTests(unittest.TestCase):
    def setUp(self):
        self.lua=l=LuaRuntime()
        d=ROOT/"TalkingForever"
        l.execute("""
        ns={}; function GetLocale() return 'enUS' end
        DEFAULT_CHAT_FRAME={AddMessage=function() end}
        function IsInGroup() return false end; IsInRaid=IsInGroup; IsInGuild=IsInGroup
        function InCombatLockdown() return combat end
        function GetChannelName(v) if v=='Trade' or v==2 then return 2,'Trade' end return 0 end
        box={k='SAY',value='',chatFrame={}}
        function box:GetText() return self.value end; function box:GetChatType() return self.k end
        function box:SetChatType(k) self.k=k end; function box:SetTellTarget(t) self.to=t end
        function box:GetTellTarget() return self.to end; function box:GetChannelTarget() return self.ch end
        function box:SetChannelTarget(c) self.ch=c end; function box:UpdateHeader() end
        function box:HasFocus() return self.focus end; function box:HighlightText() end
        function box:SetCursorPosition(n) self.caret=n end
        function box:HookScript(k,f) self[k]=f end
        function box:IsVisible() return true end; function box:IsPassword() return false end
        box.IsSecureText=box.IsPassword; box.IsInIMECompositionMode=box.IsPassword
        function box:GetCursorPosition() return #self.value end
        function box:GetMaxBytes() return 255 end; box.GetMaxLetters=box.GetMaxBytes
        function box:GetNumLetters() return #self.value end
        ChatFrameUtil={GetActiveWindow=function() return box.focus and box end, ChooseBoxForSend=function() return box end,
          ActivateChat=function(b) b.focus=true end}
        """)
        for name in ("Locale.lua","Draft.lua","VoiceDraft.lua","Interface.lua"):
            source=(d/name).read_text("utf8")
            loader=l.eval("assert(loadstring(...))",source)
            if name!="Interface.lua": loader("TalkingForever",l.globals().ns)
        l.execute("ns.db={enabled=true,destination='ASK'}; ns.choose=function() asked=true end")

    def test_wim_whisper_uses_only_the_verified_character_window(self):
        self.lua.execute("""
            ns.companionReady=true
            local edit=setmetatable({value=''}, {__index=box})
            edit.GetChatType=false
            local win={type='whisper', theUser='Alba', widgets={msg_box=edit}}
            function edit:GetParent() return win end
            function edit:SetFocus() self.focus=true; WIM.EditBoxInFocus=self end
            function win:Pop(show,focus) assert(show and focus); edit:SetFocus() end
            function GetCurrentKeyBoardFocus() return edit.focus and edit end
            WIM={db={enabled=true,pop_rules={whisper={intercept=true}}},
                 GetWhisperWindowByUser=function(user) assert(user=='Alba'); return win end}
            ns.prepare({kind='WHISPER',target='Alba'})
            local id,_,_,_,flags,dest,_,ctx=ns.draftStatus()
            assert(id and flags==17 and ctx.wim and ctx.target=='Alba' and not box.focus)
            edit.value='Ciao'
            assert(ns.draftStatus()==id)
            edit.focus=false
            assert(select(5,ns.draftStatus())==8)
            ns.focusPausedDraft(); assert(edit.focus)
            edit.value=''
            edit.OnEnterPressed(edit)
            edit.focus=false; edit.OnHide(edit)
            TalkingForever_RepeatDraft()
            local replaced,_,_,_,opened,sameDest=ns.draftStatus()
            assert(replaced~=id and opened==17 and sameDest==dest)
            win.theUser='Bruna'
            local changed,_,_,_,_,newDest=ns.draftStatus()
            assert(changed~=replaced and newDest~=dest)
            win.isBN=true; assert(ns.draftStatus()==nil)
            WIM.db.enabled=false; edit.focus=false
            ns.prepare({kind='SAY'}); assert(box.focus and box.k=='SAY')
        """)

    def test_native_ui_initializes_in_both_locales(self):
        for locale in ("itIT","enUS"):
            l=LuaRuntime()
            l.globals().locale=locale
            l.execute("""
              ns={}; SlashCmdList={}; UIParent={}; Minimap={}; CLOSE="Close"
              messages={}; timers={}; overrides={}; callbacks={}; signalTiles={}
              StaticPopupDialogs={}; setupShows=0
              setupEdit={}
              function setupEdit:SetText(value) self.text=value end
              function setupEdit:ClearFocus() keyboardFocus=nil end
              function setupEdit:SetFocus() keyboardFocus=self end
              function setupEdit:HighlightText() self.highlighted=self.text end
              function StaticPopup_FindVisible(key) return setupPopup and setupPopup.key==key and setupPopup or nil end
              function StaticPopup_Show(key)
                  if noPopupSlot then return nil end
                  setupShows=setupShows+1
                  setupPopup={key=key,GetEditBox=function() return setupEdit end}
                  StaticPopupDialogs[key].OnShow(setupPopup)
                  return setupPopup
              end
              function StaticPopup_Hide(key)
                  if StaticPopup_FindVisible(key) then
                      setupPopup=nil
                      if keyboardFocus==setupEdit then setupEdit:ClearFocus() end
                  end
              end
              DEFAULT_CHAT_FRAME={AddMessage=function(_,text) table.insert(messages,text) end}
              C_Timer={After=function(delay,callback) timers[delay]=callback end}
              C_AddOns={GetAddOnMetadata=function(name,field)
                  assert(name=='TalkingForever' and field=='Version'); return '1.0.3' end}
              function GetCurrentKeyBoardFocus() return keyboardFocus end
              function GetBindingAction(key,override) return (override and overrides[key]) or '' end
              function SetOverrideBinding(_,_,key,action) overrides[key]=action end
              function ClearOverrideBindings() overrides={} end
              local mapSize=160
              function Minimap:GetWidth() return mapSize end
              Minimap.GetHeight=Minimap.GetWidth
              function Minimap:GetCenter() return 200,200 end
              function Minimap:GetEffectiveScale() return .5 end
              function UIParent:GetEffectiveScale() return 1 end
              function UIParent:GetWidth() return 500 end
              function UIParent:GetHeight() return 500 end
              function UIParent:GetSize() return 500,500 end
              function UIParent:GetLeft() return 0 end
              function UIParent:GetTop() return 500 end
              function UIParent:GetBottom() return 0 end
              function GetPhysicalScreenSize() return 500,500 end
              function UIParent:HookScript(k,cb) self[k]=cb end
              function Minimap:HookScript(k,cb) self[k]=cb end
              function GetCursorPosition() return px,py end
              function GetMinimapShape() return shape or 'ROUND' end
              GameTooltip={Hide=function() end}
              function GetLocale() return locale end
              LE_PARTY_CATEGORY_HOME=1; LE_PARTY_CATEGORY_INSTANCE=2
              function IsInGroup(category)
                  if category==LE_PARTY_CATEGORY_INSTANCE then return inInstance==true end
                  return inGroup==true
              end
              function IsInRaid(category) assert(category==LE_PARTY_CATEGORY_HOME); return inRaid==true end
              function IsInGuild() return inGuild==true end
              function UnitGUID(unit) assert(unit=='player'); return 'Player-1' end
              C_GuildInfo={
                  CanSpeakInGuildChat=function() return guildSpeak==true end,
                  GetGuildRankOrder=function(guid) assert(guid=='Player-1'); return 3 end,
                  GuildControlGetRankFlags=function(rank) assert(rank==3); return {[4]=officerSpeak==true} end,
              }
              function GetChannelName(value)
                  if joined and (value==2 or value=='Trade') then return 2,'Trade' end
                  return 0
              end
              function strtrim(value) return value:match('^%s*(.-)%s*$') end
              function IsShiftKeyDown() return shift end
              function tContains(t,v) for _,i in ipairs(t) do if i==v then return true end end end
              function CreateFrame(kind,name,parent,template)
                local f={scripts={},events={},shown=true}
                function f:SetText(v) self.text=v; if v=="Prova una scorciatoia" or v=="Test a shortcut" then tester=self end
                  if type(v)=="string" and v:find("Ctrl%+J") then lastCheck=v end
                  if self.scripts.OnTextChanged then self.scripts.OnTextChanged(self) end end
                function f:GetText() return rawget(self,'text') or '' end
                function f:GetUnboundedStringWidth() return #self.text*5 end
                function f:HookScript(k,v) self.scripts[k]=v end
                function f:Hide()
                    self.shown=false
                    if self==chooser and self.scripts.OnHide then self.scripts.OnHide(self) end
                end
                function f:Show()
                    if self.shown then return end
                    self.shown=true
                    if self.scripts.OnShow then self.scripts.OnShow(self) end
                end
                function f:SetShown(v) self.shown=v end
                function f:IsShown() return self.shown end
                f.IsVisible=f.IsShown
                if kind=="EditBox" then capture=f end
                function f:SetScript(k,v)
                    self.scripts[k]=v
                    if k=='OnUpdate' and kind=='Frame' and parent==UIParent and not template then watcher=self end
                end
                function f:SetFrameStrata(strata)
                    self.strata=strata
                    if strata=='TOOLTIP' and kind=='Frame' then badge=self end
                end
                function f:SetPoint(...) self.point={...} end
                function f:SetupMenu(fn) self.menu=fn; dropdown=self end
                function f:Update() dropdownUpdated=true end
                function f:RegisterEvent(e)
                    self.events[e]=true
                    if e=='ADDON_LOADED' then loader=self end
                    if e=='UPDATE_BINDINGS' then bindingOwner=self end
                end
                function f:SetEnabled(v) self.enabled=v end
                function f:CreateTexture()
                    local texture=CreateFrame('Texture')
                    if self==badge then table.insert(signalTiles,texture) end
                    return texture
                end
                f.GetHighlightTexture=f.CreateTexture
                f.GetPushedTexture=f.CreateTexture
                f.CreateMaskTexture=f.CreateTexture
                function f:CreateFontString()
                    local font=CreateFrame('Font')
                    if self==channelTag then channelText=font end
                    return font
                end
                setmetatable(f,{__index=function() return function() end end})
                if name=='TalkingForeverMapButton' then map=f end
                if mic and parent==mic and template=='BackdropTemplate' then channelTag=f end
                if template=='BackdropTemplate' and parent==UIParent then chooser=f; f.buttons={} end
                if chooser and parent==chooser and kind=='Button' then
                    local setText=f.SetText
                    function f:SetText(value) setText(self,value); chooser.buttons[value]=self end
                elseif chooser and parent==chooser and kind=='EditBox' then address=f end
                if name=='TalkingForeverMicrophone' then
                    mic=f
                    function f:GetLeft() return 300 end
                    function f:GetWidth() return 40 end
                    function f:GetTop() return micTop or 300 end
                    function f:GetCenter() return 320,250 end
                    function f:StartMoving() self.moving=true end
                    function f:StopMovingOrSizing() self.moving=false end
                end
                return f
              end
              function createRadio(self,label,checked,choose,value)
                  local radio={checked=checked,choose=choose,enabled=function() return true end}
                  function radio:SetEnabled(fn) self.enabled=fn end
                  function radio:SetOnEnter(fn) self.enter=fn end
                  self.choices[value]=radio
                  return radio
              end
              MenuUtil={CreateContextMenu=function(owner,fn)
                  contextOwner=owner
                  context={choices={},CreateRadio=createRadio,CreateTitle=function(_,title) contextTitle=title end,
                      CreateCheckbox=function(_,_,_,toggle) toggleLock=toggle end,
                      CreateButton=function(_,_,callback) resetMic=callback end,CreateDivider=function() end}
                  fn(owner,context)
              end}
              Settings={RegisterCanvasLayoutCategory=function(p,n)
                  assert(n=='Talking Forever'); return {GetID=function() return 31 end} end,
                RegisterAddOnCategory=function(c) registered=true end,
                OpenToCategory=function(n) assert(n==31); opened=true end}
              EventRegistry={RegisterCallback=function(self,ev,cb,owner)
                  assert(owner~=nil); callbacks[ev]=cb
              end}
              InCombatLockdown=function() return inCombat end
              ChatFrameUtil={GetActiveWindow=function() return nil end}
              """)
            for file in ("Locale.lua","Draft.lua","VoiceDraft.lua","Interface.lua"):
                l.eval("assert(loadstring(...))",(ROOT/"TalkingForever"/file).read_text("utf8"))("TalkingForever",l.globals().ns)
            l.execute("""
              local initVoiceDraft=ns.initVoiceDraft
              ns.initVoiceDraft=function(mic,refresh,ready) showDestination=refresh; initVoiceDraft(mic,refresh,ready) end
              loader.scripts.OnEvent(loader,'ADDON_LOADED','TalkingForever')
              assert(registered and TalkingForeverDB.enabled and channelText.text==ns.t('Choose channel','Scegli canale'))
              assert(channelTag.point[1]=='BOTTOM' and channelTag.point[2]==mic and channelTag.point[3]=='TOP')
              assert(not mic.shown and not map.shown)
              loader.scripts.OnEvent(loader,'PLAYER_LOGIN')
              inCombat=true; timers[5](); assert(#messages==0 and not setupPopup)
              inCombat=false; keyboardFocus=true; timers[30](); assert(keyboardFocus and not setupPopup)
              keyboardFocus=nil; noPopupSlot=true; timers[5](); assert(#messages==0 and not setupPopup)
              noPopupSlot=false; timers[5](); assert(#messages==1 and setupPopup and not keyboardFocus)
              assert(messages[1]:find('Start the Windows companion to dictate.',1,true))
              local setupDef=StaticPopupDialogs[setupPopup.key]
              local url='https://github.com/trevonerd/talking-forever'
              assert(setupDef.button1=='Select link' and setupEdit.text==url)
              assert(setupDef.OnAccept(setupPopup) and keyboardFocus==setupEdit and setupEdit.highlighted==url)
              loader.scripts.OnEvent(loader,'PLAYER_REGEN_DISABLED'); assert(not setupPopup)
              timers[600](); assert(#messages==2 and messages[2]==messages[1] and not setupPopup and setupShows==1)
              SlashCmdList.TALKINGFOREVER('setup'); assert(setupPopup and setupEdit.text==url)
              SlashCmdList.TALKINGFOREVER('setup'); assert(setupShows==2)
              bindingOwner.scripts.OnEvent(); timers[0]()
              keyboardFocus=true; TalkingForever_ConfirmCompanion(); assert(not ns.companionReady)
              keyboardFocus=nil; TalkingForeverDB.hideMap=locale=='itIT'
              TalkingForever_ConfirmCompanion(); assert(ns.companionReady and mic.shown and map.shown==(locale=='enUS'))
              assert(not setupPopup)
              timers[0](); watcher.scripts.OnUpdate(watcher,.13)
              assert(mic.strata=='MEDIUM' and signalTiles[37].shown)
              WorldMapFrame={IsShown=function() return worldMapOpen end}
              worldMapOpen=true; callbacks.WorldMapOnShow(); watcher.scripts.OnUpdate(watcher,.13)
              assert(not mic.shown and not signalTiles[37].shown and map.shown==(locale=='enUS'))
              TalkingForeverDB.hideMic=true
              worldMapOpen=false; callbacks.WorldMapOnHide(); assert(not mic.shown)
              TalkingForeverDB.hideMic=nil
              worldMapOpen=true; callbacks.WorldMapOnShow(); assert(not mic.shown)
              worldMapOpen=false; callbacks.WorldMapOnHide(); watcher.scripts.OnUpdate(watcher,.13)
              assert(mic.shown and signalTiles[37].shown)
              assert(#messages==3 and messages[3]:find('v1.0.3 · Windows companion connected.',1,true))
              TalkingForever_ConfirmCompanion(); timers[600](); assert(#messages==3 and not setupPopup)
              SlashCmdList.TALKINGFOREVER('setup'); assert(#messages==3 and setupPopup and setupEdit.text==url)
              StaticPopup_Hide(setupPopup.key)
              TalkingForeverDB.hideMap=nil
              map.scripts.OnClick(map,'RightButton')
              assert(not opened and contextOwner==map and context.choices.ASK.checked('ASK'))
              assert(contextTitle==ns.t('Automatic chat destination','Destinazione automatica'))
              for _,kind in ipairs({'PARTY','RAID','GUILD','OFFICER','INSTANCE_CHAT','LAST'}) do
                  assert(not context.choices[kind].enabled())
                  context.choices[kind].choose(kind)
                  assert(TalkingForeverDB.destination=='ASK')
              end
              assert(context.choices.SAY.enabled() and context.choices.YELL.enabled())
              inGroup=true; assert(context.choices.PARTY.enabled() and not context.choices.RAID.enabled())
              context.choices.PARTY.choose('PARTY')
              assert(TalkingForeverDB.destination=='PARTY' and dropdownUpdated)
              inGroup=false; assert(not context.choices.PARTY.enabled() and context.choices.PARTY.checked('PARTY'))
              showDestination(nil,false); assert(channelText.text==ns.t('Choose channel','Scegli canale'))
              inGroup=true; showDestination(nil,false); assert(channelText.text==ns.labels.PARTY)
              showDestination({kind='CHANNEL',target='Trade',channel=2},true); assert(channelText.text=='Trade')
              micTop=490
              showDestination({kind='WHISPER',target='Alba'},true)
              assert(channelText.text==ns.labels.WHISPER and channelTag.point[1]=='TOP')
              showDestination(nil,true); assert(not channelTag.shown)
              ns.micAction=function(action) clicked=action end
              mic.scripts.OnClick(mic,'RightButton')
              assert(contextOwner==mic and context.choices.PARTY.checked('PARTY') and not clicked)
              shift=true; mic.scripts.OnClick(mic,'RightButton'); assert(not clicked)
              shift=false; mic.scripts.OnClick(mic,'MiddleButton'); assert(clicked==3)
              mic.scripts.OnClick(mic,'LeftButton'); assert(clicked==1)
              clicked=nil
              mic.scripts.OnDragStart(mic); assert(mic.moving)
              mic.scripts.OnDragStop(mic); assert(not mic.moving and TalkingForeverDB.micX==.64 and TalkingForeverDB.micY==.5)
              mic.scripts.OnClick(mic,'LeftButton'); assert(not clicked)
              toggleLock(); assert(TalkingForeverDB.lockMic)
              mic.scripts.OnDragStart(mic); assert(not mic.moving)
              mic.scripts.OnClick(mic,'LeftButton'); assert(not clicked)
              resetMic(); assert(TalkingForeverDB.micX==nil and mic.point[1]=='RIGHT')
              map.scripts.OnClick(map,'LeftButton'); assert(opened)
              SlashCmdList.TALKINGFOREVER('')
            """)
            l.execute("""
              function IsShiftKeyDown() return false end
              function IsControlKeyDown() return true end
              function IsAltKeyDown() return false end
              function GetBindingAction(k) assert(k=="CTRL-J");return "JUMP" end
              function GetBindingText(k) return "Ctrl+J" end
              BINDING_NAME_JUMP="Jump"
              tester.scripts.OnClick(tester)
              assert(capture:IsShown())
              capture.scripts.OnKeyDown(capture,"J")
              assert(not capture:IsShown() and lastCheck:find("Jump"))
              local root={choices={},CreateRadio=createRadio}
              dropdown.menu(dropdown,root)
              local choices=root.choices
              assert(choices.PARTY.checked("PARTY"))
              inGuild=true
              assert(not choices.GUILD.enabled() and not choices.OFFICER.enabled())
              guildSpeak=true
              assert(choices.GUILD.enabled() and not choices.OFFICER.enabled())
              officerSpeak=true; inRaid=true; inInstance=true
              assert(choices.OFFICER.enabled() and choices.RAID.enabled() and choices.INSTANCE_CHAT.enabled())
              ns.remember({GetChatType=function() return 'GUILD' end})
              assert(choices.LAST.enabled())
              choices.GUILD.choose("GUILD")
              assert(TalkingForeverDB.destination=="GUILD" and choices.GUILD.checked("GUILD"))
              inGuild=false
              assert(not choices.LAST.enabled() and not choices.GUILD.enabled())
              ns.choose()
              assert(chooser:IsShown() and chooser.buttons[ns.labels.PARTY].enabled)
              assert(not chooser.buttons[ns.labels.GUILD].enabled and not chooser.buttons[ns.labels.OFFICER].enabled)
              assert(chooser.buttons[ns.labels.RAID].enabled and chooser.buttons[ns.labels.INSTANCE_CHAT].enabled)
              assert(not chooser.buttons[ns.labels.WHISPER].enabled and not chooser.buttons[ns.labels.CHANNEL].enabled)
              address:SetText('Alba')
              assert(chooser.buttons[ns.labels.WHISPER].enabled and not chooser.buttons[ns.labels.CHANNEL].enabled)
              address:SetText('2')
              joined=true
              assert(chooser.events.CHANNEL_UI_UPDATE)
              chooser.scripts.OnEvent(chooser,'CHANNEL_UI_UPDATE')
              assert(chooser.buttons[ns.labels.CHANNEL].enabled and not chooser.buttons[ns.labels.WHISPER].enabled)
              inGroup=false; joined=false
              assert(chooser.events.GROUP_ROSTER_UPDATE)
              chooser.scripts.OnEvent(chooser,'GROUP_ROSTER_UPDATE')
              assert(not chooser.buttons[ns.labels.PARTY].enabled and not chooser.buttons[ns.labels.CHANNEL].enabled)
              local originalPrepare=ns.prepare
              ns.prepare=function(dest) selected=dest end
              chooser.buttons[ns.labels.CHANNEL].scripts.OnClick()
              assert(not selected and chooser:IsShown())
              address:SetText('Alba')
              chooser.buttons[ns.labels.WHISPER].scripts.OnClick()
              assert(selected.kind=='WHISPER' and selected.target=='Alba' and not chooser:IsShown())
              ns.prepare=originalPrepare
              assert(math.abs(math.sqrt(map.point[4]^2+map.point[5]^2)-85)<.001)
              opened=false
              map.scripts.OnMouseDown(map); map.scripts.OnDragStart(map)
              px,py=4600,100
              map.scripts.OnUpdate(map); map.scripts.OnDragStop(map)
              assert(map.scripts.OnUpdate==nil and math.abs(map.point[4]-85)<.001)
              assert(TalkingForeverDB.mapGap==nil and TalkingForeverDB.mapAngle==0)
              map.scripts.OnClick(map,'LeftButton'); assert(not opened)
              map.scripts.OnMouseDown(map); map.scripts.OnClick(map,'LeftButton'); assert(opened)
              shape='SQUARE';px,py=105,105
              map.scripts.OnDragStart(map);map.scripts.OnDragStop(map)
              assert(math.abs(map.point[4]-85)<.001 and math.abs(map.point[5]-85)<.001)
              TalkingForeverDB.mapGap=900
              loader.scripts.OnEvent(loader,'ADDON_LOADED','TalkingForever')
              assert(TalkingForeverDB.mapGap==nil and math.abs(map.point[5]-85)<.001)
              function Minimap:GetWidth() return 128 end
              shape='ROUND';Minimap.OnSizeChanged()
              assert(math.abs((map.point[4]/69)^2+(map.point[5]/85)^2-1)<.001)
            """)

    def test_draft_route_invalidates_on_recipient_change_and_combat(self):
        self.lua.execute("""
          function box:HookScript(k,f) self[k]=f end
          function box:IsVisible() return true end; function box:IsPassword() return false end
          box.IsSecureText=box.IsPassword; box.IsInIMECompositionMode=box.IsPassword
          function box:GetCursorPosition() return #self.value end
          function box:GetMaxBytes() return 255 end; box.GetMaxLetters=box.GetMaxBytes
          function box:GetNumLetters() return #self.value end
          IsMouseButtonDown=box.IsPassword; IsShiftKeyDown=box.IsPassword; IsControlKeyDown=box.IsPassword
          box.focus=true;box.k='WHISPER';box.to='Alba'
          a,rev,n,room,flags=ns.draftStatus(); assert(a and n==0 and room==255 and flags==1)
          box.value=' '; c,rev,n,room,flags=ns.draftStatus()
          assert(c==a and n==1 and room==254 and flags==1)
          box.value='   '; c,rev,n,room,flags=ns.draftStatus()
          assert(n==3 and room==252 and flags==1)
          box.value='ciao '; c,rev,n,room,flags=ns.draftStatus()
          assert(n==5 and flags==4)
          box.value='';ns.draftStatus()
          box.to='Marco'; b=ns.draftStatus(); assert(a~=b)
          box.value='hello'; c,rev,n,room,flags=ns.draftStatus(); assert(c==b and flags==6)
          ns.prepareAppend(box);c,rev,n,room,flags=ns.draftStatus(); assert(flags==7 and room==250)
          box:OnMouseDown();c,rev,n,room,flags=ns.draftStatus(); assert(flags==2)
          box.value='/run test'; assert(ns.draftStatus()==nil)
          box.value='';combat=true;assert(ns.draftStatus()==nil)
          combat=false;box.focus=false;assert(ns.draftStatus()==nil)
        """)

    def test_focused_whisper(self):
        self.lua.execute("ns.companionReady=true; box.focus=true; box.k='WHISPER'; box.to='Alba'; box.value='Existing'; TalkingForever_OpenDraft(); assert(box.caret==8 and box.k=='WHISPER' and box.to=='Alba' and box.value=='Existing')")

    def test_visible_draft_keeps_identity_until_hidden_and_end_prepares_append(self):
        self.lua.execute("""
          IsShiftKeyDown=box.IsPassword; IsAltKeyDown=box.IsPassword; IsControlKeyDown=box.IsPassword
          function GetCurrentKeyBoardFocus() return keyboardFocus end
          box.focus=true; box.value='testo già scritto'
          a=ns.draftStatus(); box.focus=false
          b,_,_,_,flags,_,_,route=ns.draftStatus(); assert(a==b and flags==8 and route.kind=='SAY')
          keyboardFocus={}; ns.focusPausedDraft(); assert(not box.focus)
          keyboardFocus=nil; ns.focusPausedDraft(); assert(box.focus and ns.draftStatus()==a)
          box:OnMouseDown(); box:OnKeyUp('END')
          c,_,_,_,flags=ns.draftStatus(); assert(c==a and flags==7)
          assert(box.value=='testo già scritto')
          box:OnHide(); assert(ns.draftStatus()~=a)
          box:OnHide(); box.focus=false; box.value=''
          ns.prepare({kind='SAY'})
          _,_,_,_,flags=ns.draftStatus(); assert(flags==17)
        """)

    def test_last_private_and_custom_channel(self):
        self.lua.execute("box.k='WHISPER'; box.to='Alba';ns.remember(box); box.to=nil;box.k='SAY';ns.prepare({kind='LAST'});assert(box.to=='Alba' and box.k=='WHISPER');box.focus=false;ns.prepare({kind='CHANNEL',target='Trade'});assert(box.ch=='Trade' and box.k=='CHANNEL')")

    def test_repeat_draft_uses_the_previous_recipient_with_ask_selected(self):
        self.lua.execute("""
            ns.companionReady=true; ns.db.destination='ASK'
            box.k='WHISPER'; box.to='Alba'; ns.remember(box)
            box.to=nil; box.k='SAY'; box.focus=false
            TalkingForever_RepeatDraft()
            assert(box.focus and box.k=='WHISPER' and box.to=='Alba' and not asked)
        """)

    def test_unknown_context_or_unavailable_party(self):
        self.lua.execute("ns.prepare({kind='LAST'});assert(asked and not box.focus);asked=false;ns.prepare({kind='PARTY'});assert(asked and not box.focus);asked=false;ns.prepare({kind='CHANNEL',target='Missing'});assert(asked and not box.focus)")

    def test_existing_inactive_command_and_combat(self):
        self.lua.execute("box.value='Existing';ns.prepare({kind='YELL'});assert(not box.focus and box.value=='Existing');box.focus=true;box.value='/run ';TalkingForever_OpenDraft();assert(not box.caret);box.focus=false;box.value='';combat=true;ns.prepare({kind='YELL'});assert(not box.focus)")

    def test_archive_manifest_and_bindings(self):
        folder=ROOT/"TalkingForever"
        toc=(folder/"TalkingForever.toc").read_text("utf8").splitlines()
        self.assertIn("## Interface: 16001",toc)
        for f in toc:
            if f and not f.startswith("#"): self.assertTrue((folder/f).is_file())
        bindings={binding.get("name"):binding.text for binding in ElementTree.parse(folder/"Bindings.xml").getroot()}
        self.assertEqual(bindings,{
            "TALKINGFOREVER_DRAFT":"TalkingForever_OpenDraft()",
            "TALKINGFOREVER_SETTINGS":"TalkingForever_Settings()",
            "TALKINGFOREVER_COMPANION":"TalkingForever_ConfirmCompanion()",
            "TALKINGFOREVER_REPEAT":"TalkingForever_RepeatDraft()",
        })

if __name__=="__main__":
    unittest.main(verbosity=2)
