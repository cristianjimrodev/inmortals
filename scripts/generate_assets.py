"""Pipeline completo de generación de assets con Gemini 3 Pro.

Genera todos los sprites necesarios para la simulación:
- Tiles de terreno (~30)
- Edificios (7)
- Objetos decorativos (~20)
- Animales (3)
- Personajes mortales (180)
- Personajes inmortales (18)

Usa los sprites de Bruno como referencia de estilo.
"""

import os
import sys
import time
import json
from pathlib import Path
from PIL import Image
import io

from google import genai
from google.genai import types

# --- Config ---
BRUNO_DIR = Path("H:/Mi unidad/Inmortals/sprites/Sprites Bruno")
ASSETS_DIR = Path("H:/Mi unidad/Inmortals/simulation/src/assets")
RAW_DIR = Path("H:/Mi unidad/Inmortals/simulation/scripts/raw_sheets")
RAW_DIR.mkdir(exist_ok=True)

MODEL = "gemini-3-pro-image-preview"

TRIBE_COLORS = {0: "roja", 1: "azul", 2: "verde"}
TRIBE_CLOTHING_DESC = {
    "roja": "red and warm-toned tribal clothing with red headband and earthy leather details",
    "azul": "blue and cool-toned tribal clothing with blue face paint and feather decorations",
    "verde": "green and nature-toned tribal clothing with leaf accessories and vine details",
}
SEXES = ["m", "f"]
SEX_DESC = {
    "m": "male, stocky build, short hair or topknot",
    "f": "female, slimmer build, long hair or braids",
}
AGES = ["growth", "maturation", "fullness", "decline", "extinction"]
AGE_DESC = {
    "growth": "small child (toddler), very short, round face, big eyes, about 1/3 adult height",
    "maturation": "adolescent/teenager, taller than child but not full adult, lanky proportions",
    "fullness": "full adult, peak physical form, strong and capable looking",
    "decline": "middle-aged/older, slightly hunched, some gray hair, still strong",
    "extinction": "elderly, small and frail, white hair, hunched over, walking stick optional",
}
DIRECTIONS = ["frontal", "trasera"]
DIR_DESC = {
    "frontal": "facing toward the camera (front-facing, we see their face and chest)",
    "trasera": "facing away from the camera (back view, we see their back and hair)",
}
FRAMES_DESC = "3 walk cycle frames side by side: (1) right leg forward mid-step, (2) both legs together standing idle, (3) left leg forward mid-step"

# --- Gemini Client ---
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])


def load_bruno_references():
    """Load all Bruno sprite sheets as Gemini Parts."""
    refs = {}
    files = {
        "tribu_rojo": "Tribu rojo.png",
        "tribu_azul": "Tribu azul.png",
        "tribu_verde": "Tribu verde.png",
        "casas1": "1.Casas.png",
        "casas2": "2. Casas.png",
        "arboles": "Árbol.png",
        "rocas_rios": "Rocas, rios, árboles.png",
        "puentes": "Puentes.png",
        "otros": "Otros.png",
        "eco": "Elementos Eco.png",
    }
    for key, fname in files.items():
        path = BRUNO_DIR / fname
        if path.exists():
            with open(path, "rb") as f:
                data = f.read()
            refs[key] = types.Part.from_bytes(data=data, mime_type="image/png")
            print(f"  Loaded reference: {fname}")
        else:
            print(f"  WARNING: Missing reference: {fname}")
    return refs


def style_preamble(refs):
    """Build the style reference preamble for all prompts."""
    parts = [
        "Study these reference sprite sheets. Match this art style closely:",
        "Characters (red tribe):", refs["tribu_rojo"],
        "Characters (blue tribe):", refs["tribu_azul"],
        "Characters (green tribe):", refs["tribu_verde"],
        "Trees:", refs["arboles"],
        "Rocks/rivers/nature:", refs["rocas_rios"],
        "Buildings:", refs["casas1"],
    ]
    return parts


