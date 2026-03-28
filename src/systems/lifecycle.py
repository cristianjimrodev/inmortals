"""Sistema de ciclo de vida: envejecimiento, etapas vitales, muerte natural."""

from __future__ import annotations

import numpy as np

from src.core.config import (
    LifeStage,
    STAGE_MODIFIERS,
    SimConfig,
    NUM_FACULTIES,
)
from src.entities.individual import Individual
from src.entities.immortal import Immortal


class LifecycleSystem:
    """Gestiona el envejecimiento y las etapas vitales."""

    def __init__(self, config: SimConfig):
        self._config = config

    def update(self, individual: Individual, current_tick: int):
        """Actualización completa del ciclo vital por tick."""
        # Los inmortales tienen reglas especiales
        if isinstance(individual, Immortal):
            individual.enforce_immortal_rules()
            return

        # Actualizar etapa vital
        individual.update_life_stage(current_tick)

        # Aplicar efectos de envejecimiento sobre facultades
        self._age_faculty_update(individual)

        # Verificar muerte natural
        if self._config.ticks_per_lifecycle > 0:
            progress = individual.get_life_progress(current_tick)
            if progress >= 1.0:
                individual.die(current_tick, "natural_death")

    def _age_faculty_update(self, individual: Individual):
        """Aplica el decaimiento/crecimiento de facultades según la edad."""
        mods = STAGE_MODIFIERS[individual.life_stage]
        decay_rate = mods["faculty_decay_rate"]
        max_cap = mods["max_faculty_cap"]

        for i in range(NUM_FACULTIES):
            # Decaimiento natural por edad
            decay = self._config.base_faculty_decay * decay_rate
            individual.faculties[i] -= decay

            # Techo efectivo: min(cap de etapa, ceiling individual derivado de PE)
            effective_cap = min(max_cap, individual.faculty_ceilings[i])
            if individual.faculties[i] > effective_cap:
                individual.faculties[i] = effective_cap

            # Clamp
            individual.faculties[i] = max(0.0, min(individual.faculties[i], 100.0))

    def get_stage_info(self, individual: Individual, current_tick: int) -> dict:
        """Información detallada de la etapa vital."""
        progress = individual.get_life_progress(current_tick)
        mods = STAGE_MODIFIERS[individual.life_stage]

        return {
            "stage": individual.life_stage.name,
            "progress": round(progress * 100, 1),
            "can_reproduce": mods["can_reproduce"],
            "movement_speed": mods["movement_speed"],
            "faculty_growth_rate": mods["faculty_growth_rate"],
            "faculty_decay_rate": mods["faculty_decay_rate"],
        }

    def get_remaining_ticks(self, individual: Individual, current_tick: int) -> int:
        """Ticks restantes de vida."""
        if isinstance(individual, Immortal):
            return -1  # Infinito
        elapsed = current_tick - individual.birth_tick
        return max(0, self._config.ticks_per_lifecycle - elapsed)

    def get_age_description(self, individual: Individual, current_tick: int) -> str:
        """Descripción textual de la edad."""
        if isinstance(individual, Immortal):
            ticks_alive = current_tick - individual.birth_tick
            lifecycles = ticks_alive / max(self._config.ticks_per_lifecycle, 1)
            return f"Inmortal ({lifecycles:.1f} vidas)"

        progress = individual.get_life_progress(current_tick)
        return f"{progress * 100:.1f}% de vida"
