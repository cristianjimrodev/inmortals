"""Analyze gap structure of sprite sheets for debugging extraction."""
import sys
from PIL import Image
import numpy as np

sheet_path = sys.argv[1]
img = Image.open(sheet_path).convert("RGBA")
arr = np.array(img)
alpha = arr[:, :, 3]
print(f"Image: {img.width}x{img.height}")

for t in [10, 30, 50, 80, 128, 200]:
    col_alpha = (alpha > t).any(axis=0)
    col_gaps = []
    in_gap = False
    gs = 0
    for i, has in enumerate(col_alpha):
        if not has:
            if not in_gap:
                gs = i
                in_gap = True
        else:
            if in_gap:
                w = i - gs
                if w > 3:
                    col_gaps.append((gs, i, w))
                in_gap = False

    row_alpha = (alpha > t).any(axis=1)
    row_gaps = []
    in_gap = False
    for i, has in enumerate(row_alpha):
        if not has:
            if not in_gap:
                gs = i
                in_gap = True
        else:
            if in_gap:
                w = i - gs
                if w > 3:
                    row_gaps.append((gs, i, w))
                in_gap = False

    print(f"\nthreshold={t}: {len(col_gaps)} col_gaps, {len(row_gaps)} row_gaps")
    if col_gaps:
        for g in col_gaps[:8]:
            print(f"  col gap: x={g[0]}-{g[1]} (w={g[2]})")
    if row_gaps:
        for g in row_gaps[:4]:
            print(f"  row gap: y={g[0]}-{g[1]} (h={g[2]})")