def generate_image(contents, output_path, retries=3):
    """Call Gemini and save the generated image."""
    for attempt in range(retries):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=contents,
                config=types.GenerateContentConfig(
                    response_modalities=["image", "text"],
                ),
            )
            for part in response.candidates[0].content.parts:
                if part.inline_data is not None:
                    with open(output_path, "wb") as f:
                        f.write(part.inline_data.data)
                    print(f"  Saved: {output_path} ({len(part.inline_data.data)} bytes)")
                    return True
                elif part.text is not None:
                    print(f"  Text: {part.text[:100]}")
            print(f"  WARNING: No image in response")
            return False
        except Exception as e:
            print(f"  Attempt {attempt+1} failed: {e}")
            if attempt < retries - 1:
                time.sleep(5)
    return False


# ============================================================
# TILES
# ============================================================
def generate_tiles(refs):
    """Generate terrain tile sprites."""
    print("\n=== GENERATING TILES ===")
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

    biome_descriptions = {
        "forest": "temperate forest floor: green grass, small twigs, fallen leaves, soft earth",
        "jungle": "tropical jungle floor: dense dark green vegetation, vines, moss, humid earth. 'densa' variants are thicker/darker",
        "desert": "arid desert: sandy yellow terrain, dry cracked earth. 'camino' variants show worn paths through sand",
        "tundra": "frozen tundra: ice and snow covered ground. 'nieve' variants show snowdrifts over rocks/ice",
        "prairie": "open prairie: light grass, wildflowers. 'flores' = flowery meadow, 'oscura' = dried/dark grassland",
        "mountain": "rocky mountain: gray stone, gravel, exposed rock surfaces",
        "coast": "coastal beach: sand with shells, tide marks, wet sand patches",
        "swamp": "murky swamp: dark muddy water, floating algae, moss, damp earth",
        "river": "flowing river water: clear blue-green water with gentle ripples and reflections",
        "volcanic": "volcanic terrain: dark basalt rock, glowing cracks, ash-covered ground with heat shimmer",
    }

    for biome, tile_names in tile_groups.items():
        n = len(tile_names)
        sheet_path = RAW_DIR / f"tiles_{biome}.png"
        if sheet_path.exists():
            print(f"  Skipping {biome} (already exists)")
            continue

        desc = biome_descriptions[biome]
        prompt = f"""Generate a sprite sheet with {n} SQUARE terrain tiles arranged in a single horizontal row.

STYLE: Match the art style of the reference images. Painterly, detailed, natural colors (muted/soft, not oversaturated).
PERSPECTIVE: Perfectly top-down (straight from above), NO isometric angle for tiles.
Each tile must be a seamless terrain texture for: {desc}

Each tile should be a distinct variation (slightly different details/patterns) but all clearly the same biome type.
Tiles should be {n} squares side by side, each ~256x256 pixels, with thin white grid lines separating them.
The tiles are named: {', '.join(tile_names)}
Transparent background outside the tiles."""

        contents = style_preamble(refs) + [prompt]
        generate_image(contents, sheet_path)
        time.sleep(2)

    # Extract tiles
    print("\n  Extracting tiles...")
    tiles_dir = ASSETS_DIR / "tiles"
    tiles_dir.mkdir(exist_ok=True)
    for biome, tile_names in tile_groups.items():
        sheet_path = RAW_DIR / f"tiles_{biome}.png"
        if not sheet_path.exists():
            continue
        extract_grid(sheet_path, tile_names, tiles_dir, cols=len(tile_names), rows=1)


