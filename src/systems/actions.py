"""Sistema de habilidades: crecimiento por práctica, enseñanza social.

Reemplaza el antiguo pool de 50 acciones abstractas con un sistema simple:
- Los individuos mejoran habilidades al realizar actividades concretas.
- La enseñanza social permite transferir habilidades entre individuos.
"""

from __future__ import annotations

from typing import Optional

import numpy as np

from src.core.config import (
    LifeStage,
    SimConfig,
    NUM_SKILLS,
    SKILL_GATHERING,
    SKILL_HUNTING,
    SKILL_BUILDING,
    SKILL_CRAFTING,
    SKILL_SOCIAL,
    SKILL_FARMING,
    STAGE_MODIFIERS,
)
from src.entities.individual import Individual


class ActionSystem:
    """Gestiona el crecimiento de habilidades y la enseñanza social."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 1111)
        # Retro-compat: lista vacía de acciones
        self.actions: list = []

    # ------------------------------------------------------------------
    # Crecimiento de habilidades por actividad
    # ------------------------------------------------------------------

    def on_activity(self, individual: Individual, skill_idx: int, intensity: float = 1.0):
        """Llamar cuando un individuo realiza una actividad.

        Mejora la habilidad correspondiente según intensidad y genética.
        """
        base_amount = self._config.skill_growth_on_use * intensity
        individual.improve_skill(skill_idx, base_amount)

    def on_gather(self, individual: Individual):
        self.on_activity(individual, SKILL_GATHERING)

    def on_hunt(self, individual: Individual):
        self.on_activity(individual, SKILL_HUNTING)

    def on_build(self, individual: Individual):
        self.on_activity(individual, SKILL_BUILDING, 0.5)

    def on_craft(self, individual: Individual):
        self.on_activity(individual, SKILL_CRAFTING)

    def on_socialize(self, individual: Individual):
        self.on_activity(individual, SKILL_SOCIAL, 0.3)

    def on_farm(self, individual: Individual):
        self.on_activity(individual, SKILL_FARMING)

    # ------------------------------------------------------------------
    # Decay de habilidades por edad
    # ------------------------------------------------------------------

    def decay_skills(self, individual: Individual, dt: float = 1.0):
        """Aplica el decaimiento de habilidades según etapa vital."""
        mods = STAGE_MODIFIERS[individual.life_stage]
        decay_rate = mods["skill_decay_rate"]
        base_decay = self._config.base_skill_decay * decay_rate * dt
        individual.skills -= base_decay
        individual.skills = np.clip(individual.skills, 0.0, 100.0)

    # ------------------------------------------------------------------
    # Enseñanza social
    # ------------------------------------------------------------------

    def check_social_discovery(
        self,
        learner: Individual,
        teacher: Individual,
        near_gathering: bool = False,
    ) -> list[int]:
        """Transferencia de conocimiento: el aprendiz mejora habilidades del maestro.

        Returns:
            Lista de índices de habilidades mejoradas (para logs).
        """
        learned = []

        elder_mult = 1.0
        if hasattr(teacher, "life_stage") and teacher.life_stage == LifeStage.DECLINE:
            elder_mult = self._config.elder_teaching_multiplier

        gathering_mult = self._config.gathering_learning_multiplier if near_gathering else 1.0

        for si in range(NUM_SKILLS):
            # Solo enseña si el maestro sabe más que el aprendiz
            gap = teacher.skills[si] - learner.skills[si]
            if gap < 5.0:
                continue
            # Probabilidad proporcional al gap
            prob = (gap / 100.0) * 0.05 * elder_mult * gathering_mult
            if self._rng.random() < prob:
                learner.improve_skill(si, gap * 0.02 * elder_mult)
                learned.append(si)

        return learned

    # ------------------------------------------------------------------
    # Retro-compat: métodos que otros sistemas pueden llamar
    # ------------------------------------------------------------------

    def check_discoveries(self, individual: Individual):
        """Retro-compat: no-op (ya no hay acciones abstractas que descubrir)."""
        pass

    def get_available_actions(self, individual, world, nearby_individuals) -> list[int]:
        """Retro-compat: devuelve lista vacía."""
        return []

    def execute_action(self, individual, action_id, target=None, world=None):
        """Retro-compat: no-op."""
        pass

    def tick_action(self, individual: Individual) -> bool:
        """Retro-compat: no-op, devuelve False."""
        return False

    def get_action_def(self, action_id: int):
        """Retro-compat: devuelve None."""
        return None
