"""Generate test image v2 - using Bruno sprites as style reference with Gemini 3 Pro."""

import os
from pathlib import Path
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

bruno_dir = Path("H:/Mi unidad/Inmortals/sprites/Sprites Bruno")


def load_image_part(path):
    with open(path, "rb") as f:
        data = f.read()
    return types.Part.from_bytes(data=data, mime_type="image/png")


# Load ALL Bruno reference images
ref_tribu_rojo = load_image_part(bruno_dir / "Tribu rojo.png")
ref_tribu_azul = load_image_part(bruno_dir / "Tribu azul.png")
ref_tribu_verde = load_image_part(bruno_dir / "Tribu verde.png")
ref_casas1 = load_image_part(bruno_dir / "1.Casas.png")
ref_casas2 = load_image_part(bruno_dir / "2. Casas.png")
ref_arboles = load_image_part(bruno_dir / "Árbol.png")
ref_rocas = load_image_part(bruno_dir / "Rocas, rios, árboles.png")
ref_puentes = load_image_part(bruno_dir / "Puentes.png")
ref_otros = load_image_part(bruno_dir / "Otros.png")
ref_eco = load_image_part(bruno_dir / "Elementos Eco.png")

contents = [
    "Study these reference sprite sheets carefully. I want you to match this art style:",
    "REFERENCE - Red tribe characters:",
    ref_tribu_rojo,
    "REFERENCE - Blue tribe characters:",
    ref_tribu_azul,
    "REFERENCE - Green tribe characters:",
    ref_tribu_verde,
    "REFERENCE - Houses/buildings sheet 1:",
    ref_casas1,
    "REFERENCE - Houses/buildings sheet 2:",
    ref_casas2,
    "REFERENCE - Trees:",
    ref_arboles,
    "REFERENCE - Rocks, rivers, nature:",
    ref_rocas,
    "REFERENCE - Bridges and paths:",
    ref_puentes,
    "REFERENCE - Other structures:",
    ref_otros,
    "REFERENCE - Eco elements:",
    ref_eco,
    """Now generate a NEW image of a primitive tribal village scene for a civilization simulation game.

STYLE INSTRUCTIONS:
- Match the illustration quality, shading, and detail level of the reference sprites above
- Characters MUST be CHIBI style: big heads, small bodies, cute proportions, exactly like the reference character sprites
- Use a LESS SATURATED, more natural/muted color palette: soft greens, gentle earth tones, subtle warm tones. NOT overly vibrant or neon.
- High detail on characters: visible clothing textures, hair details, facial features, items they carry

PERSPECTIVE:
- Almost top-down bird's eye view (20-25 degree tilt only)
- More overhead/cenital than typical isometric games
- Like looking down at a miniature diorama from almost directly above
- Similar to traditional Japanese Rakuchu Rakugai-zu screen paintings

SCENE CONTENT:
- 2 thatched round huts and 1 wooden shelter (PRIMITIVE, tribal - NOT modern houses)
- A central campfire with smoke wisps
- 4-5 tribal figures in red clothing doing activities (gathering wood, talking, tending fire, carrying baskets)
- 3-4 large detailed trees (matching the reference tree style but more saturated)
- Rocky outcrops and bushes (matching the reference nature style)
- A small stream with stepping stones
- Grass patches and worn dirt paths between structures

Transparent/white background around the scene. Game-ready sprite quality.""",
]

response = client.models.generate_content(
    model="gemini-3-pro-image-preview",
    contents=contents,
    config=types.GenerateContentConfig(
        response_modalities=["image", "text"],
    ),
)

output_path = os.path.join(os.path.dirname(__file__), "..", "test_style_preview_v3.png")
for part in response.candidates[0].content.parts:
    if part.inline_data is not None:
        img_bytes = part.inline_data.data
        with open(output_path, "wb") as f:
            f.write(img_bytes)
        print(f"Image saved to: {os.path.abspath(output_path)}")
        print(f"Size: {len(img_bytes)} bytes")
    elif part.text is not None:
        print(f"Text: {part.text[:300]}")

print("Done!")
