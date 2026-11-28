"""Build a portable Windows x64 folder with a hash-verified multilingual base model."""
from pathlib import Path
import os
import shutil
import site
import subprocess
import sys

project = Path(__file__).resolve().parent
build = Path(sys.argv[1]).resolve()
dist = Path(sys.argv[2]).resolve()
sys.path.insert(0,str(project/"companion"))
from speech import Engine
from gamepads import library_path
version_file=project/"companion"/"windows_version.txt"
args = [sys.executable,"-m","PyInstaller","--noconfirm","--windowed","--onedir","--noupx",
    "--version-file",str(version_file),"--add-data",str(version_file)+";.",
    "--name","TalkingForever","--distpath",str(dist),"--workpath",str(build/"obj"),
    "--specpath",str(build),"--additional-hooks-dir",str(project/"hooks"),
    "--hidden-import","pystray._win32","--collect-binaries","ctranslate2",
    "--exclude-module","torch","--exclude-module","transformers","--exclude-module","av",
    "--exclude-module","matplotlib","--exclude-module","scipy","--exclude-module","IPython",
    "--exclude-module","lupa","--exclude-module","pygame","--add-binary",str(library_path())+";.",
    "--add-data",str(project/"companion"/"microphone.png")+";.",
    "--add-data",str(project/"companion"/"wordmark.png")+";.",
    "--add-data",str(project/"companion"/"watchtower.png")+";.",
    "--hidden-import","PIL.TgaImagePlugin","--icon",str(project/"companion"/"microphone.ico")]
build.mkdir(parents=True,exist_ok=True)
subprocess.run(args+[str(project/"companion"/"app.py")],check=True,cwd=build)
out=dist/"TalkingForever"
models=out/"models"
models.mkdir(exist_ok=True)
# Reuse previously verified model weights when rebuilding a portable release.
seed=Path(sys.argv[3]).resolve() if len(sys.argv)>3 else models
e=Engine(seed,models)
for profile,lang,target in (("Balanced","en","it"),("Quality","it","en")):
    e.prepare({"profile":profile,"backend":"CPU","language":lang,"target":target},lambda *args:None)
from speech import PROFILES,TRANSLATORS
for name in [f"ggml-{PROFILES[p][0]}.bin" for p in ("Balanced","Quality")]+[
        "big-"+pair+"/"+f for pair,spec in TRANSLATORS.items() for f in spec["files"]]:
    if not (models/name).exists():
        (models/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(seed/name,models/name)
from prepare_vulkan import install
install(out,build)
for filepath in (project/"LICENSE",project/"THIRD-PARTY.md",project/"README.md"):
    shutil.copy2(filepath,out)
shutil.copytree(project/"licenses",out/"licenses",dirs_exist_ok=True)
shutil.copytree(project/"docs",out/"docs",dirs_exist_ok=True)
