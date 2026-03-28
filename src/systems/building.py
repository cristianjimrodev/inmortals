"""Sistema de construcción: edificios y estructuras tribales."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional

import numpy as np

from src.core.config import SimConfig


class BuildingType(IntEnum):
    SHELTER = 0       # Refugio básico (protección, descanso)
    HUT = 1           # Cabaña más grande
    GATHERING = 2     # Lugar de reunión (social)
    STORAGE = 3       # Almacén (recursos)
    WATCHTOWER = 4    # Torre vigía (defensa/detección)
    WALL = 5          # Segmento de muro (defensa)
    WELL = 6          # Pozo (fuente de agua)
    FARM = 7          # Huerto (agricultura)


# Configuración por tipo de edificio
BUILDING_DEFS = {
    BuildingType.SHELTER: {
        "name": "Refugio",
        "build_ticks": 50000,
        "max_health": 100,
        "height": 0.6,
        "color_base": (140, 100, 60),
        "color_roof": (100, 70, 40),
        "min_faculty_avg": 15.0,
        "resource_cost": 10.0,
    },
    BuildingType.HUT: {
        "name": "Cabaña",
        "build_ticks": 100000,
        "max_health": 150,
        "height": 0.8,
        "color_base": (130, 90, 50),
        "color_roof": (90, 60, 35),
        "min_faculty_avg": 25.0,
        "resource_cost": 20.0,
    },
    BuildingType.GATHERING: {
        "name": "Punto de reunión",
        "build_ticks": 80000,
        "max_health": 80,
        "height": 0.5,
        "color_base": (100, 130, 90),
        "color_roof": (80, 110, 70),
        "min_faculty_avg": 20.0,
        "resource_cost": 15.0,
    },
    BuildingType.STORAGE: {
        "name": "Almacén",
        "build_ticks": 60000,
        "max_health": 120,
        "height": 0.5,
        "color_base": (120, 110, 80),
        "color_roof": (90, 80, 55),
        "min_faculty_avg": 20.0,
        "resource_cost": 15.0,
    },
    BuildingType.WATCHTOWER: {
        "name": "Atalaya",
        "build_ticks": 120000,
        "max_health": 100,
        "height": 1.2,
        "color_base": (110, 110, 120),
        "color_roof": (80, 80, 90),
        "min_faculty_avg": 30.0,
        "resource_cost": 25.0,
    },
    BuildingType.WALL: {
        "name": "Muro",
        "build_ticks": 40000,
        "max_health": 200,
        "height": 0.4,
        "color_base": (130, 130, 130),
        "color_roof": (100, 100, 100),
        "min_faculty_avg": 15.0,
        "resource_cost": 8.0,
    },
    BuildingType.WELL: {
        "name": "Pozo",
        "build_ticks": 70000,
        "max_health": 120,
        "height": 0.3,
        "color_base": (80, 100, 130),
        "color_roof": (60, 80, 110),
        "min_faculty_avg": 20.0,
        "resource_cost": 12.0,
    },
    BuildingType.FARM: {
        "name": "Huerto",
        "build_ticks": 80000,
        "max_health": 80,
        "height": 0.3,
        "color_base": (90, 140, 60),
        "color_roof": (70, 120, 45),
        "min_faculty_avg": 25.0,
        "resource_cost": 15.0,
    },
}


@dataclass
class Building:
    """Una estructura construida en el mundo."""
    building_type: BuildingType
    x: int
    y: int
    tribe_id: int
    build_progress: float = 0.0
    health: float = 100.0
    builder_ids: list[str] = field(default_factory=list)
    food_stored: float = 0.0  # Comida almacenada (solo STORAGE)

    @property
    def completed(self) -> bool:
        return self.build_progress >= 100.0

    @property
    def definition(self) -> dict:
        return BUILDING_DEFS[self.building_type]


class BuildingSystem:
    """Gestiona la construcción y mantenimiento de edificios."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 7777)
        self.buildings: list[Building] = []
        self._building_map: dict[tuple[int, int], Building] = {}

    def get_building_at(self, x: int, y: int) -> Optional[Building]:
        """Obtiene el edificio en una posición."""
        return self._building_map.get((x, y))

    def get_tribe_buildings(self, tribe_id: int) -> list[Building]:
        """Edificios de una tribu."""
        return [b for b in self.buildings if b.tribe_id == tribe_id]

    def get_completed_tribe_buildings(self, tribe_id: int) -> list[Building]:
        """Edificios completados de una tribu."""
        return [b for b in self.buildings if b.tribe_id == tribe_id and b.completed]

    def count_type(self, tribe_id: int, btype: BuildingType) -> int:
        """Cuenta edificios completados de un tipo para una tribu."""
        return sum(
            1 for b in self.buildings
            if b.tribe_id == tribe_id and b.building_type == btype and b.completed
        )

    def can_build_at(self, x: int, y: int) -> bool:
        """Verifica si se puede construir en una posición (sin superposición)."""
        # Verificar un área 3x3 alrededor para evitar superposición visual
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                if (x + dx, y + dy) in self._building_map:
                    return False
        return True

    def start_building(
        self, btype: BuildingType, x: int, y: int, tribe_id: int,
    ) -> Building:
        """Inicia una nueva construcción."""
        building = Building(
            building_type=btype,
            x=x, y=y,
            tribe_id=tribe_id,
        )
        self.buildings.append(building)
        self._building_map[(x, y)] = building
        return building

    def work_on_building(self, building: Building, worker_count: int = 1) -> bool:
        """Avanza la construcción. Retorna True si se completó."""
        if building.completed:
            return True
        bdef = building.definition
        progress_per_tick = (100.0 / bdef["build_ticks"]) * (
            1.0 + 0.3 * max(0, worker_count - 1)
        )
        building.build_progress = min(100.0, building.build_progress + progress_per_tick)
        return building.completed

    def find_incomplete_building(self, tribe_id: int) -> Optional[Building]:
        """Busca un edificio sin completar de la tribu."""
        for b in self.buildings:
            if b.tribe_id == tribe_id and not b.completed:
                return b
        return None

    def find_nearest_shelter(
        self, tribe_id: int, x: float, y: float,
    ) -> Optional[Building]:
        """Busca el refugio/cabaña completado más cercano de la tribu."""
        best = None
        best_dist = float("inf")
        for b in self.buildings:
            if (b.tribe_id == tribe_id
                    and b.completed
                    and b.building_type in (BuildingType.SHELTER, BuildingType.HUT)):
                dist = ((b.x - x) ** 2 + (b.y - y) ** 2) ** 0.5
                if dist < best_dist:
                    best_dist = dist
                    best = b
        return best

    def find_nearest_gathering(
        self, tribe_id: int, x: float, y: float,
    ) -> Optional[Building]:
        """Busca el punto de reunión completado más cercano de la tribu."""
        best = None
        best_dist = float("inf")
        for b in self.buildings:
            if (b.tribe_id == tribe_id
                    and b.completed
                    and b.building_type == BuildingType.GATHERING):
                dist = ((b.x - x) ** 2 + (b.y - y) ** 2) ** 0.5
                if dist < best_dist:
                    best_dist = dist
                    best = b
        return best

    def find_nearest_well(
        self, tribe_id: int, x: float, y: float,
    ) -> Optional[Building]:
        """Busca el pozo completado más cercano de la tribu."""
        best = None
        best_dist = float("inf")
        for b in self.buildings:
            if (b.tribe_id == tribe_id
                    and b.completed
                    and b.building_type == BuildingType.WELL):
                dist = ((b.x - x) ** 2 + (b.y - y) ** 2) ** 0.5
                if dist < best_dist:
                    best_dist = dist
                    best = b
        return best

    def find_nearest_farm(
        self, tribe_id: int, x: float, y: float,
    ) -> Optional[Building]:
        """Busca el huerto completado más cercano de la tribu."""
        best = None
        best_dist = float("inf")
        for b in self.buildings:
            if (b.tribe_id == tribe_id
                    and b.completed
                    and b.building_type == BuildingType.FARM):
                dist = ((b.x - x) ** 2 + (b.y - y) ** 2) ** 0.5
                if dist < best_dist:
                    best_dist = dist
                    best = b
        return best

    def find_tribe_farms(self, tribe_id: int) -> list[Building]:
        """Retorna lista de huertos completados de la tribu."""
        return [
            b for b in self.buildings
            if b.tribe_id == tribe_id
            and b.completed
            and b.building_type == BuildingType.FARM
        ]

    def get_village_needs(
        self, tribe_id: int, member_count: int,
        has_natural_water: bool = True,
        agriculture_discovered: bool = False,
    ) -> Optional[BuildingType]:
        """Determina qué necesita construir la aldea a continuación."""
        shelters = self.count_type(tribe_id, BuildingType.SHELTER)
        huts = self.count_type(tribe_id, BuildingType.HUT)
        gatherings = self.count_type(tribe_id, BuildingType.GATHERING)
        storage = self.count_type(tribe_id, BuildingType.STORAGE)
        watchtowers = self.count_type(tribe_id, BuildingType.WATCHTOWER)
        wells = self.count_type(tribe_id, BuildingType.WELL)

        # Prioridad 1: 1 refugio por miembro (cada refugio = 1 ocupante)
        total_beds = shelters + huts * 2
        if total_beds < member_count:
            return BuildingType.SHELTER

        # Prioridad 2: punto de reunión (si no existe)
        if gatherings == 0 and member_count >= 3:
            return BuildingType.GATHERING

        # Prioridad 2b: pozo si no hay agua natural cerca
        if wells == 0 and not has_natural_water:
            return BuildingType.WELL

        # Prioridad 3: cabaña (mejora de refugio)
        if huts == 0 and member_count > 3:
            return BuildingType.HUT

        # Prioridad 4: almacén
        if storage == 0 and member_count >= 4:
            return BuildingType.STORAGE

        # Prioridad 5: atalaya
        if watchtowers == 0 and member_count >= 5:
            return BuildingType.WATCHTOWER

        # Prioridad 6: huerto (si descubrieron agricultura)
        farms = self.count_type(tribe_id, BuildingType.FARM)
        if agriculture_discovered and farms == 0:
            return BuildingType.FARM

        return None

    def find_nearest_storage(
        self, tribe_id: int, x: float, y: float,
    ) -> Optional[Building]:
        """Busca el almacén completado más cercano de la tribu con comida disponible."""
        best = None
        best_dist = float("inf")
        for b in self.buildings:
            if (b.tribe_id == tribe_id
                    and b.completed
                    and b.building_type == BuildingType.STORAGE
                    and b.food_stored > 0):
                dist = ((b.x - x) ** 2 + (b.y - y) ** 2) ** 0.5
                if dist < best_dist:
                    best_dist = dist
                    best = b
        return best

    def find_nearest_storage_with_space(
        self, tribe_id: int, x: float, y: float, max_capacity: float,
    ) -> Optional[Building]:
        """Busca el almacén completado más cercano con espacio disponible."""
        best = None
        best_dist = float("inf")
        for b in self.buildings:
            if (b.tribe_id == tribe_id
                    and b.completed
                    and b.building_type == BuildingType.STORAGE
                    and b.food_stored < max_capacity):
                dist = ((b.x - x) ** 2 + (b.y - y) ** 2) ** 0.5
                if dist < best_dist:
                    best_dist = dist
                    best = b
        return best

    def deposit_food(self, building: Building, amount: float, max_capacity: float) -> float:
        """Deposita comida en un almacén. Retorna la cantidad realmente depositada."""
        if building.building_type != BuildingType.STORAGE:
            return 0.0
        space = max_capacity - building.food_stored
        deposited = min(amount, space)
        building.food_stored += deposited
        return deposited

    def withdraw_food(self, building: Building, amount: float) -> float:
        """Retira comida del almacén. Retorna la cantidad realmente retirada."""
        if building.building_type != BuildingType.STORAGE:
            return 0.0
        withdrawn = min(amount, building.food_stored)
        building.food_stored -= withdrawn
        return withdrawn

    def damage_building(self, building: Building, amount: float):
        """Daña un edificio (por catástrofes, conflictos, etc.)."""
        building.health = max(0, building.health - amount)
        if building.health <= 0:
            self._remove_building(building)

    def _remove_building(self, building: Building):
        """Elimina un edificio destruido."""
        if building in self.buildings:
            self.buildings.remove(building)
        self._building_map.pop((building.x, building.y), None)
