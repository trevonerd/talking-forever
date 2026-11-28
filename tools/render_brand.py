"""Regenerate the desktop artwork from the README vector. Requires resvg-py and Pillow."""
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

from PIL import Image
from resvg_py import svg_to_bytes


root = Path(__file__).resolve().parents[1]
source = root / "docs" / "wordmark-dark.svg"
assets = root / "companion"
(assets / "wordmark.png").write_bytes(svg_to_bytes(svg_path=str(source), width=744))

# The shield and its microphone are the first two painted elements of the wordmark.
ET.register_namespace("", "http://www.w3.org/2000/svg")
svg = ET.parse(source).getroot()
shield, microphone = list(svg)[1:3]
symbol = ET.Element(svg.tag, {"viewBox": "-10 1 92 92", "width": "256", "height": "256"})
symbol.extend([shield, microphone])
with Image.open(BytesIO(svg_to_bytes(svg_string=ET.tostring(symbol, encoding="unicode")))) as icon:
    icon.save(assets / "microphone.png")
    icon.save(assets / "microphone.ico", sizes=[(n, n) for n in (16, 20, 24, 32, 40, 48, 64, 128, 256)])
    icon.convert("RGBA").save(root / "TalkingForever" / "Microphone.tga")
