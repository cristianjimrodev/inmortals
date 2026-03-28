"""Generate a single character sprite sheet using the approved reference."""

import os
import sys
from pathlib import Path
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = "gemini-3-pro-image-preview"
BRUNO_DIR = Path("H:/Mi unidad/Inmortals/sprites/Sprites Bruno")
OUTPUT_DIR = Path("H:/Mi unidad/Inmortals/simulation/scripts/Personajes")
REFERENCE = OUTPUT_DIR / "char_verde_m_decline.png"


def load_part(path):
    with open(path, "rb") as f:
        return types.Part.from_bytes(data=f.read(), mime_type="image/png")


def generate(tribe, sex, age, description):
    """Generate one sheet."""
    filename = f"char_{tribe}_{sex}_{age}.png"
    out_path = OUTPUT_DIR / filename

    ref = load_part(REFERENCE)

    # Load tribe color reference
    bruno_name = {"roja": "Tribu rojo.png", "azul": "Tribu azul.png", "verde": "Tribu verde.png"}
    ref_tribe = load_part(BRUNO_DIR / bruno_name[tribe])

    contents = [
        "THIS is the EXACT style, quality, and layout I need. Copy it precisely:",
        ref,
        "Tribe color reference:",
        ref_tribe,
        f"""Generate a NEW sprite sheet with the EXACT SAME style, layout, spacing, and quality as the reference above.

CHARACTER: {description}

LAYOUT (2 rows × 3 columns, EXACTLY like reference):
- TOP ROW (frontal, facing camera): right leg forward | standing idle | left leg forward
- BOTTOM ROW (back view, facing away): right leg forward | standing idle | left leg forward

RULES:
- EXACT same art style, chibi proportions, painterly shading, muted colors
- All 6 sprites = SAME character, consistent appearance
- Same sprite size and spacing as reference
- Clear leg position differences between walk frames
- Transparent background""",
    ]

    response = client.models.generate_content(
        model=MODEL,
        contents=contents,
        config=types.GenerateContentConfig(response_modalities=["image", "text"]),
    )

    for part in response.candidates[0].content.parts:
        if part.inline_data is not None:
            with open(out_path, "wb") as f:
                f.write(part.inline_data.data)
            print(f"Saved: {out_path}")
            return True
    return False


if __name__ == "__main__":
    tribe = sys.argv[1]  # roja/azul/verde
    sex = sys.argv[2]    # m/f
    age = sys.argv[3]    # growth/maturation/fullness/decline/extinction
    desc = sys.argv[4]   # character description

    generate(tribe, sex, age, desc)
