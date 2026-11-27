from pathlib import Path
from PyInstaller.utils.hooks import get_module_file_attribute

directory = "_sounddevice_data/portaudio-binaries"
lib = Path(get_module_file_attribute("sounddevice")).parent / directory / "libportaudio64bit.dll"
binaries = [(str(lib),directory)]
