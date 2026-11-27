"""Desktop layout and palette shared by the main window and settings."""
import sys
import webbrowser
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from PIL import Image, ImageOps, ImageTk
from platform_win import ACTION_NAMES, VOICE_ACTIONS

BG="#101b1e"
PANEL="#17282c"
KEY="#263b3e"
GOLD="#e6c98d"
TEXT="#f0eee4"
MUTED="#b2c5c2"
LINE="#354849"

def theme(root):
    style=ttk.Style(root)
    style.theme_use("clam")
    root.configure(background=BG)
    style.configure(".",background=BG,foreground=TEXT,font=("Segoe UI",10),
                    fieldbackground=PANEL,selectbackground="#315451",selectforeground=TEXT,
                    bordercolor=LINE,lightcolor=LINE,darkcolor=LINE,focuscolor=GOLD)
    style.configure("TButton",background=KEY,foreground=TEXT,padding=(10,5))
    style.map("TButton",background=[("active","#35504e"),("pressed",PANEL)],
              foreground=[("disabled","#899796")])
    style.configure("Accent.TButton",background=GOLD,foreground="#272118",font=("Segoe UI",10,"bold"))
    style.map("Accent.TButton",background=[("active","#f4dba8"),("disabled",KEY)],
              foreground=[("disabled",MUTED)])
    style.configure("Link.TButton",relief="flat",background=BG,foreground=GOLD,borderwidth=0)
    style.configure("Title.TLabel",font=("Georgia",15),foreground=GOLD)
    style.configure("Hint.TLabel",foreground=MUTED)
    style.configure("Key.TLabel",background=KEY,foreground=TEXT,padding=(9,2),font=("Consolas",10))
    style.configure("TNotebook",background=BG,borderwidth=0)
    style.configure("TNotebook.Tab",padding=(15,7))
    style.map("TNotebook.Tab",background=[("selected",PANEL)],foreground=[("selected",GOLD)])
    style.map("TCombobox",fieldbackground=[("readonly",PANEL)],foreground=[("readonly",TEXT)])
    style.map("TCheckbutton",background=[("active",BG)])
    root.option_add("*TCombobox*Listbox.background",PANEL)
    root.option_add("*TCombobox*Listbox.foreground",TEXT)
    style.configure("TSeparator",background=LINE)

def build_window(app):
    root,t=app.root,app.t
    theme(root)
    assets=Path(sys._MEIPASS) if getattr(sys,"frozen",False) else Path(__file__).parent
    with Image.open(assets/"watchtower.png") as image:
        banner=ImageOps.fit(image,(624,164),centering=(.5,.36))
    app.banner_image=ImageTk.PhotoImage(banner,master=root)
    app.dashboard=ttk.Frame(root)
    app.dashboard.pack(fill="both",expand=True)
    hero=tk.Canvas(app.dashboard,width=624,height=164,highlightthickness=0,bg=BG)
    hero.pack(fill="x")
    hero.create_image(0,0,anchor="nw",image=app.banner_image)
    with Image.open(assets/"wordmark.png") as wordmark:
        wordmark.thumbnail((372, 60), Image.Resampling.LANCZOS)
        app.wordmark_image = ImageTk.PhotoImage(wordmark, master=root)
    hero.create_image(24,74,anchor="w",image=app.wordmark_image)
    app.route_label=hero.create_text(28,119,fill="#e5ebdf",anchor="w",font=("Segoe UI",10))
    app.hero=hero
    tk.Frame(app.dashboard,height=2,bg="#95784f").pack(fill="x")
    body=ttk.Frame(app.dashboard,padding=(24,16,24,12))
    body.pack(fill="both",expand=True)
    top=ttk.Frame(body)
    top.pack(fill="x")
    app.light=tk.Label(top,text="●",font=("Segoe UI",11),background=BG)
    app.light.pack(side="left",padx=(0,8))
    app.status=ttk.Label(top,font=("Segoe UI",14,"bold"))
    app.status.pack(side="left")
    app.manual=ttk.Button(top,style="Accent.TButton",command=app.manual_toggle)
    app.manual.pack(side="right")
    app.detail=ttk.Label(body,style="Hint.TLabel",wraplength=548,justify="left")
    app.detail.pack(fill="x",pady=(7,15))
    app.queue_box=ttk.Frame(body)
    app.preview=tk.StringVar()
    app.draft=ttk.Entry(app.queue_box,textvariable=app.preview,state="readonly")
    app.draft.pack(side="left",expand=True,fill="x",padx=(0,8))
    app.copy_btn=ttk.Button(app.queue_box,text=t("Copy queue","Copia coda"),command=app.copy)
    app.copy_btn.pack(side="right")
    app.rule=ttk.Separator(body)
    app.rule.pack(fill="x")
    heading=ttk.Frame(body)
    heading.pack(fill="x",pady=(12,4))
    ttk.Label(heading,text=t("In-game controls","Comandi in gioco"),style="Title.TLabel").pack(side="left")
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
    ttk.Separator(body).pack(fill="x",pady=(14,6))
    footer=ttk.Frame(body)
    footer.pack(fill="x")
    ttk.Button(footer,text=t("Settings","Impostazioni"),command=app.options).pack(side="left")
    ttk.Button(footer,text=t("Quit","Esci"),style="Link.TButton",command=app.close).pack(side="right")

    language=ttk.Frame(footer)
    language.pack(side="left",padx=(18,0))
    ttk.Label(language,text=t("Interface language","Lingua interfaccia"),style="Hint.TLabel").pack(side="left",padx=(0,6))
    app.language_picker=ttk.Combobox(language,state="readonly",width=9,values=("English","Italiano"))
    app.language_picker.current(1 if app.cfg["ui"]=="it" else 0)
    app.language_picker.pack(side="left")
    app.language_picker.bind("<<ComboboxSelected>>",lambda _:app.select_language(("en","it")[app.language_picker.current()]))

    credits=ttk.Frame(body)
    credits.pack(anchor="w",pady=(12,0))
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
