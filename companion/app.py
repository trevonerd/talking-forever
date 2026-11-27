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
from tkinter import ttk, messagebox
import threading
import pystray
from PIL import Image, ImageDraw, ImageTk
from functools import lru_cache
from platform_win import ACTIONS, VOICE_ACTIONS, ACTION_NAMES, Inputs, Foreground, Clipboard, user, kernel, key_state, get_style, set_style, get_parent, sequence
import settings
from session import Session, microphones
from speech import Engine, PROFILES
from delivery import read_badge, append_text, paste_text, signature_after, missing_suffix, request_chat
from platform_win import foreground

ROOT = Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
STATES = {
    "idle":("Idle","Inattivo","#777d83"), "listening":("Listening","In ascolto","#299760"),
    "recording":("Recording","Registrazione","#bb3935"), "processing":("Transcribing","Trascrizione","#bc881e"),
    "loading":("Preparing model","Preparazione modello","#bc881e"), "ready":("Ready to copy","Pronto da copiare","#377fbb"),
    "error":("Error","Errore","#aa3b90")
}
@lru_cache(maxsize=1)
def microphone_art():
    assets = Path(sys._MEIPASS) if getattr(sys, "frozen", False) else Path(__file__).resolve().parents[1]
    with Image.open(assets / "TalkingForever" / "Microphone.tga") as artwork:
        return artwork.convert("RGBA")

