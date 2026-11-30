"""Exercise the shipped executable on explicit WAV fixtures. Never captures a microphone."""
import ctypes as c
from ctypes import wintypes as w
import json
from pathlib import Path
import time
import wave

def check_early_release(engine,model_dir,fixture_dir):
    from unittest.mock import Mock,patch
    import numpy as np
    from session import Session
    import settings
    clock=[10.]
    cfg={**settings.DEFAULT,"language":"it","profile":"Quality","target":"off","device":""}
    session=Session(cfg,engine,lambda:clock[0])
    try:
        deadline=time.monotonic()+45
        while not session.ready and time.monotonic()<deadline and not session.error:
            session.update()
            time.sleep(.01)
        assert session.ready,session.error
        with wave.open(str(fixture_dir/"it-IT.wav")) as wav:
            samples=np.frombuffer(wav.readframes(wav.getnframes()),dtype="<i2")
        # Release 180 ms before the last audible sample, then deliver genuine fixture audio
        # through the PortAudio callback during the same tail interval as live recording.
        last=int(np.flatnonzero(np.abs(samples.astype("int32"))>150)[-1])
        split=max(480,(last//480-6)*480)
        clock[0]=11.
        with patch("session.sd.RawInputStream") as stream:
            session.start("hold")
            callback=stream.call_args.kwargs["callback"]
            status=Mock(input_overflow=False)
            block=np.pad(samples,(0,480*13))
            for pos in range(0,split+480*12,480):
                if pos==split: session.release()
                callback(block[pos:pos+480].tobytes(),480,None,status)
                clock[0]+=.03
                session.update()
            clock[0]+=.05
            session.update()
            stream.return_value.stop.assert_called_once()
        deadline=time.monotonic()+45
        while session.pending and time.monotonic()<deadline:
            session.update()
            time.sleep(.01)
        assert session.drafts and not session.error,session.error
        text=session.drafts[0]
        assert "castello" in text.casefold(),text
        return text
    finally:
        session.close()

def run(model_dir, fixture_dir, report):
    from speech import Engine, Segmenter, MULTILINGUAL
    from acceleration import VULKAN
    import settings
    import tkinter as tk
    from options import Options
    from gamepads import Pads
    from app import App
    from updates import SetupUpdate
    from unittest.mock import patch
    import sounddevice as sd
    out={}
    try:
        root=tk.Tk()
        root.withdraw()
        with patch("app.Foreground.check",return_value=False):
            app=App(root,({**settings.DEFAULT,"language":"it","target":"en"},False),model_dir)
            try:
                options=Options(app)
                options.win.withdraw()
                out["settings_tabs"]=len(options.tabs.tabs())
                assert options.update_check.cget("text")=="Check for updates"
                out["ptt_auto_send_default_off"]=not options.values["ptt_auto_send"].get()
                out["continuous_auto_send_default_off"]=not options.values["continuous_auto_send"].get()
                assert out["ptt_auto_send_default_off"] and out["continuous_auto_send_default_off"]
                options.close()
                until=time.monotonic()+15
                while time.monotonic()<until and not app.session.ready and not app.session.error:
                    root.update()
                    time.sleep(.03)
                assert app.session.ready and app.session.stream is None, app.session.error
                app.render()
                root.update_idletasks()
                compact_height=root.winfo_reqheight()
                out["companion_version"]=app.version_label.cget("text").removeprefix("v")
                assert out["companion_version"] and root.winfo_reqwidth()==624
                with patch("session.sd.RawInputStream") as stream:
                    app.manual_toggle()
                    assert app.session.state()=="testing"
                    callback=stream.call_args.kwargs["callback"]
                    with wave.open(str(fixture_dir/"it-IT.wav")) as voice:
                        while len(frame:=voice.readframes(480))==960:
                            callback(frame,480,None,sd.CallbackFlags())
                            app.session.update()
                    assert app.session.test_heard
                    for _ in range(30):
                        callback(bytes(960),480,None,sd.CallbackFlags())
                        app.session.update()
                    until=time.monotonic()+15
                    while app.session.pending and time.monotonic()<until:
                        app.session.update()
                        time.sleep(.03)
                    assert app.session.stream is not None and not app.session.drafts and not app.session.pending
                    language,original,translated,_=app.session.test_preview
                    assert language=="it" and "castello" in original.casefold() and "castle" in translated.casefold()
                    app.render()
                    assert app.mic_test.original[2].get("1.0","end-1c")==original
                    assert app.mic_test.translation[2].get("1.0","end-1c")==translated
                    root.update_idletasks()
                    assert root.winfo_reqheight()>compact_height
                    app.manual_toggle()
                    app.render()
                    root.update_idletasks()
                    stream.return_value.close.assert_called_once()
                    assert app.session.stream is None and app.session.test_preview is None
                    assert not app.mic_test.winfo_manager() and root.winfo_reqheight()==compact_height
                    out["microphone_test"]={"source":language,"original":original,"translation":translated,
                                            "game_drafts":0,"compact_after_stop":True}
                import tempfile
                with tempfile.TemporaryDirectory() as folder, patch("settings.HOME",Path(folder)):
                    app.options()
                    options=app.dialog
                    assert app.cfg["ui"]=="en" and options.values["ui"].get()=="English"
                    options.values["ui"].set("Italiano")
                    options.apply()
                    root.update_idletasks()
                    assert app.manual.cget("text")=="Prova microfono"
                    assert app.version_label.cget("text")==f"v{out['companion_version']}" and root.winfo_reqwidth()==624
                    assert settings.load()[0]["ui"]=="it"
                    assert str(app.tray.menu.items[0].text)=="Apri"
                    app.options()
                    options=app.dialog
                    assert options.tabs.tab(0,"text")=="Voce"
                    assert options.values["ui"].get()=="Italiano"
                    assert options.update_check.cget("text")=="Controlla aggiornamenti"
                    candidate=SetupUpdate("9.8.7",Path(folder)/"setup.exe",2,"dummy")
                    with (patch("app.download_update",return_value=candidate) as check,
                          patch.object(app.tray,"notify"),patch.object(app,"close") as close,
                          patch("updates.SetupUpdate.launch") as launch):
                        options.update_check.invoke()
                        until=time.monotonic()+3
                        while not app.update and time.monotonic()<until:
                            root.update()
                            time.sleep(.01)
                        check.assert_called_once()
                        assert app.update==candidate and "9.8.7" in app.update_label.cget("text")
                        assert options.update_install.winfo_manager() and app.update_row.winfo_manager()
                        launch.assert_not_called()
                        options.update_install.invoke()
                        launch.assert_called_once()
                        close.assert_called_once()
                    app.update=None
                    app.render_updates()
                    out["update_check_and_explicit_launch"]=True
                    options.values["ui"].set("English")
                    options.apply()
                    assert settings.load()[0]["ui"]=="en" and app.manual.cget("text")=="Test microphone"
                    assert str(app.tray.menu.items[0].text)=="Open"
                    assert not app.session.drafts and app.session.ready
                    out["live_language_switch"]=True
                out["tray_started_idle"]=bool(app.tray.visible)
                assert out["tray_started_idle"]
            finally:
                app.close()
        del app,options
        import gc
        gc.collect()
        pads=Pads()
        out["sdl_initialized"]=pads.initialized
        out["connected_pads"]=len(pads.poll()[0])
        out["input_endpoints"]=sum(x["max_input_channels"]>0 for x in sd.query_devices())
        engine=Engine(model_dir,Path(report).parent/"verify-cache")
        readings=[]
        cases = (("en-US","en","off"),("it-IT","it","off"),
                                    ("en-US","auto","off"),("it-IT","it","en"),("en-US","en","it"))
        runs = [(locale,lang,target,"CPU") for locale,lang,target in cases]
        out["vulkan_device_available"] = bool(VULKAN)
        if VULKAN:
            runs.extend([("en-US","en","off","Auto"), ("en-US","en","off","Auto")])
        for locale,lang,target,backend in runs:
            cfg={**settings.DEFAULT,"language":lang,"target":target,"backend":backend}
            start=time.perf_counter()
            engine.prepare(cfg,lambda *_:None)
            load=time.perf_counter()-start
            with wave.open(str(fixture_dir/(locale+".wav"))) as source:
                assert (source.getnchannels(),source.getframerate(),source.getsampwidth())==(1,16000,2)
                audio=source.readframes(source.getnframes())
            segmenter=Segmenter()
            sample=audio+b"\0"*32000
            clips=[]
            for i in range(0,len(sample)-959,960):
                clip=segmenter.feed(sample[i:i+960],True)
                if clip: clips.append(clip)
            tail=segmenter.finish()
            if tail: clips.append(tail)
            assert clips, "VAD produced no speech"
            cpu=time.process_time()
            start=time.perf_counter()
            text=" ".join(engine.recognize(clip,cfg,lambda:False) for clip in clips)
            elapsed=time.perf_counter()-start
            assert text, "Empty result"
            expected = ("gruppo","segrete|dungeon|prigione") if target=="it" else (
                ("group","castle") if target=="en" else
                ("gruppo","castello") if locale=="it-IT" else ("party","entrance"))
            import re
            assert len(text.split()) < 35 and all(re.search(term,text,re.I) for term in expected), (
                "Fixture content or length did not match: "+text)
            readings.append(dict(fixture=locale,language=lang,target=target,backend=backend,
                                 text=text,audio_seconds=round(len(audio)/32000,3),
                                 segments=len(clips),prepare_s=round(load,3),
                                 elapsed_s=round(elapsed,3),cpu_s=round(time.process_time()-cpu,3)))
        out["readings"]=readings
        glossary_fixtures = (("glossary-en.wav","en"),("glossary-it.wav","it"))
        if all((fixture_dir/name).is_file() for name,_ in glossary_fixtures):
            glossary_results = {}
            for name,language in glossary_fixtures:
                cfg={**settings.DEFAULT,"language":language}
                engine.prepare(cfg,lambda *_:None)
                with wave.open(str(fixture_dir/name)) as source:
                    text=engine.recognize(source.readframes(source.getnframes()),cfg,lambda:False)
                assert "orgrimmar" in text.casefold(),text
                glossary_results[language]=text
            assert all("orgrimmar" not in reading["text"].casefold() for reading in readings)
            out["wow_glossary"]=glossary_results
        tauren_fixtures = (
            ("tauren-en.wav","en","off","shaman"), ("tauren-it.wav","it","off","druido"),
            ("tauren-it-short.wav","it","off",None), ("tauren-it.wav","auto","off","druido"),
            ("tauren-it.wav","it","en","druid"), ("tauren-en.wav","en","it","sciamano"),
        )
        if all((fixture_dir/name).is_file() for name,_,_,_ in tauren_fixtures):
            tauren_results=[]
            for profile in ("Balanced","Quality"):
                for name,language,target,term in tauren_fixtures:
                    cfg={**settings.DEFAULT,"profile":profile,"language":language,"target":target}
                    engine.prepare(cfg,lambda *_:None)
                    with wave.open(str(fixture_dir/name)) as source:
                        text=engine.recognize(source.readframes(source.getnframes()),cfg,lambda:False)
                    assert "tauren" in text.casefold() and (not term or term in text.casefold()),text
                    tauren_results.append(dict(fixture=name,profile=profile,language=language,target=target,text=text))
            out["tauren_glossary"]=tauren_results
        complete = []
        for lang,target,phrase,expected in (
            ("it","en","Mi dai una mano? Ho finito il mana.",("hand","out of mana")),
            ("en","it","Can you help me? I am out of mana.",("aiut","più mana")),
        ):
            engine.prepare({**settings.DEFAULT,"language":lang,"target":target},lambda *_:None)
            translated = engine.translate(phrase)
            assert all(term in translated.casefold() for term in expected), translated
            complete.append(translated)
        out["multi_sentence_translations"]=complete
        if (engine.cache/MULTILINGUAL["folder"]/"model.bin").is_file():
            multilingual=[]
            for fixture,language,target,expected in (
                ("it-IT","it","es",("grupo","castillo")),
                ("it-IT","auto","fr",("groupe","château")),
                ("en-US","en","de",("eingang","dungeon")),
            ):
                cfg={**settings.DEFAULT,"profile":"Quality","language":language,"target":target}
                engine.prepare(cfg,lambda *_:None)
                with wave.open(str(fixture_dir/(fixture+".wav"))) as source:
                    text=engine.recognize(source.readframes(source.getnframes()),cfg,lambda:False)
                assert all(term in text.casefold() for term in expected),text
                multilingual.append(dict(fixture=fixture,language=language,target=target,text=text))
            out["multilingual_fixture_results"]=multilingual
        out["early_release_italian"]=check_early_release(engine,model_dir,fixture_dir)
        class Memory(c.Structure):
            _fields_=[("cb",w.DWORD),("faults",w.DWORD)]+[(n,c.c_size_t) for n in (
                "peak_ws","ws","peak_page","page","peak_nonpage","nonpage","pagefile","peak_pagefile")]
        m=Memory()
        m.cb=c.sizeof(m)
        if c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1),c.byref(m),m.cb):
            out["peak_working_set_MiB"]=round(m.peak_ws/2**20,1)
        out["ok"]=True
    except Exception:
        import traceback
        out["error"]=traceback.format_exc()
    Path(report).write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf8")
    return 0 if out.get("ok") else 1
