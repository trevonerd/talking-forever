import sys
import os
import tkinter as tk
from tkinter import ttk, messagebox

from pywhispercpp.model import Model
from platform_win import ACTIONS, KEYS, MODIFIERS, key_state
from session import microphones
from desktop_ui import language_label
from speech import TRANSLATION_LANGUAGES, translation_model
import settings

class Options:
    def __init__(self,app):
        from platform_win import ACTION_NAMES
        self.app,self.t,self.cfg=app,app.t,app.cfg.copy()
        self.win=tk.Toplevel(app.root)
        self.win.title(self.t("Talking Forever settings","Impostazioni Talking Forever"))
        self.win.configure(background=app.root.cget("background"))
        self.win.transient(app.root)
        self.win.protocol("WM_DELETE_WINDOW",self.close)
        self.values={}
        self.mappings={}
        self.row=0
        tabs=self.tabs=ttk.Notebook(self.win)
        tabs.pack(fill="both",expand=True,padx=16,pady=(12,8))
        def page(en,it):
            self.row=0
            frame=ttk.Frame(tabs,padding=(8,12,8,8))
            tabs.add(frame,text=self.t(en,it))
            return frame
        general=page("Speech","Voce")
        general.columnconfigure(1,weight=1)
        try:
            devices=microphones()
        except Exception:
            devices={}
        names={"":self.t("Windows default microphone","Microfono predefinito di Windows"),**{d:d for d in devices}}
        if self.cfg["device"]: names.setdefault(self.cfg["device"],self.cfg["device"])
        self.select(general,"device","Microphone","Microfono",names)
        def names_by_language(codes):
            names={code:f"{language_label(code,self.t)} ({code.upper()})" for code in codes}
            return dict(sorted(names.items(),key=lambda item:item[1].casefold()))
        self.select(general,"language","Spoken language","Lingua parlata",{
            "auto":self.t("Detect automatically","Rileva automaticamente"), **names_by_language(Model.available_languages())})
        self.select(general,"target","Translate to","Traduci in",{
            "off":self.t("Off · transcription only","Disattivata · solo dettatura"), **names_by_language(TRANSLATION_LANGUAGES)})
        ttk.Label(general,style="Hint.TLabel",wraplength=460,text=self.t(
            "Choose Italian or English explicitly for the 238 MB translation models. Other pairs may use 1.26 GB. Precision uses Quality (190 MB) for direct speech-to-English translation.",
            "Seleziona italiano o inglese per i modelli di traduzione da 238 MB. Altre coppie richiedono fino a 1,26 GB. Per la traduzione vocale diretta in inglese Precision usa Qualità (190 MB)."
        )).grid(row=self.row,column=0,columnspan=2,sticky="w",pady=(2,4))
        self.row+=1
        self.select(general,"profile","Recognition model","Modello vocale",{
            "Fast":self.t("Fast · 32 MB","Rapido · 32 MB"),"Balanced":self.t("Balanced · 60 MB","Bilanciato · 60 MB"),
            "Quality":self.t("Quality · 190 MB","Qualità · 190 MB"),
            "Precision":self.t("Precision · 574 MB","Precisione · 574 MB")})
        self.section(general,"In WoW","In WoW")
        self.select(general,"mode","Microphone click","Clic sul microfono",
                    {"PTT":self.t("Record one phrase","Registra una frase"),"Always":self.t("Continuous listening","Ascolto continuo")})
        self.check(general,"ptt_auto_send","Send automatically after a single recording","Invia automaticamente dopo una registrazione singola")
        self.check(general,"continuous_auto_send","Send each phrase in continuous mode","Invia ogni frase in modalità continua")
        ttk.Label(general,style="Hint.TLabel",wraplength=460,text=self.t(
            "Move the microphone in WoW. To hide it, open Talking Forever in WoW’s AddOns settings.",
            "Sposta il microfono in WoW. Per nasconderlo, apri Talking Forever nelle impostazioni degli addon di WoW."
        )).grid(row=self.row,column=0,columnspan=2,sticky="w",pady=(6,2))
        self.row+=1
        ttk.Separator(general).grid(row=self.row,column=0,columnspan=2,sticky="ew",pady=8)
        self.row+=1
        self.select(general,"ui","Interface language","Lingua interfaccia",{"en":"English","it":"Italiano"})
        bindings=page("Controls","Comandi")
        bindings.columnconfigure(0,weight=1)
        self.keyvars,self.padvars={},{}
        for column,text in ((1,self.t("Keyboard / mouse","Tastiera / mouse")),(3,self.t("Controller","Controller"))):
            ttk.Label(bindings,text=text,style="Section.TLabel").grid(row=self.row,column=column,sticky="w",padx=4,pady=(0,6))
        self.row+=1
        for action in ACTIONS:
            ttk.Label(bindings,text=self.t(*ACTION_NAMES[action])).grid(row=self.row,column=0,sticky="w",padx=(0,12))
            key=tk.StringVar(value=self.cfg["key_"+action] or "—")
            self.keyvars[action]=key
            ttk.Button(bindings,textvariable=key,command=lambda a=action:self.learn_key(a),width=17).grid(row=self.row,column=1,padx=(4,0),pady=3)
            ttk.Button(bindings,text="×",width=2,style="Link.TButton",command=lambda k=key:k.set("—")).grid(row=self.row,column=2)
            pad=tk.StringVar(value=self.cfg["pad_"+action] or "—")
            self.padvars[action]=pad
            ttk.Button(bindings,textvariable=pad,command=lambda a=action:self.learn_pad(a),width=15).grid(row=self.row,column=3)
            ttk.Button(bindings,text="×",width=2,style="Link.TButton",command=lambda p=pad:p.set("—")).grid(row=self.row,column=4)
            self.row+=1
        self.pad_hint=ttk.Label(bindings,style="Hint.TLabel",wraplength=480,
            text=self.t("Select a shortcut and press its keys or buttons. Use × to clear it.",
                        "Seleziona una scorciatoia e premi i tasti o i pulsanti. Usa × per rimuoverla."))
        self.pad_hint.grid(row=self.row,column=0,columnspan=5,sticky="w",pady=(12,0))
        adv=page("Advanced","Avanzate")
        adv.columnconfigure(1,weight=1)
        self.select(adv,"backend","Acceleration","Accelerazione",{"CPU":"CPU","Auto":self.t("Automatic","Automatica")})
        self.select(adv,"pause_ms","Silence before processing","Pausa prima della trascrizione",
                    {i:str(i)+" ms" for i in (300,450,600,750,900,1200,1500,1800,2400)})
        self.select(adv,"floor_db","Minimum voice level","Livello voce minimo",
                    {i:str(i)+" dBFS" for i in (-65,-60,-56,-52,-48,-44,-40,-36,-32,-28,-24,-20)})
        self.section(adv,"On startup","All’avvio")
        self.check(adv,"debug","Log transcription times","Registra i tempi di trascrizione")
        self.at_start=tk.BooleanVar(value=settings.starts_with_windows())
        ttk.Checkbutton(adv,text=self.t("Start in tray at Windows sign-in","Avvia nell’area di notifica all’accesso"),
                        variable=self.at_start,state="normal" if getattr(sys,"frozen",False) else "disabled").grid(row=self.row,column=0,columnspan=2,sticky="w")
        self.row+=1
        self.section(adv,"Updates","Aggiornamenti")
        self.update_label=ttk.Label(adv,style="Hint.TLabel")
        self.update_label.grid(row=self.row,column=0,columnspan=2,sticky="w",pady=(0,6))
        update_actions=ttk.Frame(adv)
        update_actions.grid(row=self.row+1,column=0,columnspan=2,sticky="w")
        self.update_check=ttk.Button(update_actions,text=self.t("Check for updates","Controlla aggiornamenti"),
                                    command=app.check_updates)
        self.update_check.pack(side="left")
        self.update_install=ttk.Button(update_actions,text=self.t("Open Windows setup","Apri installer Windows"),
                                      command=app.install_update)
        self.render_updates()
        actions=ttk.Frame(self.win,padding=(12,0,12,12))
        actions.pack(fill="x")
        ttk.Button(actions,text=self.t("Save","Salva"),style="Accent.TButton",command=self.apply).pack(side="right")
        ttk.Button(actions,text=self.t("Cancel","Annulla"),command=self.close).pack(side="right",padx=5)
        self.win.bind("<Escape>",lambda e:self.close())

    def render_updates(self):
        self.update_label.configure(text=self.app.update_message())
        checking=self.app.update_state=="checking"
        self.update_check.configure(state="disabled" if checking else "normal")
        if self.app.update and not checking:
            self.update_install.pack(side="left",padx=(6,0))
        else:
            self.update_install.pack_forget()

    def section(self,parent,en,it):
        ttk.Label(parent,text=self.t(en,it),style="Section.TLabel").grid(row=self.row,column=0,columnspan=2,sticky="w",pady=(12,4))
        self.row+=1

    def select(self,parent,key,en,it,mapping):
        if key in ("pause_ms","floor_db"):
            mapping.setdefault(self.cfg[key],str(self.cfg[key])+(" ms" if key=="pause_ms" else " dBFS"))
        self.mappings[key]=mapping
        var=tk.StringVar(value=mapping.get(self.cfg[key],str(self.cfg[key])))
        self.values[key]=var
        ttk.Label(parent,text=self.t(en,it)).grid(row=self.row,column=0,sticky="w",pady=4,padx=(0,8))
        ttk.Combobox(parent,textvariable=var,values=list(mapping.values()),state="readonly",width=38).grid(row=self.row,column=1,sticky="ew")
        self.row+=1

    def check(self,parent,key,en,it):
        var=tk.BooleanVar(value=self.cfg[key])
        self.values[key]=var
        toggle=ttk.Checkbutton(parent,text=self.t(en,it),variable=var)
        toggle.grid(row=self.row,column=0,columnspan=2,sticky="w",pady=2)
        self.row+=1
        return toggle

    def learn_key(self,action):
        captured=None
        self.pad_hint.configure(text=self.t("Press the shortcut, then release it.","Premi la combinazione, poi rilascia i tasti."))
        def capture(_pads):
            nonlocal captured
            if self.app.fg.pid!=os.getpid() or not self.win.focus_displayof():
                captured=None
                return
            down=[key for key,vk in KEYS.items() if key_state(vk)&0x8000]
            main=[key for key in down if key not in MODIFIERS]
            if len(main)==1:
                chord="+".join([key for key in ("Ctrl","Alt","Shift") if key in down]+main)
                if captured is None or chord.count("+")>captured.count("+"):
                    captured=chord
            elif not down and captured:
                self.keyvars[action].set(captured)
                self.pad_hint.configure(text=self.t("Shortcut captured. Click Save.","Scorciatoia acquisita. Premi Salva."))
                self.app.learn=None
        self.app.learn=capture

    def learn_pad(self,action):
        best=set()
        armed=False
        owner=None
        self.pad_hint.configure(text=self.t("Hold your buttons and release…","Tieni premuti i pulsanti, poi rilasciali…"))
        def capture(pads):
            nonlocal best,armed,owner
            if self.app.fg.pid!=os.getpid() or not self.win.focus_displayof():
                best,armed,owner=set(),False,None
                return
            active=[(i,p) for i,p in zip(self.app.inputs.pads.ids,pads) if p]
            if not active and not best:
                armed=True
                return
            if not armed: return
            if len(active)>1 or (active and owner is not None and owner!=active[0][0]):
                best,armed,owner=set(),False,None
                return
            if active:
                owner,current=active[0]
                if len(current)>len(best): best=set(current)
            elif best:
                self.padvars[action].set("+".join(sorted(best)))
                self.pad_hint.configure(text=self.t("Captured","Combinazione acquisita"))
                self.app.learn=None
        self.app.learn=capture

    def apply(self):
        cfg=self.cfg.copy()
        try:
            for key,var in self.values.items():
                value=var.get()
                if key in self.mappings:
                    value=next(k for k,v in self.mappings[key].items() if v==value)
                cfg[key]=value
            for action in ACTIONS:
                raw=self.keyvars[action].get().strip().replace("—","")
                lookup={k.casefold():k for k in KEYS}
                cfg["key_"+action]="+".join(lookup.get(p.strip().casefold(),p.strip()) for p in raw.split("+"))
                cfg["pad_"+action]=self.padvars[action].get().replace("—","")
            translation_model(cfg["language"],cfg["target"])
            settings.save(cfg)
        except (ValueError,TypeError,OSError,StopIteration) as err:
            messagebox.showerror("Talking Forever",self.t("Check the settings and overlapping shortcuts.","Controlla le impostazioni e i comandi sovrapposti.")+"\n"+str(err),parent=self.win)
            return
        previous=self.app.cfg
        self.app.cfg=cfg
        self.app.session.cfg=cfg
        if self.app.session.error or any(cfg[k]!=previous[k] for k in ("language","target","backend","profile")):
            self.app.session.prepare()
        try:
            if cfg["debug"]!=previous["debug"]:
                settings.configure_logging(cfg["debug"])
            if getattr(sys,"frozen",False) and self.at_start.get()!=settings.starts_with_windows():
                settings.startup(self.at_start.get(),sys.executable)
        except OSError as err:
            messagebox.showwarning("Talking Forever",self.t("Settings saved. Check logging and Windows startup.",
                "Impostazioni salvate. Verifica registro e avvio di Windows.")+"\n"+str(err),parent=self.win)
        self.close()
        if cfg["ui"]!=previous["ui"]:
            self.app.refresh_language()

    def close(self):
        self.app.learn=None
        self.app.dialog=None
        self.win.destroy()

