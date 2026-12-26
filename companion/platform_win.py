"""Read physical inputs and expose explicit, local-only clipboard delivery."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path

from gamepads import Pads, NAMES

user = C.WinDLL("user32", use_last_error=True)
kernel = C.WinDLL("kernel32", use_last_error=True)
def api(lib, name, result, *args):
    func = getattr(lib, name)
    func.restype, func.argtypes = result, args
    return func

foreground = api(user,"GetForegroundWindow",W.HWND)
client_to_screen = api(user,"ClientToScreen",W.BOOL,W.HWND,C.POINTER(W.POINT))
set_dpi = api(user,"SetThreadDpiAwarenessContext",W.HANDLE,W.HANDLE)
get_client_rect = api(user,"GetClientRect",W.BOOL,W.HWND,C.POINTER(W.RECT))
get_parent = api(user,"GetParent",W.HWND,W.HWND)
get_style = api(user,"GetWindowLongW",W.LONG,W.HWND,C.c_int)
set_style = api(user,"SetWindowLongW",W.LONG,W.HWND,C.c_int,W.LONG)
set_window_pos = api(user,"SetWindowPos",W.BOOL,W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT)
pid_for = api(user,"GetWindowThreadProcessId",W.DWORD,W.HWND,C.POINTER(W.DWORD))
open_process = api(kernel,"OpenProcess",W.HANDLE,W.DWORD,W.BOOL,W.DWORD)
image_name = api(kernel,"QueryFullProcessImageNameW",W.BOOL,W.HANDLE,W.DWORD,W.LPWSTR,C.POINTER(W.DWORD))
close = api(kernel,"CloseHandle",W.BOOL,W.HANDLE)
key_state = api(user,"GetAsyncKeyState",C.c_short,C.c_int)
clipboard_open = api(user,"OpenClipboard",W.BOOL,W.HWND)
clipboard_close = api(user,"CloseClipboard",W.BOOL)
clipboard_owner = api(user,"GetClipboardOwner",W.HWND)
clipboard_empty = api(user,"EmptyClipboard",W.BOOL)
clipboard_set = api(user,"SetClipboardData",W.HANDLE,W.UINT,W.HANDLE)
sequence = api(user,"GetClipboardSequenceNumber",W.DWORD)
register = api(user,"RegisterClipboardFormatW",W.UINT,W.LPCWSTR)
alloc = api(kernel,"GlobalAlloc",W.HGLOBAL,W.UINT,C.c_size_t)
lock = api(kernel,"GlobalLock",C.c_void_p,W.HGLOBAL)
unlock = api(kernel,"GlobalUnlock",W.BOOL,W.HGLOBAL)
free = api(kernel,"GlobalFree",W.HGLOBAL,W.HGLOBAL)

class Foreground:
    def __init__(self):
        self.pid = None
        self.game = False

    def check(self):
        pid = W.DWORD()
        pid_for(foreground(), C.byref(pid))
        if self.pid != pid.value:
            self.pid, self.game = pid.value, False
            handle = open_process(0x1000,False,pid.value)
            if handle:
                try:
                    size = W.DWORD(32768)
                    path = C.create_unicode_buffer(size.value)
                    if image_name(handle,0,path,C.byref(size)):
                        exe = Path(path.value.lower())
                        self.game = exe.name == "wow.exe" and exe.parent.name == "_forever_"
                finally:
                    close(handle)
        return self.game

def write_format(fmt, data):
    handle = alloc(2, len(data))
    if not handle:
        raise OSError("Clipboard memory")
    try:
        address = lock(handle)
        if not address:
            raise OSError("Clipboard lock")
        C.memmove(address,data,len(data))
        unlock(handle)
        if not clipboard_set(fmt,handle):
            raise OSError("Clipboard format")
        handle = None
    finally:
        if handle:
            free(handle)

class Clipboard:
    def __init__(self, hwnd):
        self.hwnd = hwnd
        self.owned = None

    def copy(self, text):
        if not clipboard_open(self.hwnd):
            raise OSError("Clipboard busy")
        try:
            if not clipboard_empty():
                raise OSError("Clipboard busy")
            for name in ("CanIncludeInClipboardHistory","CanUploadToCloudClipboard"):
                fmt = register(name)
                if not fmt:
                    raise OSError("Clipboard flags")
                write_format(fmt,b"\0"*4)
            write_format(13,(text+"\0").encode("utf-16-le"))
        finally:
            clipboard_close()
        stamp = sequence()
        if not stamp or clipboard_owner()!=self.hwnd:
            self.owned = None
            raise OSError("Clipboard changed")
        self.owned = stamp

    def clear(self):
        if self.owned is None:
            return
        if clipboard_open(self.hwnd):
            try:
                if self.owned == sequence() and not clipboard_empty():
                    return  # Keep the stamp for a bounded retry while we still own it.
                self.owned = None
            finally:
                clipboard_close()

KEYS = {"Ctrl":0x11,"Alt":0x12,"Shift":0x10,"Mouse4":5,"Mouse5":6,"Pause":0x13,"Space":0x20,"Insert":0x2D,"Home":0x24,"End":0x23}
KEYS.update({f"F{i}":0x6f+i for i in range(1,25)})
KEYS.update({c:ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"})
MODIFIERS = {"Ctrl","Alt","Shift"}
VOICE_ACTIONS = ("ptt","always","cancel")
ACTIONS = VOICE_ACTIONS

ACTION_NAMES = {"ptt":("Hold to talk","Tieni premuto per parlare"),"always":("Continuous listening","Ascolto continuo"),
                "cancel":("Cancel this phrase","Annulla frase in corso")}

def parse_keys(binding):
    parts = binding.split("+") if binding else []
    if parts and (any(p not in KEYS for p in parts) or len(set(parts)-MODIFIERS)!=1 or len(set(parts))!=len(parts)):
        raise ValueError("Invalid keyboard chord")
    return frozenset(parts)

def validate_bindings(config):
    for prefix in ("key_","pad_"):
        chords = []
        for action in ACTIONS:
            value = config[prefix+action]
            if not isinstance(value,str):
                raise ValueError("Shortcut must be a string")
            if prefix == "key_":
                chord = parse_keys(value)
                if chord & {f"F{i}" for i in range(1,13)} and chord & MODIFIERS=={"Ctrl","Shift"}:
                    raise ValueError("Ctrl+Shift+F1 through F12 are reserved for WoW chat")
            else:
                chord = frozenset(value.split("+")) if value else frozenset()
                if any(p not in NAMES and not (p.startswith("B") and p[1:].isdigit() and 1<=int(p[1:])<=128) for p in chord):
                    raise ValueError("Invalid controller chord")
            if chord and any(chord <= c or c <= chord for c in chords):
                raise ValueError("Overlapping bindings")
            if chord:
                chords.append(chord)

class Inputs:
    def __init__(self):
        self.pads = Pads()
        self.owners={}
        self.ambiguous=set()
        self.held_talk_key = None

    def poll(self, cfg):
        pads, lost = self.pads.poll()
        actions = {}
        self.owners={}
        self.lost_ids=getattr(self.pads,"lost_ids",set())
        blocked=getattr(self,"ambiguous",set())
        self.conflicts=set()
        ids=getattr(self.pads,"ids",None)
        if not isinstance(ids,list): ids=list(range(len(pads)))
        talk=set(cfg["pad_ptt"].split("+"))
        toggle=set(cfg["pad_always"].split("+"))
        blocked.intersection_update(ids)
        for device,buttons in zip(ids,pads):
            if not buttons: blocked.discard(device)
            elif talk<=buttons and toggle<=buttons:
                self.conflicts.add(device)
                blocked.add(device)
        self.ambiguous=blocked
        modifiers = {m for m in MODIFIERS if key_state(KEYS[m]) & 0x8000}
        for action in ACTIONS:
            keys = parse_keys(cfg["key_"+action])
            pad = set(cfg["pad_"+action].split("+")) if cfg["pad_"+action] else set()
            down = bool(keys) and all(key_state(KEYS[k]) & 0x8000 for k in keys)
            keyboard = down and keys & MODIFIERS == modifiers
            if action == "ptt" and not keys & MODIFIERS:
                # A cancel shortcut can add modifiers while the talk button is still down.
                keyboard = keyboard or (down and self.held_talk_key == keys)
                self.held_talk_key = keys if keyboard else None
            elif action == "ptt":
                self.held_talk_key = None
            owner=next((device for device,buttons in zip(ids,pads)
                        if pad and pad<=buttons and (action=="cancel" or device not in blocked)),None)
            self.owners[action]=None if keyboard else owner
            actions[action]=bool(keyboard or owner is not None)
        return actions, pads, lost
