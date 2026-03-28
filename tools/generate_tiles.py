#!/usr/bin/env python3
"""
Tile Generator for Inmortals Simulation
========================================
Genera variantes de tiles por bioma con sistema de grupos de borde.

Convencion de nombres:
    {bioma}_{geografia}_g{grupo}_v{variante}.png

Grupos de borde (por bioma):
    g0: Tiles originales (backward compatible, no siguen la convencion)
    g1-g3: Variantes geograficas con bordes compatibles dentro del grupo

  - Tiles del MISMO grupo encajan perfectamente (bordes armonizados)
  - Tiles de DIFERENTES grupos NO encajan (limites geograficos visibles)

Uso: python tools/generate_tiles.py
"""

import os
import sys

import numpy as np
from PIL import Image, ImageEnhance

# Ruta de tiles
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TILES_DIR = os.path.join(ROOT, "src", "assets", "tiles")


# ─── Utilidades de imagen ──────────────────────────────────────────


def load(name: str) -> Image.Image | None:
    """Carga un tile PNG como RGBA. Retorna None si no existe."""
    path = os.path.join(TILES_DIR, f"{name}.png")
    if not os.path.exists(path):
        return None
    return Image.open(path).convert("RGBA")


def save(img: Image.Image, name: str):
    """Guarda tile PNG."""
    path = os.path.join(TILES_DIR, f"{name}.png")
    img.save(path, "PNG")
    print(f"  + {name}.png ({img.size[0]}x{img.size[1]})")


def _preserve_alpha(original: Image.Image, modified: Image.Image) -> Image.Image:
    """Restaura el canal alfa del original en la imagen modificada.
    Evita que transformaciones de color corrompan la transparencia."""
    result = modified.convert("RGBA")
    orig_a = original.convert("RGBA").split()[3]
    r, g, b, _ = result.split()
    return Image.merge("RGBA", (r, g, b, orig_a))


def tint(img: Image.Image, color: tuple, opacity: float = 0.15) -> Image.Image:
    """Aplica un tinte de color como overlay, preservando alfa original."""
    rgba = img.convert("RGBA")
    orig_alpha = rgba.split()[3]
    overlay = Image.new("RGBA", img.size, (*color, int(255 * opacity)))
    result = Image.alpha_composite(rgba, overlay)
    # Restaurar alfa original (alpha_composite puede alterarlo)
    r, g, b, _ = result.split()
    return Image.merge("RGBA", (r, g, b, orig_alpha))


def adjust(
    img: Image.Image,
    brightness: float = 1.0,
    contrast: float = 1.0,
    saturation: float = 1.0,
) -> Image.Image:
    """Ajusta brillo, contraste, saturacion. Preserva alfa."""
    rgba = img.convert("RGBA")
    orig_alpha = rgba.split()[3]
    result = rgba
    if brightness != 1.0:
        result = ImageEnhance.Brightness(result).enhance(brightness)
    if contrast != 1.0:
        result = ImageEnhance.Contrast(result).enhance(contrast)
    if saturation != 1.0:
        result = ImageEnhance.Color(result).enhance(saturation)
    # ImageEnhance puede alterar el alfa; restaurar
    r, g, b, _ = result.convert("RGBA").split()
    return Image.merge("RGBA", (r, g, b, orig_alpha))


def blend(a: Image.Image, b: Image.Image, alpha: float = 0.5) -> Image.Image:
    """Mezcla dos imagenes. Preserva alfa del original (a)."""
    a_rgba = a.convert("RGBA")
    orig_alpha = a_rgba.split()[3]
    if a.size != b.size:
        b = b.resize(a.size, Image.LANCZOS)
    result = Image.blend(a_rgba, b.convert("RGBA"), alpha)
    r, g, b_ch, _ = result.split()
    return Image.merge("RGBA", (r, g, b_ch, orig_alpha))


def hflip(img: Image.Image) -> Image.Image:
    """Volteo horizontal."""
    return img.transpose(Image.FLIP_LEFT_RIGHT)