class ControlSetup:
    def __init__(self, app):
        from platform_win import ACTION_NAMES
        self.app, self.t = app, app.t
        self.win = tk.Toplevel(app.root)
        self.win.title(self.t("Set up voice controls", "Configura i comandi vocali"))
        self.win.transient(app.root)
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        self.win.grab_set()
        frame = ttk.Frame(self.win, padding=18)
        frame.pack(fill="both", expand=True)
        self.cfg = app.cfg.copy()
        ttk.Label(frame, text=self.t("Choose a shortcut and the in-game microphone mode", "Scegli una scorciatoia e la modalità del microfono in gioco")).pack(anchor="w")
        self.mode = ttk.Combobox(frame, state="readonly", values=[
            self.t(*ACTION_NAMES["ptt"]), self.t(*ACTION_NAMES["always"])])
        self.mode.current(0 if self.cfg["mode"]=="PTT" else 1)
        self.mode.pack(fill="x", pady=(3, 10))
        self.buttons = {}
        self.chosen = {}
        for role, label in (("talk", self.t("Talk", "Parla")), ("cancel", self.t("Cancel this phrase", "Annulla questa frase"))):
            ttk.Label(frame, text=label).pack(anchor="w")
            button = ttk.Button(frame, command=lambda r=role: self.learn(r))
            button.pack(fill="x", pady=(2, 8))
            self.buttons[role] = button
        self.hint = ttk.Label(frame, wraplength=360)
        self.hint.pack(anchor="w", pady=6)
        self.mode.bind("<<ComboboxSelected>>", self.refresh)
        self.refresh()
        footer = ttk.Frame(frame)
        footer.pack(fill="x")
        ttk.Button(footer, text=self.t("Use defaults", "Usa i predefiniti"),
                   command=lambda: self.save(defaults=True)).pack(side="left")
        ttk.Button(footer, text=self.t("Save", "Salva"), command=self.save).pack(side="right")
        self.mode.focus_set()

    def action(self, role):
        return ("ptt" if self.mode.current() == 0 else "always") if role == "talk" else "cancel"

    def refresh(self, event=None):
        self.app.learn = None
        for role, button in self.buttons.items():
            action = self.action(role)
            prefix, value = self.chosen.get(action, ("key_", self.cfg["key_" + action]))
            button.configure(text=("Controller · " if prefix == "pad_" else "") + value)
        self.hint.configure(text=self.t("Select a control, then press a key or controller button. Choose a cancel button you can reach while talking.",
                                        "Seleziona un comando, poi premi un tasto o un pulsante del controller. Scegli un tasto Annulla raggiungibile mentre parli."))

    def learn(self, role):
        from platform_win import validate_bindings
        self.hint.configure(text=self.t("Press one key or controller button.", "Premi un tasto o un pulsante del controller."))
        armed = False
        def capture(pads):
            nonlocal armed
            if self.app.fg.pid != os.getpid() or not self.win.focus_displayof():
                armed = False
                return
            keys = [("key_", name) for name, vk in KEYS.items() if key_state(vk) & 0x8000]
            pressed = keys + [("pad_", name) for name in set().union(*pads)]
            if not pressed:
                armed = True
                return
            if not armed or len(pressed) != 1:
                return
            armed = False
            prefix, value = pressed[0]
            if prefix == "key_" and value in MODIFIERS:
                return
            action = self.action(role)
            candidate = {**self.chosen, action: (prefix, value)}
            try:
                validate_bindings(self.configured(candidate))
            except ValueError:
                self.hint.configure(text=self.t("Already assigned. Press a different control.", "Già assegnato. Premi un altro tasto."))
                return
            self.chosen = candidate
            self.app.pad_previous = set().union(*pads)
            self.refresh()
        self.app.learn = capture

    def configured(self, chosen):
        cfg = self.cfg.copy()
        for role in self.buttons:
            action = self.action(role)
            if action in chosen:
                prefix, value = chosen[action]
                cfg[prefix + action] = value
        cfg["mode"] = "PTT" if self.mode.current() == 0 else "Always"
        return cfg

    def save(self, defaults=False):
        cfg = self.cfg.copy() if defaults else self.configured(self.chosen)
        try:
            settings.save(cfg)
        except (OSError, ValueError) as err:
            messagebox.showerror("Talking Forever", str(err), parent=self.win)
            return
        self.app.cfg = self.app.session.cfg = cfg
        self.app.learn = self.app.dialog = None
        self.win.destroy()

    def close(self):
        self.app.close()
