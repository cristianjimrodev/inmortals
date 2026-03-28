#!/usr/bin/env python3
"""
Genera variantes extra de objetos: arboles, puentes, rios, rocas.
Usa fondo magenta + chroma key.
"""
import os, io, time, numpy as np
from collections import deque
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

ref_path = os.path.join(TILES_DIR, "cesped_1.png")
ref_buf = io.BytesIO()
Image.open(ref_path).save(ref_buf, format="PNG")
REF_BYTES = ref_buf.getvalue()

STYLE = (
    "Isometric 3/4 view game object sprite, same camera angle as the reference tile. "
    "Hand-drawn cartoon style with soft visible dark outlines. "
    "Warm earthy color palette, soft cel-shading with volume. "
    "Single isolated object on SOLID BRIGHT MAGENTA (#FF00FF) background. "
    "256x256 pixels, object centered."
)

OBJECTS = [
    # === VARIANTES DE ARBOLES ===
    ("arbol_abedul",
     "A birch tree: thin white trunk with dark horizontal bark markings, "
     "delicate small light green leaves, elegant and tall. Slender silhouette."),

    ("arbol_cerezo",
     "A cherry blossom tree: gnarled brown trunk with beautiful pink/soft rose "
     "flower blossoms covering the canopy. Petals falling. Romantic and pretty."),

    ("arbol_manzano",
     "A fruit/apple tree: medium brown trunk, round green canopy with visible "
     "red apples hanging among the leaves. Productive and healthy looking."),

    ("arbol_baobab",
     "A baobab tree: very thick massive grey-brown trunk (wider than the canopy), "
     "small green canopy on top. African savanna feel. Iconic bottle shape."),

    ("arbol_jungla",
     "A tall tropical jungle tree: thick dark trunk with buttress roots at base, "
     "dense dark green canopy high up, hanging vines. Rainforest giant."),

    ("arbol_nevado",
     "A snow-covered pine tree: conifer shape covered in white snow on branches, "
     "some dark green visible underneath. Winter/tundra feel. Cold and frosty."),

    # === PUENTES ===
    ("puente_madera",
     "A simple wooden plank bridge: rough-hewn wooden planks laid across two log supports, "
     "rope railings on sides, spans about 2 tiles wide. Primitive but functional. "
     "Isometric view showing the bridge going from near-left to far-right."),

    ("puente_piedra",
     "A small stone arch bridge: curved stone arch over a gap, cobblestone surface, "
     "low stone walls on sides. Simple medieval style. "
     "Isometric view from near-left to far-right."),

    ("puente_cuerda",
     "A rope bridge: two thick ropes with wooden plank walkway hanging between, "
     "rope handrails, swaying slightly. Adventurous and precarious looking. "
     "Isometric view spanning left to right."),

    # === ELEMENTOS DE AGUA ===
    ("cascada",
     "A small waterfall: water flowing down from a rocky ledge, white foam at base, "
     "blue water splashing, wet rocks with moss. Small and scenic."),

    ("estanque",
     "A small pond: circular shallow body of still blue-green water, "
     "lily pads floating, reeds at edges, reflections visible. Peaceful."),

    ("rio_tramo",
     "A section of river/stream: flowing blue water in a narrow channel, "
     "rocks in the stream, slight white water/rapids. Bank with grass on sides."),

    # === FORMACIONES ROCOSAS ===
    ("roca_grande",
     "A large rock formation: big cluster of grey-brown boulders stacked naturally, "
     "moss and lichen patches, impressive and tall. Like a natural landmark."),

    ("roca_plana",
     "A flat stone slab: large flat grey stone on the ground, like a natural platform. "
     "Some cracks visible on surface. Low profile, wide."),

    ("roca_volcanica",
     "Dark volcanic rock: jagged black basalt formation with orange-red glow in cracks, "
     "hot and dangerous looking. Obsidian-like sharp edges."),

    # === OTROS DECORATIVOS ===
    ("tronco_caido",
     "A fallen log: large brown tree trunk lying on the ground, broken bark, "
     "some mushrooms growing on it, moss covered. Decomposing slowly."),

    ("huesos",
     "A pile of animal bones: scattered white/ivory bones on the ground, "
     "a skull, some ribs, leg bones. Remnants of a hunt. Eerie decoration."),

    ("totems",
     "A small carved wooden totem: vertical carved dark wood pole with a tribal face "
     "carved near the top, painted markings (red, white). Cultural tribal marker."),
]


