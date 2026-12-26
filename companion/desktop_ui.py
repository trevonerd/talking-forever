"""Desktop layout and palette shared by the main window and settings."""
import sys
import webbrowser
import tkinter as tk
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
from tkinter import ttk
from PIL import Image, ImageOps, ImageTk
from delivery import mic_indicator_slot
from platform_win import (ACTION_NAMES, VOICE_ACTIONS, api, kernel, client_to_screen, foreground,
                          get_client_rect, get_parent, get_style, set_dpi, set_style, set_window_pos)
from updates import VERSION

BG="#101b1e"
PANEL="#17282c"
KEY="#263b3e"
GOLD="#e6c98d"
TEXT="#f0eee4"
MUTED="#b2c5c2"
LINE="#354849"
MIC_DOT=(184,184,249,249)
MIC_DOT_OUTLINE="#e0b774"
locale_info=api(kernel,"GetLocaleInfoEx",C.c_int,W.LPCWSTR,W.DWORD,W.LPWSTR,C.c_int)

def language_label(code,t):
    labels={"auto":t("Auto-detect","Rilevamento automatico"), "en":t("English","Inglese"),
            "it":t("Italian","Italiano"), "jw":"Javanese", "tl":"Tagalog", "yue":"Cantonese"}
    if code in labels:
        return labels[code]
    name=C.create_unicode_buffer(128)
    locale_info(code,0x1001,name,len(name))  # LOCALE_SENGLISHLANGUAGENAME
    return name.value if name.value and not name.value.startswith("Unknown Language") else code.upper()


class MicIndicator:
    """Paint the audio state over WoW's own button, with mouse input passing through."""

    def __init__(self,root):
        self.window=tk.Toplevel(root)
        self.window.withdraw()
        self.window.overrideredirect(True)
        self.window.attributes("-transparentcolor","#ff00ff")
        self.canvas=tk.Canvas(self.window,bg="#ff00ff",highlightthickness=0,borderwidth=0)
        self.canvas.pack(fill="both",expand=True)
        self.circle=self.canvas.create_oval(0,0,0,0,outline=MIC_DOT_OUTLINE)
        self.window.update_idletasks()
        widget=self.window.winfo_id()
        self.hwnd=get_parent(widget) or widget
        # WS_EX_LAYERED | TRANSPARENT | TOOLWINDOW | NOACTIVATE
        set_style(self.hwnd,-20,get_style(self.hwnd,-20)|0x080800A0)
        self.view=None

    def update(self,button,color):
        if button and color:
            hwnd,(x,y,size)=button
            slot=mic_indicator_slot(hwnd)
            if slot is None:
                # Older addons transmit coordinates for the button and have a separate signal strip.
                offset=round(size*MIC_DOT[0]/256)
                diameter=max(1,round(size*(MIC_DOT[2]+1)/256)-offset)
                slot=(x+offset,y+offset,diameter)
            x,y,diameter=slot
            previous=set_dpi(C.c_void_p(-4))
            try:
                client=W.RECT()
                origin=W.POINT(x,y)
                if (hwnd==foreground() and get_client_rect(hwnd,C.byref(client))
                        and x>=0 and y>=0 and x+diameter<=client.right and y+diameter<=client.bottom
                        and client_to_screen(hwnd,C.byref(origin))):
                    view=(origin.x,origin.y,diameter,color)
                    if self.view is None or diameter!=self.view[2]:
                        self.canvas.configure(width=diameter,height=diameter)
                        self.canvas.coords(self.circle,0,0,diameter-1,diameter-1)
                        self.canvas.itemconfigure(self.circle,width=max(1,round(diameter/13)))
                    if self.view is None or color!=self.view[3]:
                        self.canvas.itemconfigure(self.circle,fill=color)
                    if self.view is None or view[:3]!=self.view[:3]:
                        if self.view is None:
                            self.window.deiconify()
                        # HWND_TOPMOST and SWP_NOACTIVATE | SHOWWINDOW
                        set_window_pos(self.hwnd,C.c_void_p(-1),*view[:2],diameter,diameter,0x50)
                    self.view=view
                    return
            finally:
                if previous: set_dpi(previous)
        if self.view is not None:
            self.window.withdraw()
            self.view=None

