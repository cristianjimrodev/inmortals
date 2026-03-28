#!/usr/bin/env python3
"""
Genera sprites de objetos decorativos, animales e items
usando Gemini 3 Pro con referencia de angulo de cesped_1.
"""
import os
import io
import time
from collections import deque

import numpy as np
from PIL import Image
from google import genai
from google.genai import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_DIR = os.path.join(ROOT, "src", "assets", "tiles")
OBJECTS_DIR = os.path.join(ROOT, "src", "assets", "objetos")
MODEL = "gemini-3-pro-image-preview"

client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
)

# Referencia de angulo
ref_path = os.path.join(TILES_DIR, "cesped_1.png")
ref_img = Image.open(ref_path)
ref_buf = io.BytesIO()
ref_img.save(ref_buf, format="PNG")
REF_BYTES = ref_buf.getvalue()

STYLE = (
    "Isometric 3/4 view game object sprite, same camera angle as the reference tile. "
    "Hand-drawn cartoon style with soft visible dark outlines. "
    "Warm earthy color palette, soft cel-shading with volume and depth. "
    "Single isolated object on transparent PNG background. "
    "No ground/base tile - just the object itself with a tiny shadow beneath. "
    "256x256 pixels, object centered in frame."
)

# (nombre_archivo, descripcion)
OBJECTS = [
    # === ARBOLES ===
    ("pino",
     "A medium pine/conifer tree. Triangular dark green canopy with visible layers of branches, "
     "straight brown trunk. Cartoon style, about 3x taller than wide."),

    ("arbol_roble",
     "A large oak tree with a thick brown trunk and a wide, round, lush green canopy. "
     "Some visible branches poking through the leaves. Sturdy and old-looking."),

    ("palmera",
     "A tropical palm tree: tall thin curved brown trunk with a tuft of large "
     "green fan-shaped leaves at the top. A couple of brown coconuts hanging. Tropical feel."),

    ("sauce_lloron",
     "A weeping willow tree: thick trunk with long drooping branches covered in "
     "light green trailing leaves that hang down like curtains. Elegant and sad-looking."),

    ("arbol_seco",
     "A dead/dry tree: bare twisted dark brown branches with no leaves, "
     "cracked bark texture. Spooky and barren. A few broken branch stumps."),

    # === ARBUSTOS / VEGETACION ===
    ("arbusto_cuadrado",
     "A small bushy shrub: round/square shaped dense green bush, low to the ground, "
     "darker green inside with lighter green outer leaves. Simple and compact."),

    ("arbusto_con_bayas",
     "A small berry bush: green shrub dotted with small bright red berries. "
     "Round bushy shape, looks edible and inviting. Warm green leaves."),

    ("arbusto_con_flores",
     "A flowering bush: small green shrub covered with colorful small flowers "
     "(pink, yellow, white petals). Pretty and decorative. Low to the ground."),

    ("hierba",
     "A tuft of tall wild grass: several green grass blades growing in a small clump, "
     "some blades bending. Very simple, just a grass patch. Small object."),

    ("cesped",
     "A small decorative grass patch: a few short green grass tufts with tiny yellow flowers. "
     "Very small and simple ground-level decoration. Minimal."),

    # === ROCAS / MINERALES ===
    ("roca",
     "A large boulder: big grey-brown rock with visible cracks, moss patches on top, "
     "and rounded weathered shape. Solid and heavy-looking. Medium-large size."),

    ("piedra",
     "A small stone/rock: simple grey rounded stone sitting on the ground. "
     "Much smaller than a boulder. Natural pebble shape. Very simple."),

    ("cristal",
     "A cluster of ice/crystal formations: translucent blue-white pointed crystal shards "
     "growing from the ground. Magical/frozen look. Glowing slightly. Small cluster."),

    # === BIOMA ESPECIFICO ===
    ("cactus",
     "A desert cactus: classic green saguaro-style cactus with two arms, "
     "visible ridges/spines, small pink flower on top. Cartoony and cute."),

    # === ANIMALES ===
    ("conejo",
     "A small rabbit: cute brown bunny sitting alert with ears up. "
     "Cartoon style, round body, big dark eyes, small cotton tail. Tiny and adorable."),

    ("ciervo",
     "A deer: elegant brown deer standing, with small antlers, white belly spot. "
     "Alert pose, looking to the side. Cartoon style, graceful proportions."),

    ("jabali",
     "A wild boar: stocky dark brown/grey boar with small tusks, bristly fur, "
     "compact muscular body. Tough and grumpy looking. Low to the ground."),

    # === ITEMS ===
    ("cesta_frutas",
     "A woven basket filled with colorful fruits: round wicker basket with "
     "red apples, yellow bananas, orange citrus visible. Small and simple. Ground level."),

    ("seta",
     "A cluster of mushrooms: 2-3 small mushrooms with red caps with white spots "
     "(classic toadstool style), thin white stems. Cute and fairy-tale like. Very small."),

    ("fogata",
     "A campfire: circle of grey stones around burning logs with orange-yellow flames "
     "and glowing embers. Some smoke wisps rising. Warm and cozy. Small footprint."),

    ("lena",
     "A small pile of chopped firewood: 3-4 brown log pieces stacked loosely on the ground. "
     "Simple, just cut wood. Very small object."),
]


