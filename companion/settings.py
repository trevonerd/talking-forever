import json
import os
from pathlib import Path
from platform_win import ACTIONS, validate_bindings
from speech import PROFILES

HOME = Path(os.environ["LOCALAPPDATA"]) / "TalkingForever"
DEFAULT = dict(profile="Balanced", backend="CPU", language="auto", target="off",
               vocabulary="", device="", pause_ms=750, floor_db=-48, mode="Always",
               ui="en", open_after=False,
               overlay=True, locked=False, position=[], debug=False, autocopy=False, autofill=True,
               key_ptt="Mouse4", key_always="Ctrl+Space", key_copy="Ctrl+Shift+C", key_cancel="Ctrl+Shift+M", key_insert="Ctrl+Shift+J",
               pad_ptt="", pad_always="", pad_copy="", pad_cancel="", pad_insert="")

def validate(cfg):
    from pywhispercpp.model import Model
    for field, allowed in (("profile",PROFILES),("backend",("CPU","Auto")),
                           ("target",("off","en","it")),("mode",("PTT","Always")),
                           ("language",["auto"]+Model.available_languages()),("ui",("en","it"))):
        if cfg[field] not in allowed:
            raise ValueError(field)
    if not 300<=int(cfg["pause_ms"])<=2400 or not -65<=int(cfg["floor_db"])<=-20:
        raise ValueError("Audio threshold")
    for field in ("overlay","locked","debug","autocopy","autofill","open_after"):
        if not isinstance(cfg[field],bool):
            raise ValueError(field)
    if not isinstance(cfg["device"],str) or not isinstance(cfg["vocabulary"],str):
        raise ValueError("Text value")
    if len(cfg["vocabulary"])>400:
        raise ValueError("Vocabulary")
    pos=cfg["position"]
    if not isinstance(pos,list) or (pos and (len(pos)!=2 or not all(type(x) is int for x in pos))):
        raise ValueError("Position")
    validate_bindings(cfg)
    return cfg

def load():
    try:
        data=json.loads((HOME/"settings.json").read_text(encoding="utf8"))
        cfg={k:data.get(k,v) for k,v in DEFAULT.items()}
        for prefix in ("key_","pad_"):
            if prefix+"cancel" not in data and prefix+"mute" in data:
                cfg[prefix+"cancel"]=data[prefix+"mute"]
        if "key_insert" not in data:
            try:
                validate_bindings(cfg)
            except ValueError:
                cfg["key_insert"]=""
        return validate(cfg), False
    except FileNotFoundError:
        return DEFAULT.copy(), False
    except (OSError, ValueError, TypeError, AttributeError):
        return DEFAULT.copy(), True

def save(cfg):
    validate(cfg)
    HOME.mkdir(exist_ok=True,parents=True)
    tmp=HOME/"settings.tmp"
    tmp.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(HOME/"settings.json")

def startup(enable, exe):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
        if enable:
            winreg.SetValueEx(key,"TalkingForever",0,winreg.REG_SZ,'"'+str(exe)+'" --tray')
        else:
            try:
                winreg.DeleteValue(key,"TalkingForever")
            except FileNotFoundError:
                pass

def starts_with_windows():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
            return bool(winreg.QueryValueEx(key,"TalkingForever")[0])
    except FileNotFoundError:
        return False
