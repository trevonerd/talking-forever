"""Talking Forever for Windows. Launch without a terminal."""
import sys
import os
# Windowed executables have no console streams. Native libraries expect a sink.
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf8")
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf8")

from collections import deque
import ctypes as C
import json
import logging
from pathlib import Path
import queue
import time
import tkinter as tk
from tkinter import ttk
import threading
import pystray
from PIL import Image, ImageDraw, ImageTk
from functools import lru_cache
from desktop_ui import MIC_DOT, MIC_DOT_OUTLINE, MicIndicator, build_window
from platform_win import ACTIONS, VOICE_ACTIONS, ACTION_NAMES, Inputs, Foreground, Clipboard, kernel, key_state, sequence
import settings
from session import Session, microphones
from speech import Engine, PROFILES
from delivery import read_badge, decode_mic, append_text, paste_text, signature_after, missing_suffix, request_chat, opening_key, move_to_end, submit_draft
from platform_win import foreground

ROOT = Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
STATES = {
    "testing":("Microphone test","Test microfono","#299760"),
    "idle":("Microphone off","Microfono spento","#879b9b"), "listening":("Listening","In ascolto","#299760"),
    "recording":("Recording","Registrazione","#bb3935"), "processing":("Transcribing","Trascrizione","#bc881e"),
    "loading":("Preparing model","Preparazione modello","#bc881e"), "ready":("Ready to copy","Pronto da copiare","#377fbb"),
    "error":("Error","Errore","#aa3b90")
}
@lru_cache(maxsize=1)
def microphone_art():
    assets = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    with Image.open(assets / "microphone.png") as artwork:
        return artwork.convert("RGBA")

@lru_cache(maxsize=32)
def mic_image(color=None, size=32):
    artwork = microphone_art().copy()
    if color and color!=STATES["idle"][2]:
        draw = ImageDraw.Draw(artwork)
        draw.ellipse(MIC_DOT,fill=color,outline=MIC_DOT_OUTLINE,width=5)
    return artwork.resize((size, size), Image.Resampling.LANCZOS)