# ============================================================
# BUILDINGS
# ============================================================
def generate_buildings(refs):
    """Generate building sprites."""
    print("\n=== GENERATING BUILDINGS ===")
    buildings = {
        "refugio": "a simple primitive lean-to shelter made of branches and leaves, very basic survival structure",
        "cabana": "a small round thatched hut with wooden frame and straw roof, cozy primitive dwelling",
        "punto_reunion": "a tribal gathering area with a circle of stones/logs around a central totem or marker pole",
        "almacen": "a raised wooden storage structure on stilts with thatched roof, holding baskets and supplies",
        "atalaya": "a tall wooden watchtower/lookout post made of lashed logs, with a small platform at top",
        "muro": "a section of primitive defensive wall made of stacked stones and wooden stakes/palisade",
        "huerto": "a small cultivated garden plot with tilled soil rows, young plants growing, wooden fence border",
    }

    sheet_path = RAW_DIR / "buildings.png"
    if not sheet_path.exists():
        building_list = "\n".join([f"- {name}: {desc}" for name, desc in buildings.items()])
        prompt = f"""Generate a sprite sheet with 7 primitive tribal BUILDINGS, arranged in a grid (4 top row, 3 bottom row).

STYLE: Match the reference art style. Chibi/painterly, muted natural colors. These are PRIMITIVE structures, NOT modern buildings.
PERSPECTIVE: Gentle isometric bird's eye view (20-25 degree tilt), same as the reference village scene.

Each building on transparent background, clearly separated with space between them.

The 7 buildings (in order, left to right, top to bottom):
{building_list}

Each building should be roughly 256x256 pixels. Clear separation between them. Game-ready sprites."""

        contents = style_preamble(refs) + [prompt]
        generate_image(contents, sheet_path)
    else:
        print("  Skipping buildings (already exists)")

    # Extract
    print("  Extracting buildings...")
    bld_dir = ASSETS_DIR / "edificios"
    bld_dir.mkdir(exist_ok=True)
    if sheet_path.exists():
        names = list(buildings.keys())
        extract_grid(sheet_path, names, bld_dir, cols=4, rows=2)


# ============================================================
# OBJECTS
# ============================================================
def generate_objects(refs):
    """Generate decorative object sprites."""
    print("\n=== GENERATING OBJECTS ===")

    object_groups = {
        "trees": {
            "sprites": ["pino", "arbol_roble", "palmera", "sauce_lloron", "arbol_seco"],
            "desc": "5 different trees: (1) pine/conifer tree, (2) large oak tree with full canopy, (3) tropical palm tree, (4) weeping willow with drooping branches, (5) dead/dry bare tree with no leaves",
            "cols": 5, "rows": 1,
        },
        "rocks": {
            "sprites": ["roca", "piedra", "cristal", "cactus"],
            "desc": "4 objects: (1) large rock/boulder with moss, (2) small stone/pebble cluster, (3) glowing crystal/mineral formation, (4) desert cactus with spines",
            "cols": 4, "rows": 1,
        },
        "plants": {
            "sprites": ["arbusto_cuadrado", "arbusto_con_bayas", "arbusto_con_flores", "hierba", "cesped"],
            "desc": "5 plant objects: (1) trimmed square bush, (2) berry bush with red berries, (3) flowering bush with colorful flowers, (4) tall wild grass/herbs patch, (5) short lawn grass tuft",
            "cols": 5, "rows": 1,
        },
        "items": {
            "sprites": ["cesta_frutas", "fogata", "seta", "lena"],
            "desc": "4 items: (1) woven basket full of colorful fruits, (2) campfire with flames and stone ring, (3) wild mushroom cluster, (4) stack of chopped firewood/logs",
            "cols": 4, "rows": 1,
        },
        "animals": {
            "sprites": ["conejo", "ciervo", "jabali"],
            "desc": "3 animals in chibi style: (1) small rabbit/bunny, (2) deer/stag with antlers, (3) wild boar/jabalí with tusks",
            "cols": 3, "rows": 1,
        },
    }

    for group_name, group in object_groups.items():
        sheet_path = RAW_DIR / f"objects_{group_name}.png"
        if sheet_path.exists():
            print(f"  Skipping {group_name} (already exists)")
            continue

        prompt = f"""Generate a sprite sheet with {len(group['sprites'])} objects arranged in a single horizontal row.

STYLE: Match the reference art style. Painterly, detailed, muted natural colors (NOT oversaturated).
PERSPECTIVE: Gentle isometric bird's eye view (20-25 degree tilt), same as the reference images.

{group['desc']}

Each object on transparent background, clearly separated. Each roughly 256x256 pixels.
Game-ready sprites. Clear space between objects."""

        contents = style_preamble(refs) + [prompt]
        generate_image(contents, sheet_path)
        time.sleep(2)

    # Extract
    print("  Extracting objects...")
    obj_dir = ASSETS_DIR / "objetos"
    obj_dir.mkdir(exist_ok=True)
    for group_name, group in object_groups.items():
        sheet_path = RAW_DIR / f"objects_{group_name}.png"
        if sheet_path.exists():
            extract_grid(sheet_path, group["sprites"], obj_dir,
                         cols=group["cols"], rows=group["rows"])


