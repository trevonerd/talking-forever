from collections import deque
from concurrent.futures import ThreadPoolExecutor
import logging
import queue
import time

import os
import sys
# This Windows x64 build uses the standard PortAudio host APIs.
if getattr(sys, "frozen", False):
    os.environ.pop("SD_ENABLE_ASIO", None)
import sounddevice as sd

from speech import Segmenter, literal

def microphones():
    apis = sd.query_hostapis()
    from collections import Counter
    labels={i:f"{d['name']} ({apis[d['hostapi']]['name']})" for i,d in enumerate(sd.query_devices())
            if d["max_input_channels"]>0}
    counts=Counter(labels.values())
    return {name if counts[name]==1 else f"{name} [#{i}]":i for i,name in labels.items()}

class Session:
    """All session state belongs to the UI thread. Workers return tagged results."""
    def __init__(self, cfg, engine, clock=time.monotonic):
        self.cfg, self.engine, self.clock = cfg, engine, clock
        self.pool = ThreadPoolExecutor(max_workers=1,thread_name_prefix="Speech")
        self.events = queue.SimpleQueue()
        self.epoch = self.version = 0
        self.jobs = set()
        self.release_at = None
        self.discard_quiet = None
        self.stream = self.audio = self.seg = None
        self.trigger = None
        self.test_heard = False
        self.test_preview = None
        self.ready = False
        self.drafts = deque()
        self.error = self.progress = ""
        self.notice = ""
        self.until = 0
        self.prepare()

    @property
    def pending(self):
        return len(self.jobs)

    def prepare(self):
        self.stop(False)
        self.ready = False
        self.version += 1
        version, cfg = self.version, self.cfg.copy()
        def task():
            try:
                def report(name, done, size):
                    self.events.put(("progress",version,f"{name} · {done*100//size}%"))
                self.engine.prepare(cfg,report)
                self.events.put(("loaded",version,None))
            except Exception as exc:
                self.events.put(("load_error",version,str(exc)))
        self.pool.submit(task)

    def start(self, trigger):
        if (not self.ready and trigger!="test") or self.stream:
            return
        self.notice = ""
        if self.ready:
            self.error = ""
        self.test_heard = False
        self.test_preview = None
        self.seg = Segmenter(self.cfg["pause_ms"],self.cfg["floor_db"],min_voiced=7 if trigger=="always" else 3)
        frames = queue.Queue(64)
        self.audio = frames
        def callback(indata, count, timing, status):
            if status.input_overflow or count != 480:
                self.events.put(("audio_error",id(frames),"Audio overflow"))
                raise sd.CallbackAbort
            try:
                frames.put_nowait(bytes(indata))
            except queue.Full:
                self.events.put(("audio_error",id(frames),"Audio overflow"))
                raise sd.CallbackAbort
        try:
            name = self.cfg["device"]
            devices = microphones() if name else {}
            if name and name not in devices:
                raise OSError("Microphone disconnected")
            self.stream = sd.RawInputStream(device=devices.get(name), samplerate=16000,
                channels=1,dtype="int16",blocksize=480,callback=callback)
            self.stream.start()
            self.trigger = trigger
        except Exception as exc:
            self.stop(False)
            self.error = str(exc)

    def drain(self, *, cancel_current=False):
        if self.audio is None:
            return
        while True:
            try:
                frame = self.audio.get_nowait()
            except queue.Empty:
                break
            if self.discard_quiet is not None:
                self.discard_quiet = 0 if self.seg.has_voice(frame) else self.discard_quiet + 1
                if self.discard_quiet >= self.seg.pause:
                    self.discard_quiet = None
                continue
            pcm = self.seg.feed(frame,self.trigger in ("always","test"))
            if self.trigger=="test" and (self.seg.voiced or pcm):
                self.test_heard=True
            if pcm:
                if cancel_current:
                    # A queued silence frame can close the phrase during F7.
                    # Drop just that segment, leaving older jobs and later frames intact.
                    return True
                self.submit(pcm)

    def release(self):
        if self.stream and self.release_at is None:
            self.release_at = self.clock() + 0.36

    def stop(self, deliver):
        self.release_at = None
        if self.stream:
            try:
                if deliver:
                    self.stream.stop()
                else:
                    self.stream.abort()
            except sd.PortAudioError:
                pass
            try:
                self.stream.close()
            except sd.PortAudioError:
                pass
            finally:
                self.stream = None
            if deliver:
                self.drain()
                data=self.seg.finish()
                if data:
                    self.submit(data)
                elif self.pending==0 and (self.trigger!="test" or not self.test_heard):
                    self.tell("silence")
        self.trigger = self.audio = self.seg = self.discard_quiet = None

    def discard_phrase(self):
        if not self.stream: return False
        if self.trigger=="always" and self.release_at is None:
            if self.drain(cancel_current=True): return True
            if self.discard_quiet is not None or not self.seg.frames: return False
            self.seg.reset()
            self.discard_quiet=0
        else:
            self.stop(False)
        return True

    def cancel(self):
        self.epoch += 1
        self.stop(False)
        self.drafts.clear()
        self.jobs.clear()
        self.test_heard = False
        self.test_preview = None
        self.notice = self.error = ""

    def tell(self, msg):
        self.notice,self.until = msg,self.clock()+3

    def submit(self, pcm):
        testing = self.trigger=="test"
        if testing and not self.ready:
            return
        if self.pending >= 16:
            self.tell("backlog")
            return
        job = object()
        self.jobs.add(job)
        epoch, cfg = self.epoch, self.cfg.copy()
        def cancelled():
            return epoch != self.epoch
        def preview(language,text):
            if not cancelled():
                self.events.put(("test_preview",epoch,(job,language,text)))
        def task():
            try:
                start = self.clock()
                options = {"preview":preview} if testing else {}
                txt = "" if cancelled() else self.engine.recognize(pcm,cfg,cancelled,**options)
                if txt and getattr(self.engine,"uncertain",False) is True:
                    self.events.put(("uncertain",epoch,job))
                if cfg["debug"]:
                    logging.getLogger("TalkingForever.timings").info("Inference %.3f seconds", self.clock()-start)
                self.events.put(("test_result" if testing else "result",epoch,(job,txt)))
            except Exception as exc:
                self.events.put(("error",epoch,(job,str(exc))))
        self.pool.submit(task)

    def update(self):
        if self.stream and not self.stream.active:
            self.stop(False)
            self.error = "Microphone disconnected"
        self.drain()
        if self.release_at is not None and self.clock() >= self.release_at:
            self.stop(True)
        new = False
        while not self.events.empty():
            what,tag,data = self.events.get()
            if what=="uncertain":
                if tag==self.epoch and data in self.jobs: self.tell("uncertain")
            elif what=="test_preview":
                job,language,text = data
                if tag==self.epoch and job in self.jobs:
                    self.test_preview=(language,text,None,job)
            elif what in ("result","test_result","error"):
                job,data = data
                if job not in self.jobs:
                    continue
                self.jobs.remove(job)
                if tag != self.epoch:
                    continue
                if what=="error":
                    self.error=data
                elif what=="test_result":
                    if self.test_preview and self.test_preview[3] is job:
                        language,text,_,_=self.test_preview
                        self.test_preview=(language,text,data,job)
                    else:
                        self.tell("silence")
                else:
                    if not data:
                        self.tell("silence")
                        continue
                    if len(self.drafts)>=16:
                        self.tell("backlog")
                    else:
                        text=literal(data)
                        if text:
                            self.drafts.append(text)
                            new=True
            elif what=="audio_error":
                if tag==id(self.audio):
                    self.stop(False)
                    self.error=data
            elif tag==self.version:
                if what=="progress":
                    self.progress=data
                elif what=="load_error":
                    self.progress=""
                    self.error=data
                elif what=="loaded":
                    self.ready=True
                    self.progress=""
        if self.clock()>=self.until:
            self.notice=""
        return new

    def state(self):
        if self.error: return "error"
        if self.trigger=="test": return "testing"
        if not self.ready: return "loading"
        if self.trigger and (self.trigger!="always" or self.seg.frames): return "recording"
        if self.pending: return "processing"
        if self.drafts: return "ready"
        if self.trigger: return "listening"
        return "idle"

    def close(self):
        self.cancel()
        if hasattr(self.engine,"shutdown"): self.engine.shutdown()
        self.pool.shutdown(wait=False,cancel_futures=True)
