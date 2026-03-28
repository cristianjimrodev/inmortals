"""Generate a test image with Gemini to validate the art style."""

import os
from google import genai
from google.genai import types

client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

prompt = """Generate a single game sprite sheet test image showing a small primitive tribal village scene
from a gentle bird's-eye view perspective (similar to traditional Japanese Rakuchu Rakugai-zu screen paintings
like teamLab's "The World of Irreversible Change" - a soft top-down angle, NOT a steep isometric view).

The style should be:
- Slightly realistic watercolor/painterly illustration (NOT pixel art, NOT cartoony)
- Warm, natural color palette with earth tones, greens, and soft lighting
- Detailed but clean enough for game sprites
- Primitive civilization theme: thatched huts, wooden shelters, campfires, stone paths
- Small human figures in tribal clothing (one tribe in red tones, visible from above)
- Natural elements: large oak trees, bushes, rocks, a small stream
- The perspective should be a gentle tilt (about 30-35 degrees from top-down), NOT the typical 45-degree isometric

Show a cohesive village scene with 2-3 small huts, a few trees, some rocks, a campfire,
and 3-4 small tribal figures going about their daily lives.
The image should look like it could be from a civilization simulation game.
White/transparent background around the scene elements."""

# Try imagen-4.0 first
try:
    response = client.models.generate_images(
        model="imagen-4.0-generate-001",
        prompt=prompt,
        config=types.GenerateImagesConfig(
            number_of_images=1,
            output_mime_type="image/png",
        ),
    )
    img_bytes = response.generated_images[0].image.image_bytes
    output_path = os.path.join(os.path.dirname(__file__), "..", "test_style_preview.png")
    with open(output_path, "wb") as f:
        f.write(img_bytes)
    print(f"Image saved to: {os.path.abspath(output_path)}")
    print(f"Size: {len(img_bytes)} bytes")
except Exception as e:
    print(f"imagen-4.0 failed: {e}")
    print("Trying gemini-2.5-flash-image...")
    response = client.models.generate_content(
        model="gemini-2.5-flash-image",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_modalities=["image", "text"],
        ),
    )
    output_path = os.path.join(os.path.dirname(__file__), "..", "test_style_preview.png")
    for part in response.candidates[0].content.parts:
        if part.inline_data is not None:
            img_bytes = part.inline_data.data
            with open(output_path, "wb") as f:
                f.write(img_bytes)
            print(f"Image saved to: {os.path.abspath(output_path)}")
            print(f"Size: {len(img_bytes)} bytes")
        elif part.text is not None:
            print(f"Text: {part.text}")

print("Done!")
