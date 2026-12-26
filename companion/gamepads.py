"""SDL2 polling on the GUI thread. No hooks, emulated devices or generated input."""
import ctypes as c
import importlib.util
from pathlib import Path
import sys
import time

BUTTONS=("A","B","X","Y","Back","Guide","Start","LS","RS","LB","RB",
         "Up","Down","Left","Right","Misc","P1","P2","P3","P4","Touch")
NAMES=set(BUTTONS)|{"LT","RT"}

def library_path():
    if getattr(sys,"frozen",False):
        return Path(sys._MEIPASS)/"SDL2.dll"
    return Path(importlib.util.find_spec("pygame").origin).parent/"SDL2.dll"

class Pads:
    def __init__(self):
        self.dll=c.CDLL(str(library_path()))
        self.devices={}
        self.triggers={}
        self.next_scan=0
        ptr,integer,byte=c.c_void_p,c.c_int,c.c_ubyte
        signatures={
            "SetHint":(integer,c.c_char_p,c.c_char_p),"InitSubSystem":(integer,c.c_uint32),
            "PumpEvents":(None,), "GameControllerUpdate":(None,), "NumJoysticks":(integer,),
            "JoystickGetDeviceInstanceID":(integer,integer),"IsGameController":(integer,integer),
            "GameControllerOpen":(ptr,integer),"JoystickOpen":(ptr,integer),
            "GameControllerGetAttached":(integer,ptr),"JoystickGetAttached":(integer,ptr),
            "GameControllerGetButton":(byte,ptr,integer),"GameControllerGetAxis":(c.c_short,ptr,integer),
            "JoystickNumButtons":(integer,ptr),"JoystickGetButton":(byte,ptr,integer),
            "GameControllerClose":(None,ptr),"JoystickClose":(None,ptr),
            "JoystickEventState":(integer,integer),"GameControllerEventState":(integer,integer),
        }
        for name,(result,*args) in signatures.items():
            func=getattr(self.dll,"SDL_"+name)
            func.argtypes,func.restype=args,result
            setattr(self,name,func)
        self.SetHint(b"SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS",b"1")
        self.initialized=self.InitSubSystem(0x00002000)==0
        if self.initialized:
            self.GameControllerEventState(0)
            self.JoystickEventState(0)

    def poll(self):
        states=[]
        self.ids=[]
        self.lost_ids=set()
        lost=False
        if not self.initialized: return states,lost
        self.PumpEvents()
        self.GameControllerUpdate()
        if time.monotonic()>=self.next_scan:
            self.next_scan=time.monotonic()+1
            for i in range(self.NumJoysticks()):
                idx=self.JoystickGetDeviceInstanceID(i)
                if idx<0 or idx in self.devices: continue
                mapped=bool(self.IsGameController(i))
                handle=self.GameControllerOpen(i) if mapped else self.JoystickOpen(i)
                if handle: self.devices[idx]=mapped,handle
        for idx,(mapped,h) in list(self.devices.items()):
            attached=self.GameControllerGetAttached(h) if mapped else self.JoystickGetAttached(h)
            if not attached:
                (self.GameControllerClose if mapped else self.JoystickClose)(h)
                del self.devices[idx]
                self.lost_ids.add(idx)
                self.triggers.pop(idx,None)
                lost=True
                continue
            if mapped:
                buttons={v for i,v in enumerate(BUTTONS) if self.GameControllerGetButton(h,i)}
                for i,trigger in ((4,"LT"),(5,"RT")):
                    threshold=13000 if trigger in self.triggers.get(idx,()) else 16000
                    if self.GameControllerGetAxis(h,i)>threshold: buttons.add(trigger)
                self.triggers[idx]=buttons & {"LT","RT"}
            else:
                buttons={f"B{i+1}" for i in range(min(128,self.JoystickNumButtons(h))) if self.JoystickGetButton(h,i)}
            self.ids.append(idx)
            states.append(buttons)
        return states,lost
