"""Check transparency state of all raw sheets."""
from PIL import Image
import numpy as np
from pathlib import Path

raw = Path("H:/Mi unidad/Inmortals/simulation/scripts/raw_sheets")
for f in sorted(raw.glob("*.png")):
    if f.name == "desktop.ini" or f.name.startswith("tiles_"):
        continue
    img = Image.open(f)
    if img.mode == "RGBA":
        alpha = np.array(img)[:, :, 3]
        transparent_pct = (alpha < 128).sum() / alpha.size * 100
        status = "OK" if 30 < transparent_pct < 95 else "BAD" if transparent_pct > 95 else "LOW"
        print(f"{status} {f.name}: {img.width}x{img.height}, {transparent_pct:.0f}% transparent")
    else:
        print(f"RGB {f.name}: {img.width}x{img.height} (no alpha)")
