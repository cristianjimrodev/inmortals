"""Sistema cultural: emergencia, rituales, tendencias y conocimiento heredado."""

from __future__ import annotations

from collections import Counter

import numpy as np

from src.core.config import (
    LifeStage,
    SimConfig,
    NUM_PRIMORDIAL_ELEMENTS,
    NUM_ACTIONS,
)
from src.entities.individual import Individual
from src.entities.tribe import Tribe


class CultureSystem:
    """Rastrea y actualiza las métricas culturales de las tribus."""

    def __init__(self, config: SimConfig):
        self._config = config
        self.update_interval: int = 100  # Actualizar cada 100 ticks

    def update(self, tribes: dict[int, Tribe], individuals: dict[str, Individual], tick: int):
        """Actualiza métricas culturales de todas las tribus."""
        if tick % self.update_interval != 0:
            return

        for tribe_id, tribe in tribes.items():
            members = [
                individuals[mid]
                for mid in tribe.member_ids
                if mid in individuals and individuals[mid].is_alive
            ]
            if not members:
                continue

            self._update_tribe_culture(tribe, members)

    def _update_tribe_culture(self, tribe: Tribe, members: list[Individual]):
        """Actualiza métricas culturales de una tribu."""
        # Guardar PE promedio anterior para calcular drift
        tribe.prev_avg_primordial = tribe.avg_primordial.copy()

        # Media de PE (genotipo cultural)
        pe_matrix = np.array([m.primordial_elements for m in members])
        tribe.avg_primordial = np.mean(pe_matrix, axis=0)

        # Centro territorial
        tribe.territory_center_x = np.mean([m.x for m in members])
        tribe.territory_center_y = np.mean([m.y for m in members])

        # Frecuencia de acciones (comportamiento cultural)
        action_counts: Counter[int] = Counter()
        for m in members:
            action_counts.update(m.action_history)
        total = sum(action_counts.values())
        if total > 0:
            tribe.action_frequency = {
                a: c / total for a, c in action_counts.items()
            }
        else:
            tribe.action_frequency = {}

        # Acciones conocidas por la tribu
        tribe.known_actions = set()
        for m in members:
            tribe.known_actions.update(m.discovered_actions)

        # Rituales: acciones que >50% de adultos realizan frecuentemente
        adults = [
            m for m in members
            if m.life_stage in (LifeStage.MATURATION, LifeStage.FULLNESS, LifeStage.DECLINE)
        ]
        if adults:
            tribe.ritual_actions = set()
            for action_id in range(NUM_ACTIONS):
                users_count = 0
                for m in adults:
                    if action_id in m.discovered_actions:
                        history_count = list(m.action_history).count(action_id)
                        if history_count >= 3:
                            users_count += 1
                if users_count / len(adults) > 0.5:
                    tribe.ritual_actions.add(action_id)

        # Drift cultural
        if tribe.prev_avg_primordial is not None:
            tribe.cultural_drift = float(
                np.linalg.norm(tribe.avg_primordial - tribe.prev_avg_primordial)
            )

        # Generaciones
        if members:
            max_gen = 0
            for m in members:
                # Extraer generación del ID: T{tribe}-G{gen}-{num}
                parts = m.id.split("-")
                if len(parts) >= 2 and parts[1].startswith("G"):
                    try:
                        gen = int(parts[1][1:])
                        max_gen = max(max_gen, gen)
                    except ValueError:
                        pass
            tribe.generation_count = max_gen

        # Auto-enseñanza de rituales a nuevos MATURATION
        new_maturations = [
            m for m in members
            if m.life_stage == LifeStage.MATURATION
        ]
        for nm in new_maturations:
            for ritual_id in tribe.ritual_actions:
                if ritual_id not in nm.discovered_actions:
                    nm.discovered_actions.add(ritual_id)

    def on_elder_death(self, deceased: Individual, tribe: Tribe, members: list[Individual]):
        """Pérdida de conocimiento exclusivo al morir un anciano."""
        if deceased.life_stage not in (LifeStage.DECLINE, LifeStage.EXTINCTION):
            return
        # Acciones que solo este individuo conocía
        other_actions = set()
        for m in members:
            if m.id != deceased.id and m.is_alive:
                other_actions.update(m.discovered_actions)
        exclusive = deceased.discovered_actions - other_actions
        # Estas acciones se pierden de la tribu
        tribe.known_actions -= exclusive

    def get_cultural_comparison(self, tribes: dict[int, Tribe]) -> dict:
        """Compara las culturas de todas las tribus."""
        comparison = {}

        tribe_list = list(tribes.values())
        for i, t1 in enumerate(tribe_list):
            for j, t2 in enumerate(tribe_list):
                if i >= j:
                    continue

                # Distancia cultural (PE)
                pe_dist = float(np.linalg.norm(t1.avg_primordial - t2.avg_primordial))

                # Superposición de rituales
                common_rituals = t1.ritual_actions & t2.ritual_actions
                all_rituals = t1.ritual_actions | t2.ritual_actions
                ritual_overlap = len(common_rituals) / max(len(all_rituals), 1)

                # Superposición de conocimiento
                common_known = t1.known_actions & t2.known_actions
                all_known = t1.known_actions | t2.known_actions
                knowledge_overlap = len(common_known) / max(len(all_known), 1)

                key = f"{t1.id}_vs_{t2.id}"
                comparison[key] = {
                    "pe_distance": round(pe_dist, 2),
                    "ritual_overlap": round(ritual_overlap, 3),
                    "knowledge_overlap": round(knowledge_overlap, 3),
                }

        return comparison

    def get_tribe_culture_summary(self, tribe: Tribe) -> dict:
        """Resumen cultural de una tribu para la UI."""
        # Top 5 acciones más frecuentes
        top_actions = sorted(
            tribe.action_frequency.items(),
            key=lambda x: x[1],
            reverse=True,
        )[:5]

        return {
            "tribe_id": tribe.id,
            "name": tribe.name,
            "rituals": sorted(tribe.ritual_actions),
            "top_actions": [(a, round(f, 3)) for a, f in top_actions],
            "known_actions_count": len(tribe.known_actions),
            "cultural_drift": round(tribe.cultural_drift, 4),
            "avg_primordial": tribe.avg_primordial.tolist(),
            "generation": tribe.generation_count,
        }
