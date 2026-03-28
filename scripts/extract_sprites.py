"""Smart sprite extraction from generated sheets.

Uses connected-component analysis on alpha channel to find individual sprites,
then sorts by position and assigns names.
"""

import os
import sys
from pathlib import Path
from PIL import Image
import numpy as np

ASSETS_DIR = Path("H:/Mi unidad/Inmortals/simulation/src/assets")
RAW_DIR = Path("H:/Mi unidad/Inmortals/simulation/scripts/raw_sheets")

TRIBE_COLORS = ["roja", "azul", "verde"]
SEXES = ["m", "f"]
AGES = ["growth", "maturation", "fullness", "decline", "extinction"]
DIRECTIONS = ["frontal", "trasera"]


def find_sprite_regions(img, min_size=20, alpha_threshold=10, dilate_radius=8):
    """Find bounding boxes of individual sprites using connected component analysis.

    Dilates the alpha mask to merge nearby pixels into single sprites,
    then finds connected components and their bounding boxes.
    """
    from scipy import ndimage

    arr = np.array(img)
    alpha = arr[:, :, 3]

    # Binary mask
    mask = alpha > alpha_threshold

    # Dilate to merge nearby pixels (close small gaps within sprites)
    struct = ndimage.generate_binary_structure(2, 2)  # 8-connectivity
    mask_dilated = ndimage.binary_dilation(mask, structure=struct, iterations=dilate_radius)

    # Find connected components
    labeled, num_features = ndimage.label(mask_dilated)

    regions = []
    for i in range(1, num_features + 1):
        component = labeled == i
        rows = np.any(component, axis=1)
        cols = np.any(component, axis=0)

        if not rows.any() or not cols.any():
            continue

        y1 = np.argmax(rows)
        y2 = len(rows) - np.argmax(rows[::-1])
        x1 = np.argmax(cols)
        x2 = len(cols) - np.argmax(cols[::-1])

        w = x2 - x1
        h = y2 - y1
        if w >= min_size and h >= min_size:
            regions.append((x1, y1, x2, y2))

    return regions


