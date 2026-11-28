"""Fill one verified, foreground WoW chat draft with printable Unicode text."""
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass, field
from typing import NamedTuple

from platform_win import api, foreground, user, key_state, sequence, client_to_screen, get_client_rect, set_dpi
from speech import literal

gdi = C.WinDLL("gdi32", use_last_error=True)
get_dc = api(user,"GetDC",W.HDC,W.HWND)
release_dc = api(user,"ReleaseDC",C.c_int,W.HWND,W.HDC)
make_dc = api(gdi,"CreateCompatibleDC",W.HDC,W.HDC)
delete_dc = api(gdi,"DeleteDC",W.BOOL,W.HDC)
make_dib = api(gdi,"CreateDIBSection",W.HBITMAP,W.HDC,C.c_void_p,W.UINT,C.POINTER(C.c_void_p),W.HANDLE,W.DWORD)
select = api(gdi,"SelectObject",W.HANDLE,W.HDC,W.HANDLE)
delete = api(gdi,"DeleteObject",W.BOOL,W.HANDLE)
blit = api(gdi,"BitBlt",W.BOOL,W.HDC,C.c_int,C.c_int,C.c_int,C.c_int,W.HDC,C.c_int,C.c_int,W.DWORD)
flush = api(gdi,"GdiFlush",W.BOOL)
WIDE,DRAFT_HIGH,MIC_HIGH,MIC_BOUNDS_HIGH = 24,54,81,102
STRIP_WIDTH,STRIP_HEIGHT = 102,6

@dataclass(frozen=True)
class Draft:
    hwnd: int
    route: int
    revision: int
    used: int
    room: int
    flags: int

    destination: int | None = None
    fingerprint: int | None = None
    heartbeat: int | None = field(default=None,compare=False)

    def same_text(self, other):
        return (other is not None and self.hwnd==other.hwnd and self.route==other.route
                and self.revision==other.revision and self.used==other.used
                and self.fingerprint==other.fingerprint)

