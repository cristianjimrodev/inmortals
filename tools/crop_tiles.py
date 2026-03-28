#!/usr/bin/env python3
"""
Tile Crop & Clean
=================
1. Copia de seguridad en src/assets/tiles_backup/
2. Para cada tile ORIGINAL (no variantes _g*_):
   a. Detecta fondo gris horneado via BFS desde el borde (chroma < 5)
   b. Si > 30% del tile seria removido, asume que es contenido real y solo resize
   c. Convierte gris a alfa real con transicion suave
   d. Centra contenido en canvas cuadrado
   e. Redimensiona a 256x256
3. Elimina variantes _g*_ viejas
4. Re-genera variantes desde originales limpios (preservando alfa)

USO: python tools/crop_tiles.py [--dry-run]
"""
import os
import sys
import shutil
from collections import deque

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_DIR = os.path.join(ROOT, "src", "assets", "tiles")
BACKUP_DIR = os.path.join(ROOT, "src", "assets", "tiles_backup")

TARGET_SIZE = 256

# Umbral de croma ESTRICTO para fondo gris.
# Solo pixeles MUY neutros (R~=G~=B) se consideran fondo.
# Piedra (chroma ~8-12), hielo (chroma ~10-16) NO se tocan.
CHROMA_THRESHOLD = 5

# Ancho de transicion suave en el borde fondo<->contenido
TRANSITION_WIDTH = 5

# Si mas del 30% del tile se detecta como fondo, probablemente
# es contenido real de baja saturacion -> no limpiar, solo resize.
MAX_BG_FRACTION = 0.30


def compute_chroma(arr_rgb):
    """Croma = max(R,G,B) - min(R,G,B). Gris puro = 0."""
    r = arr_rgb[:, :, 0].astype(np.float32)
    g = arr_rgb[:, :, 1].astype(np.float32)
    b = arr_rgb[:, :, 2].astype(np.float32)
    return np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)


def flood_fill_from_border(gray_mask):
    """BFS 8-conectado desde borde a traves de pixeles grises.
    Retorna mascara de fondo (grises conectados al borde).
    Grises interiores no conectados NO se marcan."""
    h, w = gray_mask.shape
    visited = np.zeros((h, w), dtype=bool)
    queue = deque()

    # Semillas: pixeles grises en el borde
    for x in range(w):
        if gray_mask[0, x]:
            visited[0, x] = True
            queue.append((0, x))
        if gray_mask[h - 1, x]:
            visited[h - 1, x] = True
            queue.append((h - 1, x))
    for y in range(1, h - 1):
        if gray_mask[y, 0]:
            visited[y, 0] = True
            queue.append((y, 0))
        if gray_mask[y, w - 1]:
            visited[y, w - 1] = True
            queue.append((y, w - 1))

    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1),
            (-1, -1), (-1, 1), (1, -1), (1, 1)]
    while queue:
        cy, cx = queue.popleft()
        for dy, dx in dirs:
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and gray_mask[ny, nx]:
                visited[ny, nx] = True
                queue.append((ny, nx))

    return visited


def distance_from_mask(mask, max_dist):
    """Distancia BFS 4-conectado desde pixeles en mask. Eficiente."""
    h, w = mask.shape
    dist = np.full((h, w), max_dist + 1, dtype=np.int32)
    queue = deque()

    ys, xs = np.where(mask)
    for y, x in zip(ys, xs):
        dist[y, x] = 0
        queue.append((y, x))

    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    while queue:
        cy, cx = queue.popleft()
        cd = dist[cy, cx]
        if cd >= max_dist:
            continue
        for dy, dx in dirs:
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and dist[ny, nx] > cd + 1:
                dist[ny, nx] = cd + 1
                queue.append((ny, nx))

    return dist


