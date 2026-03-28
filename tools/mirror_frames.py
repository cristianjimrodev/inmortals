"""Crea frontal-left como espejo horizontal de frontal-right."""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(ROOT, "src", "assets", "individuos_m",
                       "azul", "decline", "frontal-right")
DST_DIR = os.path.join(ROOT, "src", "assets", "individuos_m",
                       "azul", "decline", "frontal-left")

os.makedirs(DST_DIR, exist_ok=True)

for fname in ["frame00.png", "frame01.png", "frame02.png"]:
    src = os.path.join(SRC_DIR, fname)
    if not os.path.exists(src):
        print(f"  ! {fname} no encontrado")
        continue
    img = Image.open(src).convert("RGBA")
    flipped = img.transpose(Image.FLIP_LEFT_RIGHT)
    flipped.save(os.path.join(DST_DIR, fname), "PNG")
    print(f"  + frontal-left/{fname}")

print("Done.")
