#!/usr/bin/env python3
"""
Genera sprites de edificios isometricos usando Gemini 3 Pro.
Cada edificio tiene version simple (tribal primitiva) y avanzada.
Usa cesped_1 como referencia de angulo y estilo.
"""
import os
import sys
import io
import time
from collections import deque

import numpy as np
from PIL import Image
from google import genai
from google.genai import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_DIR = os.path.join(ROOT, "src", "assets", "tiles")
BUILDINGS_DIR = os.path.join(ROOT, "src", "assets", "edificios")
MODEL = "gemini-3-pro-image-preview"

client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
)

# Cargar cesped_1 como referencia de angulo
ref_path = os.path.join(TILES_DIR, "cesped_1.png")
ref_img = Image.open(ref_path)
ref_bytes = io.BytesIO()
ref_img.save(ref_bytes, format="PNG")
REF_BYTES = ref_bytes.getvalue()

STYLE_BASE = (
    "Isometric 3/4 view game building sprite, same camera angle as the reference tile image. "
    "Hand-drawn cartoon style with soft visible dark outlines. "
    "Warm earthy color palette, soft cel-shading with volume. "
    "Single isolated building on transparent PNG background. "
    "Primitive tribal civilization aesthetic (wood, stone, thatch, animal hides, rope). "
    "No modern elements. The building sits on a small patch of ground. "
    "256x256 pixels."
)

# (nombre_archivo, descripcion)
BUILDINGS = [
    # REFUGIO - Simple
    ("refugio",
     "A very simple primitive shelter: just a few wooden poles forming a lean-to frame "
     "covered with large leaves and animal hides. Open on one side. Very basic, "
     "like the first shelter early humans would build. Small, crude, rustic."),

    # CABANA - Mas elaborada
    ("cabana",
     "A small tribal hut/cabin: circular or rectangular base made of wooden logs, "
     "walls of woven sticks and mud (wattle and daub), thatched roof with dried grass. "
     "A small dark doorway entrance. Smoke hole on top. Cozy but primitive. "
     "Bigger and more solid than a lean-to shelter."),

    # PUNTO DE REUNION
    ("punto_reunion",
     "A tribal gathering place: a circle of large stones arranged around a central area, "
     "with a tall carved wooden totem pole in the center decorated with simple tribal markings. "
     "A few wooden log benches around it. Open-air meeting spot. No roof."),

    # ALMACEN
    ("almacen",
     "A primitive storage building: a raised wooden platform on stilts (to keep food off ground), "
     "with a simple thatched roof over it. Wooden ladder on one side. "
     "Clay pots and baskets visible on the platform. Rope bindings holding it together."),

    # ATALAYA
    ("atalaya",
     "A primitive watchtower: tall wooden structure made of logs lashed together with rope, "
     "like a simple scaffolding tower. A small platform at the top with a railing. "
     "Wooden ladder going up. Thin and tall, about 3x taller than wide."),

    # MURO
    ("muro",
     "A primitive wall section: a short defensive wall made of sharpened wooden stakes "
     "(palisade) driven into the ground, reinforced with horizontal logs tied with rope. "
     "About waist-high. Rough and crude but functional. Wide and short."),

    # POZO
    ("pozo",
     "A primitive well: a hole in the ground lined with stacked stones forming a low circular wall. "
     "Two wooden posts on either side supporting a crossbar with a rope and wooden bucket hanging. "
     "Water visible at the bottom. Simple stone and wood construction."),

    # HUERTO
    ("huerto",
     "A primitive garden/farm plot: a rectangular patch of tilled brown earth with small green "
     "plant sprouts growing in rows. Surrounded by a low fence made of sticks tied together. "
     "A few simple wooden gardening tools leaning against the fence. Flat and wide."),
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

    # Transicion suave
    dist = np.full((h, w), 5, dtype=np.int32)
    q2 = deque()
    ys, xs = np.where(visited)
    for y, x in zip(ys, xs):
        dist[y, x] = 0
        q2.append((y, x))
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


def generate_building(name, description, retries=2):
    """Genera un edificio usando Gemini con referencia de angulo."""
    prompt = f"{STYLE_BASE}\n\nBuilding: {description}"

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

                    # Limpiar checkerboard
                    arr = np.array(img)
                    arr, bg_count = clean_checkerboard(arr)

                    path = os.path.join(BUILDINGS_DIR, f"{name}.png")
                    Image.fromarray(arr).save(path, "PNG")
                    print(f"  + {name}.png (bg removido: {bg_count:,} px)")
                    return True

            print(f"  ! {name}: sin imagen en respuesta (intento {attempt + 1})")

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

    print(f"  X {name}: FALLO despues de {retries + 1} intentos")
    return False


def main():
    os.makedirs(BUILDINGS_DIR, exist_ok=True)

    print("Generador de Edificios Isometricos - Gemini 3 Pro")
    print(f"Modelo: {MODEL}")
    print(f"Output: {BUILDINGS_DIR}")
    print(f"Edificios: {len(BUILDINGS)}")
    print("=" * 50)

    success = 0
    failed = 0

    for i, (name, desc) in enumerate(BUILDINGS):
        print(f"\n[{i + 1}/{len(BUILDINGS)}] {name}")
        if generate_building(name, desc):
            success += 1
        else:
            failed += 1

        if i < len(BUILDINGS) - 1:
            time.sleep(3)

    print(f"\n{'=' * 50}")
    print(f"Completado: {success} OK, {failed} fallidos")


if __name__ == "__main__":
    main()