def process_tile(arr):
    """Detecta fondo gris horneado y lo convierte en transparencia.

    Retorna (array_procesado, n_pixels_removidos).
    Si se supera MAX_BG_FRACTION, retorna el original sin cambios.
    """
    h, w = arr.shape[:2]
    total = h * w
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3].copy()

    chroma = compute_chroma(rgb)
    is_gray = chroma < CHROMA_THRESHOLD

    # Flood fill desde borde
    bg_mask = flood_fill_from_border(is_gray)
    bg_count = int(bg_mask.sum())

    if bg_count == 0:
        return arr.copy(), 0

    bg_fraction = bg_count / total

    # Seguridad: si demasiado se detecta como fondo, no tocar
    if bg_fraction > MAX_BG_FRACTION:
        return arr.copy(), 0

    # Distancia desde el fondo para transicion suave
    dist = distance_from_mask(bg_mask, TRANSITION_WIDTH + 1)

    # Alfa: fondo=0, transicion=gradiente, contenido=original
    new_alpha = np.where(bg_mask, 0, alpha).astype(np.float32)

    # Transicion suave en pixeles de contenido cercanos al fondo
    trans = (~bg_mask) & (dist <= TRANSITION_WIDTH) & (dist > 0)
    if trans.any():
        t = dist[trans].astype(np.float32) / TRANSITION_WIDTH
        t = t * t * (3.0 - 2.0 * t)  # ease cubico
        new_alpha[trans] = t * alpha[trans]

    result = arr.copy()
    result[:, :, 3] = np.clip(new_alpha, 0, 255).astype(np.uint8)

    return result, bg_count


def find_content_bbox(arr, threshold=10):
    """Bounding box del contenido con alfa > threshold."""
    alpha = arr[:, :, 3]
    rows = np.any(alpha > threshold, axis=1)
    cols = np.any(alpha > threshold, axis=0)

    if not rows.any() or not cols.any():
        return 0, 0, arr.shape[1], arr.shape[0]

    y1 = int(np.where(rows)[0][0])
    y2 = int(np.where(rows)[0][-1]) + 1
    x1 = int(np.where(cols)[0][0])
    x2 = int(np.where(cols)[0][-1]) + 1
    return x1, y1, x2, y2


def crop_center_resize(arr, target):
    """Recorta a contenido, centra en canvas cuadrado, redimensiona."""
    x1, y1, x2, y2 = find_content_bbox(arr)
    content = arr[y1:y2, x1:x2]
    ch, cw = content.shape[:2]

    if ch == 0 or cw == 0:
        return np.zeros((target, target, 4), dtype=np.uint8)

    # Canvas cuadrado, contenido centrado
    side = max(ch, cw)
    canvas = np.zeros((side, side, 4), dtype=np.uint8)
    oy = (side - ch) // 2
    ox = (side - cw) // 2
    canvas[oy:oy + ch, ox:ox + cw] = content

    img = Image.fromarray(canvas)
    return np.array(img.resize((target, target), Image.LANCZOS))


def just_resize(arr, target):
    """Solo redimensiona a target x target (para tiles sin fondo gris)."""
    img = Image.fromarray(arr)
    return np.array(img.resize((target, target), Image.LANCZOS))


def ensure_backup():
    """Backup completo de todos los tiles."""
    if os.path.exists(BACKUP_DIR):
        print(f"  Backup ya existe en {BACKUP_DIR}")
        return True

    os.makedirs(BACKUP_DIR, exist_ok=True)
    count = 0
    for f in os.listdir(TILES_DIR):
        if f.endswith(".png"):
            shutil.copy2(
                os.path.join(TILES_DIR, f),
                os.path.join(BACKUP_DIR, f),
            )
            count += 1
    print(f"  Backup de {count} tiles en {BACKUP_DIR}")
    return True


def is_generated_variant(name):
    """True si es una variante generada (_g{N}_v{N})."""
    return "_g" in name and "_v" in name


