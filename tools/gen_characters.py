#!/usr/bin/env python3
"""
Genera sprites de individuos para la simulacion.
2 sexos x 3 tribus x 5 edades x 2 direcciones x 3 frames = 180 sprites mortales
+ 3 tribus x 2 direcciones x 3 frames = 18 sprites inmortales
Total: 198 sprites

Usa la imagen de referencia para mantener estilo consistente.
Fondo magenta para chroma key limpio.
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
ASSETS_DIR = os.path.join(ROOT, "src", "assets")
MODEL = "gemini-3-pro-image-preview"

client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
)

# Referencia de estilo
REF_PATH = os.path.join(ROOT, "scripts", "Personajes",
                        "individuo_m_tribu_verde_decline_frontal_frame01.png")
ref_buf = io.BytesIO()
Image.open(REF_PATH).save(ref_buf, format="PNG")
REF_BYTES = ref_buf.getvalue()

STYLE = (
    "Chibi/super-deformed game character sprite, same art style as the reference image. "
    "Hand-drawn cartoon style with visible dark outlines, warm earthy colors. "
    "Tribal/primitive civilization aesthetic. Character standing on SOLID BRIGHT MAGENTA (#FF00FF) background. "
    "Full body visible, centered in frame. 256x256 pixels."
)

TRIBE_CLOTHES = {
    "roja": "red-dyed leather and cloth garments, red face paint markings, red feathers in hair",
    "azul": "blue-dyed leather and cloth garments, blue tribal tattoos, blue beads/shells",
    "verde": "green leaf and vine garments, green body paint, plant-fiber accessories",
}

TRIBE_SKIN = {
    "roja": "warm tanned skin",
    "azul": "olive/medium skin tone",
    "verde": "light brown skin",
}

AGE_DESC = {
    "growth": ("a small CHILD (toddler/young child), about 40% the height of an adult, "
               "chubby proportions, big curious eyes, messy short hair, very small"),
    "maturation": ("a TEENAGER/ADOLESCENT, about 70% adult height, slim/lanky build, "
                   "youthful face, medium-length hair"),
    "fullness": ("a PRIME ADULT, full height, strong/fit build, confident posture, "
                 "well-groomed hair, peak physical condition"),
    "decline": ("a MIDDLE-AGED/ELDER person, same height as adult but slightly hunched, "
                "grey-streaked hair, wrinkles, worn but wise appearance, a bit thinner"),
    "extinction": ("a VERY OLD/FRAIL person, shorter/hunched over, completely white/grey hair, "
                   "very thin, wrinkled skin, walking with difficulty, fragile looking"),
}

SEX_DESC = {
    "m": "MALE character, broader shoulders, angular jaw, short to medium hair, muscular build",
    "f": "FEMALE character, narrower shoulders, softer features, longer hair, slimmer build",
}

DIR_DESC = {
    "frontal": "facing TOWARD the camera (front view), looking at the viewer",
    "trasera": "facing AWAY from the camera (back view), showing their back",
}

FRAME_DESC = {
    0: "standing still, neutral pose, feet together",
    1: "mid-walk pose, left foot forward, slight lean",
    2: "mid-walk pose, right foot forward, slight lean (mirror of frame01)",
}


def remove_magenta(arr):
    """Chroma key magenta + cleanup."""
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

    # Residuos magenta agresivos
    is_mag = (r > 120) & (b > 120) & (g < 80)
    new_alpha[is_mag] = 0.0

    removed = int(is_bg.sum())

    if removed < 5000:
        # Fallback checkerboard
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
        dirs8 = [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]
        while queue:
            cy, cx = queue.popleft()
            for dy, dx in dirs8:
                ny, nx = cy+dy, cx+dx
                if 0<=ny<h and 0<=nx<w and not visited[ny,nx] and is_gray[ny,nx]:
                    visited[ny,nx] = True
                    queue.append((ny,nx))
        new_alpha = np.where(visited, 0, 255).astype(np.float32)
        removed = int(visited.sum())

    arr[:,:,3] = np.clip(new_alpha, 0, 255).astype(np.uint8)
    return arr, removed


def generate_character(name, prompt_text, out_dir, retries=2):
    """Genera un sprite de personaje."""
    for attempt in range(retries + 1):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=[types.Content(parts=[
                    types.Part.from_bytes(data=REF_BYTES, mime_type="image/png"),
                    types.Part.from_text(text=prompt_text),
                ])],
                config=types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"]),
            )
            for part in response.candidates[0].content.parts:
                if part.inline_data is not None:
                    img = Image.open(io.BytesIO(part.inline_data.data)).convert("RGBA")
                    if img.size != (256, 256):
                        img = img.resize((256, 256), Image.LANCZOS)
                    arr = np.array(img)
                    arr, _ = remove_magenta(arr)
                    Image.fromarray(arr).save(os.path.join(out_dir, f"{name}.png"), "PNG")
                    return True
            print(f"    ! sin imagen (intento {attempt+1})")
        except Exception as e:
            err = str(e)
            if "429" in err or "RESOURCE_EXHAUSTED" in err:
                wait = 20 * (attempt + 1)
                print(f"    ! rate limited, {wait}s...")
                time.sleep(wait)
            else:
                print(f"    ! error: {err[:120]}")
                if attempt < retries:
                    time.sleep(5)
    return False


def build_prompt(sex, tribe, age, direction, frame):
    """Construye el prompt completo para un personaje."""
    parts = [STYLE]
    parts.append(f"Character: {SEX_DESC[sex]}")
    parts.append(f"Tribe clothing: {TRIBE_CLOTHES[tribe]}")
    parts.append(f"Skin: {TRIBE_SKIN[tribe]}")
    parts.append(f"Age/stage: {AGE_DESC[age]}")
    parts.append(f"View: {DIR_DESC[direction]}")
    parts.append(f"Pose: {FRAME_DESC[frame]}")
    return "\n".join(parts)


def main():
    # Crear directorios
    for d in ("individuos_m", "individuos_f", "inmortals"):
        os.makedirs(os.path.join(ASSETS_DIR, d), exist_ok=True)

    sexes = ["m", "f"]
    tribes = ["roja", "azul", "verde"]
    ages = ["growth", "maturation", "fullness", "decline", "extinction"]
    directions = ["frontal", "trasera"]
    frames = [0, 1, 2]

    # Calcular total
    mortal_count = len(sexes) * len(tribes) * len(ages) * len(directions) * len(frames)
    immortal_count = len(tribes) * len(directions) * len(frames)
    total = mortal_count + immortal_count

    print(f"Generador de Personajes - Gemini 3 Pro")
    print(f"  Mortales: {mortal_count} ({len(sexes)}s x {len(tribes)}t x {len(ages)}a x {len(directions)}d x {len(frames)}f)")
    print(f"  Inmortales: {immortal_count}")
    print(f"  Total: {total}")
    print("=" * 50)

    ok, fail, skip = 0, 0, 0
    count = 0

    # --- MORTALES ---
    for sex in sexes:
        prefix = "individuo_m" if sex == "m" else "individuo_f"
        out_dir = os.path.join(ASSETS_DIR, f"individuos_{sex}")

        for tribe in tribes:
            for age in ages:
                for direction in directions:
                    for frame in frames:
                        count += 1
                        name = f"{prefix}_tribu_{tribe}_{age}_{direction}_frame{frame:02d}"
                        path = os.path.join(out_dir, f"{name}.png")

                        # Skip si ya existe
                        if os.path.exists(path):
                            skip += 1
                            continue

                        print(f"[{count}/{total}] {name}")
                        prompt = build_prompt(sex, tribe, age, direction, frame)

                        if generate_character(name, prompt, out_dir):
                            print(f"    + OK")
                            ok += 1
                        else:
                            print(f"    X FAIL")
                            fail += 1

                        time.sleep(2)

    # --- INMORTALES ---
    for tribe in tribes:
        out_dir = os.path.join(ASSETS_DIR, "inmortals")
        for direction in directions:
            for frame in frames:
                count += 1
                name = f"inmortal_tribu_{tribe}_{direction}_frame{frame:02d}"
                path = os.path.join(out_dir, f"{name}.png")

                if os.path.exists(path):
                    skip += 1
                    continue

                print(f"[{count}/{total}] {name}")
                prompt = (
                    f"{STYLE}\n"
                    f"Character: An IMMORTAL being, ethereal and mysterious. "
                    f"Looks like a prime adult but with an ageless, otherworldly quality. "
                    f"Glowing subtle aura, piercing eyes, perfect features. "
                    f"Slightly taller than normal humans.\n"
                    f"Tribe clothing: {TRIBE_CLOTHES[tribe]} but more ornate/regal\n"
                    f"View: {DIR_DESC[direction]}\n"
                    f"Pose: {FRAME_DESC[frame]}"
                )

                if generate_character(name, prompt, out_dir):
                    print(f"    + OK")
                    ok += 1
                else:
                    print(f"    X FAIL")
                    fail += 1

                time.sleep(2)

    print(f"\n{'='*50}")
    print(f"Completado: {ok} generados, {skip} ya existian, {fail} fallidos")


if __name__ == "__main__":
    main()
