import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import os,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"companion"))
from platform_win import user,api,Clipboard,sequence
def call(name,restype,types,*args):
    fn=api(user,name,restype,*types)
    result=fn(*args)
    if not result: raise C.WinError(C.get_last_error())
    return result
station=call("CreateWindowStationW",W.HANDLE,[W.LPCWSTR,W.DWORD,W.DWORD,W.LPVOID],None,0,0x02000000,None)
assert station!=api(user,"GetProcessWindowStation",W.HANDLE)()
call("SetProcessWindowStation",W.BOOL,[W.HANDLE],station)
class Flags(C.Structure):
    _fields_=[("inherit",W.BOOL),("reserved",W.BOOL),("flags",W.DWORD)]
flags=Flags()
size=W.DWORD()
call("GetUserObjectInformationW",W.BOOL,[W.HANDLE,C.c_int,W.LPVOID,W.DWORD,C.POINTER(W.DWORD)],station,1,C.byref(flags),C.sizeof(flags),C.byref(size))
assert not(flags.flags & 1), "interactive window station"
desktop=call("CreateDesktopW",W.HANDLE,[W.LPCWSTR,W.LPCWSTR,W.LPVOID,W.DWORD,W.DWORD,W.LPVOID],"Default",None,None,0,0xF01FF,None)
call("SetThreadDesktop",W.BOOL,[W.HANDLE],desktop)
hwnd=call("CreateWindowExW",W.HWND,[W.DWORD,W.LPCWSTR,W.LPCWSTR,W.DWORD,C.c_int,C.c_int,C.c_int,C.c_int,W.HWND,W.HMENU,W.HINSTANCE,W.LPVOID],0,"EDIT","",0x0080,0,0,400,25,None,None,None,None)
clip=Clipboard(hwnd)
from collections import deque
from types import SimpleNamespace
from unittest.mock import patch
from dataclasses import replace
from app import App
import delivery
send=api(user,"SendMessageW",C.c_ssize_t,W.HWND,W.UINT,W.WPARAM,W.LPARAM)
read=api(user,"GetWindowTextW",C.c_int,W.HWND,W.LPWSTR,C.c_int)
origin=delivery.Draft(hwnd,8,1,0,255,1,16,0,0)
def message():
    buf=C.create_unicode_buffer(256)
    read(hwnd,buf,256)
    return buf.value
now=[0.]
def badge(*args):
    value=message()
    n=len(value.encode("utf8"))
    return replace(origin,revision=1+n,heartbeat=int(now[0]*4)%256,used=n,
                   room=255-n,flags=6 if n else 1,fingerprint=delivery.signature_after(origin,value))
history=[]
submitted=[]
def native_paste(count,events,size):
    if count==2:
        assert [(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in events]==[(13,0),(13,2)]
        submitted.append(message())
        return 2
    assert [(e.payload.keyboard.vk,e.payload.keyboard.flags) for e in events]==[(17,0),(86,0),(86,2),(17,2)]
    # Force a real native partial paste twice, followed by normal acceptance.
    limits=[5,8,255,255]
    send(hwnd,0x00C5,limits[len(history)],0)  # EM_SETLIMITTEXT, UTF-16 units
    send(hwnd,0x0302,0,0)                     # WM_PASTE in this station only
    history.append(message())
    return 4
app=App.__new__(App)
app.cfg={"ui":"it","ptt_auto_send":True}
app.active_draft=origin
app.hold_submit=True
app.hold_receipt=None
app.clear_continuous_send()
app.next_attempt=0
app.clip=clip
app.awaiting=app.manual_clip=None
app.copy_requested=False
app.confirmed=deque()
app.session=SimpleNamespace(drafts=deque([("città più",0,origin),("già",1,origin)]),pending=0,stream=None)
with patch("app.time.monotonic",side_effect=lambda:now[0]),patch("app.read_badge",side_effect=badge),patch("delivery.read_badge",side_effect=badge),patch("delivery.foreground",return_value=hwnd),patch("delivery.key_state",return_value=0),patch("delivery.send_input",side_effect=native_paste):
    for _ in range(120):
        now[0]+=.1
        app.fill_draft(False,True)
        if app.hold_submit: app.finish_send(True)
        if not app.session.drafts: break
assert history==["città","città pi","città più","città più già"],history
assert not app.session.drafts
assert submitted==["città più già"]
print("Native EDIT received two truncated pastes and recovered the complete Unicode draft.")
