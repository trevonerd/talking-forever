"""Fill one verified, foreground WoW chat draft with printable Unicode text."""
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass, field
from typing import NamedTuple
from time import monotonic

import numpy as np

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
GAMEPAD_STRIP_WIDTH = 120
STRIP_INSET = 12
LOCATOR_WIDTH = 24
SEARCH_MARGIN = 3
GRILLE_WIDTH,GRILLE_HEIGHT=42,42
MAX_CAPTURE_PIXELS = max(WIDE*MIC_BOUNDS_HIGH,
                         (GRILLE_WIDTH+2*SEARCH_MARGIN)*(GRILLE_HEIGHT+2*SEARCH_MARGIN))

GRILLE_BYTES=4*GRILLE_WIDTH*GRILLE_HEIGHT

def _bevel_samples():
    points=[]
    for x in range(1,13):
        if x>6: points.append((x,0,1))
        points.append((x,13,0))
    for y in range(1,13): points.extend(((0,y,1),(13,y,0)))
    for x in range(2,12): points.extend(((x,1,0),(x,12,1)))
    for y in range(2,11): points.extend(((1,y,0),(12,y,1)))
    return [(4*((3*y+1)*GRILLE_WIDTH+3*x+1),finish) for x,y,finish in points]

_BEVEL_SAMPLES=_bevel_samples()
_grille_hwnd=None
_grille_position=None
_next_search=0.

def mic_indicator_slot(hwnd):
    if hwnd==_grille_hwnd and _grille_position is not None:
        x,y=_grille_position
        # Inside the bevel, beside the microphone stem. Leave two pixels to the inner edge.
        return x+26,y+26,8

def _gold_range(pixels,stride,x=0,y=0):
    start=4*((y+1)*stride+x+4)
    refs=[pixels[start+12*i:start+12*i+3] for i in range(6)]
    for i,base in enumerate((32,56,76,100,76,56)):
        if abs(refs[i][0]-base)>22: return None
    for a,b in ((1,5),(2,4)):
        if any(abs(u-v)>5 for u,v in zip(refs[a],refs[b])): return None
    for low,high in ((refs[0],refs[1]),(refs[2],refs[3])):
        if abs(high[1]-low[1])>5: return None
        if not all(14<=high[i]-low[i]<=37 for i in (0,2)): return None
    return ((refs[0],refs[1]),(refs[2],refs[3]))

def _find_grille(pixels,width,height,*,expected=None):
    if width<GRILLE_WIDTH or height<GRILLE_HEIGHT: return None
    blue=np.frombuffer(pixels,dtype=np.uint8).reshape(height,width,4)[:,:,0]
    rows,cols=height-GRILLE_HEIGHT+1,width-GRILLE_WIDTH+1
    matches=None
    for i,level in enumerate((32,56,76,100,76,56)):
        column=4+3*i
        part=blue[1:1+rows,column:column+cols]
        mask=(part>=level-22)&(part<=level+22)
        if matches is None: matches=mask
        else: matches &= mask
    def packet_quality(x,y):
        if not _gold_range(pixels,width,x,y): return 0
        pos=4*(y*width+x)
        frame=b"".join(pixels[pos+4*r*width:pos+4*(r*width+GRILLE_WIDTH)] for r in range(GRILLE_HEIGHT))
        mic=decode_mic(0,frame)
        draft=decode(0,frame)
        header=bool(draft or companion_key(0,frame) or opening_key(0,frame)
                    or native_chat_key(0,frame) or cleared_pad_send(0,frame))
        return int(header)+bool(draft and draft.heartbeat is not None)+bool(mic)+bool(mic and mic.bounds)+bool(mic and mic.gamepad)

    for y,x in zip(*matches.nonzero()):
        x,y=int(x),int(y)
        if not packet_quality(x,y): continue
        # A rescaled window may leave two plausible pixels on each facet.
        # Choose the centre of the positions that verify the most independent checksums.
        candidates=[(packet_quality(u,v),u,v)
                    for v in range(max(0,y-2),min(rows,y+3))
                    for u in range(max(0,x-2),min(cols,x+3)) if matches[v,u]]
        best=max(q for q,_,_ in candidates)
        points=[(u,v) for q,u,v in candidates if q==best]
        if expected in points: return expected
        cx=sum(u for u,_ in points)/len(points)
        cy=sum(v for _,v in points)/len(points)
        return min(points,key=lambda p:((p[0]-cx)**2+(p[1]-cy)**2,-p[1],-p[0]))
    return None

