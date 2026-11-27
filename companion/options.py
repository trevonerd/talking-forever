import sys
import tkinter as tk
from tkinter import ttk, messagebox

from pywhispercpp.model import Model
from platform_win import ACTIONS, VOICE_ACTIONS, KEYS, MODIFIERS, key_state
from session import microphones
from speech import PROFILES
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
        tabs.pack(fill="both",expand=True,padx=12,pady=10)
        def page(en,it):
            self.row=0
            frame=ttk.Frame(tabs,padding=12)
            tabs.add(frame,text=self.t(en,it))
            return frame
        general=page("Speech","Voce")
        self.select(general,"ui","Interface language","Lingua interfaccia",{"en":"English","it":"Italiano"})
        self.select(general,"mode","Microphone button","Pulsante microfono",
                    {"PTT":self.t("Record one phrase","Registra una frase"),"Always":self.t("Continuous listening","Ascolto continuo")})
        self.select(general,"language","Spoken language","Lingua parlata",{
            code:{"auto":self.t("Detect automatically","Rileva automaticamente"),"en":self.t("English","Inglese"),"it":self.t("Italian","Italiano")}.get(code,code)
            for code in ["auto","en","it"]+[c for c in Model.available_languages() if c not in ("en","it")]})
        self.select(general,"target","Translation","Traduzione",{"off":self.t("Off","Disattivata"),
                    "en":self.t("Speech → English (Italian: OPUS Big)","Voce → Inglese (italiano: OPUS Big)"),"it":self.t("English → Italian (OPUS Big)","Inglese → Italiano (OPUS Big)")})
        try:
            devices=microphones()
        except Exception:
            devices={}
        names={"":self.t("Windows default microphone","Microfono predefinito di Windows"),**{d:d for d in devices}}
        if self.cfg["device"]: names.setdefault(self.cfg["device"],self.cfg["device"])
        self.select(general,"device","Input device","Dispositivo di ingresso",names)
        self.select(general,"profile","Recognition model","Modello vocale",{
            "Fast":self.t("Fast · 32 MB","Rapido · 32 MB"),"Balanced":self.t("Balanced · 60 MB","Bilanciato · 60 MB"),
            "Quality":self.t("Quality · 190 MB","Qualità · 190 MB")})
        self.check(general,"autofill","Fill the open WoW chat draft","Inserisci il testo nella chat aperta di WoW")
        self.check(general,"autocopy","Automatically copy in clipboard-only mode","Copia automaticamente in modalità solo appunti")
        self.check(general,"overlay","Show microphone over WoW","Mostra il microfono su WoW")
        self.check(general,"locked","Lock microphone position","Blocca la posizione del microfono")
        ttk.Button(general,text=self.t("Reset position","Ripristina posizione"),command=lambda:self.cfg.update(position=[])).grid(row=self.row,column=1,sticky="w")
        bindings=page("Controls","Comandi")
        ttk.Label(bindings,text=self.t("Click a shortcut and press your keys or a side mouse button. Use × to clear it.",
                                       "Fai clic su una scorciatoia e premi i tasti o un pulsante laterale del mouse. Usa × per rimuoverla."),wraplength=460).grid(row=0,column=0,columnspan=5,sticky="w",pady=(0,8))
        self.row=1
        self.keyvars,self.padvars={},{}
        for column,text in ((1,self.t("Keyboard / mouse","Tastiera / mouse")),(3,self.t("Controller","Controller"))):
            ttk.Label(bindings,text=text,style="Hint.TLabel").grid(row=self.row,column=column,pady=(4,6))
        self.row+=1
        recovery=ttk.Frame(bindings)
        for action in ACTIONS:
            parent=bindings if action in VOICE_ACTIONS else recovery
            ttk.Label(parent,text=self.t(*ACTION_NAMES[action])).grid(row=self.row,column=0,sticky="w")
            key=tk.StringVar(value=self.cfg["key_"+action] or "—")
            self.keyvars[action]=key
            ttk.Button(parent,textvariable=key,command=lambda a=action:self.learn_key(a),width=17).grid(row=self.row,column=1,padx=4)
            ttk.Button(parent,text="×",width=3,command=lambda k=key:k.set("—")).grid(row=self.row,column=2)
            pad=tk.StringVar(value=self.cfg["pad_"+action] or "—")
            self.padvars[action]=pad
            ttk.Button(parent,textvariable=pad,command=lambda a=action:self.learn_pad(a),width=15).grid(row=self.row,column=3)
            ttk.Button(parent,text="×",width=3,command=lambda p=pad:p.set("—")).grid(row=self.row,column=4)
            self.row+=1
        self.pad_hint=ttk.Label(bindings,text=self.t("Click a controller field to learn its buttons.","Fai clic sul campo del controller per assegnare i pulsanti."))
        self.pad_hint.grid(row=self.row,column=0,columnspan=4,sticky="w",pady=10)
        self.row+=1
        def toggle_recovery():
            if recovery.winfo_manager():
                recovery.grid_remove()
                advanced.configure(text=self.t("Show queue recovery shortcuts","Mostra i comandi di recupero coda"))
            else:
                recovery.grid()
                advanced.configure(text=self.t("Hide queue recovery shortcuts","Nascondi i comandi di recupero coda"))
        advanced=ttk.Button(bindings,style="Link.TButton",command=toggle_recovery,
            text=self.t("Show queue recovery shortcuts","Mostra i comandi di recupero coda"))
        advanced.grid(row=self.row,column=0,columnspan=5,sticky="w",pady=(5,3))
        recovery.grid(row=self.row+1,column=0,columnspan=5,sticky="w")
        recovery.grid_remove()
        adv=page("Advanced","Avanzate")
        self.select(adv,"backend","Acceleration","Accelerazione",{"CPU":"CPU","Auto":self.t("Auto (available backend)","Auto (backend disponibile)")})
        self.select(adv,"pause_ms","Silence before processing","Pausa prima della trascrizione",
                    {i:str(i)+" ms" for i in (300,450,600,750,900,1200,1500,1800,2400)})
        self.select(adv,"floor_db","Minimum voice level","Livello voce minimo",
                    {i:str(i)+" dBFS" for i in (-65,-60,-56,-52,-48,-44,-40,-36,-32,-28,-24,-20)})
        ttk.Label(adv,text=self.t("Names and vocabulary","Nomi e vocabolario")).grid(row=self.row,column=0,sticky="w")
        self.values["vocabulary"]=tk.StringVar(value=self.cfg["vocabulary"])
        ttk.Entry(adv,textvariable=self.values["vocabulary"],width=36).grid(row=self.row,column=1,sticky="ew")
        self.row+=1
        self.check(adv,"debug","Save inference timings (restart)","Salva tempi di trascrizione (riavvia)")
        self.at_start=tk.BooleanVar(value=settings.starts_with_windows())
        ttk.Checkbutton(adv,text=self.t("Start in tray at Windows sign-in","Avvia nell’area di notifica all’accesso"),
                        variable=self.at_start,state="normal" if getattr(sys,"frozen",False) else "disabled").grid(row=self.row,column=0,columnspan=2,sticky="w")
        actions=ttk.Frame(self.win,padding=(12,0,12,12))
        actions.pack(fill="x")
        ttk.Button(actions,text=self.t("Save","Salva"),command=self.apply).pack(side="right")
        ttk.Button(actions,text=self.t("Cancel","Annulla"),command=self.close).pack(side="right",padx=5)
        self.win.bind("<Escape>",lambda e:self.close())

    def select(self,parent,key,en,it,mapping):
        self.mappings[key]=mapping
        var=tk.StringVar(value=mapping.get(self.cfg[key],str(self.cfg[key])))
        self.values[key]=var
        ttk.Label(parent,text=self.t(en,it)).grid(row=self.row,column=0,sticky="w",pady=4,padx=(0,8))
        ttk.Combobox(parent,textvariable=var,values=list(mapping.values()),state="readonly",width=38).grid(row=self.row,column=1,sticky="ew")
        self.row+=1

    def check(self,parent,key,en,it):
        var=tk.BooleanVar(value=self.cfg[key])
        self.values[key]=var
        ttk.Checkbutton(parent,text=self.t(en,it),variable=var).grid(row=self.row,column=0,columnspan=2,sticky="w",pady=2)
        self.row+=1

    def learn_key(self,action):
        import os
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
        self.pad_hint.configure(text=self.t("Hold your buttons and release…","Tieni premuti i pulsanti, poi rilasciali…"))
        def capture(pads):
            nonlocal best
            current=max(pads,key=len,default=set())
            if len(current)>len(best): best=set(current)
            if best and not current:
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
            settings.save(cfg)
            if getattr(sys,"frozen",False) and self.at_start.get()!=settings.starts_with_windows():
                settings.startup(self.at_start.get(),sys.executable)
        except (ValueError,TypeError,OSError,StopIteration) as err:
            messagebox.showerror("Talking Forever",self.t("Check the settings and overlapping shortcuts.","Controlla le impostazioni e i comandi sovrapposti.")+"\n"+str(err),parent=self.win)
            return
        previous=self.app.cfg
        self.app.cfg=cfg
        self.app.session.cfg=cfg
        if cfg["ui"]==previous["ui"] or any(cfg[k]!=previous[k] for k in cfg if k!="ui"):
            self.app.session.prepare()
        self.app.place_badge()
        self.close()
        if cfg["ui"]!=previous["ui"]:
            self.app.refresh_language()

    def close(self):
        self.app.learn=None
        self.app.dialog=None
        self.app.language_picker.configure(state="readonly")
        self.win.destroy()