def theme(root):
    style=ttk.Style(root)
    style.theme_use("clam")
    root.configure(background=BG)
    style.configure(".",background=BG,foreground=TEXT,font=("Segoe UI",10),
                    fieldbackground=PANEL,selectbackground="#315451",selectforeground=TEXT,
                    bordercolor=LINE,lightcolor=LINE,darkcolor=LINE,focuscolor=GOLD)
    style.configure("TButton",background=KEY,foreground=TEXT,padding=(10,5),borderwidth=0)
    style.map("TButton",background=[("pressed",PANEL),("active","#35504e")],
              foreground=[("disabled","#899796")])
    style.configure("Accent.TButton",background=GOLD,foreground="#272118",font=("Segoe UI",10,"bold"))
    style.map("Accent.TButton",background=[("active","#f4dba8"),("disabled",KEY)],
              foreground=[("disabled",MUTED)])
    style.configure("Link.TButton",relief="flat",background=BG,foreground=MUTED,padding=(6,4))
    style.configure("Section.TLabel",font=("Segoe UI",10,"bold"),foreground=GOLD)
    style.configure("Hint.TLabel",foreground=MUTED)
    style.configure("Key.TLabel",foreground=TEXT,font=("Consolas",10))
    style.configure("TNotebook",background=BG,borderwidth=0)
    style.configure("TNotebook.Tab",padding=(16,7),borderwidth=0,background=BG,foreground=MUTED)
    style.map("TNotebook.Tab",padding=[("selected",(16,7))],expand=[("selected",(0,0,0,0))],
              background=[("selected",KEY)],foreground=[("selected",TEXT)])
    style.configure("TCombobox",arrowcolor=TEXT,padding=(5,3))
    style.map("TCombobox",fieldbackground=[("readonly",PANEL)],foreground=[("readonly",TEXT)])
    style.map("TCheckbutton",background=[("active",BG)])
    root.option_add("*TCombobox*Listbox.background",PANEL)
    root.option_add("*TCombobox*Listbox.foreground",TEXT)
    style.configure("TSeparator",background=LINE,lightcolor=LINE,darkcolor=LINE)

class MicrophonePreview(tk.Frame):
    def __init__(self,parent,t):
        super().__init__(parent,bg=PANEL,highlightthickness=1,highlightbackground=LINE,padx=14,pady=10)
        self.t=t
        self.original=self.row(t("Transcript","Trascrizione"))
        self.original[0].pack(fill="x")
        self.separator=ttk.Separator(self)
        self.translation=self.row(t("Translation","Traduzione"))
        self.hint=ttk.Label(self,background=PANEL,foreground=MUTED,wraplength=520,justify="left",text=t(
            "Choose a translation language in Settings → Speech to test it here.",
            "Per provare la traduzione, scegli una lingua in Impostazioni → Voce."))

    def row(self,title):
        area=tk.Frame(self,bg=PANEL)
        area.columnconfigure(0,weight=1)
        ttk.Label(area,text=title,background=PANEL,foreground=TEXT,font=("Segoe UI",10,"bold")).grid(row=0,column=0,sticky="w")
        language=ttk.Label(area,background=PANEL,foreground=MUTED)
        language.grid(row=0,column=1,sticky="e")
        body=tk.Frame(area,bg=PANEL)
        body.grid(row=1,column=0,columnspan=2,sticky="ew",pady=(4,0))
        body.columnconfigure(0,weight=1)
        text=tk.Text(body,width=1,height=2,wrap="word",font=("Segoe UI",11),bg=PANEL,fg=TEXT,
                     borderwidth=0,highlightthickness=1,highlightbackground=PANEL,highlightcolor=GOLD,
                     selectbackground="#315451",selectforeground=TEXT,state="disabled")
        text.grid(row=0,column=0,sticky="ew")
        scroll=ttk.Scrollbar(body,orient="vertical",command=text.yview)
        scroll.grid(row=0,column=1,sticky="ns",padx=(5,0))
        scroll.grid_remove()
        def scroll_changed(first,last):
            scroll.set(first,last)
            if float(last)-float(first)<.999:
                scroll.grid()
            else:
                scroll.grid_remove()
        text.configure(yscrollcommand=scroll_changed)
        return area,language,text

    def write(self,row,language,text,placeholder):
        _,label,area=row
        label.configure(text=language_label(language,self.t) if language else "")
        content=text or placeholder
        if area.get("1.0","end-1c")==content and area.cget("foreground")== (TEXT if text else MUTED):
            return
        area.configure(state="normal",foreground=TEXT if text else MUTED)
        area.delete("1.0","end")
        area.insert("1.0",content)
        area.configure(state="disabled",takefocus=bool(text))

    def show(self,language,original,target,translation,waiting):
        self.write(self.original,language,original,self.t("Your words appear here after a short pause.",
                                                          "Le parole compaiono qui dopo una breve pausa."))
        if target=="off":
            self.separator.pack_forget()
            self.translation[0].pack_forget()
            self.hint.pack(fill="x",pady=(3,0))
        else:
            self.hint.pack_forget()
            self.separator.pack(fill="x",pady=(7,8))
            self.translation[0].pack(fill="x")
            self.write(self.translation,target,translation,waiting)

