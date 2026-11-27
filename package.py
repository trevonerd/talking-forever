"""Package the exact addon and an already-built, portable Windows companion."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

base=Path(__file__).resolve().parent
parser=argparse.ArgumentParser()
parser.add_argument("portable",type=Path,help="Folder containing TalkingForever.exe")
parser.add_argument("release",type=Path,help="Destination for the release archives")
args=parser.parse_args()
if not (args.portable/"TalkingForever.exe").is_file():
    parser.error("Expected the built portable folder")
args.release.mkdir(parents=True,exist_ok=True)

def archive(path, entries):
    part=path.with_suffix(".partial")
    with ZipFile(part,"w",compression=ZIP_DEFLATED,compresslevel=5) as z:
        for src,name in entries:
            if src.is_file(): z.write(src,name)
    with ZipFile(part) as z:
        bad=z.testzip()
        if bad: raise ValueError("CRC failure in "+bad)
    part.replace(path)

def tree(folder,prefix):
    for src in sorted(folder.rglob("*")):
        rel=src.relative_to(folder)
        if "__pycache__" not in rel.parts and src.suffix!=".pyc":
            yield src,Path(prefix)/rel

files=("TalkingForever.toc","Locale.lua","Draft.lua","VoiceDraft.lua","Interface.lua","Bindings.xml","Microphone.tga","MicrophoneGlyph.tga","LICENSE")
archive(args.release/"TalkingForever-0.4.1-addon.zip",
        [(base/"TalkingForever"/f,Path("TalkingForever")/f) for f in files])
archive(args.release/"TalkingForever-0.4.3-windows-x64.zip",tree(args.portable,"TalkingForever"))
