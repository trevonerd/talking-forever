"""Install the published Windows GGML Vulkan runtime in a portable release."""
import hashlib
from pathlib import Path
import shutil
import sysconfig
import urllib.request
import zipfile

VERSION="1.9.1"
SHA256="25fbea771d8aaffc4588a1d6aa1345a7bbc74912a8ada895d1695bbacfc1135a"
DLLS=("ggml-base-whisper.dll","ggml-cpu-whisper.dll","ggml-vulkan-whisper.dll","ggml-whisper.dll","whisper.dll")

def install(out,build):
    from acceleration import WHISPER_DLL
    pkg=build/"whisper-vulkan.nupkg"
    url=f"https://api.nuget.org/v3-flatcontainer/whisper.net.runtime.vulkan/{VERSION}/whisper.net.runtime.vulkan.{VERSION}.nupkg"
    if not pkg.is_file() or hashlib.sha256(pkg.read_bytes()).hexdigest()!=SHA256:
        urllib.request.urlretrieve(url,pkg)
    if hashlib.sha256(pkg.read_bytes()).hexdigest()!=SHA256:
        raise ValueError("Vulkan package checksum")
    folder=out/"vulkan"
    folder.mkdir(exist_ok=True)
    with zipfile.ZipFile(pkg) as archive:
        for name in DLLS:
            filename=WHISPER_DLL if name=="whisper.dll" else name
            (folder/filename).write_bytes(archive.read("build/win-x64/"+name))
    site=Path(sysconfig.get_path("platlib"))
    if not (site/WHISPER_DLL).is_file():
        raise ValueError("Unexpected speech binding version")
    shutil.copy2(next(site.glob("vcomp140-*.dll")), folder/"vcomp140.dll")
