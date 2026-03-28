"""Clase Immortal: especialización de Individual que nunca muere."""

from __future__ import annotations

from typing import Optional

import numpy as np

from src.core.config import (
    LifeStage,
    Sex,
    SimConfig,
    NEED_HUNGER,
    NEED_SLEEP,
    NEED_SOCIAL,
    NEED_REPRO,
    NEED_THIRST,
)
from src.entities.individual import Individual


class Immortal(Individual):
    """Un individuo inmortal. Siempre en Plenitud, nunca muere."""

    __slots__ = ("is_revealed", "reveal_tick")

    def __init__(
        self,
        individual_id: str,
        tribe_id: int,
        birth_tick: int,
        x: float,
        y: float,
        primordial_elements: np.ndarray,
        config: SimConfig,
    ):
        super().__init__(
            individual_id=individual_id,
            sex=Sex.ASEXUAL,
            tribe_id=tribe_id,
            birth_tick=birth_tick,
            x=x,
            y=y,
            primordial_elements=primordial_elements,
            config=config,
            parent_ids=None,
        )
        self.is_revealed = False
        self.reveal_tick: Optional[int] = None

        # Empezar con facultades más altas (ya en Plenitud)
        # Usar operación in-place para mantener sincronía con alias skills/faculties
        self.faculties *= 1.5
        np.clip(self.faculties, 0.0, 100.0, out=self.faculties)
        self.life_stage = LifeStage.FULLNESS

        # Inmortales: techo de facultades alto (95 para todas)
        # In-place para mantener sincronía con alias skill_ceilings/faculty_ceilings
        self.faculty_ceilings[:] = 95.0

        # Sin impulso reproductivo
        self.needs[NEED_REPRO] = 0.0

    def get_life_progress(self, current_tick: int) -> float:
        """Los inmortales siempre están en medio de Plenitud."""
        return 0.5  # Mitad de la vida = centro de Plenitud

    def update_life_stage(self, current_tick: int):
        """Los inmortales siempre están en Plenitud."""
        self.life_stage = LifeStage.FULLNESS

    def die(self, tick: int, cause: str):
        """Los inmortales no pueden morir."""
        pass  # Ignorar

    def enforce_immortal_rules(self):
        """Aplica las reglas de inmortalidad cada tick."""
        # Necesidades básicas nunca bajan del suelo
        floor = self._config.immortal_need_floor
        self.needs[NEED_HUNGER] = max(self.needs[NEED_HUNGER], floor)
        self.needs[NEED_SLEEP] = max(self.needs[NEED_SLEEP], floor)
        self.needs[NEED_SOCIAL] = max(self.needs[NEED_SOCIAL], floor)
        self.needs[NEED_THIRST] = max(self.needs[NEED_THIRST], floor)

        # Sin impulso reproductivo
        self.needs[NEED_REPRO] = 0.0

        # Siempre en Plenitud
        self.life_stage = LifeStage.FULLNESS

        # Salud siempre máxima
        self.health = self._config.health_initial
        self.body_temperature = self._config.body_temp_normal
        self.diseases.clear()

    def check_revelation(self, tribe_members: list[Individual], current_tick: int):
        """Verifica si la tribu descubre que este individuo es inmortal."""
        if self.is_revealed:
            return

        # Buscar mortales contemporáneos (nacidos cerca del mismo tick)
        lifecycle = self._config.ticks_per_lifecycle
        contemporaries = [
            m for m in tribe_members
            if m.id != self.id
            and abs(m.birth_tick - self.birth_tick) < lifecycle * 0.15
            and not isinstance(m, Immortal)
        ]

        if len(contemporaries) < self._config.revelation_min_witnesses:
            return

        # Si todos los contemporáneos están muertos o en Extinción
        all_aged = all(
            not m.is_alive or m.life_stage == LifeStage.EXTINCTION
            for m in contemporaries
        )

        if all_aged:
            self.is_revealed = True
            self.reveal_tick = current_tick

    def get_stats_dict(self) -> dict:
        """Estadísticas del inmortal."""
        stats = super().get_stats_dict()
        stats["is_immortal"] = True
        stats["is_revealed"] = self.is_revealed
        stats["reveal_tick"] = self.reveal_tick
        return stats

    def __repr__(self) -> str:
        revealed = "REVEALED" if self.is_revealed else "HIDDEN"
        return f"Immortal({self.id}, {self.life_stage.name}, {revealed})"
