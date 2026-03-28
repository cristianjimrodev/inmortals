"""Generate a walk cycle mold with proper isometric perspective."""

import os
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


ref_style = load_part(REFERENCE)
ref_tribe = load_part(BRUNO_DIR / "Tribu verde.png")

contents = [
    "Art style reference ONLY (ignore the poses, only copy the art style and shading):",
    ref_style,
    "Tribe color reference:",
    ref_tribe,
    """Generate a sprite sheet of a green-tribe middle-aged male chibi character.
Gray hair in man-bun, green tribal clothing with leaf details.

MATCH the art style, shading, and chibi proportions of the reference EXACTLY.

PERSPECTIVE: ALL sprites must be seen from a gentle ISOMETRIC bird's eye view (~25 degrees from above), like looking down at a miniature. This applies to BOTH the front and back rows. We always see the top of the head slightly.

LAYOUT: 2 rows × 3 columns on transparent background.

=== TOP ROW (WALKING TOWARD THE CAMERA - we see the face) ===
The character is walking to the RIGHT in isometric view. We see them from the front and slightly from above.

COLUMN 1 - RIGHT LEG FORWARD: The character takes a SHORT, MODERATE step to the right. Right leg is forward, left leg is behind. Arms swing naturally (left arm forward, right arm back). The stride is NOT too wide - a natural short step.
COLUMN 2 - IDLE/STANDING: Both feet together on the ground, standing still. Arms relaxed at sides. Body upright. Clearly STATIC - no movement at all.
COLUMN 3 - LEFT LEG FORWARD: The character takes a step in the SAME DIRECTION (to the right) but now the LEFT leg is forward and the right leg is behind. Arms swap (right arm forward, left arm back). Same stride length as column 1. The character is still walking to the RIGHT, just the OTHER leg is forward now.

=== BOTTOM ROW (WALKING AWAY FROM THE CAMERA - we see the back) ===
EXACTLY the same 3 poses but the character is now FACING AWAY, walking away from us.
We see them from ABOVE and BEHIND - the camera is ABOVE and BEHIND the character.
We should clearly see the TOP OF THE HEAD and the hair bun from above, the shoulders from above, and the back of the clothing. The feet should appear lower/smaller because of the elevated camera angle.
This is the SAME isometric camera angle as the top row, just the character is turned 180 degrees.

COLUMN 1 - RIGHT LEG FORWARD from behind (seen from above)
COLUMN 2 - IDLE/STANDING from behind (seen from above)
COLUMN 3 - LEFT LEG FORWARD from behind (seen from above)

CRITICAL:
- ISOMETRIC perspective on ALL 6 sprites - the camera is ALWAYS looking DOWN at about 25 degrees
- In the BACK VIEW we must clearly see the TOP of the head/hair, NOT a flat straight-on back view
- The character always faces the SAME direction (to the right) in all walking frames
- Column 1 and column 3: SAME walking direction, DIFFERENT leg forward. The stride should be SHORT and NATURAL, not exaggerated
- Column 2: clearly STANDING STILL, legs together
- Top row = front isometric view, bottom row = back isometric view (same camera height, character rotated)""",
]

response = client.models.generate_content(
    model=MODEL,
    contents=contents,
    config=types.GenerateContentConfig(response_modalities=["image", "text"]),
)

out_path = OUTPUT_DIR / "MOLD_v2.png"
for part in response.candidates[0].content.parts:
    if part.inline_data is not None:
        with open(out_path, "wb") as f:
            f.write(part.inline_data.data)
        print(f"Saved: {out_path} ({len(part.inline_data.data)} bytes)")
    elif part.text:
        print(f"Text: {part.text[:200]}")
print("Done!")
