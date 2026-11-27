"""Select the optional ABI-matched Vulkan speech library within this process."""
import ctypes
import os
from pathlib import Path
import sys

# Both the Python binding and the optional runtime build whisper.cpp f24588a2.
WHISPER_DLL = "whisper-437bb11607fb48ee75e1e453af5f91de.dll"
def load():
    root=Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
    folder=root/"vulkan"
    if not (folder/WHISPER_DLL).is_file():
        return None
    try:
        directory=os.add_dll_directory(str(folder))
        backend=ctypes.CDLL(str(folder/"ggml-vulkan-whisper.dll"))
        count=backend.ggml_backend_vk_get_device_count
        count.argtypes=[]
        count.restype=ctypes.c_int
        if count()<1:
            directory.close()
            return None
        # The binding's import name resolves to this exact, bundled ABI version.
        # Only the companion loads this library. The game has a separate process.
        library=ctypes.CDLL(str(folder/WHISPER_DLL))
        return directory,backend,library
    except OSError:
        return None

VULKAN = load()
