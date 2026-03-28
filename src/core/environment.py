"""Entorno: estaciones, catástrofes y gestión de recursos."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

import numpy as np

from src.core.config import (
    Biome,
    CatastropheType,
    Season,
    SEASON_FERTILITY_MOD,
    SimConfig,
)
from src.core.world import World


@dataclass
class Catastrophe:
    """Un evento catastrófico activo."""
    cat_type: CatastropheType
    center_x: int
    center_y: int
    radius: int
    intensity: float      # 0.0 - 1.0
    duration: int          # Ticks restantes
    start_tick: int
    total_duration: int

    @property
    def progress(self) -> float:
        """Progreso de la catástrofe (0.0 = inicio, 1.0 = fin)."""
        elapsed = self.total_duration - self.duration
        return elapsed / max(self.total_duration, 1)


# Definición de efectos por tipo de catástrofe
CATASTROPHE_EFFECTS = {
    CatastropheType.DROUGHT: {
        "fertility_change": -30.0,
        "resource_change": -40.0,
        "danger_change": 10.0,
        "duration_range": (2000, 10000),
        "radius_range": (10, 30),
        "preferred_biomes": [Biome.PRAIRIE, Biome.DESERT, Biome.FOREST],
    },
    CatastropheType.FLOOD: {
        "fertility_change": 10.0,   # Después = más fértil
        "resource_change": -20.0,
        "danger_change": 40.0,
        "duration_range": (500, 3000),
        "radius_range": (5, 20),
        "preferred_biomes": [Biome.RIVER, Biome.SWAMP, Biome.COAST],
    },
    CatastropheType.EARTHQUAKE: {
        "fertility_change": -10.0,
        "resource_change": -15.0,
        "danger_change": 50.0,
        "duration_range": (100, 500),
        "radius_range": (8, 25),
        "preferred_biomes": [Biome.MOUNTAIN, Biome.VOLCANIC],
    },
    CatastropheType.ERUPTION: {
        "fertility_change": -50.0,
        "resource_change": -60.0,
        "danger_change": 80.0,
        "duration_range": (1000, 5000),
        "radius_range": (5, 15),
        "preferred_biomes": [Biome.VOLCANIC],
    },
    CatastropheType.STORM: {
        "fertility_change": 5.0,
        "resource_change": -10.0,
        "danger_change": 30.0,
        "duration_range": (200, 1000),
        "radius_range": (10, 35),
        "preferred_biomes": [Biome.COAST, Biome.PRAIRIE],
    },
    CatastropheType.PLAGUE: {
        "fertility_change": -20.0,
        "resource_change": -30.0,
        "danger_change": 20.0,
        "duration_range": (3000, 15000),
        "radius_range": (8, 20),
        "preferred_biomes": [Biome.SWAMP, Biome.JUNGLE],
    },
    CatastropheType.WILDFIRE: {
        "fertility_change": -40.0,
        "resource_change": -50.0,
        "danger_change": 60.0,
        "duration_range": (500, 3000),
        "radius_range": (5, 25),
        "preferred_biomes": [Biome.FOREST, Biome.PRAIRIE, Biome.JUNGLE],
    },
}

# Pesos de probabilidad de catástrofes por estación
SEASON_CATASTROPHE_WEIGHTS = {
    Season.SPRING: {
        CatastropheType.FLOOD: 3.0,
        CatastropheType.STORM: 2.0,
        CatastropheType.EARTHQUAKE: 1.0,
        CatastropheType.PLAGUE: 1.5,
    },
    Season.SUMMER: {
        CatastropheType.DROUGHT: 3.0,
        CatastropheType.WILDFIRE: 3.0,
        CatastropheType.ERUPTION: 1.0,
        CatastropheType.STORM: 1.0,
    },
    Season.AUTUMN: {
        CatastropheType.STORM: 2.5,
        CatastropheType.FLOOD: 2.0,
        CatastropheType.EARTHQUAKE: 1.5,
        CatastropheType.PLAGUE: 1.0,
    },
    Season.WINTER: {
        CatastropheType.STORM: 3.0,
        CatastropheType.EARTHQUAKE: 1.5,
        CatastropheType.DROUGHT: 0.5,
        CatastropheType.FLOOD: 1.0,
    },
}


class Environment:
    """Gestión de estaciones, catástrofes y recursos del entorno."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 5555)
        self.active_catastrophes: list[Catastrophe] = []
        self.last_catastrophe_tick: int = -config.catastrophe_min_interval
        self.catastrophe_history: list[dict] = []

    def update(self, tick: int, world: World, season: Season,
               building_system=None):
        """Actualización completa del entorno por tick."""
        # Regenerar recursos
        fertility_mod = SEASON_FERTILITY_MOD[season]
        world.regenerate_resources(fertility_mod)

        # Actualizar catástrofes activas
        self._update_catastrophes(world)

        # Verificar nuevas catástrofes
        self._check_new_catastrophe(tick, world, season, building_system)

        # Recuperación de tierra quemada y agua temporal (cada update)
        self._update_tile_effects(world)

    def _update_catastrophes(self, world: World):
        """Actualiza y limpia catástrofes activas."""
        still_active = []
        for cat in self.active_catastrophes:
            cat.duration -= 1
            if cat.duration <= 0:
                # Catástrofe terminada: revertir efectos gradualmente
                self._revert_catastrophe_effects(cat, world)
            else:
                still_active.append(cat)
        self.active_catastrophes = still_active

    def _update_tile_effects(self, world: World):
        """Recupera tiles quemados y reduce agua temporal."""
        for wy in range(world.height):
            for wx in range(world.width):
                tile = world.get_tile(wx, wy)
                if tile is None:
                    continue
                # Recuperación de tierra quemada
                if tile.is_scorched:
                    tile.scorched_recovery += 0.0002
                    if tile.scorched_recovery >= 1.0:
                        tile.is_scorched = False
                        tile.scorched_recovery = 0.0
                # Agua temporal decae
                if tile.temp_water_ticks > 0:
                    tile.temp_water_ticks -= 1

    def _check_new_catastrophe(self, tick: int, world: World, season: Season,
                                building_system=None):
        """Verifica si ocurre una nueva catástrofe."""
        # Respetar intervalo mínimo
        if tick - self.last_catastrophe_tick < self._config.catastrophe_min_interval:
            return

        if self._rng.random() < self._config.catastrophe_base_prob:
            cat = self._generate_catastrophe(tick, world, season)
            if cat:
                self.active_catastrophes.append(cat)
                self._apply_catastrophe_effects(cat, world, building_system)
                self.last_catastrophe_tick = tick
                self.catastrophe_history.append({
                    "type": cat.cat_type.value,
                    "tick": tick,
                    "center": (cat.center_x, cat.center_y),
                    "radius": cat.radius,
                    "intensity": cat.intensity,
                })

    def _generate_catastrophe(self, tick: int, world: World, season: Season) -> Optional[Catastrophe]:
        """Genera una catástrofe aleatoria apropiada para la estación."""
        weights = SEASON_CATASTROPHE_WEIGHTS.get(season, {})
        if not weights:
            return None

        types = list(weights.keys())
        probs = np.array(list(weights.values()))
        probs = probs / probs.sum()

        cat_type = self._rng.choice(types, p=probs)
        effects = CATASTROPHE_EFFECTS[cat_type]

        # Elegir epicentro: preferir biomas apropiados
        center_x = self._rng.integers(0, world.width)
        center_y = self._rng.integers(0, world.height)

        # Intentar mover hacia bioma preferido
        preferred = effects["preferred_biomes"]
        for _ in range(10):
            tile = world.get_tile(center_x, center_y)
            if tile and tile.biome in preferred:
                break
            center_x = self._rng.integers(0, world.width)
            center_y = self._rng.integers(0, world.height)

        radius_min, radius_max = effects["radius_range"]
        radius = self._rng.integers(radius_min, radius_max + 1)

        dur_min, dur_max = effects["duration_range"]
        duration = self._rng.integers(dur_min, dur_max + 1)

        intensity = self._rng.uniform(0.3, 1.0)

        return Catastrophe(
            cat_type=cat_type,
            center_x=int(center_x),
            center_y=int(center_y),
            radius=int(radius),
            intensity=intensity,
            duration=int(duration),
            start_tick=tick,
            total_duration=int(duration),
        )

    def _apply_catastrophe_effects(self, cat: Catastrophe, world: World,
                                    building_system=None):
        """Aplica los efectos de una catástrofe al mundo."""
        effects = CATASTROPHE_EFFECTS[cat.cat_type]

        for dy in range(-cat.radius, cat.radius + 1):
            for dx in range(-cat.radius, cat.radius + 1):
                dist = (dx * dx + dy * dy) ** 0.5
                if dist > cat.radius:
                    continue

                tx = cat.center_x + dx
                ty = cat.center_y + dy
                tile = world.get_tile(tx, ty)
                if tile is None:
                    continue

                # Intensidad decae con la distancia
                falloff = 1.0 - (dist / cat.radius)
                strength = cat.intensity * falloff

                tile.fertility_modifier += effects["fertility_change"] * strength
                tile.danger_modifier += effects["danger_change"] * strength
                tile.resource_modifier += effects["resource_change"] * strength

                # Efectos mejorados por tipo
                if cat.cat_type == CatastropheType.FLOOD:
                    # Inundación crea agua temporal
                    tile.temp_water_ticks = max(tile.temp_water_ticks, int(1000 * strength))
                elif cat.cat_type == CatastropheType.WILDFIRE:
                    # Incendio deja tierra quemada
                    if tile.biome in (Biome.FOREST, Biome.PRAIRIE, Biome.JUNGLE):
                        tile.is_scorched = True
                        tile.scorched_recovery = 0.0
                elif cat.cat_type == CatastropheType.DROUGHT:
                    # Sequía drena agua
                    tile.temp_water_ticks = 0

        # Daño a edificios por terremotos e inundaciones
        if building_system and cat.cat_type in (CatastropheType.EARTHQUAKE, CatastropheType.FLOOD):
            damage = 40.0 if cat.cat_type == CatastropheType.EARTHQUAKE else 30.0
            for building in building_system.buildings:
                bdx = building.x - cat.center_x
                bdy = building.y - cat.center_y
                bdist = (bdx ** 2 + bdy ** 2) ** 0.5
                if bdist <= cat.radius:
                    falloff = 1.0 - (bdist / cat.radius)
                    building.build_progress = max(
                        0.0, building.build_progress - damage * falloff * cat.intensity,
                    )

    def _revert_catastrophe_effects(self, cat: Catastrophe, world: World):
        """Revierte gradualmente los efectos de una catástrofe terminada."""
        effects = CATASTROPHE_EFFECTS[cat.cat_type]

        for dy in range(-cat.radius, cat.radius + 1):
            for dx in range(-cat.radius, cat.radius + 1):
                dist = (dx * dx + dy * dy) ** 0.5
                if dist > cat.radius:
                    continue

                tx = cat.center_x + dx
                ty = cat.center_y + dy
                tile = world.get_tile(tx, ty)
                if tile is None:
                    continue

                falloff = 1.0 - (dist / cat.radius)
                strength = cat.intensity * falloff

                # Revertir (no totalmente: las catástrofes dejan huella)
                revert_factor = 0.7  # Solo revierte 70%
                tile.fertility_modifier -= effects["fertility_change"] * strength * revert_factor
                tile.danger_modifier -= effects["danger_change"] * strength * revert_factor
                tile.resource_modifier -= effects["resource_change"] * strength * revert_factor

    def get_danger_at(self, world: World, x: float, y: float) -> float:
        """Peligro total en una posición (tile + catástrofes activas)."""
        tile = world.get_tile_at_pos(x, y)
        if tile is None:
            return 100.0
        return tile.effective_danger

    def is_in_catastrophe_zone(self, x: float, y: float) -> Optional[CatastropheType]:
        """¿Está la posición dentro de una zona de catástrofe activa?"""
        for cat in self.active_catastrophes:
            dist = ((x - cat.center_x) ** 2 + (y - cat.center_y) ** 2) ** 0.5
            if dist <= cat.radius:
                return cat.cat_type
        return None