def clean_checkerboard(arr):
    """Remueve fondo checkerboard horneado."""
    rgb = arr[:, :, :3].astype(np.float32)
    chroma = np.max(rgb, axis=2) - np.min(rgb, axis=2)
    is_gray = chroma < 3
    h, w = is_gray.shape
    visited = np.zeros((h, w), dtype=bool)
    queue = deque()

    for x in range(w):
        for ye in [0, h - 1]:
            if is_gray[ye, x]:
                visited[ye, x] = True
                queue.append((ye, x))
    for y in range(1, h - 1):
        for xe in [0, w - 1]:
            if is_gray[y, xe]:
                visited[y, xe] = True
                queue.append((y, xe))

    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1),
            (-1, -1), (-1, 1), (1, -1), (1, 1)]
    while queue:
        cy, cx = queue.popleft()
        for dy, dx in dirs:
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_gray[ny, nx]:
                visited[ny, nx] = True
                queue.append((ny, nx))

    dist = np.full((h, w), 5, dtype=np.int32)
    q2 = deque()
    ys, xs = np.where(visited)
    for yy, xx in zip(ys, xs):
        dist[yy, xx] = 0
        q2.append((yy, xx))
    while q2:
        cy, cx = q2.popleft()
        cd = dist[cy, cx]
        if cd >= 4:
            continue
        for dy, dx in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and dist[ny, nx] > cd + 1:
                dist[ny, nx] = cd + 1
                q2.append((ny, nx))

    new_alpha = np.where(visited, 0, 255).astype(np.float32)
    trans = (~visited) & (dist <= 4) & (dist > 0)
    if trans.any():
        t = dist[trans].astype(np.float32) / 4.0
        t = t * t * (3.0 - 2.0 * t)
        new_alpha[trans] = t * 255.0

    arr[:, :, 3] = np.clip(new_alpha, 0, 255).astype(np.uint8)
    return arr, int(visited.sum())


def generate_object(name, description, retries=2):
    """Genera un objeto con Gemini usando referencia de angulo."""
    prompt = f"{STYLE}\n\nObject: {description}"

    for attempt in range(retries + 1):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=[
                    types.Content(
                        parts=[
                            types.Part.from_bytes(data=REF_BYTES, mime_type="image/png"),
                            types.Part.from_text(text=prompt),
                        ]
                    )
                ],
                config=types.GenerateContentConfig(
                    response_modalities=["IMAGE", "TEXT"],
                ),
            )

            for part in response.candidates[0].content.parts:
                if part.inline_data is not None:
                    img = Image.open(io.BytesIO(part.inline_data.data)).convert("RGBA")
                    if img.size != (256, 256):
                        img = img.resize((256, 256), Image.LANCZOS)

                    arr = np.array(img)
                    arr, bg_count = clean_checkerboard(arr)

                    path = os.path.join(OBJECTS_DIR, f"{name}.png")
                    Image.fromarray(arr).save(path, "PNG")
                    print(f"  + {name}.png (bg: {bg_count:,} px)")
                    return True

            print(f"  ! {name}: sin imagen (intento {attempt + 1})")

        except Exception as e:
            err = str(e)
            if "429" in err or "RESOURCE_EXHAUSTED" in err:
                wait = 15 * (attempt + 1)
                print(f"  ! {name}: rate limited, esperando {wait}s...")
                time.sleep(wait)
            else:
                print(f"  ! {name}: error - {err[:150]}")
                if attempt < retries:
                    time.sleep(5)

    print(f"  X {name}: FALLO")
    return False


def main():
    os.makedirs(OBJECTS_DIR, exist_ok=True)

    print("Generador de Objetos Isometricos - Gemini 3 Pro")
    print(f"Output: {OBJECTS_DIR}")
    print(f"Objetos: {len(OBJECTS)}")
    print("=" * 50)

    success = 0
    failed = 0

    for i, (name, desc) in enumerate(OBJECTS):
        print(f"\n[{i + 1}/{len(OBJECTS)}] {name}")
        if generate_object(name, desc):
            success += 1
        else:
            failed += 1

        if i < len(OBJECTS) - 1:
            time.sleep(3)

    print(f"\n{'=' * 50}")
    print(f"Completado: {success} OK, {failed} fallidos")


if __name__ == "__main__":
    main()
