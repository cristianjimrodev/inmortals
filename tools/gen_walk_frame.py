"""Genera frame03 pidiendo a Gemini que reduzca la zancada de frame04."""
import os, io, numpy as np
from collections import deque
from PIL import Image
from google import genai
from google.genai import types

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = "gemini-3-pro-image-preview"
BASE = os.path.join(ROOT, "src", "assets", "individuos_m",
                    "azul", "decline", "frontal-right")

client = genai.Client(
    api_key=os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
)

def load_ref(name):
    buf = io.BytesIO()
    Image.open(os.path.join(BASE, name)).save(buf, format="PNG")
    return buf.getvalue()

F00 = load_ref("frame00.png")
F01 = load_ref("frame01.png")
F04 = load_ref("frame04.png")

def clean_bg(arr):
    r, g, b = arr[:,:,0].astype(np.float32), arr[:,:,1].astype(np.float32), arr[:,:,2].astype(np.float32)
    dist = np.sqrt((r-255)**2 + g**2 + (b-255)**2)
    is_bg = dist < 80
    soft = (dist >= 80) & (dist < 110)
    is_mag = (r > 120) & (b > 120) & (g < 80)
    alpha = np.full(arr.shape[:2], 255.0, dtype=np.float32)
    alpha[is_bg] = 0.0
    alpha[is_mag] = 0.0
    if soft.any():
        t = np.clip((dist[soft]-80)/30.0, 0, 1)
        alpha[soft] = t*t*(3.0-2.0*t) * 255.0
    if int(is_bg.sum()) < 5000:
        chroma = np.max(arr[:,:,:3].astype(np.float32), axis=2) - np.min(arr[:,:,:3].astype(np.float32), axis=2)
        is_gray = chroma < 4
        h, w = is_gray.shape
        visited = np.zeros((h,w), dtype=bool)
        queue = deque()
        for x in range(w):
            for ye in [0,h-1]:
                if is_gray[ye,x]: visited[ye,x]=True; queue.append((ye,x))
        for y in range(1,h-1):
            for xe in [0,w-1]:
                if is_gray[y,xe]: visited[y,xe]=True; queue.append((y,xe))
        dirs=[(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]
        while queue:
            cy,cx=queue.popleft()
            for dy,dx in dirs:
                ny,nx=cy+dy,cx+dx
                if 0<=ny<h and 0<=nx<w and not visited[ny,nx] and is_gray[ny,nx]:
                    visited[ny,nx]=True; queue.append((ny,nx))
        alpha = np.where(visited, 0, 255).astype(np.float32)
    arr[:,:,3] = np.clip(alpha, 0, 255).astype(np.uint8)
    return arr

prompt = (
    "I'm showing you 3 images of the SAME character:\n"
    "Image 1 = standing still, feet together\n"
    "Image 2 = WALKING: the foot on the LEFT side of the image is clearly AHEAD of the other foot\n"
    "Image 3 = WALKING: the foot on the RIGHT side of the image is far ahead (big stride)\n\n"
    "Create a NEW walking pose:\n"
    "- The foot on the RIGHT side of the image must be AHEAD, stepped forward\n"
    "- The foot on the LEFT side of the image must be BEHIND, stepped backward\n"
    "- There must be VISIBLE GAP between the two feet, one clearly in front of the other\n"
    "- The stride should be MODERATE - bigger than Image 1, smaller than Image 3\n"
    "- Like Image 2 but MIRRORED (opposite leg forward)\n\n"
    "DO NOT make the character stand still. The feet must NOT be side by side. "
    "One foot FORWARD, one foot BACKWARD, with clear separation.\n\n"
    "SOLID BRIGHT MAGENTA (#FF00FF) background. 256x256 pixels.\n"
    "Same character, outfit, colors, style, proportions, face."
)

print("Generando frame03 (zancada corta, pierna opuesta a frame01)...")

response = client.models.generate_content(
    model=MODEL,
    contents=[types.Content(parts=[
        types.Part.from_bytes(data=F00, mime_type="image/png"),
        types.Part.from_bytes(data=F01, mime_type="image/png"),
        types.Part.from_bytes(data=F04, mime_type="image/png"),
        types.Part.from_text(text=prompt),
    ])],
    config=types.GenerateContentConfig(response_modalities=["IMAGE", "TEXT"]),
)

for part in response.candidates[0].content.parts:
    if part.inline_data is not None:
        img = Image.open(io.BytesIO(part.inline_data.data)).convert("RGBA")
        if img.size != (256, 256):
            img = img.resize((256, 256), Image.LANCZOS)
        arr = clean_bg(np.array(img))
        Image.fromarray(arr).save(os.path.join(BASE, "frame03.png"), "PNG")
        print("  + frame03.png")
        break
else:
    print("  ! sin imagen")
