"""Fix fake transparency (checkerboard pattern) in Gemini-generated images.

Gemini generates images with a baked-in checkerboard pattern instead of real
alpha transparency. This script detects the pattern and converts it to
actual RGBA transparency.
"""

import sys
from pathlib import Path
from PIL import Image, ImageFilter
import numpy as np


def detect_checkerboard(arr, block_sizes=[8, 16, 12, 10, 6]):
    """Detect checkerboard pattern by analyzing block alternation in corners.

    Returns (color1, color2, block_size) or None if no checkerboard found.
    """
    h, w = arr.shape[:2]

    # Sample a corner region (top-left)
    sample_size = min(120, h // 3, w // 3)
    corner = arr[:sample_size, :sample_size, :3].astype(np.float32)

    for block_size in block_sizes:
        # Check if pixels alternate in a grid pattern
        # Sample centers of alternating blocks
        colors_a = []
        colors_b = []

        for by in range(0, sample_size - block_size, block_size):
            for bx in range(0, sample_size - block_size, block_size):
                block_center = corner[by + block_size//2, bx + block_size//2]
                grid_parity = ((by // block_size) + (bx // block_size)) % 2
                if grid_parity == 0:
                    colors_a.append(block_center)
                else:
                    colors_b.append(block_center)

        if not colors_a or not colors_b:
            continue

        colors_a = np.array(colors_a)
        colors_b = np.array(colors_b)

        # Check if each group is uniform (low variance)
        var_a = colors_a.std(axis=0).mean()
        var_b = colors_b.std(axis=0).mean()

        # Check if the two groups are different from each other
        mean_a = colors_a.mean(axis=0)
        mean_b = colors_b.mean(axis=0)
        diff = np.abs(mean_a - mean_b).mean()

        # Valid checkerboard: low within-group variance, measurable between-group diff
        if var_a < 15 and var_b < 15 and diff > 5:
            # Also verify it's a gray color (R≈G≈B) - checkerboard is always gray
            if (np.abs(mean_a - mean_a.mean()).max() < 10 and
                    np.abs(mean_b - mean_b.mean()).max() < 10):
                c1 = mean_a.astype(np.uint8)
                c2 = mean_b.astype(np.uint8)
                print(f"  Checkerboard detected: colors={c1}, {c2}, block_size={block_size}")
                return c1, c2, block_size

    return None


def remove_checkerboard(img, tolerance=25):
    """Remove checkerboard background and replace with transparency."""
    arr = np.array(img.convert("RGB"))
    h, w = arr.shape[:2]

    result = detect_checkerboard(arr)
    if result is None:
        print("  No checkerboard pattern detected, skipping")
        return None

    color1, color2, block_size = result
    arr_f = arr.astype(np.float32)

    # Create distance maps to both checkerboard colors
    dist1 = np.sqrt(np.sum((arr_f - color1.astype(np.float32)) ** 2, axis=2))
    dist2 = np.sqrt(np.sum((arr_f - color2.astype(np.float32)) ** 2, axis=2))

    # A pixel is background if close to either checkerboard color
    is_bg = np.minimum(dist1, dist2) < tolerance

    # Verify the background pixels actually follow the checkerboard pattern
    # Create expected checkerboard mask
    yy, xx = np.mgrid[:h, :w]
    checker = ((yy // block_size) + (xx // block_size)) % 2

    # For each bg pixel, check if its closer color matches the expected pattern
    closer_to_1 = dist1 < dist2
    expected_color = np.where(checker == 0, True, False)  # True = color1 expected

    # Only keep bg pixels that match the expected pattern (or are very close to a bg color)
    very_close = np.minimum(dist1, dist2) < (tolerance * 0.5)
    pattern_match = (closer_to_1 == expected_color) | very_close
    is_bg = is_bg & pattern_match

    # Create alpha: 255 for content, 0 for background
    alpha = np.where(is_bg, 0, 255).astype(np.uint8)

    # Clean up with median filter
    alpha_img = Image.fromarray(alpha, mode="L")
    alpha_img = alpha_img.filter(ImageFilter.MedianFilter(3))

    # Compose RGBA
    rgba = np.dstack([arr, np.array(alpha_img)])
    return Image.fromarray(rgba, mode="RGBA")


def process_file(path):
    """Process a single file."""
    path = Path(path)
    print(f"Processing: {path.name}")
    img = Image.open(path)

    # Skip if already has real transparency
    if img.mode == "RGBA":
        alpha = np.array(img)[:, :, 3]
        if alpha.min() < 200:
            print(f"  Already has transparency, skipping")
            return

    result = remove_checkerboard(img)
    if result is not None:
        result.save(path)
        print(f"  Saved: {path.name} ({result.width}x{result.height})")


def process_directory(input_dir):
    """Process all PNGs in a directory."""
    input_dir = Path(input_dir)
    for png in sorted(input_dir.glob("*.png")):
        if png.name == "desktop.ini":
            continue
        # Skip tile sheets - they're opaque textures
        if png.name.startswith("tiles_"):
            print(f"Skipping tile: {png.name}")
            continue
        process_file(png)


def main():
    if len(sys.argv) < 2:
        print("Usage: python fix_transparency.py <directory_or_file>")
        return

    target = Path(sys.argv[1])
    if target.is_dir():
        process_directory(target)
    elif target.is_file():
        process_file(target)
    else:
        print(f"Not found: {target}")


if __name__ == "__main__":
    main()