@lru_cache(maxsize=32)
def mic_image(color=None, size=32):
    artwork = microphone_art().copy()
    if color and color!=STATES["idle"][2]:
        draw = ImageDraw.Draw(artwork)
        draw.ellipse((184, 184, 249, 249), fill=color,outline="#e0b774",width=5)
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
        self.session.read_draft=self.read_target
        self.queue_hint=""
        self.next_attempt=0
        self.manual_clip=None
        self.copy_requested=False
        self.awaiting=None
        self.exiting=False
        self.learn=None
        self.dialog=None
        self.drag=None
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
        from desktop_ui import build_window
        build_window(self)
        root.update_idletasks()
        self.clip=Clipboard(root.winfo_id())
        self.overlay=tk.Toplevel(root)
        self.overlay.withdraw()
        self.overlay.overrideredirect(True)
        self.overlay.attributes("-transparentcolor","#ff00ff")
        self.overlay.attributes("-topmost",True)
        self.badge=tk.Canvas(self.overlay,width=40,height=40,bg="#ff00ff",highlightthickness=0,cursor="hand2")
        self.badge.pack()
        self.badge.bind("<ButtonPress-1>",self.drag_start)
        self.badge.bind("<B1-Motion>",self.drag_move)
        self.badge.bind("<ButtonRelease-1>",self.drag_end)
        self.badge.bind("<Button-3>",lambda e:self.copy())
        self.badge.bind("<Button-2>",lambda e:self.cancel_phrase())
        self.overlay_shown=False
        self.place_badge()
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

    def select_language(self,code):
        if code==self.cfg["ui"]: return
        cfg={**self.cfg,"ui":code}
        try:
            settings.save(cfg)
        except OSError as exc:
            self.language_picker.current(1 if self.cfg["ui"]=="it" else 0)
            messagebox.showerror("Talking Forever",str(exc),parent=self.root)
            return
        self.cfg=self.session.cfg=cfg
        self.refresh_language()
        self.language_picker.focus_set()

    def refresh_language(self):
        from desktop_ui import build_window
        self.info=self.queue_hint=""
        self.dashboard.destroy()
        build_window(self)
        self.last_view=None
        self.tray.update_menu()
        self.render(self.was_game)

    def flash(self,text):
        self.info,self.info_until=text,time.monotonic()+5

    def place_badge(self):
        w,h=self.root.winfo_screenwidth(),self.root.winfo_screenheight()
        x,y=self.cfg["position"] or (w-95,h//2)
        self.overlay.geometry(f"40x40+{max(0,min(w-40,x))}+{max(0,min(h-40,y))}")

    def drag_start(self,event):
        self.drag=(event.x_root,event.y_root,self.overlay.winfo_x(),self.overlay.winfo_y(),False)

    def drag_move(self,event):
        if self.cfg["locked"] or not self.drag: return
        x,y,oldx,oldy,moved=self.drag
        dx,dy=event.x_root-x,event.y_root-y
        if moved or abs(dx)+abs(dy)>6:
            self.drag=(x,y,oldx,oldy,True)
            self.cfg["position"]=[oldx+dx,oldy+dy]
            self.place_badge()

    def drag_end(self,event):
        moved=self.drag and self.drag[4]
        self.drag=None
        if moved:
            settings.save(self.cfg)
        elif self.fg.check():
            if self.session.ready and not self.session.stream:
                request_chat(foreground())
            self.toggle("manual")

    def cancel_phrase(self):
        if self.session.discard_phrase():
            self.hold_block=True
            self.flash(self.t("Phrase cancelled.","Frase annullata."))
        else:
            self.flash(self.t("No phrase is being recorded.","Nessuna frase in registrazione."))

    def mute(self):
        self.confirmed.clear()
        self.awaiting=None
        self.session.cancel()
        self.copy_requested=False
        self.manual_clip=None
        self.queue_hint=""
        self.source=None
        self.clip_until=0
        self.clip.clear()
        self.hold_block=True
        self.flash(self.t("Microphone off. Drafts discarded.","Microfono spento. Bozze eliminate."))

    def copy(self):
        drafts=self.session.drafts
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
        self.session.stop(False)
        self.hold_block=True
        self.source=None
        self.retry_untouched=False

    def insert_here(self):
        drafts=self.session.drafts
        if not drafts or not self.fg.check(): return
        state=read_badge(foreground())
        if not state or not ((state.flags & 1) or
                (self.confirmed and self.confirmed[-1].same_text(state) and state.flags & 4)):
            self.flash(self.t("Open an empty chat, then try Insert queue here.",
                              "Apri una chat vuota, poi riprova Inserisci coda qui."))
            return
        if self.awaiting:
            self.check_receipt()
            if self.awaiting and time.monotonic()<self.awaiting[-1]: return
            if self.awaiting and state.used and not self.awaiting[1].same_text(state):
                self.flash(self.t("Check the existing text or open an empty draft.",
                                  "Controlla il testo presente oppure apri una bozza vuota."))
                return
        self.awaiting=None
        self.manual_clip=None
        self.queue_hint=""
        for i,(text,created,_) in enumerate(drafts):
            drafts[i]=(text,created,state)

    def toggle(self,kind):
        if self.session.release_at is not None:
            self.session.stop(True)
        if self.session.stream:
            self.session.release()
        else:
            self.source="game"
            self.session.start("always" if kind=="always" or (kind=="manual" and self.cfg["mode"]=="Always") else kind)

    def manual_toggle(self):
        if self.session.stream:
            self.session.release()
        else:
            self.source="desktop"
            self.session.start("always" if self.cfg["mode"]=="Always" else "manual")

    def render(self,game):
        state=self.session.state()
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
                (self.queue_hint if n else "") or
                self.t("In WoW, click the floating microphone. Press Enter when your message is ready.",
                       "In WoW fai clic sul microfono mobile. Premi Invio quando il messaggio è pronto."))
        if self.session.trigger=="always" and state!="listening":
            name += self.t(" · Listening on"," · Ascolto attivo")
        if n: name+=f" · {n}"
        view=(state,name,draft,detail,self.session.trigger,self.cfg["language"],self.cfg["target"],tuple((self.cfg["key_"+a],self.cfg["pad_"+a]) for a in VOICE_ACTIONS))
        if view!=self.last_view:
            self.last_view=view
            self.status.configure(text=name)
            self.detail.configure(text=detail)
            self.preview.set(draft)
            self.manual.configure(text=self.t("Stop","Ferma") if self.session.stream else self.t("Test microphone","Prova microfono"),
                                  state="normal" if self.session.ready else "disabled")
            self.copy_btn.configure(state="normal" if n else "disabled")
            if n:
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
            self.tray.title="Talking Forever · "+name
            self.overlay_icon = ImageTk.PhotoImage(mic_image(color, 40), master=self.overlay)
            self.badge.delete("all")
            self.badge.create_image(20, 20, image=self.overlay_icon)
        show=bool(game and self.cfg["overlay"])
        if show!=self.overlay_shown:
            self.overlay_shown=show
            if show:
                self.overlay.update_idletasks()
                hwnd=get_parent(self.overlay.winfo_id()) or self.overlay.winfo_id()
                set_style(hwnd,-20,get_style(hwnd,-20)|0x08000000|0x80)
                # SW_SHOWNOACTIVATE avoids stealing the chat edit box's keyboard focus.
                self.overlay.deiconify()
                user.ShowWindow(C.c_void_p(hwnd),4)
            else:
                self.overlay.withdraw()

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
            if self.was_game and not game or lost:
                self.suspend_capture()
            if self.source=="desktop" and self.session.stream and self.fg.pid!=os.getpid():
                self.suspend_capture()
            self.was_game=game
            if self.learn:
                self.learn(pads)
            else:
                self.navigate(pads)
            if not states["ptt"]:
                self.hold_block=False
            if game and not self.dialog and not lost:
                edges={a for a in ACTIONS if states[a] and not self.prev.get(a)}
                if "cancel" in edges:
                    self.cancel_phrase()
                elif "always" in edges:
                    self.toggle("always")
                elif "ptt" in edges and not self.hold_block:
                    self.toggle("hold")
                elif self.session.trigger=="hold" and not states["ptt"] and self.session.release_at is None:
                    self.session.release()
                if "copy" in edges: self.copy()
                elif "insert" in edges: self.insert_here()
            self.prev=states
            new=self.session.update()
            if self.copy_requested:
                self.copy()
            if self.manual_clip is not None and (sequence()!=self.manual_clip or time.monotonic()>=self.clip_until
                    or (game and key_state(17)&0x8000 and key_state(86)&0x8000)):
                self.manual_clip=None
            if self.cfg["autofill"]:
                self.fill_draft(new,game)
            elif (new and game and self.cfg["autocopy"] and
                  (self.clip.owned is None or self.clip.owned!=sequence())):
                self.copy()
            self.render(game)
        except Exception as exc:
            self.suspend_capture()
            self.session.error=str(exc)
            self.render(False)
        if not self.exiting:
            self.root.after(30,self.tick)

    def read_target(self):
        hwnd=foreground()
        if self.cfg["autofill"] and self.source=="game" and self.fg.check() and foreground()==hwnd:
            state=read_badge(hwnd)
            if self.awaiting and state:
                _,origin,expected,_,_=self.awaiting
                if (state.hwnd==origin.hwnd and state.route==origin.route and
                        origin.used<=state.used<=expected):
                    return origin
            return state
        return None

    def check_receipt(self,recover=False):
        item,origin,expected,signature,deadline=self.awaiting
        state=read_badge(origin.hwnd)
        drafts=self.session.drafts
        now=time.monotonic()
        if state!=self.receipt_sample:
            self.receipt_sample=state
            self.sample_since=now
        self.retry_untouched = self.retry_untouched and state==origin
        if (state and state.route==origin.route and state.used==expected and
                state.revision!=origin.revision and (signature is None or signature==state.fingerprint)):
            if drafts and drafts[0] is item:
                drafts.popleft()
            if not self.confirmed or self.confirmed[-1]!=origin:
                self.confirmed.clear()
                self.confirmed.append(origin)
            self.confirmed.append(state)
            self.awaiting=None
            self.queue_hint=""
        elif now>=deadline and recover and not self.copy_requested:
            same_dest=state and origin.destination is not None and state.destination==origin.destination
            if (same_dest and state.used==0 and state.fingerprint==0 and state.flags & 1
                    and (state.route!=origin.route or state.revision!=origin.revision)):
                self.awaiting=None
                self.confirmed.clear()
                return
            if (self.retry_untouched and origin.heartbeat is not None and state.heartbeat is not None
                    and state.heartbeat!=origin.heartbeat):
                self.awaiting=None
                return
            if (state and now-self.sample_since>=.4 and self.receipt_sample.heartbeat!=state.heartbeat
                    and now>=self.next_attempt):
                suffix=missing_suffix(origin,state,self.sent_value)
                if suffix:
                    self.next_attempt=now+.25
                    self.clip_until=now+90
                    if paste_text(state,suffix,self.clip):
                        self.awaiting=(item,origin,expected,signature,now+2)
                    return
            self.queue_hint=self.t("Paste unconfirmed. Check the draft, then use Insert queue here or Copy queue.",
                                   "Incolla da verificare. Controlla la bozza, poi usa Inserisci coda qui oppure Copia coda.")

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
        if not state:
            self.queue_hint=self.t("Waiting for chat. You can also use Insert queue here or Copy queue.",
                                   "In attesa della chat. Puoi usare Inserisci coda qui oppure Copia coda.")
            return
        same_dest=origin.destination is not None and state.destination==origin.destination
        reopened=same_dest and origin.route!=state.route
        same_route=origin.route==state.route
        continued=bool(self.confirmed and self.confirmed[-1].same_text(state) and (same_route or reopened))
        cleared=same_route and state.used==0 and state.flags & 1
        target=state if continued or cleared or (reopened and state.flags & 1) else origin
        value=append_text(target,state,text,continued)
        if not value:
            self.queue_hint=self.t("Waiting for room in the original chat. To change chat, use Insert queue here.",
                                   "In attesa di spazio nella chat originale. Per cambiare chat usa Inserisci coda qui.")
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
        self.language_picker.configure(state="disabled")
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
