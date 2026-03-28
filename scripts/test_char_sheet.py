"""Generate a single test character sprite sheet to validate format."""
import os
from pathlib import Path
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
bruno_dir = Path("H:/Mi unidad/Inmortals/sprites/Sprites Bruno")

def load_ref(name):
    with open(bruno_dir / name, "rb") as f:
        return types.Part.from_bytes(data=f.read(), mime_type="image/png")

refs = [
    "Characters (red):", load_ref("Tribu rojo.png"),
    "Characters (blue):", load_ref("Tribu azul.png"),
    "Characters (green):", load_ref("Tribu verde.png"),
    "Trees:", load_ref("Árbol.png"),
    "Nature:", load_ref("Rocas, rios, árboles.png"),
    "Buildings:", load_ref("1.Casas.png"),
]

prompt = """Generate a character sprite sheet with 6 sprites arranged in a 2-row x 3-column grid.

STYLE: Match the reference character sprites exactly. CHIBI style (big head, small body). Painterly, muted natural colors.
PERSPECTIVE: Gentle isometric view (~25 degrees from top-down).

CHARACTER: A primitive tribal male, full adult, peak physical form, strong and capable looking.
CLOTHING: red and warm-toned tribal clothing with red headband and earthy leather details.

LAYOUT (2 rows x 3 columns):
- TOP ROW (frontal/facing camera - we see their face): 3 walk cycle frames: (1) right leg forward mid-step, (2) both legs together standing idle, (3) left leg forward mid-step
- BOTTOM ROW (back view/facing away - we see their back): 3 walk cycle frames: (1) right leg forward mid-step, (2) both legs together standing idle, (3) left leg forward mid-step

IMPORTANT:
- All 6 sprites must be the SAME character with CONSISTENT appearance
- Each sprite on transparent background, clearly separated
- Each cell roughly 200x250 pixels
- Walk poses should show clear leg movement difference between frames"""

contents = ["Study these references closely:"] + refs + [prompt]
response = client.models.generate_content(
    model="gemini-3-pro-image-preview",
    contents=contents,
    config=types.GenerateContentConfig(response_modalities=["image", "text"]),
)

out = Path("H:/Mi unidad/Inmortals/simulation/test_char_sheet.png")
for part in response.candidates[0].content.parts:
    if part.inline_data is not None:
        with open(out, "wb") as f:
            f.write(part.inline_data.data)
        print(f"Saved: {out} ({len(part.inline_data.data)} bytes)")
    elif part.text:
        print(f"Text: {part.text[:150]}")
print("Done!")