def badge_rows(pixels, start=0, end=DRAFT_HIGH):
    if len(pixels)==4*STRIP_WIDTH*STRIP_HEIGHT:
        return strip_rows(pixels,start//3,end//3)
    rows=[]
    for y in range(start+1,min(end,len(pixels)//(4*WIDE)),3):
        value=0
        for x in range(1,WIDE,3):
            start=4*(WIDE*y+x)
            rgb=pixels[start:start+3]
            if max(rgb)<65: bit=0
            elif min(rgb)>190: bit=1
            else: break
            value=2*value+bit
        else:
            rows.append(value)
            continue
        break
    return rows

def strip_rows(pixels, start, end):
    rows=[]
    for column in range(start,end):
        value=0
        for scanlines in ((1,0,2),(4,3,5)):
            for y in scanlines:
                index=4*(STRIP_WIDTH*y+3*column+1)
                blue,green,red=pixels[index:index+3]
                # Blue is constant in the strip and measures the client's color shift.
                shift=blue-24
                if abs(shift)>10: continue
                red,green=red-shift,green-shift
                r,g=(red+8)//16,(green+8)//16
                if 1<=r<=4 and 1<=g<=4 and abs(red-16*r)<=7 and abs(green-16*g)<=7:
                    value=16*value+4*(r-1)+(g-1)
                    break
            else:
                return rows
        rows.append(value)
    return rows

def decode(hwnd,pixels):
    rows=badge_rows(pixels)
    if len(rows)<10 or rows[0]!=165 or rows[9]!=90 or not (rows[7]<=8 or 16<=rows[7]<=23):
        return None
    if rows[8]!=sum(i*v for i,v in enumerate(rows[:8],1))%251:
        return None
    route=int.from_bytes(bytes(rows[1:4]),"big")
    if not route: return None
    dest = fingerprint = None
    heartbeat = None
    if len(rows)>=16 and rows[15]==sum(i*v for i,v in enumerate(rows[:15],1))%251:
        dest = int.from_bytes(bytes(rows[10:13]),"big") or None
        if dest:
            fingerprint = int.from_bytes(bytes(rows[13:15]),"big")
            if len(rows)==18 and rows[17]==(rows[15]+rows[16])%251:
                heartbeat=rows[16]
    return Draft(hwnd,route,*rows[4:8],dest,fingerprint,heartbeat)

def opening_key(hwnd,pixels):
    rows=badge_rows(pixels)[:5]
    if len(rows)==5 and 7<=rows[2]<=12 and rows==[213,58,rows[2],255-rows[2],147]:
        return rows[2]

def repeat_key(hwnd,pixels):
    rows=badge_rows(pixels)[:7]
    if len(rows)==7 and opening_key(hwnd,pixels) and 7<=rows[5]<=12 and rows[5]!=rows[2] and rows[6]==255-rows[5]:
        return rows[5]

def companion_key(hwnd,pixels):
    rows=badge_rows(pixels)[:5]
    if len(rows)==5 and 1<=rows[2]<=6 and rows==[214,59,rows[2],255-rows[2],148]:
        return rows[2]

class MicSignal(NamedTuple):
    epoch: int
    sequence: int
    clicks: int
    choosing: bool
    bounds: tuple[int, int, int] | None = None

def decode_mic(hwnd,pixels):
    rows=badge_rows(pixels,DRAFT_HIGH,MIC_HIGH)
    if (len(rows)==9 and rows[:2]==[204,91] and rows[7] in (0,1)
            and rows[8]==sum(i*v for i,v in enumerate(rows[:8],1))%251):
        epoch=int.from_bytes(bytes(rows[2:5]),"big")
        if epoch:
            box=badge_rows(pixels,MIC_HIGH,MIC_BOUNDS_HIGH)
            bounds=None
            if len(box)==7 and box[0]==215 and box[5] and box[6]==sum(i*v for i,v in enumerate(box[:6],1))%251:
                bounds=(256*box[1]+box[2],256*box[3]+box[4],box[5])
            return MicSignal(epoch,rows[5],rows[6],bool(rows[7]),bounds)

def read_badge(hwnd,decoder=decode):
    """Sample the compact bottom-edge receipt, with support for older addons."""
    if not hwnd or foreground()!=hwnd: return None
    previous=set_dpi(C.c_void_p(-4))
    desktop=memory=None
    try:
        desktop=get_dc(None)
        if not desktop: return None
        memory=make_dc(desktop)
        if not memory: return None
        import struct
        def read_region(x,y,width,height):
            point=W.POINT(x,y)
            if not client_to_screen(hwnd,C.byref(point)): return None
            header=C.create_string_buffer(struct.pack("<IiiHHIIiiII",40,width,-height,1,32,0,0,0,0,0,0))
            bits=C.c_void_p()
            bitmap=make_dib(memory,header,0,C.byref(bits),None,0)
            old=None
            try:
                if not bitmap or not bits.value: return None
                old=select(memory,bitmap)
                if not old or not blit(memory,0,0,width,height,desktop,point.x,point.y,0x00CC0020): return None
                flush()
                if foreground()==hwnd:
                    return decoder(hwnd,C.string_at(bits,width*height*4))
            finally:
                if old: select(memory,old)
                if bitmap: delete(bitmap)

        bounds=W.RECT()
        if get_client_rect(hwnd,C.byref(bounds)) and bounds.right>=STRIP_WIDTH+4 and bounds.bottom>=STRIP_HEIGHT+1:
            result=read_region(4,bounds.bottom-STRIP_HEIGHT-1,STRIP_WIDTH,STRIP_HEIGHT)
            if result is not None: return result
        if foreground()==hwnd:
            height=MIC_BOUNDS_HIGH if decoder is decode_mic else DRAFT_HIGH
            return read_region(8,8,WIDE,height)
    finally:
        if memory: delete_dc(memory)
        if desktop: release_dc(None,desktop)
        if previous: set_dpi(previous)
    return None

def append_text(origin,current,text,continued=False):
    if not origin or origin!=current: return None
    if not (origin.flags & 1 or continued and origin.flags & 4): return None
    text=literal(text).replace("/","／")
    if not text or not all(ch.isprintable() for ch in text): return None
    value=(" " if origin.flags & 2 else "")+text
    return value if len(value.encode("utf8"))<=origin.room else None

def signature_after(origin, text):
    value = origin.fingerprint
    if value is not None:
        for byte in text.encode("utf8"):
            value = (value*31 + byte) % 65521
    return value

def missing_suffix(origin, state, value, *, require_end=True):
    """Match the visible UTF-8 prefix, including the existing draft and any separator."""
    if (origin.fingerprint is None or state.fingerprint is None or state.route!=origin.route
            or (require_end and not state.flags & 4) or state.revision==origin.revision):
        return None
    raw=value.encode("utf8")
    n=state.used-origin.used
    if not 0<n<len(raw) or len(raw)-n>state.room: return None
    try:
        prefix=raw[:n].decode("utf8")
    except UnicodeDecodeError:
        return None
    return raw[n:].decode("utf8") if signature_after(origin,prefix)==state.fingerprint else None

class KeyboardInput(C.Structure):
    _fields_ = [("vk",W.WORD),("scan",W.WORD),("flags",W.DWORD),
                ("time",W.DWORD),("extra",C.c_size_t)]

class MouseInput(C.Structure):
    _fields_ = [("x",W.LONG),("y",W.LONG),("data",W.DWORD),("flags",W.DWORD),
                ("time",W.DWORD),("extra",C.c_size_t)]

class Payload(C.Union):
    _fields_ = [("keyboard",KeyboardInput),("mouse",MouseInput)]

class Input(C.Structure):
    _fields_ = [("kind",W.DWORD),("payload",Payload)]

send_input = api(user,"SendInput",W.UINT,W.UINT,C.POINTER(Input),C.c_int)

def key_event(vk, up=False):
    event = Input(kind=1)
    event.payload.keyboard = KeyboardInput(vk,0,2 if up else 0,0,0)
    return event

def paste_text(origin, text, clip):
    """None means no paste was dispatched. A dispatched chord requires a draft receipt."""
    if not text or not all(ch.isprintable() and ch not in "|/" for ch in text):
        raise ValueError("Invalid chat text")
    def ready():
        return (foreground()==origin.hwnd and read_badge(origin.hwnd)==origin
                and not any(key_state(k)&0x8000 for k in (1,2,13,16,17,18,27,86,91,92)))
    if not ready(): return None
    try:
        clip.copy(text)
    except OSError:
        return None
    events = (Input*4)(key_event(17),key_event(86),key_event(86,True),key_event(17,True))
    if not ready() or sequence()!=clip.owned or foreground()!=origin.hwnd:
        return None
    count = send_input(4,events,C.sizeof(Input))
    if 0 < count < 4:
        ups = ([key_event(86,True)] if count==2 else []) + [key_event(17,True)]
        send_input(len(ups),(Input*len(ups))(*ups),C.sizeof(Input))
    return True if count >= 2 else None

def move_to_end(draft):
    """Collapse a selection before appending; the addon acknowledges the caret at End."""
    vk=0x23
    if (draft.flags==8 or foreground()!=draft.hwnd or read_badge(draft.hwnd)!=draft
            or any(key_state(k)&0x8000 for k in (1,2,13,16,17,18,27,91,92,vk))):
        return False
    count=send_input(2,(Input*2)(key_event(vk),key_event(vk,True)),C.sizeof(Input))
    if count==1: send_input(1,(Input*1)(key_event(vk,True)),C.sizeof(Input))
    return count==2

def submit_draft(draft):
    """Press Enter once for the exact draft acknowledged after a paste."""
    vk=0x0D
    if (not draft.used or draft.fingerprint is None or not draft.flags & 4
            or any(key_state(k)&0x8000 for k in (1,2,vk,16,17,18,27,91,92))
            or read_badge(draft.hwnd)!=draft or foreground()!=draft.hwnd):
        return False
    count=send_input(2,(Input*2)(key_event(vk),key_event(vk,True)),C.sizeof(Input))
    if count==1: send_input(1,(Input*1)(key_event(vk,True)),C.sizeof(Input))
    return count>0

def request_chat(hwnd,*,repeat=False):
    """Invoke the native draft binding advertised by the addon."""
    return request_binding(hwnd,repeat_key if repeat else opening_key)

def confirm_companion(hwnd):
    return request_binding(hwnd,companion_key)

def request_binding(hwnd,decoder):
    number=read_badge(hwnd,decoder)
    if not number: return False
    vk=0x6F+number
    blocked=(1,2,16,17,18,91,92,vk)
    if any(key_state(k)&0x8000 for k in blocked): return False
    down=[17,16,vk]
    count=2*len(down)
    events=(Input*count)(*[key_event(k) for k in down],*[key_event(k,True) for k in reversed(down)])
    if read_badge(hwnd,decoder)!=number or foreground()!=hwnd: return False
    sent=send_input(count,events,C.sizeof(Input))
    if 0<sent<count:
        held=down[:min(sent,count-sent)]
        releases=(Input*len(held))(*[key_event(k,True) for k in reversed(held)])
        send_input(len(held),releases,C.sizeof(Input))
    return sent==count
