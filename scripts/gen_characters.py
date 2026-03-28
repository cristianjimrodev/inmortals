"""Generate character walk cycle sprite sheets using the approved reference."""

import os
import sys
import time
from pathlib import Path
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

MODEL = "gemini-3-pro-image-preview"
BRUNO_DIR = Path("H:/Mi unidad/Inmortals/sprites/Sprites Bruno")
OUTPUT_DIR = Path("H:/Mi unidad/Inmortals/simulation/scripts/Personajes")
OUTPUT_DIR.mkdir(exist_ok=True)

# The approved reference
REFERENCE_PATH = OUTPUT_DIR / "X char_verde_m_decline.png"

TRIBE_COLORS = ["roja", "azul", "verde"]
SEXES = ["m", "f"]
AGES = ["growth", "maturation", "fullness", "decline", "extinction"]

TRIBE_CLOTHING_DESC = {
    "roja": "red and warm-toned tribal clothing with red headband, red/brown leather straps, earthy leather details",
    "azul": "blue and cool-toned tribal clothing with blue face markings, blue fabric/leather with silver-toned accessories",
    "verde": "green and nature-toned tribal clothing with leaf accessories, green fabric with vine/leaf details and brown leather",
}
SEX_DESC = {
    "m": "male, stocky/muscular chibi build, short hair or topknot/man-bun",
    "f": "female, slimmer chibi build, long hair with braids or flowing, slightly smaller",
}
AGE_DESC = {
    "growth": "small child (toddler), very short and small, round chubby face, big curious eyes, about 1/3 adult height, wearing simpler/smaller version of tribal clothing",
    "maturation": "adolescent/teenager, taller than child but not full adult size, lanky proportions, youthful face, about 2/3 adult height",
    "fullness": "full adult in prime, peak physical form, strong and capable, confident posture, full tribal attire with decorations",
    "decline": "middle-aged/older, gray streaks in hair, weathered face, still strong but slightly less tall, experienced look",
    "extinction": "elderly, white/gray hair in thin bun, wrinkled face, small and slightly hunched, may use walking stick, frail but dignified",
}


def load_part(path):
    with open(path, "rb") as f:
        return types.Part.from_bytes(data=f.read(), mime_type="image/png")


def generate_sheet(tribe, sex, age):
    """Generate one character sprite sheet."""
    filename = f"char_{tribe}_{sex}_{age}.png"
    out_path = OUTPUT_DIR / filename

    if out_path.exists():
        print(f"  Skipping {filename} (exists)")
        return True

    # Load references
    ref_approved = load_part(REFERENCE_PATH)
    ref_tribe = load_part(BRUNO_DIR / f"Tribu {'rojo' if tribe == 'roja' else tribe.replace('a','')}.png")

    clothing = TRIBE_CLOTHING_DESC[tribe]
    sex_d = SEX_DESC[sex]
    age_d = AGE_DESC[age]

    contents = [
        "THIS is the EXACT style, quality, and layout I need. Study it carefully:",
        ref_approved,
        "This is a reference for the tribe color palette:",
        ref_tribe,
        f"""Now generate a NEW sprite sheet following the EXACT SAME style, layout, and quality as the reference image above.

THE CHARACTER: A primitive tribal person, {sex_d}.
AGE/STAGE: {age_d}
CLOTHING: {clothing}

LAYOUT - EXACTLY like the reference:
- 6 sprites total, arranged in 2 rows × 3 columns
- TOP ROW (frontal, facing camera, we see their face):
  Column 1: walking pose, RIGHT leg forward mid-step
  Column 2: standing idle, both legs together
  Column 3: walking pose, LEFT leg forward mid-step
- BOTTOM ROW (back view, facing away, we see their back):
  Column 1: walking pose, RIGHT leg forward mid-step
  Column 2: standing idle, both legs together
  Column 3: walking pose, LEFT leg forward mid-step

CRITICAL RULES:
- Match the EXACT art style of the reference: chibi proportions, painterly shading, muted natural colors
- All 6 sprites must be the SAME character, perfectly consistent appearance
- Clear transparent background (checkerboard pattern like the reference)
- Same sprite size and spacing as the reference
- Walking poses must show clear distinct leg positions
- The character should look like they belong in the same primitive civilization game
- DO NOT change the art style, proportions, or shading quality from the reference""",
    ]

    for attempt in range(3):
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
                    with open(out_path, "wb") as f:
                        f.write(part.inline_data.data)
                    print(f"  Saved: {filename} ({len(part.inline_data.data)} bytes)")
                    return True
            print(f"  WARNING: No image in response for {filename}")
            return False
        except Exception as e:
            print(f"  Attempt {attempt+1} failed: {e}")
            if attempt < 2:
                time.sleep(5)
    return False