class App:
    def __init__(self,root, preferences=None, model_dir=None):
        self.root=root
        self.cfg, repaired=preferences or settings.load()
        self.fg, self.inputs = Foreground(),Inputs()
        self.events=queue.SimpleQueue()
        self.session=Session(self.cfg,Engine(model_dir or ROOT/"models",settings.HOME/"models"))
        self.prev={}
        self.pad_previous=set()
        self.was_game=False
        self.source=None
        self.confirmed=deque(maxlen=32)
        self.active_draft=None
        self.opening_chat=None
        self.deferred_hwnd=None
        self.hold_submit=False
        self.hold_receipt=None
        self.clear_continuous_send()
        self.resume_listening=False
        self.missing_since=None
        self.request_until=0
        self.session.read_draft=lambda: self.active_draft
        self.queue_hint=""
        self.next_attempt=0
        self.manual_clip=None
        self.copy_requested=False
        self.awaiting=None
        self.exiting=False
        self.learn=None
        self.dialog=None
        self.mic_cursor=None
        self.mic_bounds=None
        self.choosing_destination=False
        self.clip_until=0
        self.hold_block=True
        self.info=""
        self.info_until=0
        self.last_view=None
        root.title("Talking Forever")
        self.window_icon = ImageTk.PhotoImage(mic_image(size=48), master=root)
        root.iconphoto(True, self.window_icon)
        root.resizable(False,False)
        root.protocol("WM_DELETE_WINDOW",root.withdraw)
        build_window(self)
        root.update_idletasks()
        self.clip=Clipboard(root.winfo_id())
        self.mic_indicator=MicIndicator(root)
        menu=pystray.Menu(
            pystray.MenuItem(lambda item:self.t("Open","Apri"),lambda:self.events.put("show"),default=True),
            pystray.MenuItem(lambda item:self.t("Mute and discard","Silenzia e scarta"),lambda:self.events.put("mute")),
            pystray.MenuItem(lambda item:self.t("Settings","Impostazioni"),lambda:self.events.put("settings")),
            pystray.MenuItem(lambda item:self.t("Exit","Esci"),lambda:self.events.put("quit")))
        self.tray=pystray.Icon("TalkingForever",mic_image(STATES["idle"][2]),"Talking Forever",menu)
        self.tray.run_detached()
        if repaired:
            self.flash(self.t("Invalid settings. Defaults restored.","Impostazioni non valide. Ripristinati i valori iniziali."))
        self.tick()

    def t(self,en,it):
        return it if self.cfg["ui"]=="it" else en

    def refresh_language(self):
        self.info=self.queue_hint=""
        self.dashboard.destroy()
        build_window(self)
        self.last_view=None
        self.tray.update_menu()
        self.render()

    def flash(self,text):
        self.info,self.info_until=text,time.monotonic()+5

    def poll_mic(self,game):
        self.choosing_destination=False
        self.mic_bounds=None
        if not game:
            self.mic_cursor=None
            return
        hwnd=foreground()
        signal=read_badge(hwnd,decode_mic)
        if not signal: return
        if signal.bounds:
            self.mic_bounds=(hwnd,signal.bounds)
        self.choosing_destination=signal.choosing
        now=time.monotonic()
        previous=self.mic_cursor
        self.mic_cursor=(hwnd,signal.epoch,signal.sequence,now)
        if not previous or previous[:2]!=self.mic_cursor[:2] or now-previous[3]>.4: return
        count=(signal.sequence-previous[2])%256
        if not 1<=count<=4: return
        clicks=[(signal.clicks >> (2*i))&3 for i in reversed(range(count))]
        if not all(clicks): return
        for click in clicks:
            if foreground()!=hwnd: return
            if click==1:
                if self.opening_chat and not self.deferred_hwnd: self.end_chat()
                else: self.toggle("manual")
            elif click==2: self.copy()
            else: self.cancel_phrase()

    def cancel_phrase(self):
        if self.deferred_hwnd or self.opening_chat or self.hold_submit or self.continuous_send_requested:
            self.end_chat()
            self.flash(self.t("Phrase cancelled.","Frase annullata."))
            return
        if self.session.discard_phrase():
            self.hold_block=True
            self.flash(self.t("Phrase cancelled.","Frase annullata."))
        else:
            self.flash(self.t("No phrase is being recorded.","Nessuna frase in registrazione."))

    def mute(self):
        self.end_chat()
        self.clip.clear()
        self.flash(self.t("Microphone off. Drafts discarded.","Microfono spento. Bozze eliminate."))

    def clear_continuous_send(self):
        self.continuous_baseline=self.continuous_receipt=None
        self.continuous_send_requested=False

    def end_chat(self):
        self.hold_submit=False
        self.hold_receipt=None
        self.clear_continuous_send()
        self.active_draft=self.opening_chat=None
        self.deferred_hwnd=None
        self.resume_listening=False
        self.missing_since=None
        self.request_until=0
        self.confirmed.clear()
        self.awaiting=None
        self.session.cancel()
        self.copy_requested=False
        if self.manual_clip is None:
            self.clip.clear()
            self.clip_until=0
        self.manual_clip=None
        self.queue_hint=""
        self.source=None
        self.next_attempt=0
        self.hold_block=True

    def copy(self):
        drafts=self.session.drafts
        if self.deferred_hwnd: return
        self.clear_continuous_send()
        if drafts or self.awaiting: self.hold_submit=False
        if drafts and self.active_draft:
            if not self.fg.check(): return
            state=read_badge(self.active_draft.hwnd)
            if not self.input_ready(state): return
        if self.awaiting:
            self.check_receipt()
        if self.awaiting and time.monotonic()<self.awaiting[-1]:
            self.copy_requested=True
            return
        self.copy_requested=False
        if not drafts: return
        parts=[]
        size=0
        for phrase,_,_ in drafts:
            added=len(phrase.encode("utf8")) + bool(parts)
            if size+added>255: break
            parts.append(phrase)
            size+=added
        if not parts: return
        try:
            self.clip.copy(" ".join(parts))
        except OSError:
            self.flash(self.t("Clipboard busy. Try Copy again.","Appunti occupati. Riprova a copiare."))
            return
        self.awaiting=None
        self.confirmed.clear()
        for _ in parts: drafts.popleft()
        self.manual_clip=self.clip.owned
        self.clip_until=time.monotonic()+90
        self.queue_hint=""
        self.flash(self.t("Phrases copied","Frasi copiate")+f" ({len(parts)}). "+
                   self.t("Check the draft and paste with Ctrl+V.","Controlla la bozza e incolla con Ctrl+V."))

    def suspend_capture(self):
        self.hold_submit=False
        self.clear_continuous_send()
        if self.deferred_hwnd or self.opening_chat:
            self.end_chat()
            return
        if self.active_draft:
            self.resume_listening |= self.session.trigger=="always" and self.session.release_at is None
            self.session.stop(True)
        else:
            self.session.stop(False)
        self.hold_block=True
        self.source=None

    def insert_here(self):
        drafts=self.session.drafts
        if not drafts or not self.fg.check(): return
        self.clear_continuous_send()
        state=read_badge(foreground())
        if not self.input_ready(state): return
        if not ((state.flags & 1) or
                (self.confirmed and self.confirmed[-1].same_text(state) and state.flags & 4)):
            move_to_end(state)
            return
        if self.awaiting:
            self.check_receipt()
            if self.awaiting and time.monotonic()<self.awaiting[-1]: return
            if self.awaiting and state.used and not self.awaiting[1].same_text(state):
                self.flash(self.t("Check the text already in this draft.",
                                  "Controlla il testo già presente nella bozza."))
                return
        self.awaiting=None
        self.manual_clip=None
        self.queue_hint=""
        for i,(text,created,_) in enumerate(drafts):
            drafts[i]=(text,created,state)

    def toggle(self,kind):
        if self.hold_submit or self.continuous_send_requested: return
        if self.session.release_at is not None:
            self.session.stop(True)
        if self.session.stream:
            if self.continuous_baseline and kind in ("manual","always"):
                self.continuous_send_requested=True
            else:
                self.clear_continuous_send()
            self.session.release()
            return
        if self.deferred_hwnd or self.opening_chat: return
        if not self.session.ready: return
        hwnd=foreground()
        draft=read_badge(hwnd)
        if self.active_draft and not self.same_input(draft):
            self.end_chat()
        if kind=="hold" and self.cfg["autofill"]:
            if self.session.pending or self.session.drafts or self.awaiting:
                self.flash(self.t("Finishing the previous phrase.","Sto completando la frase precedente."))
                return
            if draft and draft.flags==8: return
            if not draft and not read_badge(hwnd,opening_key):
                self.flash(self.t("Open the chat you want to use.","Apri la chat che vuoi usare."))
                return
            self.hold_submit=True
            self.hold_receipt=None
            self.active_draft=draft
            self.source="game"
            self.session.start("deferred_hold")
            if not self.session.stream:
                self.hold_submit=False
            elif not draft:
                self.deferred_hwnd=hwnd
                self.request_until=time.monotonic()+3
                if request_chat(hwnd):
                    self.opening_chat=(hwnd,time.monotonic()+30)
        elif draft:
            if draft.flags!=8: self.start_game(draft,kind)
        elif self.cfg["autofill"] and self.cfg["open_after"] and read_badge(hwnd,opening_key):
            self.deferred_hwnd=hwnd
            self.request_until=0
            self.source="game"
            self.session.start("phrase")
        elif kind=="manual" and request_chat(hwnd):
            self.opening_chat=(hwnd,time.monotonic()+1.2)
        else:
            self.flash(self.t("Open a WoW chat to dictate.","Apri la chat di WoW per dettare."))

    def start_game(self,draft,kind):
        self.opening_chat=None
        self.active_draft=draft
        self.source="game"
        self.clear_continuous_send()
        if (kind in ("manual","always") and self.cfg["autofill"] and self.cfg["continuous_auto_send"]
                and not (self.session.pending or self.session.drafts or self.awaiting)):
            self.continuous_baseline=draft
        self.session.start("always" if kind=="always" or (kind=="manual" and self.cfg["mode"]=="Always") else kind)

    def same_input(self,draft):
        return bool(self.active_draft and draft and self.active_draft.hwnd==draft.hwnd and self.active_draft.route==draft.route)

    def input_ready(self,draft):
        if self.same_input(draft):
            self.missing_since=None
            if draft.flags!=8: return True
        elif (draft is None and self.active_draft and foreground()==self.active_draft.hwnd
                and not read_badge(self.active_draft.hwnd,opening_key)):
            now=time.monotonic()
            if self.missing_since is None: self.missing_since=now
            if now-self.missing_since>=.4:
                self.end_chat()
                return False
        else:
            self.end_chat()
            return False
        if self.session.stream: self.suspend_capture()
        return False

    def watch_chat(self,game):
        if self.opening_chat:
            hwnd,deadline=self.opening_chat
            now=time.monotonic()
            if game and not self.deferred_hwnd and self.choosing_destination:
                deadline=now+.4
                self.opening_chat=(hwnd,deadline)
            if not game or foreground()!=hwnd or now>=deadline:
                self.end_chat()
                if game:
                    self.flash(self.t("Open a WoW chat to dictate.","Apri la chat di WoW per dettare."))
            else:
                draft=read_badge(hwnd)
                if draft and draft.flags!=8:
                    if not self.deferred_hwnd and draft.flags & 16:
                        self.start_game(draft,"manual")
                    elif self.deferred_hwnd and draft.flags & 16 and draft.flags & 1 and draft.used==0:
                        self.opening_chat=self.deferred_hwnd=None
                        self.active_draft=draft
                        self.session.origin=draft
                        for i,(text,created,_) in enumerate(self.session.drafts):
                            self.session.drafts[i]=(text,created,draft)
                    elif self.deferred_hwnd:
                        self.end_chat()
                        self.flash(self.t("The addon did not confirm the new chat. Check the destination and reload the addon.",
                                          "L’addon non ha confermato la nuova chat. Controlla la destinazione e ricarica l’addon."))
            return
        if self.deferred_hwnd:
            hwnd=self.deferred_hwnd
            if not game or foreground()!=hwnd or not read_badge(hwnd,opening_key):
                self.end_chat()
            elif self.hold_submit or (not self.session.stream and not self.session.pending):
                if not self.hold_submit and not self.session.drafts:
                    self.deferred_hwnd=self.source=None
                elif request_chat(hwnd):
                    self.opening_chat=(hwnd,time.monotonic()+30)
                elif not self.request_until:
                    self.request_until=time.monotonic()+3
                elif time.monotonic()>=self.request_until:
                    self.end_chat()
                    self.flash(self.t("Could not open chat. Release the shortcut and try again.",
                                      "Impossibile aprire la chat. Rilascia la scorciatoia e riprova."))
            return
        if self.active_draft and game:
            state=read_badge(self.active_draft.hwnd)
            if self.input_ready(state) and self.resume_listening and not self.dialog:
                self.resume_listening=False
                self.start_game(state,"always")

    def manual_toggle(self):
        if self.session.trigger=="test":
            self.suspend_capture()
        else:
            if self.active_draft or self.opening_chat or self.deferred_hwnd:
                self.end_chat()
            self.source="desktop"
            self.session.start("test")

    def render(self):
        state=self.session.state()
        self.mic_indicator.update(self.mic_bounds,STATES[state][2] if state!="idle" else None)
        name=self.t(*STATES[state][:2])
        if state=="ready" and self.cfg["autofill"] and (
                self.awaiting or any(origin for _,_,origin in self.session.drafts)):
            name=self.t("Filling chat","Inserimento in chat")
        if self.session.pending>1:
            name+=self.t(" · to process: "," · da elaborare: ")+str(self.session.pending)
        now=time.monotonic()
        if self.clip.owned is not None and now>=self.clip_until:
            self.clip.clear()
        n=len(self.session.drafts)
        draft=self.session.drafts[0][0] if n else ""
        hints={"silence":self.t("No clear speech detected.","Nessuna voce rilevata."),
               "backlog":self.t("Queue full. Copy or discard waiting phrases.","Coda piena. Copia o scarta le frasi in attesa.")}
        detail=((self.info if now<self.info_until else "") or self.session.error or self.session.progress or hints.get(self.session.notice) or
                (self.queue_hint if n else ""))
        if state=="testing":
            detail=(self.t("Voice detected.","Voce rilevata.") if now<self.session.voice_until else
                    self.t("Speak into the microphone.","Parla nel microfono."))
        if not detail and state=="idle":
            detail=self.t("Click the microphone in WoW to dictate. Press Enter to send.",
                          "Clicca sul microfono in WoW per dettare. Premi Invio per inviare.")
        if self.session.trigger=="always" and state!="listening":
            name += self.t(" · Listening on"," · Ascolto attivo")
        view=(state,name,n,draft,detail,self.session.trigger,self.cfg["language"],self.cfg["target"],tuple((self.cfg["key_"+a],self.cfg["pad_"+a]) for a in VOICE_ACTIONS))
        if view!=self.last_view:
            self.last_view=view
            self.status.configure(text=name)
            if detail:
                self.detail.configure(text=detail)
                self.detail.pack(fill="x",before=self.rule,pady=(7,12))
            else:
                self.detail.pack_forget()
            self.preview.set(draft)
            self.manual.configure(text=self.t("End test","Termina test") if state=="testing" else self.t("Test microphone","Prova microfono"))
            self.copy_btn.configure(state="normal" if n else "disabled")
            if n:
                self.queue_count.configure(text=self.t("Queued","In coda")+f" ({n})")
                self.queue_box.pack(fill="x",before=self.rule,pady=(0,12))
            else:
                self.queue_box.pack_forget()
            for action,label in self.binding_labels.items():
                bindings=[self.cfg[k+action] for k in ("key_","pad_") if self.cfg[k+action]]
                label.configure(text="  /  ".join(bindings) or self.t("Unassigned","Non assegnato"))
            languages={"it":self.t("Italian","Italiano"),"en":self.t("English","Inglese"),"auto":self.t("Auto-detect","Rilevamento automatico")}
            source=languages.get(self.cfg["language"],self.cfg["language"].upper())
            route=(source+"   →   "+languages[self.cfg["target"]]) if self.cfg["target"]!="off" else source+"   ·   "+self.t("Transcription","Trascrizione")
            self.hero.itemconfigure(self.route_label,text=route)
            self.light.configure(foreground=STATES[state][2])
            color=STATES[state][2]
            self.tray.icon=mic_image(color)
            self.tray.title="Talking Forever · "+name+(f" · {n}" if n else "")

    def tick(self):
        try:
            while not self.events.empty():
                action=self.events.get()
                if action=="quit":
                    self.close()
                    return
                if action=="show": self.root.deiconify()
                if action=="mute": self.mute()
                if action=="settings": self.options()
            game=self.fg.check()
            states,pads,lost=self.inputs.poll(self.cfg)
            if (self.was_game and not game and self.source!="desktop") or lost:
                self.suspend_capture()
                if lost: self.resume_listening=False
            if self.source=="desktop" and self.session.stream and self.fg.pid!=os.getpid():
                self.suspend_capture()
            self.was_game=game
            self.poll_mic(game and not self.dialog and not lost)
            self.watch_chat(game)
            if self.learn:
                self.learn(pads)
            else:
                self.navigate(pads)
            if not states["ptt"] or (self.prev and not self.prev["ptt"] and not lost):
                self.hold_block=False
            if game and not self.dialog and not lost:
                edges={a for a in ACTIONS if states[a] and not self.prev.get(a)}
                if "cancel" in edges:
                    self.cancel_phrase()
                elif "always" in edges:
                    self.toggle("always")
                elif "ptt" in edges and not self.hold_block:
                    self.toggle("hold")
                elif self.session.trigger in ("hold","deferred_hold") and not states["ptt"] and self.session.release_at is None:
                    self.session.release()
                if "copy" in edges: self.copy()
                elif "insert" in edges: self.insert_here()
            self.prev=states
            new=self.session.update()
            if self.hold_submit and self.active_draft and new:
                for i,(text,created,origin) in enumerate(self.session.drafts):
                    if origin is None:
                        self.session.drafts[i]=(text,created,self.active_draft)
            if self.session.error or self.session.notice=="backlog":
                self.hold_submit=False
                self.clear_continuous_send()
            if self.copy_requested:
                self.copy()
            if self.manual_clip is not None and (sequence()!=self.manual_clip or time.monotonic()>=self.clip_until
                    or (game and key_state(17)&0x8000 and key_state(86)&0x8000)):
                self.manual_clip=None
            if self.cfg["autofill"]:
                if not self.deferred_hwnd and not (self.hold_submit and self.session.stream):
                    self.fill_draft(new,game)
                    if self.hold_submit or self.continuous_send_requested:
                        self.finish_send(game)
            elif (new and game and self.cfg["autocopy"] and
                  (self.clip.owned is None or self.clip.owned!=sequence())):
                self.copy()
            self.render()
        except Exception as exc:
            self.suspend_capture()
            self.session.error=str(exc)
            self.mic_bounds=None
            self.render()
        if not self.exiting:
            self.root.after(30,self.tick)

    def finish_send(self,game):
        if self.session.stream or self.session.pending or self.session.drafts or self.awaiting: return
        if self.hold_submit:
            receipt,enabled=self.hold_receipt,self.cfg["ptt_auto_send"]
            self.hold_submit=False
            self.hold_receipt=None
        elif self.continuous_send_requested:
            receipt,enabled=self.continuous_receipt,self.cfg["continuous_auto_send"]
            self.clear_continuous_send()
        else:
            return
        if not game or not self.same_input(receipt): return
        if not enabled or not submit_draft(receipt):
            self.flash(self.t("Draft ready. Press Enter to send.","Bozza pronta. Premi Invio per inviare."))

    def check_receipt(self,recover=False):
        item,origin,expected,signature,deadline=self.awaiting
        state=read_badge(origin.hwnd)
        if not self.input_ready(state): return
        drafts=self.session.drafts
        now=time.monotonic()
        if state!=self.receipt_sample:
            self.receipt_sample=state
            self.sample_since=now
        self.retry_untouched = self.retry_untouched and origin.same_text(state)
        if (state and state.route==origin.route and state.used==expected and
                state.revision!=origin.revision and (signature is None or signature==state.fingerprint)):
            if drafts and drafts[0] is item:
                drafts.popleft()
            if not self.confirmed or self.confirmed[-1]!=origin:
                self.confirmed.clear()
                self.confirmed.append(origin)
            self.confirmed.append(state)
            if self.hold_submit:
                self.hold_submit=signature is not None
                self.hold_receipt=state if self.hold_submit else None
            if self.continuous_baseline:
                if signature is None: self.clear_continuous_send()
                else: self.continuous_receipt=state
            self.awaiting=None
            self.queue_hint=""
        elif now>=deadline and recover and not self.copy_requested:
            if (state.used==0 and state.fingerprint==0 and state.flags & 1
                    and state.revision!=origin.revision):
                self.awaiting=None
                self.confirmed.clear()
                return
            if (self.retry_untouched and origin.heartbeat is not None and state.heartbeat is not None
                    and state.heartbeat!=origin.heartbeat):
                self.awaiting=None
                return
            if (state and now-self.sample_since>=.4 and self.receipt_sample.heartbeat!=state.heartbeat
                    and now>=self.next_attempt):
                suffix=missing_suffix(origin,state,self.sent_value,require_end=False)
                if suffix:
                    self.next_attempt=now+.25
                    if not state.flags & 4:
                        move_to_end(state)
                        return
                    self.clip_until=now+90
                    if paste_text(state,suffix,self.clip):
                        self.awaiting=(item,origin,expected,signature,now+2)
                    return
            if now-self.sample_since>=.6:
                self.end_chat()
                self.flash(self.t("Paste could not be confirmed. Check the open chat.",
                                  "Incolla non confermato. Controlla il testo nella chat aperta."))

    def fill_draft(self,new,game):
        drafts=self.session.drafts
        if not game or not drafts: return
        if self.awaiting:
            self.check_receipt(recover=True)
            return
        now=time.monotonic()
        if self.manual_clip is not None:
            self.queue_hint=self.t("Paste the copied text, or use Insert queue here to continue.",
                                   "Incolla il testo copiato oppure usa Inserisci coda qui per continuare.")
            return
        if now<self.next_attempt: return
        self.next_attempt=now+0.12
        item=drafts[0]
        text,_,origin=item
        state=read_badge(origin.hwnd) if origin else None
        if not self.input_ready(state): return
        if state.route!=origin.route:
            self.end_chat()
            return
        if self.hold_submit and not (self.hold_receipt or self.active_draft).same_text(state):
            self.hold_submit=False
        if self.continuous_baseline and not (self.continuous_receipt or self.continuous_baseline).same_text(state):
            self.clear_continuous_send()
        continued=bool(self.confirmed and self.confirmed[-1].same_text(state))
        target=state if continued or state.flags & 1 else origin
        value=append_text(target,state,text,continued)
        if not value:
            if state.room>=len(text.encode("utf8"))+bool(state.flags & 2):
                move_to_end(state)
                self.next_attempt=now+.35
                return
            self.end_chat()
            self.flash(self.t("Dictation stopped. Check the text and remaining space in chat.",
                              "Dettatura interrotta. Controlla il testo e lo spazio rimasto nella chat."))
            return
        self.clip_until=now+90
        self.queue_hint=self.t("Waiting to paste into the open chat.","In attesa di incollare nella chat aperta.")
        if paste_text(target,value,self.clip):
            self.retry_untouched=True
            self.sent_value=value
            self.receipt_sample=target
            self.sample_since=now
            self.awaiting=(item,target,target.used+len(value.encode("utf8")),signature_after(target,value),now+2)

    def navigate(self,pads):
        pressed=set().union(*pads)
        just=pressed-self.pad_previous
        self.pad_previous=pressed
        if self.fg.pid!=os.getpid() or self.learn or not just:
            return
        window=self.dialog.win if self.dialog else self.root
        widget=window.focus_get()
        if not widget or widget.winfo_toplevel()!=window: widget=window
        if "Down" in just: widget.tk_focusNext().focus_set()
        elif "Up" in just: widget.tk_focusPrev().focus_set()
        elif "A" in just and isinstance(widget,(ttk.Button,ttk.Checkbutton)): widget.invoke()
        elif "B" in just:
            if self.dialog: self.dialog.close()
            else: self.cancel_phrase()
        elif just & {"Left","Right"} and isinstance(widget,ttk.Combobox):
            count=len(widget["values"])
            if count and not widget.instate(["disabled"]):
                widget.current((widget.current()+(1 if "Right" in just else -1))%count)
                widget.event_generate("<<ComboboxSelected>>")
        elif just & {"LB","RB"} and self.dialog:
            tabs=self.dialog.tabs
            tabs.select((tabs.index("current")+(1 if "RB" in just else -1))%len(tabs.tabs()))
            tabs.focus_set()

    def options(self,controls=False):
        from options import Options
        if self.dialog:
            self.dialog.win.lift()
            return
        self.suspend_capture()
        self.root.deiconify()
        self.dialog=Options(self)
        if controls:
            self.dialog.tabs.select(1)

    def close(self):
        self.exiting=True
        self.session.close()
        self.clip.clear()
        self.tray.stop()
        self.root.destroy()

def main():
    import ctypes.wintypes as W
    kernel.CreateMutexW.argtypes=[C.c_void_p,W.BOOL,W.LPCWSTR]
    kernel.CreateMutexW.restype=W.HANDLE
    mutex=kernel.CreateMutexW(None,False,"Local\\TalkingForeverCompanion_v1")
    if C.get_last_error()==183:
        return
    root=tk.Tk()
    if "--tray" in sys.argv: root.withdraw()
    app=App(root)
    if app.cfg["debug"]:
        settings.HOME.mkdir(exist_ok=True,parents=True)
        logging.basicConfig(filename=settings.HOME/"timings.log",level=logging.INFO)
    root.mainloop()

if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--verify":
        from verify import run
        sys.exit(run(ROOT/"models",Path(sys.argv[2]),Path(sys.argv[3])))
    main()
