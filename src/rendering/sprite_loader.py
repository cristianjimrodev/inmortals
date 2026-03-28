"""Carga, caché y mapeo de sprites para tiles, individuos, edificios y objetos."""

from __future__ import annotations

import os
from typing import Optional

import pygame

from src.core.config import Biome
from src.systems.building import BuildingType


# Ruta base de assets (relativa al proyecto)
_ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")

# Mapeo tribu ID → nombre de color en sprites
TRIBE_COLOR_NAMES = {0: "roja", 1: "azul", 2: "verde"}

# Direcciones de animación (frontal=mirando cámara, trasera=de espaldas)
# Movimiento lateral usa flip horizontal de estos sprites.
DIRECTIONS = ("frontal", "trasera")

# Frames por walk cycle (pierna derecha, idle, pierna izquierda)
WALK_FRAMES = 3  # frame00-frame02

# Nombres de etapas vitales para sprites
LIFE_STAGE_SPRITE_NAMES = {
    0: "growth",       # LifeStage.GROWTH
    1: "maturation",   # LifeStage.MATURATION
    2: "fullness",     # LifeStage.FULLNESS
    3: "decline",      # LifeStage.DECLINE
    4: "extinction",   # LifeStage.EXTINCTION
}

# Mapeo Biome → lista de nombres de sprites de tile base (fallback)
BIOME_TILE_MAP: dict[Biome, list[str]] = {
    Biome.FOREST:   ["cesped_1", "cesped_2"],
    Biome.JUNGLE:   ["jungla_1", "jungla_2"],
    Biome.DESERT:   ["desierto_1", "desierto_2"],
    Biome.TUNDRA:   ["hielo_1", "hielo_2"],
    Biome.PRAIRIE:  ["cesped_claro_1", "cesped_claro_2"],
    Biome.MOUNTAIN: ["piedra_1", "piedra_2"],
    Biome.COAST:    ["playa_1", "playa_2"],
    Biome.SWAMP:    ["pantano_1", "pantano_2"],
    Biome.RIVER:    ["agua_1", "agua_2"],
    Biome.VOLCANIC: ["lava_1", "lava_2"],
}

