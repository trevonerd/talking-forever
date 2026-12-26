"""Wrap the verified Windows companion folder in a per-user Inno Setup installer."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import pefile
from PIL import Image, ImageOps


def create_artwork(companion, folder):
    background = "#101b1e"
    size = (410, 785)
    with Image.open(companion / "watchtower.png") as image:
        cover = ImageOps.fit(image.convert("RGB"), size, centering=(0.94, 0.5))
    shade = Image.linear_gradient("L").resize((size[0], 300))
    mask = Image.new("L", size, 0)
    mask.paste(ImageOps.invert(shade), (0, 0))
    cover = Image.composite(Image.new("RGB", size, background), cover, mask)
    with Image.open(companion / "wordmark.png") as image:
        wordmark = ImageOps.contain(image.convert("RGBA"), (334, 100), Image.Resampling.LANCZOS)
    cover.paste(wordmark, ((size[0] - wordmark.width) // 2, 47), wordmark)
    cover.save(folder / "welcome.bmp")

    header = Image.new("RGB", (160, 160), background)
    with Image.open(companion / "microphone.png") as image:
        shield = ImageOps.contain(image.convert("RGBA"), (132, 132), Image.Resampling.LANCZOS)
    header.paste(shield, (14, 14), shield)
    header.save(folder / "shield.bmp")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path, help="Path to Inno Setup's ISCC.exe")
    parser.add_argument("portable", type=Path, help="The built folder containing TalkingForever.exe")
    parser.add_argument("output", type=Path, help="Destination for the Windows setup executable")
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[1]
    portable = args.portable.resolve()
    exe = portable / "TalkingForever.exe"
    if not args.compiler.is_file() or not exe.is_file() or any(
        not (portable / name).is_dir() for name in ("_internal", "licenses")
    ):
        parser.error("Provide ISCC.exe and the complete Windows companion folder")

    toc = (project / "TalkingForever" / "TalkingForever.toc").read_text(encoding="utf-8")
    version = next(line.removeprefix("## Version: ") for line in toc.splitlines()
                   if line.startswith("## Version: "))
    with pefile.PE(str(exe), fast_load=True) as binary:
        binary.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        info = getattr(binary, "VS_FIXEDFILEINFO", [])
        if not info:
            parser.error("The companion executable has no version resource")
        candidate = info[0]
        built_version = f"{candidate.FileVersionMS >> 16}.{candidate.FileVersionMS & 0xffff}.{candidate.FileVersionLS >> 16}"
    if built_version != version.partition("-")[0]:
        parser.error(f"The companion reports {built_version}. Expected {version} from the addon")

    sys.path.insert(0, str(project / "companion"))
    from speech import PROFILES, REV
    short, size, sha = PROFILES["Balanced"]
    name = f"ggml-{short}.bin"
    url = f"https://huggingface.co/ggerganov/whisper.cpp/resolve/{REV}/{name}"
    args.output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="talking-forever-art-") as staging:
        create_artwork(project / "companion", Path(staging))
        subprocess.run([
            str(args.compiler.resolve()), "/Qp", f"/O{args.output.resolve()}",
            f"/DReleaseVersion={version}", f"/DNumericVersion={built_version}", f"/DPayload={portable}", f"/DArtwork={staging}",
            f"/DBaseName={name}", f"/DBaseSize={size}", f"/DBaseHash={sha}", f"/DBaseUrl={url}",
            str(Path(__file__).with_name("companion.iss").resolve()),
        ], check=True)


if __name__ == "__main__":
    main()