def generate_immortal(tribe):
    """Generate one immortal sprite sheet."""
    filename = f"immortal_{tribe}.png"
    out_path = OUTPUT_DIR / filename

    if out_path.exists():
        print(f"  Skipping {filename} (exists)")
        return True

    ref_approved = load_part(REFERENCE_PATH)
    ref_tribe = load_part(BRUNO_DIR / f"Tribu {'rojo' if tribe == 'roja' else tribe.replace('a','')}.png")

    clothing = TRIBE_CLOTHING_DESC[tribe]

    contents = [
        "THIS is the EXACT style, quality, and layout I need. Study it carefully:",
        ref_approved,
        "This is a reference for the tribe color palette:",
        ref_tribe,
        f"""Now generate a NEW sprite sheet following the EXACT SAME style, layout, and quality as the reference image above.

THE CHARACTER: An IMMORTAL tribal warrior/sage, full adult form. {clothing}.
This character has a subtle mystical quality - perhaps slightly glowing eyes or a faint golden shimmer, but still looks mostly like a normal tribal member (they hide among mortals). Slightly more ornate/decorated clothing than regular members.

LAYOUT - EXACTLY like the reference:
- 6 sprites total, arranged in 2 rows × 3 columns
- TOP ROW (frontal, facing camera):
  Column 1: walking, RIGHT leg forward
  Column 2: standing idle
  Column 3: walking, LEFT leg forward
- BOTTOM ROW (back view, facing away):
  Column 1: walking, RIGHT leg forward
  Column 2: standing idle
  Column 3: walking, LEFT leg forward

CRITICAL RULES:
- Match the EXACT art style: chibi proportions, painterly shading, muted natural colors
- All 6 sprites must be the SAME character, perfectly consistent
- Clear transparent background
- Same size and spacing as the reference
- DO NOT change the art style from the reference""",
    ]

    for attempt in range(3):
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
                    with open(out_path, "wb") as f:
                        f.write(part.inline_data.data)
                    print(f"  Saved: {filename} ({len(part.inline_data.data)} bytes)")
                    return True
            return False
        except Exception as e:
            print(f"  Attempt {attempt+1} failed: {e}")
            if attempt < 2:
                time.sleep(5)
    return False


def main():
    what = sys.argv[1] if len(sys.argv) > 1 else "all"

    if what in ("all", "mortals"):
        print("=== GENERATING MORTAL CHARACTERS ===")
        for tribe in TRIBE_COLORS:
            for sex in SEXES:
                for age in AGES:
                    print(f"\n[{tribe}/{sex}/{age}]")
                    generate_sheet(tribe, sex, age)
                    time.sleep(1)

    if what in ("all", "immortals"):
        print("\n=== GENERATING IMMORTAL CHARACTERS ===")
        for tribe in TRIBE_COLORS:
            print(f"\n[immortal/{tribe}]")
            generate_immortal(tribe)
            time.sleep(1)

    print("\n=== DONE ===")


if __name__ == "__main__":
    main()