# Grupos de borde por bioma.
# Tiles del MISMO grupo tienen bordes armonizados (encajan entre si).
# Tiles de DIFERENTES grupos NO encajan (crean limites geograficos visibles).
# Grupo 0 = tiles originales. Grupos 1-3 = variantes geograficas.
# Convencion de nombres: {bioma}_{geografia}_g{grupo}_v{variante}
BIOME_TILE_GROUPS: dict[Biome, dict[int, list[str]]] = {
    Biome.FOREST: {
        0: ["cesped_1", "cesped_2"],
        1: ["cesped_sotobosque_g1_v1", "cesped_sotobosque_g1_v2", "cesped_sotobosque_g1_v3"],
        2: ["cesped_hojarasca_g2_v1", "cesped_hojarasca_g2_v2"],
        3: ["cesped_rocoso_g3_v1", "cesped_rocoso_g3_v2"],
    },
    Biome.JUNGLE: {
        0: ["jungla_1", "jungla_2"],
        1: ["jungla_abierta_g1_v1", "jungla_abierta_g1_v2"],
        2: ["jungla_lodosa_g2_v1", "jungla_lodosa_g2_v2"],
        3: ["jungla_oscura_g3_v1", "jungla_oscura_g3_v2"],
    },
    Biome.DESERT: {
        0: ["desierto_1", "desierto_2"],
        1: ["desierto_dunas_g1_v1", "desierto_dunas_g1_v2"],
        2: ["desierto_pedregoso_g2_v1", "desierto_pedregoso_g2_v2"],
        3: ["desierto_sal_g3_v1", "desierto_sal_g3_v2"],
    },
    Biome.TUNDRA: {
        0: ["hielo_1", "hielo_2"],
        1: ["hielo_nieve_g1_v1", "hielo_nieve_g1_v2"],
        2: ["hielo_glaciar_g2_v1", "hielo_glaciar_g2_v2"],
        3: ["hielo_permafrost_g3_v1", "hielo_permafrost_g3_v2"],
    },
    Biome.PRAIRIE: {
        0: ["cesped_claro_1", "cesped_claro_2"],
        1: ["pradera_hierba_g1_v1", "pradera_hierba_g1_v2"],
        2: ["pradera_seca_g2_v1", "pradera_seca_g2_v2"],
        3: ["pradera_tierra_g3_v1", "pradera_tierra_g3_v2"],
    },
    Biome.MOUNTAIN: {
        0: ["piedra_1", "piedra_2"],
        1: ["piedra_grava_g1_v1", "piedra_grava_g1_v2"],
        2: ["piedra_oscura_g2_v1", "piedra_oscura_g2_v2"],
        3: ["piedra_musgo_g3_v1", "piedra_musgo_g3_v2"],
    },
    Biome.COAST: {
        0: ["playa_1", "playa_2"],
        1: ["playa_seca_g1_v1", "playa_seca_g1_v2"],
        2: ["playa_mojada_g2_v1", "playa_mojada_g2_v2"],
        3: ["playa_rocosa_g3_v1", "playa_rocosa_g3_v2"],
    },
    Biome.SWAMP: {
        0: ["pantano_1", "pantano_2"],
        1: ["pantano_turbio_g1_v1", "pantano_turbio_g1_v2"],
        2: ["pantano_verde_g2_v1", "pantano_verde_g2_v2"],
        3: ["pantano_seco_g3_v1", "pantano_seco_g3_v2"],
    },
    Biome.RIVER: {
        0: ["agua_1", "agua_2"],
        1: ["agua_calma_g1_v1", "agua_calma_g1_v2"],
        2: ["agua_rapidos_g2_v1", "agua_rapidos_g2_v2"],
        3: ["agua_profundo_g3_v1", "agua_profundo_g3_v2"],
    },
    Biome.VOLCANIC: {
        0: ["lava_1", "lava_2"],
        1: ["lava_activa_g1_v1", "lava_activa_g1_v2"],
        2: ["lava_fria_g2_v1", "lava_fria_g2_v2"],
        3: ["lava_ceniza_g3_v1", "lava_ceniza_g3_v2"],
    },
}

# Tamano de region para grupos de borde (tiles por zona coherente)
_EDGE_GROUP_REGION_SIZE = 6

# Variantes especiales: bioma → (condición_fn, sprites)
# condición_fn recibe (fertility, wx, wy) y retorna True si aplica
BIOME_TILE_VARIANTS: dict[Biome, list[tuple]] = {
    Biome.JUNGLE: [
        (lambda f, wx, wy: f > 70, ["jungla_densa_1", "jungla_densa_2"]),
    ],
    Biome.DESERT: [
        (lambda f, wx, wy: (wx + wy) % 7 == 0, ["desierto_camino_1", "desierto_camino_2"]),
    ],
    Biome.TUNDRA: [
        (lambda f, wx, wy: f < 30, ["nieve_hielo", "nieve_rocas"]),
    ],
    Biome.PRAIRIE: [
        (lambda f, wx, wy: f > 60, ["pradera_flores_1", "pradera_flores_2"]),
        (lambda f, wx, wy: f < 30, ["pradera_oscura_1", "pradera_oscura_2"]),
    ],
}

# Mapeo BuildingType → nombre de archivo sprite (sin extensión)
BUILDING_SPRITE_MAP = {
    BuildingType.SHELTER:    "refugio",
    BuildingType.HUT:        "cabana",
    BuildingType.GATHERING:  "punto_reunion",
    BuildingType.STORAGE:    "almacen",
    BuildingType.WATCHTOWER: "atalaya",
    BuildingType.WALL:       "muro",
    BuildingType.FARM:       "huerto",
}