def remove_magenta_and_clean(arr):
    """Chroma key magenta + limpieza residuos + fallback checkerboard."""
    r = arr[:,:,0].astype(np.float32)
    g = arr[:,:,1].astype(np.float32)
    b = arr[:,:,2].astype(np.float32)
    dist = np.sqrt((r - 255)**2 + g**2 + (b - 255)**2)

    is_bg = dist < 80
    soft = (dist >= 80) & (dist < 110)

    new_alpha = np.full(arr.shape[:2], 255.0, dtype=np.float32)
    new_alpha[is_bg] = 0.0
    if soft.any():
        t = np.clip((dist[soft] - 80) / 30.0, 0, 1)
        t = t * t * (3.0 - 2.0 * t)
        new_alpha[soft] = t * 255.0

    # Limpieza agresiva de residuos magenta
    is_mag = (r > 120) & (b > 120) & (g < 80)
    new_alpha[is_mag] = 0.0

    removed = int(is_bg.sum()) + int(is_mag.sum())

    if removed < 5000:
        # Magenta no funciono, probar checkerboard
        chroma = np.max(arr[:,:,:3].astype(np.float32), axis=2) - np.min(arr[:,:,:3].astype(np.float32), axis=2)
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
        new_alpha = np.where(visited, 0, 255).astype(np.float32)
        removed = int(visited.sum())

    arr[:,:,3] = np.clip(new_alpha, 0, 255).astype(np.uint8)
    return arr, removed


def generate(name, desc, retries=2):
    prompt = f"{STYLE}\n\nObject: {desc}"
    for attempt in range(retries + 1):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=[types.Content(parts=[
                    types.Part.from_bytes(data=REF_BYTES, mime_type="image/png"),
                    types.Part.from_text(text=prompt),
                ])],
                config=types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"]),
            )
            for part in response.candidates[0].content.parts:
                if part.inline_data is not None:
                    img = Image.open(io.BytesIO(part.inline_data.data)).convert("RGBA")
                    if img.size != (256, 256):
                        img = img.resize((256, 256), Image.LANCZOS)
                    arr = np.array(img)
                    arr, removed = remove_magenta_and_clean(arr)
                    Image.fromarray(arr).save(os.path.join(OBJECTS_DIR, f"{name}.png"), "PNG")
                    print(f"  + {name}.png (bg: {removed:,} px)")
                    return True
            print(f"  ! sin imagen (intento {attempt+1})")
        except Exception as e:
            err = str(e)
            if "429" in err or "RESOURCE_EXHAUSTED" in err:
                wait = 15 * (attempt + 1)
                print(f"  ! rate limited, {wait}s...")
                time.sleep(wait)
            else:
                print(f"  ! error: {err[:150]}")
                if attempt < retries: time.sleep(5)
    return False


def main():
    print(f"Generador de Objetos Extra - Gemini 3 Pro")
    print(f"Output: {OBJECTS_DIR}")
    print(f"Objetos: {len(OBJECTS)}")
    print("=" * 50)

    ok, fail = 0, 0
    for i, (name, desc) in enumerate(OBJECTS):
        print(f"\n[{i+1}/{len(OBJECTS)}] {name}")
        if generate(name, desc):
            ok += 1
        else:
            fail += 1
        if i < len(OBJECTS) - 1:
            time.sleep(3)

    print(f"\n{'='*50}")
    print(f"Completado: {ok} OK, {fail} fallidos")


if __name__ == "__main__":
    main()