# ============================================================
# CHARACTERS
# ============================================================
def generate_characters(refs):
    """Generate character walk cycle sprites."""
    print("\n=== GENERATING CHARACTERS (MORTALS) ===")

    for tribe_id, tribe_color in TRIBE_COLORS.items():
        for sex in SEXES:
            for age in AGES:
                sheet_name = f"char_{tribe_color}_{sex}_{age}.png"
                sheet_path = RAW_DIR / sheet_name
                if sheet_path.exists():
                    print(f"  Skipping {sheet_name} (already exists)")
                    continue

                clothing = TRIBE_CLOTHING_DESC[tribe_color]
                sex_d = SEX_DESC[sex]
                age_d = AGE_DESC[age]

                prompt = f"""Generate a character sprite sheet with 6 sprites arranged in a 2-row × 3-column grid.

STYLE: Match the reference character sprites exactly. CHIBI style (big head, small body). Painterly, muted natural colors.
PERSPECTIVE: Gentle isometric view (~25 degrees from top-down).

CHARACTER: A primitive tribal {sex_d}, {age_d}.
CLOTHING: {clothing}.

LAYOUT (2 rows × 3 columns):
- TOP ROW (frontal/facing camera - we see their face): {FRAMES_DESC}
- BOTTOM ROW (back view/facing away - we see their back): {FRAMES_DESC}

IMPORTANT:
- All 6 sprites must be the SAME character with CONSISTENT appearance
- Each sprite on transparent background, clearly separated
- Each cell roughly 200x250 pixels
- The character should look like they belong in a primitive civilization simulation
- Walk poses should show clear leg movement difference between frames"""

                contents = style_preamble(refs) + [prompt]
                generate_image(contents, sheet_path)
                time.sleep(2)

    # Extract mortal characters
    print("\n  Extracting mortal characters...")
    extract_characters()


def generate_immortals(refs):
    """Generate immortal character sprites."""
    print("\n=== GENERATING CHARACTERS (IMMORTALS) ===")

    for tribe_id, tribe_color in TRIBE_COLORS.items():
        sheet_name = f"immortal_{tribe_color}.png"
        sheet_path = RAW_DIR / sheet_name
        if sheet_path.exists():
            print(f"  Skipping {sheet_name} (already exists)")
            continue

        clothing = TRIBE_CLOTHING_DESC[tribe_color]

        prompt = f"""Generate a character sprite sheet with 6 sprites arranged in a 2-row × 3-column grid.

STYLE: Match the reference character sprites exactly. CHIBI style (big head, small body). Painterly, muted natural colors.
PERSPECTIVE: Gentle isometric view (~25 degrees from top-down).

CHARACTER: An IMMORTAL tribal warrior/sage. Adult form, {clothing}.
This character has a subtle mystical/ethereal quality - perhaps faintly glowing eyes or a slight golden shimmer to their skin, but still looks mostly like a normal tribal member (they are hidden among mortals).

LAYOUT (2 rows × 3 columns):
- TOP ROW (frontal/facing camera - we see their face): {FRAMES_DESC}
- BOTTOM ROW (back view/facing away - we see their back): {FRAMES_DESC}

IMPORTANT:
- All 6 sprites must be the SAME character with CONSISTENT appearance
- Each sprite on transparent background, clearly separated
- Each cell roughly 200x250 pixels
- Walk poses should show clear leg movement difference between frames"""

        contents = style_preamble(refs) + [prompt]
        generate_image(contents, sheet_path)
        time.sleep(2)

    print("\n  Extracting immortal characters...")
    extract_immortals()