def extract_auto(sheet_path, names, output_dir, expected_cols=None, expected_rows=None,
                 gap_tolerance=5, dilate_radius=3, padding=4):
    """Extract sprites automatically from a sheet.

    Args:
        sheet_path: path to the sprite sheet
        names: list of sprite names (in reading order: left→right, top→bottom)
        output_dir: where to save extracted PNGs
        expected_cols: hint for number of columns (helps with gap detection)
        expected_rows: hint for number of rows
        gap_tolerance: pixels of gap to tolerate within a sprite
        padding: extra pixels to add around each sprite
    """
    try:
        img = Image.open(sheet_path).convert("RGBA")
    except Exception as e:
        print(f"  ERROR opening {sheet_path}: {e}")
        return []

    n = len(names)
    regions = find_sprite_regions(img, dilate_radius=dilate_radius)

    # If component analysis didn't find the right number, try smaller dilation
    if len(regions) != n:
        regions = find_sprite_regions(img, dilate_radius=1)

    # Fallback: grid-based splitting
    if len(regions) != n:
        cols = expected_cols or n
        rows_count = expected_rows or 1
        if cols * rows_count < n:
            if n <= 5:
                cols, rows_count = n, 1
            elif n <= 8:
                cols, rows_count = (n + 1) // 2, 2
            else:
                cols, rows_count = (n + 2) // 3, 3

        cell_w = img.width // cols
        cell_h = img.height // rows_count
        regions = []
        for r in range(rows_count):
            for c in range(cols):
                if len(regions) >= n:
                    break
                x1 = c * cell_w
                y1 = r * cell_h
                cell_arr = np.array(img.crop((x1, y1, x1 + cell_w, y1 + cell_h)))
                if cell_arr.shape[2] == 4:
                    alpha = cell_arr[:, :, 3]
                    content = alpha > 10
                    if content.any():
                        rr = content.any(axis=1)
                        cc = content.any(axis=0)
                        ly1 = int(np.argmax(rr))
                        ly2 = int(len(rr) - np.argmax(rr[::-1]))
                        lx1 = int(np.argmax(cc))
                        lx2 = int(len(cc) - np.argmax(cc[::-1]))
                        regions.append((x1 + lx1, y1 + ly1, x1 + lx2, y1 + ly2))
                        continue
                regions.append((x1, y1, x1 + cell_w, y1 + cell_h))
        print(f"    (using grid fallback: {cols}x{rows_count})")

    if not regions:
        print(f"  WARNING: No sprites found in {sheet_path.name}")
        return []

    # Sort: top-to-bottom then left-to-right
    # Group by approximate Y position (within 30% of average height)
    if regions:
        heights = [r[3] - r[1] for r in regions]
        avg_h = sum(heights) / len(heights)
        y_tolerance = avg_h * 0.3

        rows = []
        sorted_by_y = sorted(regions, key=lambda r: r[1])
        current_row = [sorted_by_y[0]]
        current_y = sorted_by_y[0][1]

        for r in sorted_by_y[1:]:
            if abs(r[1] - current_y) < y_tolerance:
                current_row.append(r)
            else:
                rows.append(sorted(current_row, key=lambda r: r[0]))
                current_row = [r]
                current_y = r[1]
        rows.append(sorted(current_row, key=lambda r: r[0]))

        sorted_regions = []
        for row in rows:
            sorted_regions.extend(row)
        regions = sorted_regions

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    extracted = []
    for idx, (x1, y1, x2, y2) in enumerate(regions):
        if idx >= len(names):
            break

        # Add padding
        x1p = max(0, x1 - padding)
        y1p = max(0, y1 - padding)
        x2p = min(img.width, x2 + padding)
        y2p = min(img.height, y2 + padding)

        sprite = img.crop((x1p, y1p, x2p, y2p))
        name = names[idx]
        out_path = output_dir / f"{name}.png"
        sprite.save(out_path)
        print(f"    {name}.png ({sprite.width}x{sprite.height})")
        extracted.append(name)

    if len(extracted) < len(names):
        print(f"  WARNING: Only found {len(extracted)}/{len(names)} sprites in {sheet_path.name}")

    return extracted


