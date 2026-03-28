"""Sistema de necesidades: 5 necesidades reales con tasas per-individuo."""

from __future__ import annotations

import numpy as np

from src.core.config import (
    LifeStage,
    STAGE_MODIFIERS,
    SimConfig,
    NEED_HUNGER,
    NEED_SLEEP,
    NEED_REPRO,
    NEED_SOCIAL,
    NEED_THIRST,
    NUM_BASIC_NEEDS,
    NUM_TOTAL_NEEDS,
    NUM_SKILLS,
    Sex,
)
from src.entities.individual import Individual


class NeedsSystem:
    """Gestiona las 5 necesidades reales de cada individuo."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 3333)

    def get_camp_distance_penalty(self, individual: Individual, tribe_cx: float, tribe_cy: float) -> float:
        """Penalización por distancia al campamento (1.0 = sin penalización, max 2.0)."""
        dx = individual.x - tribe_cx
        dy = individual.y - tribe_cy
        dist = (dx ** 2 + dy ** 2) ** 0.5
        max_r = individual.param_wander_radius
        if dist <= max_r * 0.6:
            return 1.0
        ratio = dist / max(max_r, 1.0)
        if ratio <= 1.0:
            return 1.0 + (ratio - 0.6) * 1.0  # 1.0 → 1.4
        return min(1.4 + (ratio - 1.0) * 0.6, 2.0)  # Max 2.0 (antes era 8.0)

    def decay(
        self,
        individual: Individual,
        dt: float,
        tribe_cx: float = 0.0,
        tribe_cy: float = 0.0,
        individual_index: dict | None = None,
    ):
        """Aplica el decaimiento natural de necesidades por tick.

        Usa tasas PER-INDIVIDUO almacenadas en individual.param_*.
        """
        stage_mods = STAGE_MODIFIERS[individual.life_stage]
        need_mult = stage_mods["need_decay_multiplier"]

        camp_penalty = self.get_camp_distance_penalty(individual, tribe_cx, tribe_cy)

        # Reducción de decay para bebés GROWTH con cuidador cerca
        baby_care_mult = 1.0
        if (individual.life_stage == LifeStage.GROWTH
                and individual.caretaker_id is not None
                and individual_index is not None):
            caretaker = individual_index.get(individual.caretaker_id)
            if caretaker and caretaker.is_alive and individual.distance_to(caretaker) < 3.0:
                baby_care_mult = 0.3  # 70% menos decay (antes 50%)

        is_sleeping = (individual.current_action_id == -1 and individual.action_progress > 0)

        # --- Hambre: NO decae al dormir ---
        if not is_sleeping:
            hunger_decay = individual.param_hunger_decay * need_mult * camp_penalty * baby_care_mult * dt
            if individual.is_busy():
                hunger_decay *= 1.2
            individual.needs[NEED_HUNGER] -= hunger_decay

        # --- Sed: NO decae al dormir ---
        if not is_sleeping:
            thirst_decay = individual.param_thirst_decay * need_mult * camp_penalty * dt
            if individual.is_busy():
                thirst_decay *= 1.1
            individual.needs[NEED_THIRST] -= thirst_decay

        # --- Sueño: NO decae al dormir ---
        if not is_sleeping:
            sleep_decay = individual.param_sleep_decay * need_mult * camp_penalty * dt
            if individual.is_busy():
                sleep_decay *= 1.1
            individual.needs[NEED_SLEEP] -= sleep_decay

        # --- Impulso reproductivo: crece en Plenitud ---
        if (
            individual.life_stage == LifeStage.FULLNESS
            and individual.sex != Sex.ASEXUAL
        ):
            individual.needs[NEED_REPRO] += self._config.repro_growth_rate * dt
            individual.needs[NEED_REPRO] = min(individual.needs[NEED_REPRO], 100.0)
        else:
            individual.needs[NEED_REPRO] = max(individual.needs[NEED_REPRO] - 0.0001 * dt, 0.0)

        # --- Social: decae, más lento si hay gente cerca ---
        # SOCIAL NO MATA — solo causa tristeza (gestionado en emociones)
        social_decay = individual.param_social_decay * need_mult * dt
        individual.needs[NEED_SOCIAL] -= social_decay

        # --- Recuperación pasiva de habilidades ---
        stage_max_cap = stage_mods["max_skill_cap"]
        avg_survival = float(
            (individual.needs[NEED_HUNGER] + individual.needs[NEED_SLEEP]
             + individual.needs[NEED_THIRST]) / 3.0
        )
        for si in range(NUM_SKILLS):
            effective_cap = min(individual.skill_ceilings[si], stage_max_cap)
            # Recuperación lenta si necesidades cubiertas
            if avg_survival > 50 and individual.skills[si] < effective_cap:
                recovery = (avg_survival - 50) / 50.0 * self._config.skill_passive_recovery * dt
                individual.skills[si] = min(individual.skills[si] + recovery, effective_cap)
            # Enforce techo
            if individual.skills[si] > effective_cap:
                individual.skills[si] = effective_cap

        # Clamp
        individual.needs = np.clip(individual.needs, 0.0, 100.0)
        individual.skills = np.clip(individual.skills, 0.0, 100.0)

    def reduce_social_decay(self, individual: Individual, nearby_count: int, dt: float):
        """Reduce el decaimiento social si hay individuos cerca."""
        if nearby_count > 0:
            bonus = min(nearby_count * 0.0003, 0.0015) * dt
            individual.needs[NEED_SOCIAL] = min(
                individual.needs[NEED_SOCIAL] + bonus, 100.0,
            )

    def satisfy(self, individual: Individual, need_idx: int, amount: float):
        """Satisface parcial o totalmente una necesidad."""
        individual.needs[need_idx] = min(
            individual.needs[need_idx] + amount, 100.0,
        )

    def check_death(self, individual: Individual) -> str | None:
        """Verifica si el individuo debe morir por necesidad básica a 0 o salud a 0.

        NOTA: Social NO mata — solo causa penalizaciones emocionales.
        """
        if individual.needs[NEED_HUNGER] <= 0:
            return "starvation"
        if individual.needs[NEED_THIRST] <= 0:
            return "dehydration"
        if individual.needs[NEED_SLEEP] <= 0:
            return "exhaustion"
        # Social ya NO mata
        if individual.health <= 0:
            return "health_failure"
        return None

    def get_most_urgent_need(self, individual: Individual) -> int:
        """Devuelve el índice de la necesidad más urgente (más baja)."""
        basic = individual.needs[:NUM_BASIC_NEEDS].copy()
        if individual.life_stage != LifeStage.FULLNESS:
            basic[NEED_REPRO] = 100.0
        if individual.needs[NEED_REPRO] > self._config.repro_threshold:
            basic[NEED_REPRO] = 100.0 - individual.needs[NEED_REPRO]
        # Social no es urgente para supervivencia
        basic[NEED_SOCIAL] = max(basic[NEED_SOCIAL], 30.0)
        return int(np.argmin(basic))

    def get_need_urgencies(self, individual: Individual) -> np.ndarray:
        """Devuelve un vector de urgencias (100 = máxima urgencia)."""
        urgencies = np.zeros(NUM_TOTAL_NEEDS, dtype=np.float64)
        for i in range(NUM_BASIC_NEEDS):
            urgencies[i] = 100.0 - individual.needs[i]
        # Reproducción: urgencia crece con el valor
        if individual.needs[NEED_REPRO] > self._config.repro_threshold:
            urgencies[NEED_REPRO] = individual.needs[NEED_REPRO]
        else:
            urgencies[NEED_REPRO] = 0.0
        # Social es menos urgente (no mata)
        urgencies[NEED_SOCIAL] *= 0.5
        return urgencies

    # ------------------------------------------------------------------
    # Retro-compat: métodos que otros sistemas pueden llamar
    # ------------------------------------------------------------------

    def get_weight_matrices(self) -> dict:
        """Retro-compat: devuelve dict vacío (ya no hay matrices de pesos)."""
        return {"W": [], "V": [], "urgency_faculty_impact": []}

    def load_weight_matrices(self, data: dict):
        """Retro-compat: no-op."""
        pass

    # ------------------------------------------------------------------
    # Temperatura corporal
    # ------------------------------------------------------------------

    def update_body_temperature(
        self,
        individual: Individual,
        tile_temp: float,
        in_shelter: bool,
        dt: float = 1.0,
    ):
        config = self._config
        target_body = config.body_temp_normal

        env_temp = tile_temp
        if in_shelter:
            comfort = 22.5
            env_temp += (comfort - env_temp) * 0.4

        resilience = individual.physical_traits.get("resilience", 50.0) / 100.0
        env_factor = 1.0 - resilience * 0.4

        homeostasis_pull = (target_body - individual.body_temperature) * 0.004 * dt
        env_pull = (env_temp - individual.body_temperature) * config.body_temp_adapt_rate * env_factor * dt

        individual.body_temperature += homeostasis_pull + env_pull
        individual.body_temperature = max(25.0, min(45.0, individual.body_temperature))

    def check_temperature_damage(self, individual: Individual, dt: float = 1.0):
        config = self._config
        temp = individual.body_temperature

        if temp < config.body_temp_min_safe:
            severity = (config.body_temp_min_safe - temp) / 5.0
            individual.health -= config.health_temp_damage * severity * dt
            individual.skills -= 0.0001 * severity * dt
        elif temp > config.body_temp_max_safe:
            severity = (temp - config.body_temp_max_safe) / 5.0
            individual.health -= config.health_temp_damage * severity * dt
            individual.skills -= 0.0001 * severity * dt

        individual.health = max(0.0, individual.health)
        individual.skills = np.clip(individual.skills, 0.0, 100.0)

    # ------------------------------------------------------------------
    # Salud
    # ------------------------------------------------------------------

    def update_health(
        self,
        individual: Individual,
        in_shelter: bool,
        dt: float = 1.0,
    ):
        config = self._config

        regen = config.health_natural_regen * dt
        if in_shelter:
            regen = config.health_shelter_regen * dt

        avg_nutrition = (individual.needs[NEED_HUNGER] + individual.needs[NEED_THIRST]) / 2.0
        if avg_nutrition > 60:
            regen *= 1.5

        individual.health += regen

        if individual.needs[NEED_HUNGER] < 15:
            individual.health -= config.health_starvation_drain * dt
        if individual.needs[NEED_THIRST] < 15:
            individual.health -= config.health_starvation_drain * dt

        # Social baja causa penalización leve de salud (estrés crónico, no muerte)
        if individual.needs[NEED_SOCIAL] < 10:
            individual.health -= 0.001 * dt

        individual.health = max(0.0, min(config.health_initial, individual.health))
