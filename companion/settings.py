import json
import os
from pathlib import Path
from platform_win import ACTIONS, validate_bindings
from speech import PROFILES, TRANSLATION_LANGUAGES

HOME = Path(os.environ["LOCALAPPDATA"]) / "TalkingForever"
DEFAULT = dict(profile="Balanced", backend="CPU", language="auto", target="off",
               device="", pause_ms=750, floor_db=-48, mode="Always",
               ui="en", debug=False, ptt_auto_send=False, continuous_auto_send=False,
               key_ptt="F6", key_always="F8", key_cancel="F7",
               pad_ptt="", pad_always="", pad_cancel="")

def validate(cfg):
    from pywhispercpp.model import Model
    for field, allowed in (("profile",PROFILES),("backend",("CPU","Auto")),
                           ("target",TRANSLATION_LANGUAGES | {"off"}),("mode",("PTT","Always")),
                           ("language",["auto"]+Model.available_languages()),("ui",("en","it"))):
        if cfg[field] not in allowed:
            raise ValueError(field)
    if not 300<=int(cfg["pause_ms"])<=2400 or not -65<=int(cfg["floor_db"])<=-20:
        raise ValueError("Audio threshold")
    for field in ("debug","ptt_auto_send","continuous_auto_send"):
        if not isinstance(cfg[field],bool):
            raise ValueError(field)
    if not isinstance(cfg["device"],str):
        raise ValueError("Microphone")
    validate_bindings(cfg)
    return cfg

def load():
    try:
        data=json.loads((HOME/"settings.json").read_text(encoding="utf8"))
        legacy_defaults=dict(DEFAULT,key_ptt="Mouse4",key_always="Ctrl+Space",key_cancel="Ctrl+Shift+M")
        cfg={k:data.get(k,v) for k,v in legacy_defaults.items()}
        for prefix in ("key_","pad_"):
            if prefix+"cancel" not in data and prefix+"mute" in data:
                cfg[prefix+"cancel"]=data[prefix+"mute"]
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
