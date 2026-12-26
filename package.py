"""Package the exact addon and an already-built, portable Windows companion."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

base=Path(__file__).resolve().parent
addon=base/"TalkingForever"
parser=argparse.ArgumentParser()
parser.add_argument("portable",nargs="?",type=Path,help="Folder containing TalkingForever.exe")
parser.add_argument("release",type=Path,help="Destination for the release archives")
parser.add_argument("--addon-only",action="store_true",help="Package the WoW addon without a Windows build")
args=parser.parse_args()
version=next(line.removeprefix("## Version: ") for line in
             (addon/"TalkingForever.toc").read_text(encoding="utf8").splitlines()
             if line.startswith("## Version: "))
if not args.addon_only:
    import pefile

    if args.portable is None or not (exe:=args.portable/"TalkingForever.exe").is_file():
        parser.error("Expected the built portable folder")
    with pefile.PE(str(exe),fast_load=True) as binary:
        binary.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        if not getattr(binary,"VS_FIXEDFILEINFO",None):
            parser.error("The companion executable has no version information")
        info=binary.VS_FIXEDFILEINFO[0]
        companion_version=f"{info.FileVersionMS >> 16}.{info.FileVersionMS & 0xffff}.{info.FileVersionLS >> 16}"
    if companion_version!=version.partition("-")[0]:
        parser.error(f"Expected matching addon and companion versions, got {version} and {companion_version}")
args.release.mkdir(parents=True,exist_ok=True)

def archive(path, entries):
    part=path.with_suffix(".partial")
    with ZipFile(part,"w",compression=ZIP_DEFLATED,compresslevel=5) as z:
        for src,name in entries:
            z.write(src,name)
    with ZipFile(part) as z:
        bad=z.testzip()
        if bad: raise ValueError("CRC failure in "+bad)
    part.replace(path)

def tree(folder,prefix):
    for src in sorted(folder.rglob("*")):
        rel=src.relative_to(folder)
        if rel.parts[0]!="models" and src.is_file() and "__pycache__" not in rel.parts and src.suffix!=".pyc":
            yield src,Path(prefix)/rel

files=("TalkingForever.toc","Locale.lua","Draft.lua","VoiceDraft.lua","PadDestination.lua","Interface.lua","Bindings.xml","Microphone.tga","MicrophoneGlyph.tga","LICENSE")
archive(args.release/f"TalkingForever-{version}-addon.zip",
        [(addon/f,Path("TalkingForever")/f) for f in files])
if not args.addon_only:
    archive(args.release/f"TalkingForever-{version}-windows-x64.zip",tree(args.portable,"TalkingForever"))
