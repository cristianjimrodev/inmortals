#!/usr/bin/env python3
"""
Genera edificios nivel 2 (avanzados) usando Gemini 3 Pro.
Evolucion del nivel 1 primitivo -> construcciones mas solidas y elaboradas.
Nombres: {edificio}_2.png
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
BUILDINGS_DIR = os.path.join(ROOT, "src", "assets", "edificios")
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

# Cargar edificio nivel 1 como segunda referencia de estilo
def load_ref(name):
    p = os.path.join(BUILDINGS_DIR, f"{name}.png")
    if not os.path.exists(p):
        return None
    img = Image.open(p)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

STYLE = (
    "Isometric 3/4 view game building sprite, same camera angle as the reference images. "
    "Hand-drawn cartoon style with soft visible dark outlines. "
    "Warm earthy color palette, soft cel-shading with volume and depth. "
    "Single isolated building on SOLID BRIGHT MAGENTA (#FF00FF) background. "
    "This is an UPGRADED/ADVANCED version of a primitive tribal building. "
    "Uses better materials: carved wood planks, adobe/clay walls, stone foundations, "
    "woven thatch roofs, dyed cloth, animal bone decorations, painted symbols. "
    "More polished and sturdy than primitive version, but still pre-industrial/tribal. "
    "256x256 pixels."
)

BUILDINGS_LV2 = [
    ("refugio_2",
     "refugio",
     "An upgraded shelter: proper A-frame structure with carved wooden poles, "
     "woven grass mat walls, a thick layered thatch roof, a hide door flap, "
     "decorated with hanging bone chimes. Sturdier and more enclosed than a lean-to."),

    ("cabana_2",
     "cabana",
     "An upgraded tribal hut: larger rectangular cabin with adobe/clay-plastered walls, "
     "carved wooden door frame, a steep thatched roof with smoke hole chimney, "
     "small window openings with hide covers, painted tribal symbols on walls. "
     "Two-room house feel, more permanent."),

    ("punto_reunion_2",
     "punto_reunion",
     "An upgraded gathering place: a raised circular wooden platform with carved posts "
     "supporting a large open-air thatched canopy roof. Central fire pit with stone border, "
     "carved wooden throne-like seats for elders. Decorative banners hanging from posts. "
     "Ceremonial and impressive."),

    ("almacen_2",
     "almacen",
     "An upgraded storage building: larger raised granary on thick wooden stilts, "
     "full walls made of woven bamboo/reed mats, proper thatched roof, "
     "multiple clay storage pots visible, a proper wooden ramp instead of ladder. "
     "Organized and bigger than the basic version."),

    ("atalaya_2",
     "atalaya",
     "An upgraded watchtower: taller and sturdier wooden tower with reinforced cross-braces, "
     "enclosed lookout cabin at top with small thatched roof, "
     "a flag/banner hanging from the peak, proper wooden stairs wrapping around. "
     "Imposing and well-built."),

    ("muro_2",
     "muro",
     "An upgraded wall section: taller defensive wall with thick sharpened wooden palisade "
     "backed by a stone base/foundation, reinforced with cross-beams, "
     "pointed tips carved more uniformly, a small watchers platform on top. "
     "More imposing and solid than basic stakes."),

    ("pozo_2",
     "pozo",
     "An upgraded well: larger stone-lined well with a proper wooden frame structure above it, "
     "a pulley mechanism with rope and reinforced bucket, "
     "a small thatched roof sheltering the mechanism, decorative carved posts. "
     "More functional and prettier."),

    ("huerto_2",
     "huerto",
     "An upgraded farm/garden: larger cultivated area with irrigation channels visible, "
     "taller mature crops in neat rows, a proper wooden fence with a gate, "
     "a small scarecrow in one corner, a tool rack on the side. "
     "More productive and organized looking."),
]


def remove_magenta_bg(arr, tolerance=80):
    """Chroma key magenta."""
    r = arr[:,:,0].astype(np.float32)
    g = arr[:,:,1].astype(np.float32)
    b = arr[:,:,2].astype(np.float32)
    dist = np.sqrt((r - 255)**2 + g**2 + (b - 255)**2)

    is_bg = dist < tolerance
    soft = (dist >= tolerance) & (dist < tolerance + 30)

    new_alpha = np.full(arr.shape[:2], 255.0, dtype=np.float32)
    new_alpha[is_bg] = 0.0
    if soft.any():
        t = np.clip((dist[soft] - tolerance) / 30.0, 0, 1)
        t = t * t * (3.0 - 2.0 * t)
        new_alpha[soft] = t * 255.0

    arr[:,:,3] = np.clip(new_alpha, 0, 255).astype(np.uint8)
    return arr, int(is_bg.sum())


def clean_checkerboard(arr):
    """Fallback: remueve fondo checkerboard gris."""
    rgb = arr[:,:,:3].astype(np.float32)
    chroma = np.max(rgb, axis=2) - np.min(rgb, axis=2)
    is_gray = chroma < 4
    h, w = is_gray.shape
    visited = np.zeros((h, w), dtype=bool)
    queue = deque()
    for x in range(w):
        for ye in [0, h-1]:
            if is_gray[ye, x]:
                visited[ye, x] = True
                queue.append((ye, x))
    for y in range(1, h-1):
        for xe in [0, w-1]:
            if is_gray[y, xe]:
                visited[y, xe] = True
                queue.append((y, xe))
    dirs = [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]
    while queue:
        cy, cx = queue.popleft()
        for dy, dx in dirs:
            ny, nx = cy+dy, cx+dx
            if 0<=ny<h and 0<=nx<w and not visited[ny,nx] and is_gray[ny,nx]:
                visited[ny,nx] = True
                queue.append((ny,nx))
    arr[:,:,3] = np.where(visited, 0, arr[:,:,3]).astype(np.uint8)
    return arr, int(visited.sum())


def generate_building(name, lv1_name, description, retries=2):
    prompt = f"{STYLE}\n\nBuilding: {description}"

    # Cargar referencia lv1
    lv1_bytes = load_ref(lv1_name)

    for attempt in range(retries + 1):
        try:
            parts = [
                types.Part.from_bytes(data=REF_BYTES, mime_type="image/png"),
            ]
            if lv1_bytes:
                parts.append(types.Part.from_bytes(data=lv1_bytes, mime_type="image/png"))
            parts.append(types.Part.from_text(text=prompt))

            response = client.models.generate_content(
                model=MODEL,
                contents=[types.Content(parts=parts)],
                config=types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"]),
            )

            for part in response.candidates[0].content.parts:
                if part.inline_data is not None:
                    img = Image.open(io.BytesIO(part.inline_data.data)).convert("RGBA")
                    if img.size != (256, 256):
                        img = img.resize((256, 256), Image.LANCZOS)

                    arr = np.array(img)

                    # Intentar magenta key primero
                    arr_m, rem_m = remove_magenta_bg(arr.copy())
                    if rem_m > 8000:
                        # Limpiar residuos magenta agresivamente
                        r, g, b = arr_m[:,:,0].astype(float), arr_m[:,:,1].astype(float), arr_m[:,:,2].astype(float)
                        is_mag = (r > 120) & (b > 120) & (g < 80)
                        arr_m[:,:,3] = np.where(is_mag, 0, arr_m[:,:,3])
                        Image.fromarray(arr_m).save(
                            os.path.join(BUILDINGS_DIR, f"{name}.png"), "PNG")
                        print(f"  + {name}.png (magenta: {rem_m:,} px)")
                        return True
                    else:
                        # Fallback checkerboard
                        arr2, rem_c = clean_checkerboard(arr)
                        Image.fromarray(arr2).save(
                            os.path.join(BUILDINGS_DIR, f"{name}.png"), "PNG")
                        print(f"  + {name}.png (checker: {rem_c:,} px)")
                        return True

            print(f"  ! {name}: sin imagen (intento {attempt + 1})")
        except Exception as e:
            err = str(e)
            if "429" in err or "RESOURCE_EXHAUSTED" in err:
                wait = 15 * (attempt + 1)
                print(f"  ! rate limited, {wait}s...")
                time.sleep(wait)
            else:
                print(f"  ! error: {err[:150]}")
                if attempt < retries:
                    time.sleep(5)

    print(f"  X {name}: FALLO")
    return False


def main():
    print("Generador de Edificios Nivel 2 - Gemini 3 Pro")
    print(f"Output: {BUILDINGS_DIR}")
    print(f"Edificios: {len(BUILDINGS_LV2)}")
    print("=" * 50)

    ok, fail = 0, 0
    for i, (name, lv1, desc) in enumerate(BUILDINGS_LV2):
        print(f"\n[{i+1}/{len(BUILDINGS_LV2)}] {name}")
        if generate_building(name, lv1, desc):
            ok += 1
        else:
            fail += 1
        if i < len(BUILDINGS_LV2) - 1:
            time.sleep(3)

    print(f"\n{'='*50}")
    print(f"Completado: {ok} OK, {fail} fallidos")


if __name__ == "__main__":
    main()
