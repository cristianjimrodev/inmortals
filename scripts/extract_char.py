"""Extract 6 individual sprites from a character sprite sheet.

Usage: python extract_char.py <sheet_path> [output_dir]

Expects a 2×3 grid (top row: frontal, bottom row: trasera).
Each row: frame00 (right leg), frame01 (idle), frame02 (left leg).
"""

import sys
from pathlib import Path
from PIL import Image
import numpy as np
from scipy import ndimage


def extract_sheet(sheet_path, output_dir=None, prefix=None):
    sheet_path = Path(sheet_path)
    if output_dir is None:
        output_dir = sheet_path.parent
    else:
        output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if prefix is None:
        prefix = sheet_path.stem

    img = Image.open(sheet_path).convert("RGBA")
    arr = np.array(img)
    alpha = arr[:, :, 3]

    # Find content bounds
    mask = alpha > 15
    if not mask.any():
        print("No content found!")
        return

    # Find the horizontal midpoint to split into rows
    row_content = mask.any(axis=1)
    content_rows = np.where(row_content)[0]
    top_y = content_rows[0]
    bot_y = content_rows[-1]
    total_h = bot_y - top_y

    # Find the gap between rows (largest horizontal gap in the middle region)
    mid_region = row_content[top_y + total_h // 4: top_y + 3 * total_h // 4]
    # Find longest run of False
    best_gap_start = 0
    best_gap_len = 0
    gap_start = None
    for i, has in enumerate(mid_region):
        if not has:
            if gap_start is None:
                gap_start = i
        else:
            if gap_start is not None:
                gap_len = i - gap_start
                if gap_len > best_gap_len:
                    best_gap_len = gap_len
                    best_gap_start = gap_start
                gap_start = None
    if gap_start is not None:
        gap_len = len(mid_region) - gap_start
        if gap_len > best_gap_len:
            best_gap_len = gap_len
            best_gap_start = gap_start

    row_split = top_y + total_h // 4 + best_gap_start + best_gap_len // 2

    rows = [
        (top_y, row_split, "frontal"),
        (row_split, bot_y + 1, "trasera"),
    ]

    for ry1, ry2, direction in rows:
        row_mask = mask[ry1:ry2, :]
        col_content = row_mask.any(axis=0)

        # Find 3 sprites by finding connected column groups
        labeled, n = ndimage.label(col_content)
        col_groups = []
        for i in range(1, n + 1):
            cols_i = np.where(labeled == i)[0]
            col_groups.append((cols_i[0], cols_i[-1] + 1))

        # Sort by x position
        col_groups.sort(key=lambda g: g[0])

        if len(col_groups) < 3:
            # Fallback: split evenly into 3
            w = img.width
            col_groups = [(0, w // 3), (w // 3, 2 * w // 3), (2 * w // 3, w)]

        # Merge if more than 3 (take the 3 largest)
        if len(col_groups) > 3:
            col_groups.sort(key=lambda g: g[1] - g[0], reverse=True)
            col_groups = sorted(col_groups[:3], key=lambda g: g[0])

        for frame_idx, (cx1, cx2) in enumerate(col_groups):
            # Crop the sprite
            sprite = img.crop((cx1, ry1, cx2, ry2))

            # Trim transparent borders
            bbox = sprite.getbbox()
            if bbox:
                sprite = sprite.crop(bbox)

            fname = f"{prefix}_{direction}_frame{frame_idx:02d}.png"
            out_path = output_dir / fname
            sprite.save(out_path)
            print(f"  {fname} ({sprite.width}x{sprite.height})")


if __name__ == "__main__":
    sheet = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else None
    prefix = sys.argv[3] if len(sys.argv) > 3 else None
    extract_sheet(sheet, out_dir, prefix)
