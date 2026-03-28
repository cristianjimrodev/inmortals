"""Sistema de domesticación: animales domésticos, corrales, cría."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

import numpy as np

from src.core.config import (
    AnimalCategory,
    AnimalType,
    ANIMAL_DEFS,
    SimConfig,
)

if TYPE_CHECKING:
    from src.core.world import World
    from src.entities.individual import Individual
    from src.entities.tribe import Tribe


class DomesticationSystem:
    """Gestiona la domesticación de animales y corrales."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 8888)

    def check_domestication_discovery(
        self, tribe: Tribe, members: list[Individual], tick: int,
    ) -> bool:
        """Verifica si una tribu descubre la domesticación.

        Requiere: agricultura descubierta + avg faculty >= threshold.
        """
        if getattr(tribe, "domestication_discovered", False):
            return False
        if not tribe.agriculture_discovered:
            return False
        if not members:
            return False

        avg_faculty = float(np.mean([np.mean(m.faculties) for m in members]))
        if avg_faculty >= self._config.domestication_faculty_threshold:
            tribe.domestication_discovered = True
            return True
        return False

    def update_domestic_animals(self, world: World, tribes: dict, tick: int):
        """Actualiza animales domésticos: permanecen cerca del campamento, cría."""
        for animal in world.animals:
            adef = ANIMAL_DEFS.get(animal.animal_type)
            if adef is None or adef.get("category") != AnimalCategory.DOMESTIC:
                continue

            tribe = tribes.get(animal.tribe_id)
            if tribe is None:
                continue

            # Mantener cerca del campamento
            dx = tribe.territory_center_x - animal.x
            dy = tribe.territory_center_y - animal.y
            dist = max((dx ** 2 + dy ** 2) ** 0.5, 0.01)
            if dist > 8.0:
                # Pull hacia campamento
                speed = adef.get("speed", 0.03)
                animal.heading_x = dx / dist
                animal.heading_y = dy / dist
                animal.x += animal.heading_x * speed
                animal.y += animal.heading_y * speed
                animal.x, animal.y = world.clamp_position(animal.x, animal.y)

    def try_breed(self, world: World, tribe: Tribe, tick: int) -> bool:
        """Intenta criar un animal doméstico en el corral.

        Returns:
            True si se crió un animal.
        """
        if not getattr(tribe, "domestication_discovered", False):
            return False

        # Contar animales domésticos de esta tribu
        domestic_count = sum(
            1 for a in world.animals
            if a.tribe_id == tribe.id
            and ANIMAL_DEFS.get(a.animal_type, {}).get("category") == AnimalCategory.DOMESTIC
        )
        if domestic_count >= self._config.corral_max_animals:
            return False

        # Necesita al menos 2 del mismo tipo para criar
        type_counts: dict[int, int] = {}
        for a in world.animals:
            if a.tribe_id == tribe.id:
                adef = ANIMAL_DEFS.get(a.animal_type)
                if adef and adef.get("category") == AnimalCategory.DOMESTIC:
                    type_counts[a.animal_type] = type_counts.get(a.animal_type, 0) + 1

        for atype, count in type_counts.items():
            if count >= 2 and self._rng.random() < 0.3:
                # Crear nuevo animal doméstico
                x = tribe.territory_center_x + float(self._rng.uniform(-3, 3))
                y = tribe.territory_center_y + float(self._rng.uniform(-3, 3))
                x, y = world.clamp_position(x, y)
                adef = ANIMAL_DEFS[atype]
                from src.core.world import Animal
                animal = Animal(
                    animal_id=world._next_animal_id,
                    animal_type=atype,
                    x=x, y=y,
                    origin_x=x, origin_y=y,
                    hunger_value=adef.get("hunger_value", 20),
                    health=adef.get("health", 50.0),
                    tribe_id=tribe.id,
                )
                world._next_animal_id += 1
                world.animals.append(animal)
                return True

        return False
