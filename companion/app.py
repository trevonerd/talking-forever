"""Talking Forever for Windows. Launch without a terminal."""
import sys
import os
# Windowed executables have no console streams. Native libraries expect a sink.
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf8")
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf8")

import ctypes as C
from http.client import HTTPException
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
from platform_win import ACTIONS, VOICE_ACTIONS, Inputs, Foreground, Clipboard, kernel
import settings
from session import Session
from speech import Engine, translation_language
from delivery import (read_badge, decode_mic, append_text, paste_text, signature_after, missing_suffix,
                      closed_send, close_empty_pad_draft, confirm_companion, request_chat, request_binding, native_chat_key, opening_key, move_to_end, submit_draft)
from platform_win import foreground
from updates import VERSION, download_update

ROOT = Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
STATES = {
    "testing":("Microphone test","Test microfono","#299760"),
    "idle":("Microphone off","Microfono spento","#879b9b"), "listening":("Listening","In ascolto","#299760"),
    "recording":("Recording","Registrazione","#bb3935"), "processing":("Transcribing","Trascrizione","#bc881e"),
    "loading":("Preparing model","Preparazione modello","#bc881e"), "ready":("Filling chat","Inserimento in chat","#377fbb"),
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
        migrated=[]
        self.cfg, repaired=preferences or settings.load(on_migration=migrated.append)
        self.fg, self.inputs = Foreground(),Inputs()
        self.events=queue.SimpleQueue()
        self.update=None
        self.update_state=""
        self.update_timer=None
        self.session=Session(self.cfg,Engine(model_dir or ROOT/"models",settings.CACHE/"models"))
        self.prev={}
        self.pad_previous=set()
        self.was_game=False
        self.source=None
        self.reset_delivery()
        self.exiting=False
        self.learn=None
        self.dialog=None
        self.mic_cursor=None
        self.gamepad_cursor=None
        self.mic_bounds=None
        self.next_companion_check=0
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
            pystray.MenuItem(lambda item:self.t("Open Windows setup","Apri installer Windows"),
                            lambda:self.events.put("install_update"),visible=lambda item:self.update is not None),
            pystray.MenuItem(lambda item:self.t("Exit","Esci"),lambda:self.events.put("quit")))
        self.tray=pystray.Icon("TalkingForever",mic_image(STATES["idle"][2]),"Talking Forever",menu)
        self.tray.run_detached()
        if migrated:
            self.flash(self.t("Older mute shortcuts now cancel a phrase. Use Mute and discard in the tray to stop.",
                              "Il vecchio tasto silenzia ora annulla una frase. Per fermarti usa Silenzia e scarta."))
        if repaired:
            self.flash(self.t("Invalid settings. Defaults restored.","Impostazioni non valide. Ripristinati i valori iniziali."))
        self.tick()

    def t(self,en,it):
        return it if self.cfg["ui"]=="it" else en

    def refresh_language(self):
        self.info=""
        self.dashboard.destroy()
        build_window(self)
        self.last_view=None
        self.tray.update_menu()
        self.render_updates()
        self.render()

    def check_updates(self):
        if self.update_state=="checking":
            return
        if self.update_timer:
            self.root.after_cancel(self.update_timer)
            self.update_timer=None
        self.update_state="checking"
        self.render_updates()

        def work():
            try:
                setup=download_update(VERSION,settings.HOME/"updates")
            except (OSError,ValueError,TypeError,KeyError,HTTPException) as exc:
                logging.info("Update check failed: %s",type(exc).__name__)
                self.events.put((None,"failed"))
            else:
                self.events.put((setup,"current"))
        threading.Thread(target=work,name="updates",daemon=True).start()

    def update_message(self):
        if self.update_state=="checking":
            return self.t("Checking for updates…","Ricerca aggiornamenti…")
        if self.update:
            return self.t("Update ready","Aggiornamento pronto")+f" · v{self.update.version}"
        if self.update_state=="failed":
            return self.t("Could not check GitHub. Try again.","Impossibile controllare GitHub. Riprova.")
        if self.update_state=="current":
            return self.t("You’re up to date.","Hai già l’ultima versione.")
        return f"v{VERSION}"

    def render_updates(self):
        if self.update:
            self.update_label.configure(text=self.t("Update ready","Aggiornamento pronto")+f" · v{self.update.version}")
            self.update_button.configure(state="disabled" if self.update_state=="checking" else "normal")
            self.update_row.pack(fill="x",after=self.rule,pady=(10,0))
        else:
            self.update_row.pack_forget()
        if hasattr(self.dialog,"render_updates"):
            self.dialog.render_updates()

    def install_update(self):
        if not self.update or self.update_state=="checking":
            return False
        if (self.session.stream or self.session.pending or self.session.drafts
                or self.awaiting or self.send_receipt or self.opening_until):
            self.flash(self.t("Finish dictating before opening setup.","Termina la dettatura prima di aprire il setup."))
            return False
        try:
            self.update.launch()
        except ValueError:
            self.update=None
            self.tray.update_menu()
            self.check_updates()
            return False
        except OSError:
            self.flash(self.t("Could not open setup.","Impossibile aprire il setup."))
            return False
        self.close()
        return True

    def flash(self,text):
        self.info,self.info_until=text,time.monotonic()+5

    def poll_mic(self,game):
        self.choosing_destination=False
        self.mic_bounds=None
        if not game:
            self.mic_cursor=None
            self.gamepad_cursor=None
            if self.gamepad_session: self.end_chat()
            return
        hwnd=foreground()
        signal=read_badge(hwnd,decode_mic)
        now=time.monotonic()
        self.poll_gamepad(hwnd,signal,now)
        if not signal: return
        if signal.bounds:
            self.mic_bounds=(hwnd,signal.bounds)
        self.choosing_destination=signal.choosing
        previous=self.mic_cursor
        self.mic_cursor=(hwnd,signal.epoch,signal.sequence,now)
        if not previous or previous[:2]!=self.mic_cursor[:2] or now-previous[3]>.4: return
        count=(signal.sequence-previous[2])%256
        if not 1<=count<=4: return
        clicks=[(signal.clicks >> (2*i))&3 for i in reversed(range(count))]
        if not all(clicks): return
        for click in clicks:
            if foreground()!=hwnd: return
            if click==1: self.toggle("manual")
            elif click==2 and self.opening_until:
                self.end_chat()
            elif click==3: self.cancel_phrase()

    def poll_gamepad(self, hwnd, signal, now):
        previous=self.gamepad_cursor
        packet=signal.gamepad if signal else None
        if not packet:
            if previous and now-previous[3]>.8:
                self.gamepad_cursor=None
                if self.gamepad_session: self.end_chat()
            return
        identity=(hwnd,signal.epoch)
        if not previous or previous[:2]!=identity or now-previous[3]>.8:
            if self.gamepad_session: self.end_chat()
            if not previous or previous[:2]!=identity or packet.heartbeat!=previous[2].heartbeat:
                self.gamepad_cursor=(*identity,packet,now)
            return
        fresh=now if packet.heartbeat!=previous[2].heartbeat else previous[3]
        self.gamepad_cursor=(*identity,packet,fresh)
        count=(packet.sequence-previous[2].sequence)%256
        if not count: return
        actions=[(packet.actions >> (3*i))&7 for i in reversed(range(min(count,4)))]
        if count>4 or any(action not in (1,2,3,4,5) for action in actions):
            if self.gamepad_session: self.end_chat()
            return
        for action in actions:
            if foreground()!=hwnd: return
            self.gamepad_action(action)
            if action==3:
                # A mapped SDL button may report the same native TF C press.
                self.pad_toggle_until=now+.18

    def gamepad_action(self, action):
        if action==5:
            if self.gamepad_session: self.end_chat()
        elif action==2:
            if self.gamepad_session=="hold": self.session.release()
        elif action==4 and self.continuous and self.session.stream:
            self.session.release()
        elif action==3 and self.gamepad_session=="always" and self.session.stream:
            self.session.release()
        elif action in (1,3) and not self.session.stream:
            kind="hold" if action==1 else "always"
            self.toggle(kind)
            if self.session.stream: self.gamepad_session=kind

    def reset_delivery(self):
        self.game_hwnd=self.active_draft=self.awaiting=self.send_receipt=None
        self.repeat_destination=None
        self.continuous=self.auto_send=False
        self.opening_until=self.request_until=self.sent_until=self.send_until=0
        self.native_open_sent=False
        self.next_attempt=self.paste_deadline=self.next_idle_check=0
        self.chooser_deadline=0
        self.pad_toggle_until=0
        self.input_owner=None
        self.review_prefix=False
        self.missing_since=None
        self.gamepad_session=None

    def end_chat(self):
        self.reset_delivery()
        self.session.cancel()
        self.clip.clear()
        self.clip_until=0
        self.source=None
        self.hold_block=True

    def stop_with_notice(self,en,it):
        self.end_chat()
        self.flash(self.t(en,it))

    def cancel_phrase(self):
        if self.session.discard_phrase() or (not self.continuous and self.game_hwnd):
            if not self.continuous: self.end_chat()
            self.hold_block=True
            self.flash(self.t("Phrase cancelled.","Frase annullata."))
        else:
            self.flash(self.t("No phrase is being recorded.","Nessuna frase in registrazione."))

    def mute(self):
        self.end_chat()
        self.flash(self.t("Microphone off.","Microfono spento."))

    def suspend_capture(self):
        self.end_chat()

    def toggle(self,kind):
        if self.session.stream:
            if kind!="hold" and self.source=="game": self.session.release()
            return
        if not self.session.ready or self.opening_until or self.send_receipt or self.session.pending or self.session.drafts:
            return
        hwnd=foreground()
        draft=read_badge(hwnd)
        if (draft and draft.flags==8) or (not draft and not read_badge(hwnd,opening_key)):
            self.flash(self.t("Return to a normal WoW chat outside combat.","Torna a una chat normale di WoW fuori dal combattimento."))
            return
        self.reset_delivery()
        self.game_hwnd,self.active_draft=hwnd,draft
        self.continuous=kind=="always" or (kind=="manual" and self.cfg["mode"]=="Always")
        self.auto_send=self.cfg["continuous_auto_send" if self.continuous else "ptt_auto_send"]
        # Existing typed text may be appended to, but only the player can send it.
        self.review_prefix=bool(self.auto_send and draft and draft.used)
        if self.review_prefix:
            self.flash(self.t("This draft contains text. Review it and send it manually.",
                              "Bozza già iniziata. Controllala e inviala manualmente."))
        self.source="game"
        self.session.start("always" if self.continuous else kind)

    def same_input(self,draft):
        return bool(self.active_draft and draft and self.active_draft.hwnd==draft.hwnd and self.active_draft.route==draft.route
                    and self.active_draft.destination==draft.destination)

    def open_failed(self):
        self.stop_with_notice("Could not open the intended chat. Start dictation again.",
                              "Impossibile aprire la chat prevista. Riavvia la dettatura.")

    def watch_chat(self,game):
        if not game or not self.game_hwnd: return
        hwnd=self.game_hwnd
        now=time.monotonic()
        if self.send_receipt:
            self.finish_send(now)
            return
        if self.opening_until:
            if self.chooser_deadline and now>=self.chooser_deadline:
                self.open_failed()
                return
            draft=read_badge(hwnd)
            if draft:
                if (draft.flags & 16 and draft.flags & 1 and draft.used==0 and
                        (self.repeat_destination is None or draft.destination==self.repeat_destination)):
                    self.active_draft=draft
                    self.opening_until=self.request_until=self.chooser_deadline=0
                    self.next_attempt=0
                    self.missing_since=None
                else:
                    self.open_failed()
            elif self.choosing_destination:
                if self.chooser_deadline:
                    # Allow the picker to hand focus to the native editor after acceptance.
                    self.opening_until=now+(.9 if not self.gamepad_session else 3)
            elif now>=self.opening_until:
                self.open_failed()
            elif not self.native_open_sent and read_badge(hwnd,native_chat_key):
                self.native_open_sent=request_binding(hwnd,native_chat_key)
            return
        if self.active_draft:
            state=read_badge(hwnd)
            self.input_ready(state)
        elif self.session.stream and now>=self.next_idle_check:
            # Closed chat has no draft receipt. The open binding disappears on
            # combat, loading, lost visibility and disabled integration.
            self.next_idle_check=now+.15
            if read_badge(hwnd,opening_key):
                self.missing_since=None
            elif self.missing_since is None:
                self.missing_since=now
            elif now-self.missing_since>=.8:
                self.open_failed()

    def input_ready(self,draft):
        if self.same_input(draft):
            self.missing_since=None
            if draft.flags!=8:
                if (self.review_prefix and not self.awaiting and draft.used==0 and draft.fingerprint==0
                        and draft.revision!=self.active_draft.revision and draft.flags & 1):
                    self.active_draft=draft
                    self.review_prefix=False
                return True
            self.stop_with_notice("The draft lost focus. Review it before dictating again.",
                                  "La bozza ha perso il focus. Controllala prima di dettare di nuovo.")
            return False
        if draft is None and self.active_draft and (not self.auto_send or self.review_prefix):
            origin=self.active_draft
            sent=read_badge(origin.hwnd,closed_send) if self.continuous else None
            confirmed=sent and sent[:2]==(origin.route,origin.destination)
            if self.awaiting and confirmed:
                _,used,signature,_=self.awaiting
                if sent[2:]!=(used,signature):
                    self.end_chat()
                    return False
                self.session.drafts.popleft()
                self.awaiting=None
            pad_closed=False
            if self.gamepad_session and not self.awaiting:
                if confirmed:
                    pad_closed=close_empty_pad_draft(origin,sent=True,confirmed=sent)
                elif origin.used:
                    pad_closed=close_empty_pad_draft(origin,sent=True)
            if confirmed or pad_closed:
                self.repeat_destination=origin.destination
                self.review_prefix=False
                self.paste_deadline=self.next_attempt=0
                self.active_draft=None
                self.missing_since=None
                if not self.continuous: self.end_chat()
                return False
        if draft is None and foreground()==self.game_hwnd and not read_badge(self.game_hwnd,opening_key):
            now=time.monotonic()
            if self.missing_since is None: self.missing_since=now
            if now-self.missing_since<.4: return False
        self.end_chat()
        return False

    def manual_toggle(self):
        if self.session.trigger=="test":
            self.end_chat()
        else:
            model_error=self.session.error if not self.session.ready else ""
            self.end_chat()
            self.session.error=model_error
            self.source="desktop"
            self.session.start("test")

    def render(self):
        state=self.session.state()
        self.mic_indicator.update(self.mic_bounds,STATES[state][2] if state!="idle" else None)
        name=self.t(*STATES[state][:2])
        now=time.monotonic()
        if self.clip.owned is not None and now>=self.clip_until:
            self.clip.clear()
            self.clip_until=now+.25
        hints={"silence":self.t("No clear speech detected.","Nessuna voce rilevata.")}
        detail=(self.info if now<self.info_until else "") or self.session.error or self.session.progress or hints.get(self.session.notice)
        test_active=self.session.trigger=="test"
        show_test=self.source=="desktop"
        preview=self.session.test_preview if show_test else None
        test_waiting=""
        target=self.cfg["target"]
        color=STATES[state][2]
        if show_test:
            name=(self.t(*STATES["testing"][:2]) if test_active
                  else self.t("Test result","Risultato del test"))
            if not detail and not self.session.ready:
                detail=self.t("Preparing the speech model…","Preparazione del modello vocale…")
            if self.session.test_heard and not self.session.error:
                color=STATES["testing" if test_active else "idle"][2]
                status=self.t("Voice detected","Voce rilevata")
                if self.session.pending:
                    step=self.t("Translating…","Traduzione in corso…") if preview and preview[2] is None and target!="off" else self.t("Transcribing…","Trascrizione in corso…")
                    status += " · "+step
                detail=status+(" · "+detail if detail else "")
            elif not detail:
                color=STATES["idle"][2]
                detail=(self.t("Say a short phrase, then pause.","Pronuncia una frase breve, poi fai una pausa.") if test_active
                        else self.t("Start the test again to try another phrase.","Riavvia il test per provare un'altra frase."))
            if not preview:
                test_waiting=self.t("Appears after the transcript.","Compare dopo la trascrizione.")
            elif translation_language(preview[0])==target:
                test_waiting=self.t("This phrase is already in the selected language.","La frase è già nella lingua selezionata.")
            elif self.session.error or preview[2]=="":
                test_waiting=self.t("Translation unavailable for this phrase.","Traduzione non disponibile per questa frase.")
            else:
                test_waiting=self.t("Translating…","Traduzione in corso…")
        if not detail and state=="idle":
            detail=self.t("Click the microphone in WoW to dictate. Press Enter to send.",
                          "Clicca sul microfono in WoW per dettare. Premi Invio per inviare.")
        if self.session.trigger=="always" and state!="listening":
            name += self.t(" · Listening on"," · Ascolto attivo")
        view=(state,name,detail,color,test_active,show_test,preview,test_waiting,self.session.trigger,target,tuple((self.cfg["key_"+a],self.cfg["pad_"+a]) for a in VOICE_ACTIONS))
        if view!=self.last_view:
            self.last_view=view
            self.status.configure(text=name)
            if detail:
                self.detail.configure(text=detail)
                self.detail.pack(fill="x",before=self.rule,pady=(7,12))
            else:
                self.detail.pack_forget()
            if show_test:
                language,original,translated,_=preview or ("","",None,None)
                if language and translation_language(language)==target:
                    translated=None
                self.mic_test.show(language,original,target,translated,test_waiting)
                self.mic_test.pack(fill="x",before=self.rule,pady=(0,12))
            else:
                self.mic_test.pack_forget()
            self.manual.configure(text=self.t("End test","Termina test") if test_active else self.t("Test microphone","Prova microfono"))
            for action,label in self.binding_labels.items():
                bindings=[self.cfg[k+action] for k in ("key_","pad_") if self.cfg[k+action]]
                label.configure(text="  /  ".join(bindings) or self.t("Unassigned","Non assegnato"))
            self.light.configure(foreground=color)
            self.tray.icon=mic_image(color)
            self.tray.title="Talking Forever · "+name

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
                if action=="install_update" and self.install_update(): return
                if isinstance(action,tuple):
                    setup,self.update_state=action
                    previous=self.update
                    if self.update_state!="failed": self.update=setup
                    self.update_timer=self.root.after(6*60*60*1000,self.check_updates)
                    self.render_updates()
                    self.tray.update_menu()
                    if setup and setup!=previous and self.tray.visible and self.tray.HAS_NOTIFICATION:
                        try: self.tray.notify(self.update_message(),"Talking Forever")
                        except OSError: pass
            game=self.fg.check()
            states,pads,lost=self.inputs.poll(self.cfg)
            if isinstance(self.inputs,Inputs):
                if lost and self.learn:
                    self.learn=None
                    self.flash(self.t("Controller disconnected.","Controller disconnesso."))
                if not self.dialog:
                    lost=self.input_owner in self.inputs.lost_ids
                if self.input_owner in self.inputs.conflicts:
                    lost=True
            if (self.was_game and not game and self.source!="desktop") or lost:
                self.suspend_capture()
            if self.source=="desktop" and self.session.stream and self.fg.pid!=os.getpid():
                self.suspend_capture()
            if game and self.source=="game" and self.game_hwnd and foreground()!=self.game_hwnd:
                self.suspend_capture()
            self.was_game=game
            self.poll_mic(game and not self.dialog and not lost)
            if game and not self.dialog and not lost and not self.mic_bounds and not any(states.values()):
                now=time.monotonic()
                if now>=self.next_companion_check:
                    self.next_companion_check=now+1
                    confirm_companion(foreground())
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
                    if time.monotonic()>=self.pad_toggle_until:
                        starting=not self.session.stream
                        self.toggle("always")
                        if starting and self.session.stream:
                            self.input_owner=self.inputs.owners["always"]
                elif "ptt" in edges and not self.hold_block:
                    starting=not self.session.stream
                    self.toggle("hold")
                    if starting and self.session.stream:
                        self.input_owner=self.inputs.owners["ptt"]
                elif (self.session.trigger=="hold" and self.gamepad_session!="hold"
                      and not states["ptt"] and self.session.release_at is None):
                    self.session.release()
            self.prev=states
            self.session.update()
            if self.session.notice=="uncertain" and self.session.until!=getattr(self,"last_uncertain",None):
                self.last_uncertain=self.session.until
                self.flash(self.t("Some words were unclear. Check the message.",
                                  "Alcune parole non erano chiare. Controlla il messaggio."))
            if self.game_hwnd and (self.session.error or self.session.notice=="backlog"):
                reason=self.session.error or self.t("Speech processing fell behind.","L’elaborazione vocale è rimasta indietro.")
                self.end_chat()
                self.flash(reason)
            self.fill_draft(game)
            self.render()
        except Exception as exc:
            self.suspend_capture()
            self.session.error=str(exc)
            self.mic_bounds=None
            self.render()
        if not self.exiting:
            self.root.after(30,self.tick)

    def finish_send(self,now):
        receipt=self.send_receipt
        state=read_badge(receipt.hwnd)
        if self.sent_until:
            cleared=(state and self.same_input(state) and state.destination==receipt.destination
                     and state.used==0 and state.fingerprint==0 and state.flags & 1
                     and state.revision!=receipt.revision)
            closed_pad=(state is None and self.gamepad_session and close_empty_pad_draft(receipt,sent=True))
            confirmed=False
            if state is None and not closed_pad:
                sent=read_badge(receipt.hwnd,closed_send)
                confirmed=sent==(receipt.route,receipt.destination,receipt.used,receipt.fingerprint)
            if closed_pad or cleared or confirmed:
                if cleared and self.gamepad_session and close_empty_pad_draft(state):
                    state=None
                self.active_draft,self.send_receipt=state,None
                self.sent_until=self.next_attempt=0
                self.repeat_destination=receipt.destination
                if not self.continuous: self.end_chat()
                return
            if (state and not self.same_input(state)) or now>=self.sent_until:
                self.stop_with_notice("WoW did not close the sent draft. Check chat.",
                                      "WoW non ha chiuso la bozza inviata. Controlla la chat.")
            return
        if state==receipt and submit_draft(receipt):
            self.sent_until=now+2
        elif (state and not receipt.same_text(state)) or now>=self.send_until:
            if self.gamepad_session:
                self.stop_with_notice("Draft ready. Review it and use WoW’s Send control.",
                                      "Bozza pronta. Controllala e usa il comando Invia di WoW.")
            else:
                self.stop_with_notice("Draft ready. Review it and press Enter to send.",
                                      "Bozza pronta. Controllala e premi Invio per inviarla.")

    def check_receipt(self):
        origin,expected,signature,deadline=self.awaiting
        state=read_badge(origin.hwnd)
        if not self.input_ready(state): return
        now=time.monotonic()
        if state!=self.receipt_sample:
            self.receipt_sample=state
            self.sample_since=now
        self.retry_untouched = self.retry_untouched and origin.same_text(state)
        if (state.used==expected and state.revision!=origin.revision and signature is not None
                and signature==state.fingerprint):
            self.session.drafts.popleft()
            self.active_draft=state
            self.awaiting=None
            self.paste_deadline=self.next_attempt=0
            if self.auto_send and not self.review_prefix:
                self.send_receipt=state
                self.send_until=now+2
            elif not self.continuous:
                if self.gamepad_session:
                    self.flash(self.t("Draft ready. Use WoW’s Send control.","Bozza pronta. Usa il comando Invia di WoW."))
                else:
                    self.flash(self.t("Draft ready. Press Enter to send.","Bozza pronta. Premi Invio per inviarla."))
        elif now>=deadline:
            if (self.retry_untouched and origin.heartbeat is not None and state.heartbeat is not None
                    and state.heartbeat!=origin.heartbeat):
                self.awaiting=None
                return
            if (now-self.sample_since>=.4 and self.receipt_sample.heartbeat!=state.heartbeat
                    and now>=self.next_attempt):
                suffix=missing_suffix(origin,state,self.sent_value,require_end=False)
                if suffix:
                    self.next_attempt=now+.25
                    if not state.flags & 4:
                        move_to_end(state)
                        return
                    self.clip_until=now+90
                    if paste_text(state,suffix,self.clip):
                        self.awaiting=(origin,expected,signature,now+2)
                    return
            if now-self.sample_since>=.6:
                self.stop_with_notice("Paste could not be confirmed. Check the open chat.",
                                      "Incolla non confermato. Controlla la chat aperta.")

    def fill_draft(self,game):
        drafts=self.session.drafts
        if not game or not self.game_hwnd or not drafts or self.opening_until or self.send_receipt: return
        if not self.continuous and (self.session.stream or self.session.pending): return
        now=time.monotonic()
        if self.paste_deadline and now>=self.paste_deadline:
            self.stop_with_notice("Paste timed out. Check the draft before trying again.",
                                  "Tempo scaduto. Controlla la bozza prima di riprovare.")
            return
        if self.awaiting:
            self.check_receipt()
            return
        if now<self.next_attempt: return
        self.next_attempt=now+.12
        if not self.continuous and len(drafts)>1:
            text=" ".join(drafts)
            drafts.clear()
            drafts.append(text)
        # Count exactly the bytes we will paste, including fullwidth slashes.
        text=drafts[0].replace("/","／")
        if len(text.encode("utf8"))>255:
            self.stop_with_notice("Phrase too long for one WoW message. Try a shorter phrase.",
                                  "Frase troppo lunga per un messaggio di WoW. Prova una frase più corta.")
            return
        if not self.active_draft:
            # Never adopt a chat that appeared after recording began. Only a
            # confirmed open request may introduce a new route.
            if read_badge(self.game_hwnd):
                self.open_failed()
                return
            repeat=self.repeat_destination is not None
            if request_chat(self.game_hwnd,repeat=repeat):
                self.native_open_sent=False
                self.opening_until=self.chooser_deadline=now+30
            elif not self.request_until:
                self.request_until=now+3
            elif now>=self.request_until:
                self.open_failed()
            return
        state=read_badge(self.game_hwnd)
        if not self.input_ready(state): return
        unchanged=self.active_draft.same_text(state)
        if self.auto_send and not unchanged:
            self.stop_with_notice("The draft changed. Review it before sending.","La bozza è cambiata. Controllala prima di inviarla.")
            return
        if state.room < len(text.encode("utf8"))+bool(state.flags & 2):
            self.stop_with_notice("There is no room for this phrase. Review the open draft.",
                                  "Non c’è spazio per questa frase. Controlla la bozza aperta.")
            return
        if not self.paste_deadline: self.paste_deadline=now+8
        value=append_text(state,state,text,continued=unchanged)
        if not value:
            move_to_end(state)
            self.next_attempt=now+.35
            return
        signature=signature_after(state,value)
        if signature is None:
            self.open_failed()
            return
        self.clip_until=now+90
        if paste_text(state,value,self.clip):
            self.retry_untouched=True
            self.sent_value=value
            self.receipt_sample=state
            self.sample_since=now
            self.awaiting=(state,state.used+len(value.encode("utf8")),signature,now+2)

    def navigate(self,pads):
        # Do not combine navigation from different physical controllers.
        pressed=next((buttons for buttons in pads if buttons),set())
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
        elif just & {"LB","RB"} and hasattr(self.dialog,"tabs"):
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
        for attempt in range(4):
            self.clip.clear()
            if self.clip.owned is None: break
            time.sleep(.025)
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
    first_run=not (settings.HOME/"settings.json").exists()
    app=App(root)
    if first_run:
        from options import ControlSetup
        root.deiconify()
        app.dialog=ControlSetup(app)
    try:
        settings.configure_logging(app.cfg["debug"])
    except OSError:
        app.flash(app.t("Could not start the timing log.","Impossibile avviare il registro dei tempi."))
    root.after(0,app.check_updates)
    root.mainloop()

if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--verify":
        from verify import run
        sys.exit(run(ROOT/"models",Path(sys.argv[2]),Path(sys.argv[3])))
    main()
