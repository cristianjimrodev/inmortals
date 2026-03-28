#!/usr/bin/env python3
"""
Genera tiles de suelo isometricos 3/4 usando Gemini 3 Pro Image.
Cada bioma obtiene 2 tiles base con perspectiva isometrica coherente.
"""
import os
import sys
import time

from google import genai
from google.genai import types
from PIL import Image
import io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_DIR = os.path.join(ROOT, "src", "assets", "tiles")
MODEL = "gemini-3-pro-image-preview"

client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
)

# Estilo base compartido por todos los prompts
STYLE = (
    "Isometric 3/4 view game ground tile seen from above at ~35 degree angle. "
    "Hand-drawn cartoon style with soft visible outlines. "
    "Warm earthy color palette, soft cel-shading with subtle volume. "
    "Square seamless tileable texture, single isolated tile. "
    "No vertical objects (no trees, no buildings, no characters). "
    "Only ground/floor texture. Transparent PNG background outside the tile area. "
    "The tile should look like a slightly angled parallelogram showing depth perspective. "
    "256x256 pixels."
)

# Definicion de tiles por bioma: (nombre_archivo, descripcion_bioma)
TILES = [
    # FOREST
    ("cesped_1",
     "Forest floor: lush green grass with scattered fallen brown leaves, small twigs, "
     "tiny mushrooms, moss patches between dirt. Rich greens and warm browns."),
    ("cesped_2",
     "Forest floor variant: darker green grass, more pine needles on ground, "
     "small pebbles, patches of bare earth visible between grass tufts."),

    # JUNGLE
    ("jungla_1",
     "Tropical jungle floor: dense dark green vegetation, large tropical leaves on ground, "
     "vines, wet mud patches, very lush and humid looking. Deep greens and dark browns."),
    ("jungla_2",
     "Tropical jungle floor variant: muddy ground with moss, rotting leaves, "
     "small ferns growing, puddles of water, dense undergrowth. Dark saturated greens."),

    # DESERT
    ("desierto_1",
     "Desert sand ground: golden-yellow sand with subtle dune ripples, "
     "small rocks scattered, dry cracked patches, wind-swept texture. Warm yellows and tans."),
    ("desierto_2",
     "Desert ground variant: lighter sand with small desert pebbles, "
     "dried shrub remnants, subtle sand wave patterns. Sandy beige tones."),

    # TUNDRA
    ("hielo_1",
     "Tundra frozen ground: white snow covering with ice patches showing through, "
     "frost crystals, smooth snow drifts. Cold whites and pale blues."),
    ("hielo_2",
     "Tundra ground variant: packed snow with visible ice cracks, "
     "frozen puddles, slight blue tint to the ice beneath snow. White and icy blue."),

    # PRAIRIE
    ("cesped_claro_1",
     "Prairie grassland: tall golden-green grass swaying, wildflowers (small yellow and white dots), "
     "patches of exposed light brown earth. Bright warm greens and golden tones."),

    # MOUNTAIN
    ("piedra_1",
     "Rocky mountain ground: gray and brown stone surface with cracks, "
     "small gravel, lichen patches (yellow-green), rough hewn rock texture. Cool grays with warm accents."),
    ("piedra_2",
     "Mountain ground variant: darker stone with more visible fractures, "
     "small boulders embedded in ground, sparse moss. Dark gray and brown."),

    # COAST
    ("playa_1",
     "Sandy beach: light beige sand with small seashells, "
     "pebbles, subtle wave marks in the sand, slightly wet area near edge. Warm sandy colors."),
    ("playa_3",
     "Beach variant: coarser sand with more visible shells and small driftwood pieces, "
     "wet sand patches reflecting light. Tan and cream colors."),

    # SWAMP
    ("pantano_1",
     "Swamp ground: dark muddy water with algae, floating lily pad fragments, "
     "murky green-brown sludge, partially submerged dead leaves. Dark greens and muddy browns."),
    ("pantano_2",
     "Swamp variant: mossy wet ground, shallow stagnant water pools, "
     "reed stumps, decomposing plant matter. Olive green and dark brown."),

    # RIVER
    ("agua_1",
     "River water surface: flowing blue-green water with subtle current ripples, "
     "light reflections, slight transparency showing riverbed pebbles. Blue-green tones."),
    ("agua_2",
     "Water variant: calmer water surface, deeper blue with gentle ripple pattern, "
     "slight foam near edges. Medium to deep blue."),

    # VOLCANIC
    ("lava_1",
     "Volcanic ground: dark black basalt rock with glowing orange-red lava cracks, "
     "smoke wisps rising from fissures, hardened magma texture. Black with fiery orange veins."),
    ("lava_2",
     "Volcanic ground variant: cooler dark volcanic rock with fewer but wider lava streams, "
     "ash deposits, ember glow in cracks. Dark charcoal with red-orange accents."),
]


def generate_tile(name, description, retries=2):
    """Genera un tile usando Gemini 3 Pro."""
    prompt = f"{STYLE}\n\nBiome description: {description}"

    for attempt in range(retries + 1):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                ),
            )

            for part in response.candidates[0].content.parts:
                if part.inline_data is not None:
                    # Guardar imagen
                    img_data = part.inline_data.data
                    img = Image.open(io.BytesIO(img_data)).convert("RGBA")

                    # Resize a 256x256 si no lo es
                    if img.size != (256, 256):
                        img = img.resize((256, 256), Image.LANCZOS)

                    path = os.path.join(TILES_DIR, f"{name}.png")
                    img.save(path, "PNG")
                    print(f"  + {name}.png ({img.size[0]}x{img.size[1]})")
                    return True

            print(f"  ! {name}: no image in response (attempt {attempt + 1})")

        except Exception as e:
            err = str(e)
            if "429" in err or "RESOURCE_EXHAUSTED" in err:
                wait = 15 * (attempt + 1)
                print(f"  ! {name}: rate limited, waiting {wait}s...")
                time.sleep(wait)
            else:
                print(f"  ! {name}: error - {err[:120]}")
                if attempt < retries:
                    time.sleep(5)

    print(f"  X {name}: FAILED after {retries + 1} attempts")
    return False


def main():
    print(f"Generador de Tiles Isometricos - Gemini 3 Pro")
    print(f"Modelo: {MODEL}")
    print(f"Output: {TILES_DIR}")
    print(f"Tiles a generar: {len(TILES)}")
    print("=" * 50)

    success = 0
    failed = 0

    for i, (name, desc) in enumerate(TILES):
        print(f"\n[{i + 1}/{len(TILES)}] {name}")
        if generate_tile(name, desc):
            success += 1
        else:
            failed += 1

        # Pausa entre requests para evitar rate limiting
        if i < len(TILES) - 1:
            time.sleep(3)

    print(f"\n{'=' * 50}")
    print(f"Completado: {success} OK, {failed} fallidos")

    if success > 0:
        print(f"\nRe-generando variantes con generate_tiles.py...")
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        from generate_tiles import main as gen_main
        gen_main()


if __name__ == "__main__":
    main()