def extract_tiles():
    """Extract tile sprites - special handling as square tiles."""
    print("\n=== EXTRACTING TILES ===")
    tile_groups = {
        "forest": ["cesped_1", "cesped_2"],
        "jungle": ["jungla_1", "jungla_2", "jungla_densa_1", "jungla_densa_2"],
        "desert": ["desierto_1", "desierto_2", "desierto_camino_1", "desierto_camino_2"],
        "tundra": ["hielo_1", "hielo_2", "nieve_hielo", "nieve_rocas"],
        "prairie": ["cesped_claro_1", "pradera_flores_1", "pradera_flores_2",
                     "pradera_oscura_1", "pradera_oscura_2"],
        "mountain": ["piedra_1", "piedra_2"],
        "coast": ["playa_1", "playa_3"],
        "swamp": ["pantano_1", "pantano_2", "pantano_3"],
        "river": ["agua_1", "agua_2", "agua_3"],
        "volcanic": ["lava_1", "lava_2", "lava_3"],
    }

    tiles_dir = ASSETS_DIR / "tiles"
    tiles_dir.mkdir(exist_ok=True)

    for biome, names in tile_groups.items():
        sheet = RAW_DIR / f"tiles_{biome}.png"
        if not sheet.exists():
            print(f"  Missing: {sheet.name}")
            continue

        print(f"  {biome}:")
        # Tiles are opaque, so auto-detect won't work well on transparent bg.
        # Use simple even grid splitting instead, but make tiles square.
        img = Image.open(sheet).convert("RGBA")
        n = len(names)

        # Try to detect grid from white/thin grid lines
        # Fallback: split evenly by number of tiles
        cell_w = img.width // n
        # Make square tiles using the smaller dimension
        cell_size = min(cell_w, img.height)

        for idx, name in enumerate(names):
            x1 = idx * cell_w
            # Center vertically
            y_offset = max(0, (img.height - cell_size) // 2)
            sprite = img.crop((x1, y_offset, x1 + cell_w, y_offset + cell_size))

            # Trim any transparent borders for tiles too
            bbox = sprite.getbbox()
            if bbox:
                sprite = sprite.crop(bbox)

            out_path = tiles_dir / f"{name}.png"
            sprite.save(out_path)
            print(f"    {name}.png ({sprite.width}x{sprite.height})")


def extract_buildings():
    """Extract building sprites."""
    print("\n=== EXTRACTING BUILDINGS ===")
    buildings = ["refugio", "cabana", "punto_reunion", "almacen",
                 "atalaya", "muro", "huerto"]
    sheet = RAW_DIR / "buildings.png"
    if sheet.exists():
        extract_auto(sheet, buildings, ASSETS_DIR / "edificios", gap_tolerance=8)


def extract_objects():
    """Extract decorative object sprites."""
    print("\n=== EXTRACTING OBJECTS ===")
    groups = {
        "trees": ["pino", "arbol_roble", "palmera", "sauce_lloron", "arbol_seco"],
        "rocks": ["roca", "piedra", "cristal", "cactus"],
        "plants": ["arbusto_cuadrado", "arbusto_con_bayas", "arbusto_con_flores",
                    "hierba", "cesped"],
        "items": ["cesta_frutas", "fogata", "seta", "lena"],
        "animals": ["conejo", "ciervo", "jabali"],
    }

    obj_dir = ASSETS_DIR / "objetos"
    for group_name, names in groups.items():
        sheet = RAW_DIR / f"objects_{group_name}.png"
        if not sheet.exists():
            print(f"  Missing: {sheet.name}")
            continue
        print(f"  {group_name}:")
        extract_auto(sheet, names, obj_dir, gap_tolerance=8)


def extract_characters():
    """Extract mortal character walk cycle frames."""
    print("\n=== EXTRACTING MORTAL CHARACTERS ===")
    for tribe_color in TRIBE_COLORS:
        for sex in SEXES:
            out_dir = ASSETS_DIR / f"individuos_{sex}"
            out_dir.mkdir(exist_ok=True)

            for age in AGES:
                sheet = RAW_DIR / f"char_{tribe_color}_{sex}_{age}.png"
                if not sheet.exists():
                    continue

                # Expected: 2 rows × 3 cols = 6 sprites
                names = []
                for direction in DIRECTIONS:
                    for frame in range(3):
                        names.append(
                            f"individuo_{sex}_tribu_{tribe_color}_{age}_{direction}_frame{frame:02d}"
                        )

                print(f"  {tribe_color}/{sex}/{age}:")
                extract_auto(sheet, names, out_dir, gap_tolerance=10)


def extract_immortals():
    """Extract immortal character walk cycle frames."""
    print("\n=== EXTRACTING IMMORTAL CHARACTERS ===")
    out_dir = ASSETS_DIR / "inmortals"
    out_dir.mkdir(exist_ok=True)

    for tribe_color in TRIBE_COLORS:
        sheet = RAW_DIR / f"immortal_{tribe_color}.png"
        if not sheet.exists():
            continue

        names = []
        for direction in DIRECTIONS:
            for frame in range(3):
                names.append(f"inmortal_tribu_{tribe_color}_{direction}_frame{frame:02d}")

        print(f"  {tribe_color}:")
        extract_auto(sheet, names, out_dir, gap_tolerance=10)


def main():
    category = sys.argv[1] if len(sys.argv) > 1 else "all"

    if category in ("all", "tiles"):
        extract_tiles()
    if category in ("all", "buildings"):
        extract_buildings()
    if category in ("all", "objects"):
        extract_objects()
    if category in ("all", "characters"):
        extract_characters()
    if category in ("all", "immortals"):
        extract_immortals()

    print("\n=== EXTRACTION DONE ===")


if __name__ == "__main__":
    main()