def _grille_rows(pixels,start,end):
    rows=[]
    reference=_gold_range(pixels,GRILLE_WIDTH)
    if reference is None: return rows
    for column in range(start,end):
        value=0
        for n in (2*column,2*column+1):
            pos,finish=_BEVEL_SAMPLES[n]
            low,high=reference[finish]
            b,g,r=pixels[pos:pos+3]
            shift=g-(low[1]+high[1])/2
            if abs(shift)>5: return rows
            ri=round(3*(r-shift-low[2])/(high[2]-low[2]))
            bi=round(3*(b-shift-low[0])/(high[0]-low[0]))
            if not (0<=ri<=3 and 0<=bi<=3): return rows
            value=value*16+4*ri+bi
        rows.append(value)
    return rows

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

def badge_rows(pixels, start=0, end=DRAFT_HIGH, width=STRIP_WIDTH):
    if len(pixels)==GRILLE_BYTES:
        return _grille_rows(pixels,start//3,end//3)
    if len(pixels)==4*width*STRIP_HEIGHT:
        return strip_rows(pixels,start//3,end//3,width)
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

def strip_rows(pixels, start, end, width):
    rows=[]
    for column in range(start,end):
        value=0
        for scanlines in ((1,0,2),(4,3,5)):
            for y in scanlines:
                index=4*(width*y+3*column+1)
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

def cleared_pad_send(hwnd,pixels):
    rows=badge_rows(pixels)[:9]
    if len(rows)==9 and rows[0]==218 and rows[8]==sum(i*v for i,v in enumerate(rows[:8],1))%251:
        return int.from_bytes(bytes(rows[1:4]),"big"),rows[4],int.from_bytes(bytes(rows[5:8]),"big")

def opening_key(hwnd,pixels):
    rows=badge_rows(pixels)[:5]
    if len(rows)==5 and 7<=rows[2]<=12 and rows==[213,58,rows[2],255-rows[2],147]:
        return rows[2]

def native_chat_key(hwnd,pixels):
    rows=badge_rows(pixels)[:5]
    if len(rows)==5 and 7<=rows[2]<=12 and rows==[217,61,rows[2],255-rows[2],149]:
        return rows[2]

def closed_send(hwnd,pixels):
    rows=badge_rows(pixels)
    if len(rows)>=13 and rows[0]==218:
        pad=cleared_pad_send(hwnd,pixels)
        if pad and rows[12]==(rows[8]+10*rows[9]+11*rows[10]+12*rows[11])%251:
            return pad[0],pad[2],rows[9],256*rows[10]+rows[11]
    if (len(rows)>=17 and opening_key(hwnd,pixels)
            and rows[16]==sum(i*v for i,v in enumerate(rows[:16],1))%251):
        return (int.from_bytes(bytes(rows[7:10]),"big"),int.from_bytes(bytes(rows[10:13]),"big"),
                rows[13],256*rows[14]+rows[15])

def repeat_key(hwnd,pixels):
    rows=badge_rows(pixels)[:7]
    if len(rows)==7 and opening_key(hwnd,pixels) and 7<=rows[5]<=12 and rows[5]!=rows[2] and rows[6]==255-rows[5]:
        return rows[5]

def companion_key(hwnd,pixels):
    rows=badge_rows(pixels)[:5]
    if len(rows)==5 and 1<=rows[2]<=6 and rows==[214,59,rows[2],255-rows[2],148]:
        return rows[2]

class GamepadSignal(NamedTuple):
    sequence: int
    actions: int
    heartbeat: int

class MicSignal(NamedTuple):
    epoch: int
    sequence: int
    clicks: int
    choosing: bool
    bounds: tuple[int, int, int] | None = None
    gamepad: GamepadSignal | None = None

def decode_mic(hwnd,pixels):
    has_gamepad_strip=len(pixels) in (GRILLE_BYTES,4*GAMEPAD_STRIP_WIDTH*STRIP_HEIGHT)
    width=GAMEPAD_STRIP_WIDTH if has_gamepad_strip else STRIP_WIDTH
    rows=badge_rows(pixels,DRAFT_HIGH,MIC_HIGH,width)
    if (len(rows)==9 and rows[:2]==[204,91] and rows[7] in (0,1)
            and rows[8]==sum(i*v for i,v in enumerate(rows[:8],1))%251):
        epoch=int.from_bytes(bytes(rows[2:5]),"big")
        if epoch:
            box=badge_rows(pixels,MIC_HIGH,MIC_BOUNDS_HIGH,width)
            bounds=None
            if len(box)==7 and box[0]==215 and box[5] and box[6]==sum(i*v for i,v in enumerate(box[:6],1))%251:
                bounds=(256*box[1]+box[2],256*box[3]+box[4],box[5])
            gamepad=None
            if has_gamepad_strip:
                pad=badge_rows(pixels,STRIP_WIDTH,GAMEPAD_STRIP_WIDTH,width)
                if (len(pad)==6 and pad[0]==216 and pad[3]<16
                        and pad[5]==sum(i*v for i,v in enumerate(pad[:5],1))%251):
                    gamepad=GamepadSignal(pad[1],pad[2]+256*pad[3],pad[4])
            return MicSignal(epoch,rows[5],rows[6],bool(rows[7]),bounds,gamepad)

def _locate_badge(capture,width,height):
    """Read the fixed 24x6 marker, then verify the actual packet near its coordinates."""
    if width<GRILLE_WIDTH or height<GRILLE_HEIGHT:
        return None
    marker=capture(STRIP_INSET,STRIP_INSET,LOCATOR_WIDTH,STRIP_HEIGHT)
    if not marker: return None
    data=strip_rows(marker,0,8,LOCATOR_WIDTH)
    if (len(data)!=8 or data[:2]!=[219,93] or data[7]!=sum(data[:6])%251
            or data[6]!=sum(i*v for i,v in enumerate(data[:6],1))%251):
        return None
    x,y=256*data[2]+data[3],256*data[4]+data[5]
    if x+GRILLE_WIDTH>width or y+GRILLE_HEIGHT>height:
        return None
    left,top=max(0,x-SEARCH_MARGIN),max(0,y-SEARCH_MARGIN)
    w=min(width,x+GRILLE_WIDTH+SEARCH_MARGIN)-left
    h=min(height,y+GRILLE_HEIGHT+SEARCH_MARGIN)-top
    frame=capture(left,top,w,h)
    offset=_find_grille(frame,w,h,expected=(x-left,y-top)) if frame else None
    if offset is not None:
        return left+offset[0],top+offset[1]

def read_badge(hwnd,decoder=decode):
    """Read the cached icon rectangle; locate it again only after losing its signature."""
    global _grille_hwnd,_grille_position,_next_search
    if not hwnd or foreground()!=hwnd: return None
    previous=set_dpi(C.c_void_p(-4))
    desktop=memory=None
    try:
        desktop=get_dc(None)
        if not desktop: return None
        memory=make_dc(desktop)
        if not memory: return None
        import struct
        bounds=W.RECT()
        if not get_client_rect(hwnd,C.byref(bounds)): return None
        def capture(x,y,width,height):
            # A stale cache after a resize must never read outside the client.
            if (min(x,y)<0 or x+width>bounds.right or y+height>bounds.bottom
                    or width*height>MAX_CAPTURE_PIXELS):
                return None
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
                    return C.string_at(bits,width*height*4)
            finally:
                if old: select(memory,old)
                if bitmap: delete(bitmap)

        def read_region(x,y,width,height):
            frame=capture(x,y,width,height)
            return decoder(hwnd,frame) if frame else None

        if bounds.right>=STRIP_WIDTH+4 and bounds.bottom>=STRIP_HEIGHT+1:
            if hwnd!=_grille_hwnd:
                _grille_hwnd,_grille_position,_next_search=hwnd,None,0.
            if _grille_position is not None:
                frame=capture(*_grille_position,GRILLE_WIDTH,GRILLE_HEIGHT)
                if frame and _gold_range(frame,GRILLE_WIDTH):
                    return decoder(hwnd,frame)
                _grille_position=None
            now=monotonic()
            if now>=_next_search and decoder in (decode_mic,companion_key):
                _next_search=now+.15
                _grille_position=_locate_badge(capture,bounds.right,bounds.bottom)
                if _grille_position is not None:
                    return read_region(*_grille_position,GRILLE_WIDTH,GRILLE_HEIGHT)
            # Previous addon versions used fixed screen positions.
            width=GAMEPAD_STRIP_WIDTH if decoder is decode_mic and bounds.right>=GAMEPAD_STRIP_WIDTH+4 else STRIP_WIDTH
            if bounds.right>=width+STRIP_INSET and bounds.bottom>=STRIP_HEIGHT+STRIP_INSET:
                result=read_region(STRIP_INSET,STRIP_INSET,width,STRIP_HEIGHT)
                if result is not None: return result
            result=read_region(4,bounds.bottom-STRIP_HEIGHT-1,width,STRIP_HEIGHT)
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

def close_empty_pad_draft(draft, *, sent=False, confirmed=None):
    """Release native chat focus only while the acknowledged empty edit box owns it."""
    if foreground()!=draft.hwnd or any(key_state(k)&0x8000 for k in (1,2,13,16,17,18,27,91,92)):
        return False
    if sent:
        if confirmed is not None:
            def matches(hwnd,pixels):
                return cleared_pad_send(hwnd,pixels) and closed_send(hwnd,pixels)==confirmed
            if not read_badge(draft.hwnd,matches): return False
        elif read_badge(draft.hwnd,cleared_pad_send)!=(draft.route,draft.revision,draft.destination):
            return False
    elif draft.used or draft.fingerprint!=0 or not draft.flags & 1 or read_badge(draft.hwnd)!=draft:
        return False
    events=(Input*2)(key_event(27),key_event(27,True))
    count=send_input(2,events,C.sizeof(Input))
    if count==1: send_input(1,(Input*1)(key_event(27,True)),C.sizeof(Input))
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
