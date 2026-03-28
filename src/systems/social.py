"""Sistema social: interacciones, selección de pareja, reproducción, conflictos."""

from __future__ import annotations

from typing import Optional

import numpy as np

from src.core.config import (
    Biome,
    LifeStage,
    Sex,
    SimConfig,
    NEED_REPRO,
    NEED_SOCIAL,
    NUM_PRIMORDIAL_ELEMENTS,
    NUM_FACULTIES,
    NUM_TOTAL_NEEDS,
)
from src.entities.individual import Individual
from src.entities.immortal import Immortal
from src.entities.tribe import Tribe
from src.entities.genetics import GeneticSystem
from src.core.world import World
from src.core.time_system import TimeSystem


class SocialSystem:
    """Gestiona interacciones sociales, reproducción y conflictos."""

    def __init__(self, config: SimConfig, genetics: GeneticSystem):
        self._config = config
        self._genetics = genetics
        self._rng = np.random.default_rng(config.world_seed + 4444)
        self._next_individual_id = 0
        self._generation_count: dict[int, int] = {}  # tribe_id -> max generation

    def set_initial_id_counter(self, count: int):
        """Establece el contador de IDs después de cargar."""
        self._next_individual_id = count

    def calculate_compatibility(self, ind1: Individual, ind2: Individual) -> float:
        """Calcula la compatibilidad entre dos individuos para reproducción."""
        # Incompatibilidades fundamentales
        if ind1.sex == ind2.sex:
            return -1.0
        if ind1.sex == Sex.ASEXUAL or ind2.sex == Sex.ASEXUAL:
            return -1.0
        if ind1.life_stage != LifeStage.FULLNESS or ind2.life_stage != LifeStage.FULLNESS:
            return -1.0

        # Similitud de PE (cosine similarity)
        pe1 = ind1.primordial_elements
        pe2 = ind2.primordial_elements
        pe_norm1 = np.linalg.norm(pe1)
        pe_norm2 = np.linalg.norm(pe2)
        pe_sim = 0.0
        if pe_norm1 > 0 and pe_norm2 > 0:
            pe_sim = float(np.dot(pe1, pe2) / (pe_norm1 * pe_norm2))

        # Complementariedad de facultades
        f1 = ind1.faculties
        f2 = ind2.faculties
        f_norm1 = np.linalg.norm(f1)
        f_norm2 = np.linalg.norm(f2)
        f_cos = 0.0
        if f_norm1 > 0 and f_norm2 > 0:
            f_cos = float(np.dot(f1, f2) / (f_norm1 * f_norm2))
        f_comp = 1.0 - f_cos  # Complementariedad

        # Alineación de necesidades
        n1 = ind1.needs
        n2 = ind2.needs
        n_norm1 = np.linalg.norm(n1)
        n_norm2 = np.linalg.norm(n2)
        need_align = 0.0
        if n_norm1 > 0 and n_norm2 > 0:
            need_align = float(np.dot(n1, n2) / (n_norm1 * n_norm2))

        # Acciones en común
        common = len(ind1.discovered_actions & ind2.discovered_actions)
        total = len(ind1.discovered_actions | ind2.discovered_actions)
        action_overlap = common / max(total, 1)

        # Score compuesto
        score = (
            self._config.compat_pe_weight * pe_sim
            + self._config.compat_f_weight * f_comp
            + self._config.compat_need_weight * need_align
            + self._config.compat_action_weight * action_overlap
        )

        # Bonus por relación existente
        rel = ind1.relationships.get(ind2.id, 0.0)
        score += rel / 200.0  # [-0.5, +0.5]

        return score

    def seek_mate(
        self, individual: Individual, nearby: list[Individual],
    ) -> Optional[Individual]:
        """Busca la mejor pareja entre los individuos cercanos."""
        if individual.sex == Sex.ASEXUAL:
            return None
        if individual.needs[NEED_REPRO] < self._config.repro_threshold:
            return None

        candidates = [
            ind for ind in nearby
            if ind.sex != individual.sex
            and ind.sex != Sex.ASEXUAL
            and ind.life_stage == LifeStage.FULLNESS
            and ind.needs[NEED_REPRO] > self._config.repro_threshold * 0.5
            and ind.is_alive
            and (not ind.is_busy() or ind.current_action_id == -2)  # Permite interrumpir construcción
        ]

        if not candidates:
            return None

        scores = []
        for c in candidates:
            s = self.calculate_compatibility(individual, c)
            if s > 0:
                scores.append((c, s))

        if not scores:
            return None

        scores.sort(key=lambda x: x[1], reverse=True)

        # Selección probabilística ponderada (no siempre el mejor)
        weights = np.array([s ** 2 for _, s in scores])
        weights /= weights.sum()
        idx = self._rng.choice(len(scores), p=weights)
        return scores[idx][0]

    def reproduce(
        self,
        parent1: Individual,
        parent2: Individual,
        world: World,
        time_system: TimeSystem,
        tribes: dict[int, Tribe],
    ) -> Optional[Individual]:
        """Crea un nuevo individuo descendiente de dos padres."""
        # Determinar posición: cerca de los padres (no en bosque lejano)
        mid_x = (parent1.x + parent2.x) / 2
        mid_y = (parent1.y + parent2.y) / 2

        # Spawnear hijo cerca de los padres (evitar agua)
        for _attempt in range(10):
            child_x = mid_x + float(self._rng.uniform(-1.5, 1.5))
            child_y = mid_y + float(self._rng.uniform(-1.5, 1.5))
            child_x, child_y = world.clamp_position(child_x, child_y)
            if world.is_walkable_pos(child_x, child_y):
                break
        birth_biome = world.get_biome_at(int(child_x), int(child_y)) or Biome.PRAIRIE

        # Herencia genética
        season = time_system.season
        child_pe = self._genetics.inherit(parent1, parent2, birth_biome, season)

        # Sexo del descendiente (50/50)
        child_sex = Sex.MALE if self._rng.random() < 0.5 else Sex.FEMALE

        # Tribu: hereda de uno de los padres (aleatorio)
        child_tribe = parent1.tribe_id if self._rng.random() < 0.5 else parent2.tribe_id

        # Generación
        gen = self._generation_count.get(child_tribe, 0) + 1
        self._generation_count[child_tribe] = gen

        # Crear ID
        self._next_individual_id += 1
        child_id = f"T{child_tribe}-G{gen}-{self._next_individual_id:03d}"

        child = Individual(
            individual_id=child_id,
            sex=child_sex,
            tribe_id=child_tribe,
            birth_tick=time_system.tick_count,
            x=child_x,
            y=child_y,
            primordial_elements=child_pe,
            config=self._config,
            parent_ids=(parent1.id, parent2.id),
        )

        # Añadir a la tribu
        if child_tribe in tribes:
            tribes[child_tribe].add_member(child_id)
            tribes[child_tribe].total_births += 1

        # Asignar cuidador al bebé (padre aleatorio que no tenga ya un dependiente)
        possible_caretakers = [p for p in (parent1, parent2) if p.dependent_id is None]
        if not possible_caretakers:
            possible_caretakers = [parent1, parent2]  # Si ambos tienen dependiente, elegir cualquiera
        caretaker = possible_caretakers[int(self._rng.integers(0, len(possible_caretakers)))]
        child.caretaker_id = caretaker.id
        caretaker.dependent_id = child.id

        # Satisfacer impulso reproductivo de los padres
        parent1.needs[NEED_REPRO] = 0.0
        parent2.needs[NEED_REPRO] = 0.0

        # Mejorar relación entre padres
        parent1.relationships[parent2.id] = parent1.relationships.get(parent2.id, 0) + 30
        parent2.relationships[parent1.id] = parent2.relationships.get(parent1.id, 0) + 30

        return child

    def interact(self, ind1: Individual, ind2: Individual):
        """Interacción social entre dos individuos cercanos.

        La recuperación de NEED_SOCIAL es progresiva (tick a tick mientras
        socializan, gestionada en simulation.py), aquí solo se manejan
        relaciones y compatibilidad.
        """
        cross_tribe = ind1.tribe_id != ind2.tribe_id

        # Ajustar relaciones
        current_rel = ind1.relationships.get(ind2.id, 0.0)

        # La afinidad depende de compatibilidad cultural (PE similares)
        pe_diff = np.linalg.norm(ind1.primordial_elements - ind2.primordial_elements)
        max_diff = np.sqrt(NUM_PRIMORDIAL_ELEMENTS * 100**2)
        similarity = 1.0 - (pe_diff / max_diff)

        rel_change = (similarity - 0.5) * 2.0  # [-1, +1]
        rel_change *= self._rng.uniform(0.5, 1.5)  # Variación

        # Inter-tribal: relación cambia más lento (desconfianza inicial)
        if cross_tribe:
            rel_change *= 0.6

        new_rel = np.clip(current_rel + rel_change, -100.0, 100.0)
        ind1.relationships[ind2.id] = float(new_rel)
        ind2.relationships[ind1.id] = float(new_rel)

    def check_conflict(self, ind1: Individual, ind2: Individual) -> Optional[str]:
        """Verifica si hay conflicto entre dos individuos.

        Returns:
            'ind1_wins', 'ind2_wins', o None si no hay conflicto.
        """
        # Probabilidad de conflicto basada en relación negativa
        rel = ind1.relationships.get(ind2.id, 0.0)
        if rel > -20:
            return None  # No hay tensión suficiente

        conflict_prob = abs(rel) / 500.0  # Máx ~20% con rel=-100
        if self._rng.random() > conflict_prob:
            return None

        # Resolución: fuerza física (strength*0.6 + avg_faculty*0.4)
        str1 = ind1.physical_traits.get("strength", 50.0) * 0.6 + float(np.mean(ind1.faculties)) * 0.4
        str2 = ind2.physical_traits.get("strength", 50.0) * 0.6 + float(np.mean(ind2.faculties)) * 0.4

        # Con variación aleatoria
        str1 *= self._rng.uniform(0.7, 1.3)
        str2 *= self._rng.uniform(0.7, 1.3)

        if str1 > str2:
            # ind1 gana: ind2 pierde salud + necesidades
            winner_strength = ind1.physical_traits.get("strength", 50.0)
            damage = 5.0 + winner_strength * 0.15  # 5-20 pts de daño
            ind2.health = max(0.0, ind2.health - damage)
            ind2.needs[NEED_SOCIAL] -= 10
            ind2.faculties -= self._rng.uniform(0, 1, size=NUM_FACULTIES)
            ind2.faculties = np.clip(ind2.faculties, 0, 100)
            return "ind1_wins"
        else:
            winner_strength = ind2.physical_traits.get("strength", 50.0)
            damage = 5.0 + winner_strength * 0.15
            ind1.health = max(0.0, ind1.health - damage)
            ind1.needs[NEED_SOCIAL] -= 10
            ind1.faculties -= self._rng.uniform(0, 1, size=NUM_FACULTIES)
            ind1.faculties = np.clip(ind1.faculties, 0, 100)
            return "ind2_wins"

    def check_tribe_change(self, individual: Individual, tribes: dict[int, Tribe], all_individuals: list[Individual]):
        """Verifica si un individuo debería cambiar de tribu."""
        if isinstance(individual, Immortal):
            return  # Los inmortales no cambian de tribu fácilmente

        # Condiciones: baja satisfacción social + alta afinidad con otra tribu
        if individual.needs[NEED_SOCIAL] > 40:
            return  # Suficientemente satisfecho

        # Calcular afinidad media con cada tribu
        best_tribe = individual.tribe_id
        best_affinity = -float("inf")

        for tribe_id, tribe in tribes.items():
            if tribe_id == individual.tribe_id:
                continue

            affinities = []
            for member_id in tribe.member_ids:
                rel = individual.relationships.get(member_id, 0.0)
                affinities.append(rel)

            if affinities:
                avg_affinity = np.mean(affinities)
                if avg_affinity > best_affinity and avg_affinity > 20:
                    best_affinity = avg_affinity
                    best_tribe = tribe_id

        if best_tribe != individual.tribe_id:
            # Cambiar de tribu
            old_tribe = tribes.get(individual.tribe_id)
            new_tribe = tribes.get(best_tribe)
            if old_tribe and new_tribe:
                old_tribe.remove_member(individual.id)
                new_tribe.add_member(individual.id)
                individual.tribe_id = best_tribe

    def start_mourning(
        self,
        mourner: Individual,
        deceased_id: str,
        current_tick: int,
    ):
        """Inicia el duelo por un individuo muerto."""
        rel = mourner.relationships.get(deceased_id, 0.0)
        if rel <= 0:
            return  # No hay duelo por individuos con relación negativa

        # Duración proporcional a la relación
        duration = self._config.mourning_base_ticks + int(
            (rel / 100.0) * self._config.mourning_scale_ticks
        )
        mourner.mourning_target_id = deceased_id
        mourner.mourning_end_tick = current_tick + duration
        mourner.mourning_intensity = min(rel / 100.0, 1.0)

    def update_mourning(self, individual: Individual, current_tick: int):
        """Actualiza estado de duelo."""
        if individual.mourning_target_id is None:
            return
        if individual.mourning_end_tick is not None and current_tick >= individual.mourning_end_tick:
            individual.mourning_target_id = None
            individual.mourning_end_tick = None
            individual.mourning_intensity = 0.0
