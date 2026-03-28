"""Split a 3x2 sprite sheet into 6 individual sprites."""
import sys
from PIL import Image
from pathlib import Path

sheet = Path(sys.argv[1])
out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else sheet.parent
prefix = sys.argv[3] if len(sys.argv) > 3 else sheet.stem
out_dir.mkdir(parents=True, exist_ok=True)

img = Image.open(sheet)
w, h = img.size
cw, ch = w // 3, h // 2

for row, direction in enumerate(["frontal", "trasera"]):
    for col in range(3):
        x1 = col * cw
        y1 = row * ch
        sprite = img.crop((x1, y1, x1 + cw, y1 + ch))
        fname = f"{prefix}_{direction}_frame{col:02d}.png"
        sprite.save(out_dir / fname)
        print(f"  {fname} ({cw}x{ch})")