def vflip(img: Image.Image) -> Image.Image:
    """Volteo vertical."""
    return img.transpose(Image.FLIP_TOP_BOTTOM)


# ─── Armonizacion de bordes ───────────────────────────────────────


def _make_edge_mask(w: int, h: int, border: int = None) -> np.ndarray:
    """
    Crea mascara de gradiente: 0.0 en bordes -> 1.0 en centro.
    Usada para armonizar bordes entre tiles del mismo grupo.
    """
    if border is None:
        border = max(6, min(w, h) // 8)

    x_ramp = np.ones(w, dtype=np.float32)
    y_ramp = np.ones(h, dtype=np.float32)

    for i in range(border):
        # Ease cubico para transicion suave
        t = i / border
        t = t * t * (3 - 2 * t)
        x_ramp[i] = t
        x_ramp[w - 1 - i] = t
        y_ramp[i] = t
        y_ramp[h - 1 - i] = t

    # Mascara 2D = minimo de rampa horizontal y vertical
    mask = np.minimum(
        y_ramp[:, np.newaxis].repeat(w, axis=1),
        x_ramp[np.newaxis, :].repeat(h, axis=0),
    )
    return mask


def harmonize(tile: Image.Image, reference: Image.Image, border: int = None) -> Image.Image:
    """
    Armoniza los bordes de 'tile' con los de 'reference'.
    Centro del tile = original, bordes = reference.
    Tiles armonizados con la misma referencia encajan entre si.
    """
    if tile.size != reference.size:
        reference = reference.resize(tile.size, Image.LANCZOS)

    w, h = tile.size
    mask = _make_edge_mask(w, h, border)

    t = np.array(tile).astype(np.float32)
    r = np.array(reference).astype(np.float32)
    m = mask[:, :, np.newaxis]

    # Mezcla: bordes de referencia, interior del tile
    result = r * (1.0 - m) + t * m
    return Image.fromarray(result.astype(np.uint8))


# ─── Generadores por bioma ────────────────────────────────────────


def gen_missing_bases():
    """Genera tiles base que faltan (referenciados pero inexistentes)."""
    print("\n[TILES BASE FALTANTES]")

    # cesped_claro_2 (referenciado en BIOME_TILE_MAP pero no existe)
    if not os.path.exists(os.path.join(TILES_DIR, "cesped_claro_2.png")):
        base = load("cesped_claro_1")
        if base:
            v2 = adjust(hflip(base), brightness=0.97, saturation=1.05)
            save(v2, "cesped_claro_2")

    # playa_2 (referenciado en BIOME_TILE_MAP pero no existe)
    if not os.path.exists(os.path.join(TILES_DIR, "playa_2.png")):
        base = load("playa_1")
        if base:
            v2 = adjust(tint(hflip(base), (240, 220, 190), 0.05), brightness=0.98)
            save(v2, "playa_2")


def _check_bases(*bases):
    """Verifica que todos los tiles base existan."""
    for b in bases:
        if b is None:
            return False
    return True


def gen_forest():
    """FOREST - Variantes de suelo de bosque."""
    print("\n[FOREST / BOSQUE]")
    base1 = load("cesped_1")
    base2 = load("cesped_2")
    piedra = load("piedra_1")
    if not _check_bases(base1, base2, piedra):
        print("  (skipped - tiles base no encontrados)")
        return

    # g1: Sotobosque (undergrowth) - mas oscuro, verdoso
    ref = adjust(tint(base1, (20, 60, 10), 0.15), brightness=0.85, saturation=1.2)
    save(ref, "cesped_sotobosque_g1_v1")
    save(harmonize(
        adjust(tint(base2, (20, 60, 10), 0.15), brightness=0.85, saturation=1.2), ref
    ), "cesped_sotobosque_g1_v2")
    save(harmonize(
        adjust(tint(hflip(base1), (30, 50, 10), 0.12), brightness=0.88, saturation=1.15), ref
    ), "cesped_sotobosque_g1_v3")

    # g2: Hojarasca (leaf litter) - tonos calidos, naranja-marron
    ref = adjust(tint(base1, (120, 70, 20), 0.2), brightness=0.92, saturation=0.85)
    save(ref, "cesped_hojarasca_g2_v1")
    save(harmonize(
        adjust(tint(base2, (110, 60, 15), 0.2), brightness=0.9, saturation=0.8), ref
    ), "cesped_hojarasca_g2_v2")

    # g3: Rocoso (rocky ground) - mezcla con piedra, desaturado
    ref = adjust(blend(base1, piedra, 0.35), saturation=0.7, brightness=0.95)
    save(ref, "cesped_rocoso_g3_v1")
    save(harmonize(
        adjust(blend(base2, piedra, 0.3), saturation=0.75, brightness=0.92), ref
    ), "cesped_rocoso_g3_v2")


def gen_jungle():
    """JUNGLE - Variantes de selva tropical."""
    print("\n[JUNGLE / SELVA]")
    base1 = load("jungla_1")
    base2 = load("jungla_2")
    if base1 is None or base2 is None:
        print("  (skipped - tiles base no encontrados)")
        return

    # g1: Abierta (open canopy) - mas luminoso
    ref = adjust(base1, brightness=1.2, saturation=1.15, contrast=1.05)
    save(ref, "jungla_abierta_g1_v1")
    save(harmonize(
        adjust(base2, brightness=1.18, saturation=1.1, contrast=1.05), ref
    ), "jungla_abierta_g1_v2")

    # g2: Lodosa (muddy) - tonos marrones
    ref = adjust(tint(base1, (100, 70, 30), 0.25), brightness=0.8, saturation=0.7)
    save(ref, "jungla_lodosa_g2_v1")
    save(harmonize(
        adjust(tint(base2, (90, 65, 25), 0.25), brightness=0.78, saturation=0.65), ref
    ), "jungla_lodosa_g2_v2")

    # g3: Oscura (deep dark jungle) - muy oscuro, alto contraste
    ref = adjust(tint(base1, (10, 30, 10), 0.2), brightness=0.7, contrast=1.2, saturation=1.1)
    save(ref, "jungla_oscura_g3_v1")
    save(harmonize(
        adjust(tint(hflip(base2), (10, 25, 10), 0.2), brightness=0.72, contrast=1.15, saturation=1.05), ref
    ), "jungla_oscura_g3_v2")


def gen_desert():
    """DESERT - Variantes de desierto."""
    print("\n[DESERT / DESIERTO]")
    base1 = load("desierto_1")
    base2 = load("desierto_2")
    piedra = load("piedra_1")
    if not _check_bases(base1, base2, piedra):
        print("  (skipped - tiles base no encontrados)")
        return

    # g1: Dunas (sand dunes) - mas claro, calido
    ref = adjust(tint(base1, (255, 220, 150), 0.12), brightness=1.12, saturation=0.9)
    save(ref, "desierto_dunas_g1_v1")
    save(harmonize(
        adjust(tint(base2, (255, 210, 140), 0.12), brightness=1.1, saturation=0.85), ref
    ), "desierto_dunas_g1_v2")

    # g2: Pedregoso (stony desert) - mezcla con piedra
    ref = adjust(blend(base1, piedra, 0.3), saturation=0.65, brightness=0.9)
    save(ref, "desierto_pedregoso_g2_v1")
    save(harmonize(
        adjust(blend(base2, piedra, 0.25), saturation=0.7, brightness=0.88), ref
    ), "desierto_pedregoso_g2_v2")

    # g3: Salinas (salt flats) - muy brillante, desaturado
    ref = adjust(tint(base1, (240, 235, 220), 0.3), brightness=1.25, saturation=0.4)
    save(ref, "desierto_sal_g3_v1")
    save(harmonize(
        adjust(tint(hflip(base2), (235, 230, 215), 0.3), brightness=1.22, saturation=0.45), ref
    ), "desierto_sal_g3_v2")


def gen_tundra():
    """TUNDRA - Variantes de tundra helada."""
    print("\n[TUNDRA / HIELO]")
    base1 = load("hielo_1")
    base2 = load("hielo_2")
    if not _check_bases(base1, base2):
        print("  (skipped)")
        return

    # g1: Nieve fresca (fresh snow) - blanco brillante
    ref = adjust(tint(base1, (250, 250, 255), 0.15), brightness=1.2, saturation=0.6)
    save(ref, "hielo_nieve_g1_v1")
    save(harmonize(
        adjust(tint(base2, (245, 248, 255), 0.15), brightness=1.18, saturation=0.55), ref
    ), "hielo_nieve_g1_v2")

    # g2: Glaciar (glacier) - azul intenso
    ref = adjust(tint(base1, (100, 150, 220), 0.2), contrast=1.15, saturation=1.2)
    save(ref, "hielo_glaciar_g2_v1")
    save(harmonize(
        adjust(tint(base2, (90, 140, 210), 0.2), contrast=1.1, saturation=1.15), ref
    ), "hielo_glaciar_g2_v2")

    # g3: Permafrost - marron grisaceo bajo la nieve
    ref = adjust(tint(base1, (120, 100, 80), 0.25), brightness=0.85, saturation=0.5)
    save(ref, "hielo_permafrost_g3_v1")
    save(harmonize(
        adjust(tint(hflip(base2), (115, 95, 75), 0.25), brightness=0.82, saturation=0.45), ref
    ), "hielo_permafrost_g3_v2")


def gen_prairie():
    """PRAIRIE - Variantes de pradera."""
    print("\n[PRAIRIE / PRADERA]")
    base1 = load("cesped_claro_1")
    if not _check_bases(base1):
        print("  (skipped)")
        return
    base2 = hflip(base1)  # Solo hay 1 base, usar flip como v2

    # g1: Hierba alta (tall grass) - verde intenso
    ref = adjust(tint(base1, (40, 120, 20), 0.12), saturation=1.3, brightness=0.95)
    save(ref, "pradera_hierba_g1_v1")
    save(harmonize(
        adjust(tint(base2, (35, 110, 15), 0.12), saturation=1.25, brightness=0.93), ref
    ), "pradera_hierba_g1_v2")

    # g2: Seca (dry grassland) - amarillento
    ref = adjust(tint(base1, (180, 160, 60), 0.2), saturation=0.6, brightness=1.05)
    save(ref, "pradera_seca_g2_v1")
    save(harmonize(
        adjust(tint(base2, (170, 150, 50), 0.2), saturation=0.55, brightness=1.03), ref
    ), "pradera_seca_g2_v2")

    # g3: Tierra expuesta (exposed earth) - marron
    ref = adjust(tint(base1, (130, 90, 40), 0.3), saturation=0.4, brightness=0.82)
    save(ref, "pradera_tierra_g3_v1")
    save(harmonize(
        adjust(tint(base2, (120, 85, 35), 0.3), saturation=0.35, brightness=0.8), ref
    ), "pradera_tierra_g3_v2")


def gen_mountain():
    """MOUNTAIN - Variantes de montana."""
    print("\n[MOUNTAIN / MONTANA]")
    base1 = load("piedra_1")
    base2 = load("piedra_2")
    if not _check_bases(base1, base2):
        print("  (skipped)")
        return

    # g1: Grava (gravel) - mas claro
    ref = adjust(base1, brightness=1.15, contrast=0.9, saturation=0.8)
    save(ref, "piedra_grava_g1_v1")
    save(harmonize(
        adjust(base2, brightness=1.12, contrast=0.88, saturation=0.75), ref
    ), "piedra_grava_g1_v2")

    # g2: Roca oscura (dark rock) - oscuro, alto contraste
    ref = adjust(base1, brightness=0.75, contrast=1.2, saturation=0.7)
    save(ref, "piedra_oscura_g2_v1")
    save(harmonize(
        adjust(base2, brightness=0.72, contrast=1.18, saturation=0.65), ref
    ), "piedra_oscura_g2_v2")

    # g3: Musgo (mossy rock) - tinte verde
    ref = adjust(tint(base1, (40, 100, 30), 0.2), saturation=1.1, brightness=0.95)
    save(ref, "piedra_musgo_g3_v1")
    save(harmonize(
        adjust(tint(base2, (35, 90, 25), 0.2), saturation=1.05, brightness=0.92), ref
    ), "piedra_musgo_g3_v2")


def gen_coast():
    """COAST - Variantes de costa."""
    print("\n[COAST / PLAYA]")
    base1 = load("playa_1")
    base2 = load("playa_3")
    if not _check_bases(base1, base2):
        print("  (skipped)")
        return

    # g1: Arena seca (dry sand) - mas brillante, calida
    ref = adjust(tint(base1, (255, 230, 180), 0.1), brightness=1.1, saturation=0.85)
    save(ref, "playa_seca_g1_v1")
    save(harmonize(
        adjust(tint(base2, (250, 225, 175), 0.1), brightness=1.08, saturation=0.8), ref
    ), "playa_seca_g1_v2")

    # g2: Arena mojada (wet sand) - oscuro, tinte azul
    ref = adjust(tint(base1, (60, 90, 130), 0.2), brightness=0.82, saturation=1.1)
    save(ref, "playa_mojada_g2_v1")
    save(harmonize(
        adjust(tint(base2, (55, 85, 125), 0.2), brightness=0.8, saturation=1.05), ref
    ), "playa_mojada_g2_v2")

    # g3: Costa rocosa (rocky coast) - mezcla con piedra
    piedra = load("piedra_1")
    if piedra:
        ref = adjust(blend(base1, piedra, 0.35), saturation=0.7, brightness=0.92)
        save(ref, "playa_rocosa_g3_v1")
        save(harmonize(
            adjust(blend(base2, piedra, 0.3), saturation=0.75, brightness=0.9), ref
        ), "playa_rocosa_g3_v2")


def gen_swamp():
    """SWAMP - Variantes de pantano."""
    print("\n[SWAMP / PANTANO]")
    base1 = load("pantano_1")
    base2 = load("pantano_2")
    if not _check_bases(base1, base2):
        print("  (skipped)")
        return

    # g1: Turbio (murky) - oscuro, marron
    ref = adjust(tint(base1, (80, 60, 30), 0.2), brightness=0.82, saturation=0.8)
    save(ref, "pantano_turbio_g1_v1")
    save(harmonize(
        adjust(tint(base2, (75, 55, 25), 0.2), brightness=0.8, saturation=0.75), ref
    ), "pantano_turbio_g1_v2")

    # g2: Verdoso (green/mossy) - verde saturado
    ref = adjust(tint(base1, (30, 90, 20), 0.18), saturation=1.3, brightness=0.95)
    save(ref, "pantano_verde_g2_v1")
    save(harmonize(
        adjust(tint(base2, (25, 85, 15), 0.18), saturation=1.25, brightness=0.93), ref
    ), "pantano_verde_g2_v2")

    # g3: Seco (dry swamp) - mas claro, desaturado
    ref = adjust(tint(base1, (150, 130, 80), 0.15), brightness=1.1, saturation=0.5)
    save(ref, "pantano_seco_g3_v1")
    save(harmonize(
        adjust(tint(hflip(base2), (140, 125, 75), 0.15), brightness=1.08, saturation=0.45), ref
    ), "pantano_seco_g3_v2")


def gen_river():
    """RIVER - Variantes de rio/agua."""
    print("\n[RIVER / AGUA]")
    base1 = load("agua_1")
    base2 = load("agua_2")
    if not _check_bases(base1, base2):
        print("  (skipped)")
        return

    # g1: Calma (calm water) - azul claro
    ref = adjust(tint(base1, (80, 130, 200), 0.12), brightness=1.08, saturation=1.1)
    save(ref, "agua_calma_g1_v1")
    save(harmonize(
        adjust(tint(base2, (75, 125, 195), 0.12), brightness=1.06, saturation=1.05), ref
    ), "agua_calma_g1_v2")

    # g2: Rapidos (rapids) - brillante, alto contraste
    ref = adjust(tint(base1, (200, 220, 240), 0.15), brightness=1.2, contrast=1.15)
    save(ref, "agua_rapidos_g2_v1")
    save(harmonize(
        adjust(tint(base2, (190, 210, 235), 0.15), brightness=1.18, contrast=1.1), ref
    ), "agua_rapidos_g2_v2")

    # g3: Profundo (deep water) - oscuro, azul intenso
    ref = adjust(tint(base1, (20, 40, 100), 0.25), brightness=0.72, saturation=1.2)
    save(ref, "agua_profundo_g3_v1")
    save(harmonize(
        adjust(tint(hflip(base2), (15, 35, 95), 0.25), brightness=0.7, saturation=1.15), ref
    ), "agua_profundo_g3_v2")


def gen_volcanic():
    """VOLCANIC - Variantes volcanicas."""
    print("\n[VOLCANIC / LAVA]")
    base1 = load("lava_1")
    base2 = load("lava_2")
    if not _check_bases(base1, base2):
        print("  (skipped)")
        return

    # g1: Activa (active lava) - rojo brillante
    ref = adjust(tint(base1, (255, 80, 20), 0.15), brightness=1.15, saturation=1.3)
    save(ref, "lava_activa_g1_v1")
    save(harmonize(
        adjust(tint(base2, (250, 75, 15), 0.15), brightness=1.12, saturation=1.25), ref
    ), "lava_activa_g1_v2")

    # g2: Enfriada (cooled lava) - oscuro, desaturado
    ref = adjust(base1, brightness=0.65, saturation=0.35, contrast=0.9)
    save(ref, "lava_fria_g2_v1")
    save(harmonize(
        adjust(base2, brightness=0.62, saturation=0.3, contrast=0.88), ref
    ), "lava_fria_g2_v2")

    # g3: Ceniza (volcanic ash) - gris casi sin color
    ref = adjust(tint(base1, (150, 145, 140), 0.35), saturation=0.2, brightness=0.85)
    save(ref, "lava_ceniza_g3_v1")
    save(harmonize(
        adjust(tint(hflip(base2), (145, 140, 135), 0.35), saturation=0.15, brightness=0.82), ref
    ), "lava_ceniza_g3_v2")


def main():
    print(f"Tile Generator - Inmortals")
    print(f"Output: {TILES_DIR}")
    print("=" * 50)

    gen_missing_bases()
    gen_forest()
    gen_jungle()
    gen_desert()
    gen_tundra()
    gen_prairie()
    gen_mountain()
    gen_coast()
    gen_swamp()
    gen_river()
    gen_volcanic()

    # Contar tiles generados
    count = 0
    for f in os.listdir(TILES_DIR):
        if f.endswith(".png") and ("_g" in f or f in ("cesped_claro_2.png", "playa_2.png")):
            count += 1

    print(f"\n{'=' * 50}")
    print(f"Generados {count} tiles nuevos.")
    print(f"\nSistema de grupos de borde:")
    print(f"  g0 = tiles originales (siempre compatibles entre si)")
    print(f"  g1 = variante geografica primaria (encajan entre si)")
    print(f"  g2 = variante geografica secundaria (encajan entre si)")
    print(f"  g3 = variante geografica terciaria (encajan entre si)")
    print(f"  Tiles de DIFERENTES grupos NO encajan (crean limites visibles)")


if __name__ == "__main__":
    main()
