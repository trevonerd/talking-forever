"""Desktop layout and palette shared by the main window and settings."""
import sys
import webbrowser
import tkinter as tk
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
from tkinter import ttk
from PIL import Image, ImageOps, ImageTk
from platform_win import (ACTION_NAMES, VOICE_ACTIONS, client_to_screen, foreground,
                          get_client_rect, get_parent, get_style, set_dpi, set_style, set_window_pos)

BG="#101b1e"
PANEL="#17282c"
KEY="#263b3e"
GOLD="#e6c98d"
TEXT="#f0eee4"
MUTED="#b2c5c2"
LINE="#354849"
MIC_DOT=(184,184,249,249)
MIC_DOT_OUTLINE="#e0b774"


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
            previous=set_dpi(C.c_void_p(-4))
            try:
                client=W.RECT()
                origin=W.POINT(x,y)
                if (hwnd==foreground() and get_client_rect(hwnd,C.byref(client))
                        and x>=0 and y>=0 and x+size<=client.right and y+size<=client.bottom
                        and client_to_screen(hwnd,C.byref(origin))):
                    offset=round(size*MIC_DOT[0]/256)
                    diameter=max(1,round(size*(MIC_DOT[2]+1)/256)-offset)
                    view=(origin.x+offset,origin.y+offset,diameter,color)
                    if view!=self.view:
                        self.canvas.configure(width=diameter,height=diameter)
                        self.canvas.coords(self.circle,0,0,diameter-1,diameter-1)
                        self.canvas.itemconfigure(self.circle,fill=color,width=max(1,round(size*5/256)))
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
    app.route_label=hero.create_text(26,77,fill="#e5ebdf",anchor="w",font=("Segoe UI",10))
    app.hero=hero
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
    app.queue_box=ttk.Frame(body)
    app.queue_count=ttk.Label(app.queue_box,style="Hint.TLabel")
    app.queue_count.pack(side="left",padx=(0,8))
    app.preview=tk.StringVar()
    app.draft=ttk.Entry(app.queue_box,textvariable=app.preview,state="readonly")
    app.draft.pack(side="left",expand=True,fill="x",padx=(0,8))
    app.copy_btn=ttk.Button(app.queue_box,text=t("Copy queue","Copia coda"),command=app.copy)
    app.copy_btn.pack(side="right")
    app.rule=ttk.Separator(body)
    app.rule.pack(fill="x")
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
    ttk.Button(footer,text=t("Settings","Impostazioni"),command=app.options).pack(side="left",expand=True,anchor="e",padx=(8,6))
    ttk.Button(footer,text=t("Quit","Esci"),style="Link.TButton",command=app.close).pack(side="right")