# Escala de edificios: cuántos tiles de ancho ocupa cada tipo.
# La altura se calcula respetando el aspect ratio del sprite.
BUILDING_SCALE: dict[BuildingType, float] = {
    BuildingType.SHELTER:    1.8,
    BuildingType.HUT:        2.0,
    BuildingType.GATHERING:  2.5,
    BuildingType.STORAGE:    2.2,
    BuildingType.WATCHTOWER: 1.5,
    BuildingType.WALL:       2.0,
    BuildingType.FARM:       2.0,
}

# Escala de objetos decorativos: cuántos tiles de ancho ocupa cada tipo.
# La altura se calcula respetando el aspect ratio del sprite.
# Objetos no listados = 1.0 (caben en 1 tile).
OBJECT_SCALE: dict[str, float] = {
    "pino":         1.8,
    "arbol_roble":  2.2,
    "palmera":      1.8,
    "sauce_lloron": 2.2,
    "arbol_seco":   1.5,
    "roca":         1.8,
    "cactus":       1.5,
    "cristal":      1.0,
    "piedra":       1.3,
    "cesta_frutas": 0.8,
    "conejo":       0.7,
    "ciervo":       1.2,
    "jabali":       1.0,
    "fogata":       1.2,
}

# Objetos decorativos por bioma: (nombre_sprite, probabilidad)
# La probabilidad se evalúa con hash determinista por coordenada
BIOME_OBJECTS: dict[Biome, list[tuple[str, float]]] = {
    Biome.FOREST: [
        ("pino", 0.09), ("arbol_roble", 0.06),
        ("arbusto_cuadrado", 0.025),
    ],
    Biome.JUNGLE: [
        ("palmera", 0.07), ("arbusto_con_flores", 0.03), ("hierba", 0.04),
    ],
    Biome.DESERT: [
        ("cactus", 0.06), ("piedra", 0.02), ("arbol_seco", 0.015),
    ],
    Biome.TUNDRA: [
        ("roca", 0.025), ("cristal", 0.01),
    ],
    Biome.PRAIRIE: [
        ("arbusto_con_bayas", 0.03), ("hierba", 0.04), ("arbusto_con_flores", 0.025),
    ],
    Biome.MOUNTAIN: [
        ("roca", 0.04), ("piedra", 0.025),
    ],
    Biome.COAST: [
        ("piedra", 0.015),
    ],
    Biome.SWAMP: [
        ("sauce_lloron", 0.04), ("hierba", 0.03),
    ],
    Biome.RIVER: [],
    Biome.VOLCANIC: [
        ("roca", 0.025),
    ],
}

# Biomas que usan distribución dispersa (sin clusters, salpicados)
_SCATTERED_BIOMES = {Biome.PRAIRIE, Biome.COAST, Biome.DESERT, Biome.MOUNTAIN,
                     Biome.TUNDRA, Biome.VOLCANIC, Biome.JUNGLE, Biome.SWAMP}