def main():
    dry_run = "--dry-run" in sys.argv

    print("Tile Crop & Clean")
    print(f"  Target: {TARGET_SIZE}x{TARGET_SIZE}")
    print(f"  Chroma threshold: {CHROMA_THRESHOLD}")
    print(f"  Safety limit: max {MAX_BG_FRACTION:.0%} removal")
    print(f"  Transition: {TRANSITION_WIDTH}px")
    if dry_run:
        print("  ** DRY RUN **")
    print()

    # ── Paso 1: Backup ──
    print("[1/4] Backup...")
    if not dry_run:
        ensure_backup()
    else:
        print("  (skipped)")

    # ── Paso 2: Listar tiles ──
    all_files = sorted(f[:-4] for f in os.listdir(TILES_DIR)
                       if f.endswith(".png") and f != "desktop.ini")
    originals = [n for n in all_files if not is_generated_variant(n)]
    variants = [n for n in all_files if is_generated_variant(n)]

    print(f"\n[2/4] Procesando {len(originals)} tiles originales "
          f"(ignorando {len(variants)} variantes _g*_)...")

    stats = {"cleaned": 0, "safety_skip": 0, "resized": 0, "errors": 0}

    for name in originals:
        path = os.path.join(TILES_DIR, f"{name}.png")
        try:
            img = Image.open(path).convert("RGBA")
            arr = np.array(img)
            h, w = arr.shape[:2]
            total = h * w

            # Detectar y limpiar fondo gris
            processed, bg_removed = process_tile(arr)

            if bg_removed > 100:
                pct = bg_removed / total * 100
                final = crop_center_resize(processed, TARGET_SIZE)
                status = f"limpio ({bg_removed:,} px = {pct:.1f}% fondo removido)"
                stats["cleaned"] += 1
            elif bg_removed == 0 and (h != TARGET_SIZE or w != TARGET_SIZE):
                # Chroma check flageo mucho -> safety skip, o simplemente no hay gris
                chroma = compute_chroma(arr[:, :, :3])
                gray_border = (chroma < CHROMA_THRESHOLD)
                bg_try = flood_fill_from_border(gray_border)
                total_bg = int(bg_try.sum())
                if total_bg > total * MAX_BG_FRACTION:
                    final = just_resize(arr, TARGET_SIZE)
                    status = f"skip limpieza ({total_bg / total:.0%} excede limite), resize {w}x{h}"
                    stats["safety_skip"] += 1
                else:
                    final = just_resize(arr, TARGET_SIZE)
                    status = f"resize {w}x{h} -> {TARGET_SIZE}x{TARGET_SIZE}"
                    stats["resized"] += 1
            else:
                final = just_resize(arr, TARGET_SIZE)
                status = f"resize {w}x{h} -> {TARGET_SIZE}x{TARGET_SIZE}"
                stats["resized"] += 1

            if not dry_run:
                Image.fromarray(final).save(path, "PNG")

            print(f"  {name:<40} {status}")

        except Exception as e:
            print(f"  {name:<40} ERROR: {e}")
            stats["errors"] += 1

    print(f"\n  Limpiados: {stats['cleaned']}")
    print(f"  Safety skip: {stats['safety_skip']}")
    print(f"  Solo resize: {stats['resized']}")
    print(f"  Errores: {stats['errors']}")

    # ── Paso 3: Eliminar variantes viejas ──
    if not dry_run:
        print(f"\n[3/4] Eliminando {len(variants)} variantes viejas...")
        for name in variants:
            os.remove(os.path.join(TILES_DIR, f"{name}.png"))
    else:
        print(f"\n[3/4] Eliminacion de variantes (skipped)")

    # ── Paso 4: Re-generar variantes ──
    if not dry_run:
        print(f"\n[4/4] Re-generando variantes desde originales limpios...")
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        from generate_tiles import main as gen_main
        gen_main()
    else:
        print(f"\n[4/4] Re-generacion (skipped)")

    print(f"\nCompletado.")


if __name__ == "__main__":
    main()
