#!/usr/bin/env python3
"""
Limpieza de tiles generados por Gemini.
Convierte el fondo checkerboard horneado (gris neutro) en transparencia real.

Estrategia:
  1. Backup de los tiles actuales
  2. Detectar pixeles de fondo: chroma < 3 (gris perfecto R~=G~=B)
  3. Flood fill desde el borde a traves de esos pixeles
  4. Transicion suave de 4px en el borde contenido/fondo
  5. Mantener posicion original del contenido (no recentrar)
  6. Re-generar variantes
"""
import os
import sys
import shutil
from collections import deque

import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_DIR = os.path.join(ROOT, "src", "assets", "tiles")
BACKUP_DIR = os.path.join(ROOT, "src", "assets", "tiles_backup_gemini")

CHROMA_THRESHOLD = 3      # Solo gris MUY puro (R=G=B +/- 1)
TRANSITION_PX = 4         # Pixeles de transicion suave


def compute_chroma(rgb):
    """Chroma = max(R,G,B) - min(R,G,B). Gris puro = 0."""
    r = rgb[:, :, 0].astype(np.float32)
    g = rgb[:, :, 1].astype(np.float32)
    b = rgb[:, :, 2].astype(np.float32)
    return np.maximum(np.maximum(r, g), b) - np.minimum(np.minimum(r, g), b)


def flood_fill_from_border(mask):
    """BFS 8-conectado desde borde a traves de pixeles en mask."""
    h, w = mask.shape
    visited = np.zeros((h, w), dtype=bool)
    queue = deque()

    # Semillas: borde de la imagen
    for x in range(w):
        if mask[0, x]:
            visited[0, x] = True
            queue.append((0, x))
        if mask[h - 1, x]:
            visited[h - 1, x] = True
            queue.append((h - 1, x))
    for y in range(1, h - 1):
        if mask[y, 0]:
            visited[y, 0] = True
            queue.append((y, 0))
        if mask[y, w - 1]:
            visited[y, w - 1] = True
            queue.append((y, w - 1))

    dirs = [(-1, 0), (1, 0), (0, -1), (0, 1),
            (-1, -1), (-1, 1), (1, -1), (1, 1)]
    while queue:
        cy, cx = queue.popleft()
        for dy, dx in dirs:
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and mask[ny, nx]:
                visited[ny, nx] = True
                queue.append((ny, nx))
    return visited


def distance_transform(mask, max_dist):
    """Distancia BFS desde pixeles en mask."""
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


def clean_tile(arr):
    """Detecta fondo checkerboard y convierte a transparencia.
    Retorna (resultado_RGBA, n_pixeles_removidos)."""
    h, w = arr.shape[:2]
    rgb = arr[:, :, :3]
    chroma = compute_chroma(rgb)

    # Mascara de gris neutro puro
    is_gray = chroma < CHROMA_THRESHOLD

    # Flood fill desde el borde
    bg_mask = flood_fill_from_border(is_gray)
    bg_count = int(bg_mask.sum())

    if bg_count == 0:
        return arr.copy(), 0

    # Distancia desde el fondo para transicion suave
    dist = distance_transform(bg_mask, TRANSITION_PX + 1)

    # Nuevo alfa
    new_alpha = np.full((h, w), 255.0, dtype=np.float32)

    # Fondo = totalmente transparente
    new_alpha[bg_mask] = 0.0

    # Transicion: pixeles de contenido cercanos al fondo
    trans = (~bg_mask) & (dist <= TRANSITION_PX) & (dist > 0)
    if trans.any():
        t = dist[trans].astype(np.float32) / TRANSITION_PX
        t = t * t * (3.0 - 2.0 * t)  # smoothstep
        new_alpha[trans] = t * 255.0

    result = arr.copy()
    result[:, :, 3] = np.clip(new_alpha, 0, 255).astype(np.uint8)
    return result, bg_count


def main():
    dry_run = "--dry-run" in sys.argv
    print("Limpieza de Tiles Gemini -> Transparencia Real")
    print(f"  Chroma threshold: {CHROMA_THRESHOLD}")
    print(f"  Transicion: {TRANSITION_PX}px")
    if dry_run:
        print("  ** DRY RUN **")
    print()

    # Backup
    print("[1/3] Backup...")
    if not dry_run:
        if os.path.exists(BACKUP_DIR):
            print(f"  Backup ya existe en {BACKUP_DIR}")
        else:
            os.makedirs(BACKUP_DIR, exist_ok=True)
            count = 0
            for f in os.listdir(TILES_DIR):
                if f.endswith(".png"):
                    shutil.copy2(
                        os.path.join(TILES_DIR, f),
                        os.path.join(BACKUP_DIR, f),
                    )
                    count += 1
            print(f"  Backup de {count} tiles")
    else:
        print("  (skipped)")

    # Procesar solo tiles base (no variantes _g*_)
    bases = sorted(f[:-4] for f in os.listdir(TILES_DIR)
                   if f.endswith(".png") and "_g" not in f and f != "desktop.ini")

    print(f"\n[2/3] Limpiando {len(bases)} tiles base...")

    stats = {"cleaned": 0, "no_bg": 0, "errors": 0}

    for name in bases:
        path = os.path.join(TILES_DIR, f"{name}.png")
        try:
            img = Image.open(path).convert("RGBA")
            arr = np.array(img)
            h, w = arr.shape[:2]
            total = h * w

            result, bg_count = clean_tile(arr)
            pct = bg_count / total * 100

            if bg_count > 50:
                if not dry_run:
                    Image.fromarray(result).save(path, "PNG")
                print(f"  {name:<30} fondo removido: {bg_count:>6,} px ({pct:.1f}%)")
                stats["cleaned"] += 1
            else:
                print(f"  {name:<30} sin fondo detectado")
                stats["no_bg"] += 1

        except Exception as e:
            print(f"  {name:<30} ERROR: {e}")
            stats["errors"] += 1

    print(f"\n  Limpiados: {stats['cleaned']}, Sin fondo: {stats['no_bg']}, Errores: {stats['errors']}")

    # Re-generar variantes
    if not dry_run and stats["cleaned"] > 0:
        print(f"\n[3/3] Re-generando variantes...")
        # Eliminar variantes viejas
        old_variants = [f for f in os.listdir(TILES_DIR)
                        if f.endswith(".png") and "_g" in f and "_v" in f]
        for f in old_variants:
            os.remove(os.path.join(TILES_DIR, f))
        print(f"  Eliminadas {len(old_variants)} variantes viejas")

        sys.path.insert(0, os.path.join(ROOT, "tools"))
        from generate_tiles import main as gen_main
        gen_main()
    else:
        print(f"\n[3/3] (skipped)")

    print(f"\nCompletado.")


if __name__ == "__main__":
    main()
