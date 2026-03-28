"""Sistema de ecología: depredadores, comportamiento estacional, cadena alimentaria."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

import numpy as np

from src.core.config import (
    AnimalCategory,
    AnimalType,
    ANIMAL_DEFS,
    Season,
    SimConfig,
)

if TYPE_CHECKING:
    from src.core.world import World, Animal
    from src.entities.individual import Individual


class EcologySystem:
    """Gestiona depredadores, comportamiento estacional y cadena alimentaria."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 7777)

    # ------------------------------------------------------------------
    # Depredadores: movimiento y ataques
    # ------------------------------------------------------------------

    def update_predators(
        self,
        world: World,
        individuals: list[Individual],
        season: Season,
        tick: int,
    ):
        """Actualiza comportamiento de depredadores cada 2 ticks."""
        for animal in list(world.animals):
            adef = ANIMAL_DEFS.get(animal.animal_type)
            if adef is None or adef.get("category") != AnimalCategory.PREDATOR:
                continue

            # Hibernación de osos en invierno
            if adef.get("hibernates") and season == Season.WINTER:
                animal.is_hibernating = True
                continue
            animal.is_hibernating = False

            # Salud: si muere, eliminar
            if animal.health <= 0:
                world.remove_animal(animal.animal_id)
                continue

            speed = adef["speed"]

            # Buscar individuos cercanos
            detection = adef.get("detection_radius", 10.0)
            nearby_individuals = [
                ind for ind in individuals
                if ind.is_alive
                and ((ind.x - animal.x) ** 2 + (ind.y - animal.y) ** 2) <= detection ** 2
            ]

            # Lobos huyen de grupos grandes
            flee_size = self._config.predator_flee_group_size
            if len(nearby_individuals) >= flee_size:
                # Huir del centro del grupo
                if nearby_individuals:
                    avg_x = sum(i.x for i in nearby_individuals) / len(nearby_individuals)
                    avg_y = sum(i.y for i in nearby_individuals) / len(nearby_individuals)
                    dx = animal.x - avg_x
                    dy = animal.y - avg_y
                    dist = max((dx ** 2 + dy ** 2) ** 0.5, 0.01)
                    animal.heading_x = dx / dist
                    animal.heading_y = dy / dist
                    new_x = animal.x + animal.heading_x * speed * 1.5
                    new_y = animal.y + animal.heading_y * speed * 1.5
                    animal.x, animal.y = world.clamp_position(new_x, new_y)
                continue

            # Buscar presas animales (lobos → conejos, osos → ciervos)
            prey_target = self._find_animal_prey(animal, world)
            if prey_target is not None:
                dx = prey_target.x - animal.x
                dy = prey_target.y - animal.y
                dist = max((dx ** 2 + dy ** 2) ** 0.5, 0.01)
                if dist < 1.0:
                    # Cazar presa animal
                    world.remove_animal(prey_target.animal_id)
                    animal.health = min(animal.health + 20.0, adef["health"])
                else:
                    animal.heading_x += (dx / dist - animal.heading_x) * 0.2
                    animal.heading_y += (dy / dist - animal.heading_y) * 0.2
                    hmag = max((animal.heading_x ** 2 + animal.heading_y ** 2) ** 0.5, 0.01)
                    animal.heading_x /= hmag
                    animal.heading_y /= hmag
                    new_x = animal.x + animal.heading_x * speed
                    new_y = animal.y + animal.heading_y * speed
                    animal.x, animal.y = world.clamp_position(new_x, new_y)
                continue

            # Buscar individuos solitarios para atacar
            attack_range = adef.get("attack_range", 1.5)
            attack_damage = adef.get("attack_damage", 10)

            # Atacar individuo más cercano (si hay pocos)
            if nearby_individuals and len(nearby_individuals) < flee_size:
                target = min(
                    nearby_individuals,
                    key=lambda i: (i.x - animal.x) ** 2 + (i.y - animal.y) ** 2,
                )
                dx = target.x - animal.x
                dy = target.y - animal.y
                dist = max((dx ** 2 + dy ** 2) ** 0.5, 0.01)

                if dist < attack_range:
                    # Atacar
                    target.health = max(0.0, target.health - attack_damage)
                    # Emociones: miedo y dolor
                    target.emotion_fear = min(100.0, target.emotion_fear + 15.0)
                    target.emotion_anger = min(100.0, target.emotion_anger + 8.0)
                    # Guardianes/valientes pueden contraatacar
                    courage = getattr(target, "personality_courage", 50.0)
                    strength = target.physical_traits.get("strength", 50.0)
                    if courage > 50 and self._rng.random() < 0.4:
                        damage_to_pred = 5 + strength * 0.1
                        animal.health -= damage_to_pred
                else:
                    # Perseguir
                    animal.heading_x += (dx / dist - animal.heading_x) * 0.15
                    animal.heading_y += (dy / dist - animal.heading_y) * 0.15
                    hmag = max((animal.heading_x ** 2 + animal.heading_y ** 2) ** 0.5, 0.01)
                    animal.heading_x /= hmag
                    animal.heading_y /= hmag
                    new_x = animal.x + animal.heading_x * speed
                    new_y = animal.y + animal.heading_y * speed
                    animal.x, animal.y = world.clamp_position(new_x, new_y)
                continue

            # Sin objetivo: vagabundeo normal
            self._wander_predator(animal, speed, world)

    def _find_animal_prey(self, predator: Animal, world: World) -> Optional[Animal]:
        """Busca una presa animal para el depredador."""
        prey_types: dict[int, list[int]] = {
            AnimalType.LOBO: [AnimalType.CONEJO],
            AnimalType.OSO: [AnimalType.CIERVO],
        }
        target_types = prey_types.get(predator.animal_type, [])
        if not target_types:
            return None

        best = None
        best_dist = 15.0  # Radio máximo de caza
        for animal in world.animals:
            if animal.animal_id == predator.animal_id:
                continue
            if animal.animal_type not in target_types:
                continue
            dx = animal.x - predator.x
            dy = animal.y - predator.y
            dist = (dx ** 2 + dy ** 2) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best = animal
        return best

    def _wander_predator(self, animal: Animal, speed: float, world: World):
        """Vagabundeo aleatorio para depredadores."""
        if self._rng.random() < 0.05:
            angle = float(self._rng.uniform(0, 6.28))
            animal.heading_x = float(np.cos(angle))
            animal.heading_y = float(np.sin(angle))

        # Pull hacia origen
        dx = animal.origin_x - animal.x
        dy = animal.origin_y - animal.y
        dist = max((dx ** 2 + dy ** 2) ** 0.5, 0.01)
        if dist > 10.0:
            animal.heading_x += (dx / dist) * 0.1
            animal.heading_y += (dy / dist) * 0.1

        hmag = max((animal.heading_x ** 2 + animal.heading_y ** 2) ** 0.5, 0.01)
        animal.heading_x /= hmag
        animal.heading_y /= hmag

        new_x = animal.x + animal.heading_x * speed * 0.5
        new_y = animal.y + animal.heading_y * speed * 0.5
        animal.x, animal.y = world.clamp_position(new_x, new_y)

    # ------------------------------------------------------------------
    # Presas: huida de individuos y depredadores
    # ------------------------------------------------------------------

    def update_prey_behavior(self, world: World, individuals: list[Individual]):
        """Presas huyen de individuos cercanos y depredadores."""
        flee_radius = self._config.prey_flee_radius

        for animal in world.animals:
            adef = ANIMAL_DEFS.get(animal.animal_type)
            if adef is None or adef.get("category") != AnimalCategory.PREY:
                continue

            # Buscar amenazas cercanas (individuos + depredadores)
            threats_dx = 0.0
            threats_dy = 0.0
            has_threat = False

            # Huir de individuos
            for ind in individuals:
                if not ind.is_alive:
                    continue
                dx = animal.x - ind.x
                dy = animal.y - ind.y
                dist_sq = dx * dx + dy * dy
                if dist_sq < flee_radius ** 2 and dist_sq > 0.01:
                    dist = dist_sq ** 0.5
                    threats_dx += dx / dist
                    threats_dy += dy / dist
                    has_threat = True

            # Huir de depredadores
            for pred in world.animals:
                if pred.animal_id == animal.animal_id:
                    continue
                pred_def = ANIMAL_DEFS.get(pred.animal_type)
                if pred_def is None or pred_def.get("category") != AnimalCategory.PREDATOR:
                    continue
                dx = animal.x - pred.x
                dy = animal.y - pred.y
                dist_sq = dx * dx + dy * dy
                if dist_sq < (flee_radius * 1.5) ** 2 and dist_sq > 0.01:
                    dist = dist_sq ** 0.5
                    threats_dx += dx / dist * 2  # Más peso a depredadores
                    threats_dy += dy / dist * 2
                    has_threat = True

            if has_threat:
                mag = max((threats_dx ** 2 + threats_dy ** 2) ** 0.5, 0.01)
                speed = adef["speed"] * 1.5  # Velocidad de huida
                animal.heading_x = threats_dx / mag
                animal.heading_y = threats_dy / mag
                new_x = animal.x + animal.heading_x * speed
                new_y = animal.y + animal.heading_y * speed
                animal.x, animal.y = world.clamp_position(new_x, new_y)

    # ------------------------------------------------------------------
    # Comportamiento estacional
    # ------------------------------------------------------------------

    def apply_seasonal_activity(self, world: World, season: Season):
        """Aplica modificadores estacionales al movimiento de fauna."""
        for animal in world.animals:
            adef = ANIMAL_DEFS.get(animal.animal_type)
            if adef is None:
                continue
            seasonal = adef.get("seasonal_activity")
            if seasonal is None:
                continue
            # seasonal_activity modifica la probabilidad de moverse
            # (ya integrado en update_animals de world.py implícitamente)

    def get_seasonal_spawn_cap(self, base_cap: int, season: Season) -> int:
        """Caps dinámicos: más presas en primavera, menos en invierno."""
        season_mults = {
            Season.SPRING: 1.3,
            Season.SUMMER: 1.0,
            Season.AUTUMN: 0.8,
            Season.WINTER: 0.5,
        }
        mult = season_mults.get(season, 1.0)
        return max(2, int(base_cap * mult))