def build_window(app):
    root,t=app.root,app.t
    theme(root)
    assets=Path(sys._MEIPASS) if getattr(sys,"frozen",False) else Path(__file__).parent
    with Image.open(assets/"watchtower.png") as image:
        banner=ImageOps.fit(image,(624,104),centering=(.5,.32))
    app.banner_image=ImageTk.PhotoImage(banner,master=root)
    app.dashboard=ttk.Frame(root)
    app.dashboard.pack(fill="both",expand=True)
    hero=tk.Canvas(app.dashboard,width=624,height=104,highlightthickness=0,bg=BG)
    hero.pack(fill="x")
    hero.create_image(0,0,anchor="nw",image=app.banner_image)
    with Image.open(assets/"wordmark.png") as wordmark:
        wordmark.thumbnail((300, 46), Image.Resampling.LANCZOS)
        app.wordmark_image = ImageTk.PhotoImage(wordmark, master=root)
    hero.create_image(24,40,anchor="w",image=app.wordmark_image)
    hero.create_text(26,77,text=t("Voice typing and translation for WoW Forever",
                                 "Dettatura e traduzione per WoW Forever"),
                     fill="#e5ebdf",anchor="w",font=("Segoe UI",10))
    body=ttk.Frame(app.dashboard,padding=(24,16,24,12))
    body.pack(fill="both",expand=True)
    top=ttk.Frame(body)
    top.pack(fill="x",pady=(0,4))
    app.light=tk.Label(top,text="●",font=("Segoe UI",11),background=BG)
    app.light.pack(side="left",padx=(0,8))
    app.status=ttk.Label(top,font=("Segoe UI",14,"bold"),wraplength=350,justify="left")
    app.status.pack(side="left",fill="x",expand=True)
    app.manual=ttk.Button(top,style="Accent.TButton",command=app.manual_toggle)
    app.manual.pack(side="right")
    app.detail=ttk.Label(body,style="Hint.TLabel",wraplength=548,justify="left")
    app.mic_test=MicrophonePreview(body,t)
    app.rule=ttk.Separator(body)
    app.rule.pack(fill="x")
    app.update_row=ttk.Frame(body)
    app.update_label=ttk.Label(app.update_row,style="Section.TLabel")
    app.update_label.pack(side="left")
    app.update_button=ttk.Button(app.update_row,text=t("Open Windows setup","Apri installer Windows"),
                                  command=app.install_update)
    app.update_button.pack(side="right")
    heading=ttk.Frame(body)
    heading.pack(fill="x",pady=(12,4))
    ttk.Label(heading,text=t("In-game shortcuts","Scorciatoie in gioco"),style="Section.TLabel").pack(side="left")
    ttk.Button(heading,text=t("Edit shortcuts","Cambia tasti"),style="Link.TButton",
               command=lambda:app.options(controls=True)).pack(side="right")
    app.binding_labels={}
    for action in VOICE_ACTIONS:
        row=ttk.Frame(body)
        row.pack(fill="x",pady=3)
        ttk.Label(row,text=t(*ACTION_NAMES[action])).pack(side="left")
        cap=ttk.Label(row,style="Key.TLabel")
        cap.pack(side="right")
        app.binding_labels[action]=cap
    ttk.Separator(body).pack(fill="x",pady=(14,10))
    footer=ttk.Frame(body)
    footer.pack(fill="x")
    credits=ttk.Frame(footer)
    credits.pack(side="left")
    style=ttk.Style(root)
    style.configure("Credit.TLabel",foreground=MUTED,font=("Segoe UI",9))
    style.configure("CreditLink.TLabel",foreground=GOLD,font=("Segoe UI",9))
    def link(text,url):
        label=ttk.Label(credits,text=text,style="CreditLink.TLabel",cursor="hand2",takefocus=True)
        label.pack(side="left")
        label.bind("<Button-1>",lambda _:webbrowser.open(url))
        label.bind("<Return>",lambda _:webbrowser.open(url))
        label.bind("<FocusIn>",lambda _:label.configure(font=("Segoe UI",9,"underline")))
        label.bind("<FocusOut>",lambda _:label.configure(font=("Segoe UI",9)))
    ttk.Label(credits,text=t("Created by ","Realizzata da "),style="Credit.TLabel").pack(side="left")
    link("Marco Trevisani","https://www.marcotrevisani.com")
    link(" (trevonerd)","https://github.com/trevonerd")
    ttk.Label(credits,text=t(" for "," per "),style="Credit.TLabel").pack(side="left")
    link("Trevisoft","https://trevisoft.dev")
    app.version_label=ttk.Label(footer,text=f"v{VERSION}",style="Credit.TLabel")
    app.version_label.pack(side="left",padx=(14,0))
    ttk.Button(footer,text=t("Settings","Impostazioni"),command=app.options).pack(side="left",expand=True,anchor="e",padx=(8,6))
    ttk.Button(footer,text=t("Quit","Esci"),style="Link.TButton",command=app.close).pack(side="right")