class SpriteLoader:
    """Carga y cachea todos los sprites del juego, escalados por zoom."""

    def __init__(self):
        self._raw: dict[str, pygame.Surface] = {}
        # Caché por zoom level: zoom_key → {nombre → Surface escalada}
        self._scaled_cache: dict[int, dict[str, pygame.Surface]] = {}
        # Sprites laterales flippeados (raw)
        self._flipped_raw: dict[str, pygame.Surface] = {}
        self._loaded = False

    def load_all(self):
        """Carga todos los PNG de src/assets/ con convert_alpha()."""
        if self._loaded:
            return
        base = os.path.abspath(_ASSETS_DIR)
        for subdir in ("tiles", "individuos_m", "individuos_f", "inmortals",
                        "edificios", "objetos"):
            folder = os.path.join(base, subdir)
            if not os.path.isdir(folder):
                continue
            for fname in os.listdir(folder):
                if not fname.endswith(".png"):
                    continue
                name = fname[:-4]  # sin extensión
                path = os.path.join(folder, fname)
                try:
                    surf = pygame.image.load(path).convert_alpha()
                    self._raw[name] = surf
                except pygame.error:
                    pass

        # Pre-cachear sprites flippeados (para movimiento lateral)
        for name, surf in list(self._raw.items()):
            if "_frontal_" in name or "_trasera_" in name:
                self._flipped_raw[name] = pygame.transform.flip(surf, True, False)

        self._loaded = True

    # --- Acceso a sprites escalados ---

    def _zoom_key(self, tile_w: float) -> int:
        """Clave de caché: redondea tile_w * 2 para no re-escalar cada frame."""
        return int(tile_w * 2)

    def _get_scaled(self, name: str, target_w: int, target_h: int,
                    zoom_key: int, flipped: bool = False) -> Optional[pygame.Surface]:
        """Obtiene un sprite escalado desde la caché o lo crea."""
        cache_name = f"{name}_flip" if flipped else name

        bucket = self._scaled_cache.get(zoom_key)
        if bucket and cache_name in bucket:
            return bucket[cache_name]

        raw = self._flipped_raw.get(name) if flipped else self._raw.get(name)
        if raw is None:
            return None

        if target_w < 1 or target_h < 1:
            return None

        scaled = pygame.transform.smoothscale(raw, (target_w, target_h))
        if bucket is None:
            bucket = {}
            self._scaled_cache[zoom_key] = bucket
        bucket[cache_name] = scaled
        return scaled

    def _clear_old_caches(self, current_key: int):
        """Limpia cachés de zoom muy alejados del actual."""
        keys_to_remove = [
            k for k in self._scaled_cache
            if abs(k - current_key) > 20
        ]
        for k in keys_to_remove:
            del self._scaled_cache[k]

    # --- Tiles ---

    @staticmethod
    def _get_edge_group(biome: Biome, wx: int, wy: int) -> int:
        """Asigna grupo de borde usando ruido espacial de baja frecuencia.

        Crea regiones coherentes de ~6x6 tiles donde todos los tiles
        pertenecen al mismo grupo, generando zonas geograficas visibles.
        """
        groups = BIOME_TILE_GROUPS.get(biome)
        if not groups or len(groups) <= 1:
            return 0

        # Hash de baja frecuencia: celdas grandes -> zonas coherentes
        rx = wx // _EDGE_GROUP_REGION_SIZE
        ry = wy // _EDGE_GROUP_REGION_SIZE
        h = (rx * 48271 + ry * 31337 + int(biome) * 73856093) & 0xFFFFFFFF
        h = (((h >> 16) ^ h) * 0x45D9F3B) & 0xFFFFFFFF

        group_ids = sorted(groups.keys())
        return group_ids[h % len(group_ids)]

    def get_tile_sprite(self, biome: Biome, fertility: float,
                        wx: int, wy: int,
                        tile_w: float, tile_h: float) -> Optional[pygame.Surface]:
        """Retorna el sprite de tile apropiado para el bioma y coordenada.

        Usa sistema de grupos de borde: tiles del mismo grupo encajan,
        tiles de diferentes grupos crean limites geograficos.
        """
        zk = self._zoom_key(tile_w)
        tw = int(tile_w) + 1
        th = int(tile_h) + 1

        # Verificar variantes condicionales (override por fertilidad, etc.)
        variants = BIOME_TILE_VARIANTS.get(biome)
        if variants:
            for cond_fn, sprite_names in variants:
                if cond_fn(fertility, wx, wy):
                    idx = (wx * 7 + wy * 13) % len(sprite_names)
                    spr = self._get_scaled(sprite_names[idx], tw, th, zk)
                    if spr is not None:
                        return spr

        # Seleccion por grupo de borde
        groups = BIOME_TILE_GROUPS.get(biome)
        if groups:
            group_id = self._get_edge_group(biome, wx, wy)
            tile_names = groups.get(group_id)
            if tile_names:
                idx = (wx * 7 + wy * 13) % len(tile_names)
                spr = self._get_scaled(tile_names[idx], tw, th, zk)
                if spr is not None:
                    return spr
            # Fallback a grupo 0 si el grupo seleccionado no tiene tiles
            fallback = groups.get(0)
            if fallback:
                idx = (wx * 7 + wy * 13) % len(fallback)
                spr = self._get_scaled(fallback[idx], tw, th, zk)
                if spr is not None:
                    return spr

        # Fallback final al mapa legacy
        base_names = BIOME_TILE_MAP.get(biome, ["cesped_1"])
        idx = (wx * 7 + wy * 13) % len(base_names)
        return self._get_scaled(base_names[idx], tw, th, zk)

    # --- Edificios ---

    def get_building_sprite(self, building_type: BuildingType,
                            tile_w: float, tile_h: float) -> Optional[pygame.Surface]:
        """Retorna el sprite de edificio escalado según BUILDING_SCALE."""
        name = BUILDING_SPRITE_MAP.get(building_type)
        if name is None:
            return None

        raw = self._raw.get(name)
        if raw is None:
            return None

        scale = BUILDING_SCALE.get(building_type, 1.5)
        aspect = raw.get_width() / max(1, raw.get_height())

        # Ancho = scale × tile_w, alto respeta aspect ratio
        final_w = max(2, int(tile_w * scale))
        final_h = max(2, int(final_w / aspect))

        zk = self._zoom_key(tile_w)
        return self._get_scaled(name, final_w, final_h, zk)

    # --- Individuos (mortales e inmortales) ---

    def get_individual_sprite(
        self,
        is_immortal: bool,
        sex_value: str,
        tribe_id: int,
        direction: str,
        frame: int,
        target_w: int,
        target_h: int,
        flip: bool = False,
        life_stage: int = 2,
    ) -> Optional[pygame.Surface]:
        """Retorna el sprite de individuo animado.

        Args:
            is_immortal: si es inmortal
            sex_value: "M", "F" o "A"
            tribe_id: 0, 1 o 2
            direction: "frontal" o "trasera"
            frame: número de frame de animación (0-2)
            target_w, target_h: tamaño de destino
            flip: si hay que voltear horizontalmente (movimiento lateral)
            life_stage: etapa vital (0-4), solo para mortales
        """
        color = TRIBE_COLOR_NAMES.get(tribe_id, "roja")
        max_frame = WALK_FRAMES - 1
        frame = min(frame, max_frame)

        if is_immortal:
            # Inmortales no tienen edad en el sprite
            name = f"inmortal_tribu_{color}_{direction}_frame{frame:02d}"
        else:
            prefix = "individuo_m" if sex_value == "M" else "individuo_f"
            age = LIFE_STAGE_SPRITE_NAMES.get(life_stage, "fullness")
            name = f"{prefix}_tribu_{color}_{age}_{direction}_frame{frame:02d}"

        if target_w < 1 or target_h < 1:
            return None

        zk = self._zoom_key(target_w)
        return self._get_scaled(name, target_w, target_h, zk, flipped=flip)

    # --- Objetos decorativos ---

    def get_object_sprite(self, name: str,
                          tile_w: float, tile_h: float) -> Optional[pygame.Surface]:
        """Retorna un sprite de objeto escalado según OBJECT_SCALE.

        Usa la escala definida para cada tipo de objeto y respeta
        el aspect ratio del sprite original.
        """
        raw = self._raw.get(name)
        if raw is None:
            return None

        scale = OBJECT_SCALE.get(name, 1.0)
        aspect = raw.get_width() / max(1, raw.get_height())

        # Ancho = scale × tile_w, alto respeta aspect ratio
        final_w = max(2, int(tile_w * scale))
        final_h = max(2, int(final_w / aspect))

        zk = self._zoom_key(tile_w)
        return self._get_scaled(name, final_w, final_h, zk)

    def get_objects_for_tile(self, biome: Biome, wx: int, wy: int) -> Optional[str]:
        """Retorna el nombre del objeto decorativo para un tile, o None.

        Usa sistema de clusters: zonas densas de objetos (pequeños bosques,
        grupos de cactus, etc.) con áreas vacías entre ellas.
        """
        objs = BIOME_OBJECTS.get(biome)
        if not objs:
            return None

        # Biomas dispersos: distribución uniforme sin clusters
        if biome in _SCATTERED_BIOMES:
            h = (wx * 73856093 ^ wy * 19349669) & 0xFFFFFFFF
            h = (((h >> 16) ^ h) * 0x45D9F3B) & 0xFFFFFFFF
            h = (((h >> 16) ^ h) * 0x45D9F3B) & 0xFFFFFFFF
            h = ((h >> 16) ^ h) & 0xFFFFFFFF
            roll = (h % 10000) / 10000.0
            cumulative = 0.0
            for obj_name, prob in objs:
                cumulative += prob
                if roll < cumulative:
                    return obj_name
            return None

        # --- Sistema de clusters ---
        # Buscar el cluster más cercano en una grilla gruesa
        cell = 8  # Tamaño de celda de la grilla
        gx = wx // cell
        gy = wy // cell
        cluster_radius_sq = 18.0  # Radio² ≈ 4.2 tiles de radio

        best_dist_sq = 999.0
        best_cluster_hash = 0
        for dgy in range(-1, 2):
            for dgx in range(-1, 2):
                cgx, cgy = gx + dgx, gy + dgy
                # Hash para decidir si esta celda tiene un cluster (~15%)
                ch = (cgx * 48271 + cgy * 31337) & 0xFFFFFFFF
                if (ch % 100) >= 15:
                    continue
                # Posición del centro del cluster (offset dentro de la celda)
                cx = cgx * cell + ((ch >> 8) % cell)
                cy = cgy * cell + ((ch >> 16) % cell)
                dx = wx - cx
                dy = wy - cy
                dist_sq = dx * dx + dy * dy
                if dist_sq < best_dist_sq:
                    best_dist_sq = dist_sq
                    best_cluster_hash = ch

        # Multiplicador de probabilidad según distancia al cluster
        if best_dist_sq <= cluster_radius_sq:
            # Dentro del cluster: densidad alta con caída cuadrática
            t = best_dist_sq / cluster_radius_sq
            multiplier = 5.0 * (1.0 - t)

            # Cada cluster se especializa en un tipo de objeto dominante
            dominant_idx = best_cluster_hash % len(objs)
            dominant_name = objs[dominant_idx][0]

            h = (wx * 73856093 ^ wy * 19349669) & 0xFFFFFFFF
            h = (((h >> 16) ^ h) * 0x45D9F3B) & 0xFFFFFFFF
            h = (((h >> 16) ^ h) * 0x45D9F3B) & 0xFFFFFFFF
            h = ((h >> 16) ^ h) & 0xFFFFFFFF
            roll = (h % 10000) / 10000.0
            total_prob = sum(p for _, p in objs) * multiplier
            if roll < total_prob:
                return dominant_name
            return None
        else:
            # Fuera: muy esporádico, cualquier tipo
            multiplier = 0.1
            h = (wx * 73856093 ^ wy * 19349669) & 0xFFFFFFFF
            h = (((h >> 16) ^ h) * 0x45D9F3B) & 0xFFFFFFFF
            h = (((h >> 16) ^ h) * 0x45D9F3B) & 0xFFFFFFFF
            h = ((h >> 16) ^ h) & 0xFFFFFFFF
            roll = (h % 10000) / 10000.0
            cumulative = 0.0
            for obj_name, prob in objs:
                cumulative += prob * multiplier
                if roll < cumulative:
                    return obj_name
            return None

    def on_zoom_changed(self, tile_w: float):
        """Llamar cuando cambie el zoom para limpiar cachés antiguas."""
        self._clear_old_caches(self._zoom_key(tile_w))