# ============================================================
# EXTRACTION UTILITIES
# ============================================================
def extract_grid(sheet_path, names, output_dir, cols, rows):
    """Extract individual sprites from a grid-based sprite sheet."""
    try:
        img = Image.open(sheet_path).convert("RGBA")
    except Exception as e:
        print(f"    ERROR opening {sheet_path}: {e}")
        return

    w, h = img.size
    cell_w = w // cols
    cell_h = h // rows

    idx = 0
    for row in range(rows):
        for col in range(cols):
            if idx >= len(names):
                break
            name = names[idx]
            x1 = col * cell_w
            y1 = row * cell_h
            x2 = x1 + cell_w
            y2 = y1 + cell_h

            cell = img.crop((x1, y1, x2, y2))
            # Trim transparent borders
            bbox = cell.getbbox()
            if bbox:
                cell = cell.crop(bbox)

            out_path = output_dir / f"{name}.png"
            cell.save(out_path)
            print(f"    Extracted: {name}.png ({cell.size[0]}x{cell.size[1]})")
            idx += 1


def extract_characters():
    """Extract mortal character walk cycle frames from sheets."""
    for tribe_color in TRIBE_COLORS.values():
        for sex in SEXES:
            for age in AGES:
                sheet_path = RAW_DIR / f"char_{tribe_color}_{sex}_{age}.png"
                if not sheet_path.exists():
                    continue

                try:
                    img = Image.open(sheet_path).convert("RGBA")
                except Exception as e:
                    print(f"    ERROR: {e}")
                    continue

                w, h = img.size
                cell_w = w // 3
                cell_h = h // 2

                prefix = f"individuo_{sex}"
                # Determine output dir
                out_dir = ASSETS_DIR / f"individuos_{sex}"
                out_dir.mkdir(exist_ok=True)

                for row_idx, direction in enumerate(DIRECTIONS):
                    for frame_idx in range(3):
                        x1 = frame_idx * cell_w
                        y1 = row_idx * cell_h
                        cell = img.crop((x1, y1, x1 + cell_w, y1 + cell_h))
                        bbox = cell.getbbox()
                        if bbox:
                            cell = cell.crop(bbox)

                        fname = f"{prefix}_tribu_{tribe_color}_{age}_{direction}_frame{frame_idx:02d}.png"
                        cell.save(out_dir / fname)

                print(f"    Extracted: {tribe_color}/{sex}/{age} (6 frames)")


def extract_immortals():
    """Extract immortal character walk cycle frames from sheets."""
    for tribe_color in TRIBE_COLORS.values():
        sheet_path = RAW_DIR / f"immortal_{tribe_color}.png"
        if not sheet_path.exists():
            continue

        try:
            img = Image.open(sheet_path).convert("RGBA")
        except Exception as e:
            print(f"    ERROR: {e}")
            continue

        w, h = img.size
        cell_w = w // 3
        cell_h = h // 2

        out_dir = ASSETS_DIR / "inmortals"
        out_dir.mkdir(exist_ok=True)

        for row_idx, direction in enumerate(DIRECTIONS):
            for frame_idx in range(3):
                x1 = frame_idx * cell_w
                y1 = row_idx * cell_h
                cell = img.crop((x1, y1, x1 + cell_w, y1 + cell_h))
                bbox = cell.getbbox()
                if bbox:
                    cell = cell.crop(bbox)

                fname = f"inmortal_tribu_{tribe_color}_{direction}_frame{frame_idx:02d}.png"
                cell.save(out_dir / fname)

        print(f"    Extracted: immortal/{tribe_color} (6 frames)")


# ============================================================
# MAIN
# ============================================================
def main():
    category = sys.argv[1] if len(sys.argv) > 1 else "all"

    print("Loading Bruno references...")
    refs = load_bruno_references()

    if category in ("all", "tiles"):
        generate_tiles(refs)
    if category in ("all", "buildings"):
        generate_buildings(refs)
    if category in ("all", "objects"):
        generate_objects(refs)
    if category in ("all", "characters"):
        generate_characters(refs)
    if category in ("all", "immortals"):
        generate_immortals(refs)

    print("\n=== DONE ===")


if __name__ == "__main__":
    main()
