"""Clase Individual: un ser mortal de la simulación."""

from __future__ import annotations

from collections import deque
from typing import Optional

import numpy as np

from src.core.config import (
    NUM_GENETIC_TRAITS,
    NUM_SKILLS,
    NUM_TOTAL_NEEDS,
    NEED_REPRO,
    NEED_THIRST,
    NEED_HUNGER,
    NEED_SLEEP,
    NEED_SOCIAL,
    TRAIT_STRENGTH,
    TRAIT_ENDURANCE,
    TRAIT_AGILITY,
    TRAIT_INTELLIGENCE,
    TRAIT_PERCEPTION,
    TRAIT_SOCIABILITY,
    TRAIT_COURAGE,
    TRAIT_CREATIVITY,
    SKILL_GENETIC_WEIGHTS,
    LifeStage,
    Sex,
    SimConfig,
    LIFE_STAGE_THRESHOLDS,
)


class Individual:
    """Un individuo mortal de la simulación."""

    __slots__ = (
        "id", "sex", "tribe_id", "birth_tick", "parent_ids",
        "x", "y",
        "heading_x", "heading_y",
        # Genética: 8 rasgos concretos (fijos de nacimiento)
        "genetics",
        # Alias retro-compat
        "primordial_elements",
        # Habilidades: 6 concretas (dinámicas, crecen con práctica)
        "skills",
        # Alias retro-compat
        "faculties",
        # Techo individual por habilidad (derivado de genética)
        "skill_ceilings",
        # Alias retro-compat
        "faculty_ceilings",
        # 5 necesidades reales
        "needs",
        # Acción actual
        "current_action_id", "action_target_id",
        "action_progress", "action_target_pos",
        # Estado vital
        "is_alive", "death_tick", "death_cause",
        "life_stage",
        # Historial y relaciones
        "action_history", "relationships",
        # Cuidado parental
        "caretaker_id", "dependent_id",
        # Biología
        "body_temperature", "health", "diseases", "immunity", "physical_traits",
        # Personalidad (5 traits, fijos de genética)
        "personality_curiosity", "personality_aggression", "personality_sociability",
        "personality_courage", "personality_industriousness",
        # Emociones (6, dinámicas)
        "emotion_happiness", "emotion_fear", "emotion_anger",
        "emotion_sadness", "emotion_curiosity", "emotion_contentment",
        # Memoria
        "food_memory", "danger_memory", "trusted_individuals", "safe_spots",
        # Duelo y rol
        "mourning_target_id", "mourning_end_tick", "mourning_intensity",
        "current_role",
        # Inventario (crafting)
        "inventory_tools", "inventory_resources",
        "equipped_clothing", "clothing_durability",
        "_craft_target",
        "_social_target",
        "_farm_task",
        "_farm_crop_type",
        # Cultura
        "known_tokens", "teaching_score",
        # ---- PER-INDIVIDUAL PARAMS (derivados de genética, fijos de nacimiento) ----
        "param_hunger_decay", "param_thirst_decay", "param_sleep_decay",
        "param_social_decay",
        "param_hunger_threshold", "param_thirst_threshold", "param_sleep_threshold",
        "param_move_speed", "param_wander_radius",
        "param_gather_efficiency", "param_hunt_success",
        "param_build_speed", "param_craft_quality",
        "param_social_recovery",
        # Acciones descubiertas — ahora vacío (retro-compat)
        "discovered_actions",
        # Config ref
        "_config",
    )

    def __init__(
        self,
        individual_id: str,
        sex: Sex,
        tribe_id: int,
        birth_tick: int,
        x: float,
        y: float,
        primordial_elements: np.ndarray,
        config: SimConfig,
        parent_ids: Optional[tuple[str, str]] = None,
    ):
        self.id = individual_id
        self.sex = sex
        self.tribe_id = tribe_id
        self.birth_tick = birth_tick
        self.parent_ids = parent_ids
        self._config = config

        # Posición y heading
        self.x = x
        self.y = y
        self.heading_x: float = 0.0
        self.heading_y: float = 0.0

        # --- Genética: 8 rasgos concretos (inmutables) ---
        # Acepta arrays de cualquier tamaño y recorta/rellena a 8
        raw = primordial_elements
        self.genetics = np.zeros(NUM_GENETIC_TRAITS, dtype=np.float64)
        n = min(len(raw), NUM_GENETIC_TRAITS)
        self.genetics[:n] = raw[:n]
        self.genetics = np.clip(self.genetics, 0.0, 100.0)
        # Alias retro-compat
        self.primordial_elements = self.genetics

        # --- Habilidades: 6 concretas ---
        self.skills = np.zeros(NUM_SKILLS, dtype=np.float64)
        self._init_skills()
        # Alias retro-compat
        self.faculties = self.skills

        # Techos de habilidad (derivados de genética)
        self.skill_ceilings = self._compute_skill_ceilings()
        self.faculty_ceilings = self.skill_ceilings  # alias

        # --- 5 necesidades reales ---
        self.needs = np.full(NUM_TOTAL_NEEDS, config.need_initial_value, dtype=np.float64)
        self.needs[NEED_REPRO] = 0.0
        self.needs[NEED_THIRST] = config.need_initial_value

        # --- Acción actual ---
        self.current_action_id: Optional[int] = None
        self.action_target_id: Optional[str] = None
        self.action_progress: int = 0
        self.action_target_pos: Optional[tuple[float, float]] = None

        # --- Estado vital ---
        self.is_alive = True
        self.death_tick: Optional[int] = None
        self.death_cause: Optional[str] = None
        self.life_stage = LifeStage.GROWTH

        # --- Historial ---
        self.action_history: deque[int] = deque(maxlen=200)
        self.relationships: dict[str, float] = {}
        self.discovered_actions: set[int] = set()  # retro-compat (vacío)

        # --- Cuidado parental ---
        self.caretaker_id: Optional[str] = None
        self.dependent_id: Optional[str] = None

        # --- Biología ---
        self.body_temperature: float = config.body_temp_normal
        self.health: float = config.health_initial
        self.diseases: list[dict] = []
        self.immunity: dict[str, int] = {}
        self.physical_traits: dict[str, float] = self._calculate_physical_traits()

        # --- Personalidad (derivada de genética, fija) ---
        g = self.genetics
        self.personality_curiosity: float = float(np.clip(
            g[TRAIT_INTELLIGENCE] * 0.4 + g[TRAIT_PERCEPTION] * 0.3 + g[TRAIT_CREATIVITY] * 0.3, 0, 100))
        self.personality_aggression: float = float(np.clip(
            g[TRAIT_STRENGTH] * 0.4 + g[TRAIT_COURAGE] * 0.4 + (100 - g[TRAIT_SOCIABILITY]) * 0.2, 0, 100))
        self.personality_sociability: float = float(np.clip(
            g[TRAIT_SOCIABILITY] * 0.7 + g[TRAIT_CREATIVITY] * 0.3, 0, 100))
        self.personality_courage: float = float(np.clip(
            g[TRAIT_COURAGE] * 0.6 + g[TRAIT_STRENGTH] * 0.2 + g[TRAIT_ENDURANCE] * 0.2, 0, 100))
        self.personality_industriousness: float = float(np.clip(
            g[TRAIT_ENDURANCE] * 0.4 + g[TRAIT_INTELLIGENCE] * 0.3 + g[TRAIT_CREATIVITY] * 0.3, 0, 100))

        # --- Emociones (dinámicas, neutral=50) ---
        self.emotion_happiness: float = 50.0
        self.emotion_fear: float = 50.0
        self.emotion_anger: float = 50.0
        self.emotion_sadness: float = 50.0
        self.emotion_curiosity: float = 50.0
        self.emotion_contentment: float = 50.0

        # --- Memoria ---
        self.food_memory: list = []
        self.danger_memory: list = []
        self.trusted_individuals: list = []
        self.safe_spots: list = []

        # --- Duelo y rol ---
        self.mourning_target_id: Optional[str] = None
        self.mourning_end_tick: Optional[int] = None
        self.mourning_intensity: float = 0.0
        self.current_role: Optional[str] = None

        # --- Inventario ---
        self.inventory_tools: list[dict] = []
        self.inventory_resources: dict[int, int] = {}
        self.equipped_clothing: Optional[int] = None
        self.clothing_durability: float = 0.0
        self._craft_target: Optional[dict] = None
        self._social_target: Optional[str] = None
        self._farm_task: Optional[str] = None
        self._farm_crop_type = None

        # --- Cultura ---
        self.known_tokens: set[int] = set()
        self.teaching_score: float = 0.0

        # --- PER-INDIVIDUAL PARAMS (computados de genética) ---
        self._compute_individual_params()

    # ------------------------------------------------------------------
    # Inicialización de habilidades
    # ------------------------------------------------------------------

    def _init_skills(self):
        """Inicializa habilidades según genética con variación."""
        rng = np.random.default_rng()
        g = self.genetics
        for skill_idx, weights in SKILL_GENETIC_WEIGHTS.items():
            base = sum(g[trait] * w for trait, w in weights) * 0.2  # ~0..20
            noise = rng.normal(0, 2)
            self.skills[skill_idx] = np.clip(base + noise, 1.0, 30.0)

    def _compute_skill_ceilings(self) -> np.ndarray:
        """Techo individual de cada habilidad basado en genética.

        Rango: ~40-95. Individuos con genética baja tendrán techos más bajos.
        """
        ceilings = np.zeros(NUM_SKILLS, dtype=np.float64)
        g = self.genetics
        for skill_idx, weights in SKILL_GENETIC_WEIGHTS.items():
            weighted_sum = sum(g[trait] * w for trait, w in weights)
            # weighted_sum está en rango ~0-100, escalar a 40-95
            ceilings[skill_idx] = np.clip(30.0 + weighted_sum * 0.65, 40.0, 95.0)
        return ceilings

    def _compute_individual_params(self):
        """Computa parámetros per-individuo a partir de genética y config base.

        Cada parámetro varía ±20% respecto a la base según rasgos relevantes.
        """
        cfg = self._config
        g = self.genetics

        # Helpers: normalizar rasgo 0-100 a factor multiplicativo ~0.8-1.2
        def trait_factor(trait_val: float, inverted: bool = False) -> float:
            """Convierte un rasgo (0-100) en un multiplicador centrado en 1.0."""
            norm = (trait_val - 50.0) / 250.0  # ~-0.2 a +0.2
            return 1.0 + (-norm if inverted else norm)

        # --- Tasas de decaimiento de necesidades ---
        # Alta resistencia = metabolismo más eficiente = menos hambre/sed/sueño
        # Alta fuerza = más grande = come más
        endurance_factor = trait_factor(g[TRAIT_ENDURANCE], inverted=True)
        strength_hunger = 1.0 + (g[TRAIT_STRENGTH] - 50.0) / 500.0  # +0.1 si fuerte

        self.param_hunger_decay = cfg.hunger_decay_rate * endurance_factor * strength_hunger
        self.param_thirst_decay = cfg.thirst_decay_rate * endurance_factor
        self.param_sleep_decay = cfg.sleep_decay_rate * endurance_factor

        # Sociabilidad alta = necesita más contacto social = decay más rápido
        social_factor = 1.0 + (g[TRAIT_SOCIABILITY] - 50.0) / 250.0
        self.param_social_decay = cfg.social_decay_rate * social_factor

        # --- Umbrales de decisión (cuándo buscar satisfacer necesidades) ---
        # Inteligencia alta = planifica antes = umbrales más altos (busca comida antes)
        int_bonus = g[TRAIT_INTELLIGENCE] * 0.1
        self.param_hunger_threshold = 65.0 + int_bonus  # 65-75
        self.param_thirst_threshold = 70.0 + int_bonus   # 70-80
        # Valentía alta = aguanta más sin dormir
        courage_penalty = g[TRAIT_COURAGE] * 0.05
        self.param_sleep_threshold = 55.0 + int_bonus * 0.5 - courage_penalty  # ~50-60

        # --- Eficiencias ---
        self.param_gather_efficiency = 0.8 + g[TRAIT_PERCEPTION] * 0.004 + g[TRAIT_AGILITY] * 0.002
        self.param_hunt_success = 0.5 + g[TRAIT_STRENGTH] * 0.002 + g[TRAIT_AGILITY] * 0.002 + g[TRAIT_COURAGE] * 0.001
        self.param_build_speed = 0.8 + g[TRAIT_STRENGTH] * 0.003 + g[TRAIT_CREATIVITY] * 0.001
        self.param_craft_quality = 0.7 + g[TRAIT_CREATIVITY] * 0.003 + g[TRAIT_INTELLIGENCE] * 0.002
        self.param_social_recovery = 0.8 + g[TRAIT_SOCIABILITY] * 0.004

        # --- Movimiento ---
        self.param_move_speed = cfg.base_move_speed * (0.8 + g[TRAIT_AGILITY] * 0.004)
        self.param_wander_radius = cfg.max_wander_radius * (0.7 + g[TRAIT_COURAGE] * 0.003 + g[TRAIT_PERCEPTION] * 0.001)

    # ------------------------------------------------------------------
    # Rasgos físicos y personalidad
    # ------------------------------------------------------------------

    def _calculate_physical_traits(self) -> dict[str, float]:
        """Calcula rasgos físicos a partir de genética. Fijos de nacimiento."""
        g = self.genetics
        return {
            "strength": float(np.clip(g[TRAIT_STRENGTH] * 0.7 + g[TRAIT_ENDURANCE] * 0.3, 0, 100)),
            "endurance": float(np.clip(g[TRAIT_ENDURANCE] * 0.7 + g[TRAIT_AGILITY] * 0.3, 0, 100)),
            "agility": float(np.clip(g[TRAIT_AGILITY] * 0.6 + g[TRAIT_PERCEPTION] * 0.4, 0, 100)),
            "resilience": float(np.clip(g[TRAIT_ENDURANCE] * 0.5 + g[TRAIT_COURAGE] * 0.3 + g[TRAIT_STRENGTH] * 0.2, 0, 100)),
        }

    # ------------------------------------------------------------------
    # Crecimiento de habilidades
    # ------------------------------------------------------------------

    def improve_skill(self, skill_idx: int, amount: float = 0.0):
        """Mejora una habilidad por uso. Respeta techo individual y de etapa."""
        from src.core.config import STAGE_MODIFIERS
        mods = STAGE_MODIFIERS[self.life_stage]
        growth_rate = mods["skill_growth_rate"]
        stage_cap = mods["max_skill_cap"]
        effective_cap = min(self.skill_ceilings[skill_idx], stage_cap)

        if self.skills[skill_idx] >= effective_cap:
            return

        # Rendimientos decrecientes: más difícil mejorar cuanto más alto
        current = self.skills[skill_idx]
        diminishing = 1.0 - (current / effective_cap) * 0.5
        if amount <= 0:
            amount = self._config.skill_growth_on_use
        gain = amount * growth_rate * max(diminishing, 0.1)
        self.skills[skill_idx] = min(self.skills[skill_idx] + gain, effective_cap)

    # ------------------------------------------------------------------
    # Ciclo de vida
    # ------------------------------------------------------------------

    def get_life_progress(self, current_tick: int) -> float:
        """Progreso vital de 0.0 (nacimiento) a 1.0 (muerte natural)."""
        elapsed = current_tick - self.birth_tick
        return min(elapsed / self._config.ticks_per_lifecycle, 1.0)

    def update_life_stage(self, current_tick: int):
        """Actualiza la etapa vital según el progreso."""
        progress = self.get_life_progress(current_tick)
        for stage, (low, high) in LIFE_STAGE_THRESHOLDS.items():
            if low <= progress < high:
                self.life_stage = stage
                return
        self.life_stage = LifeStage.EXTINCTION

    def die(self, tick: int, cause: str):
        """Marca al individuo como muerto."""
        self.is_alive = False
        self.death_tick = tick
        self.death_cause = cause
        self.current_action_id = None
        self.action_progress = 0

    # ------------------------------------------------------------------
    # Utilidades
    # ------------------------------------------------------------------

    def distance_to(self, other: Individual) -> float:
        return ((self.x - other.x) ** 2 + (self.y - other.y) ** 2) ** 0.5

    def distance_to_pos(self, px: float, py: float) -> float:
        return ((self.x - px) ** 2 + (self.y - py) ** 2) ** 0.5

    def is_busy(self) -> bool:
        return self.current_action_id is not None and self.action_progress > 0

    def get_best_skill(self) -> int:
        """Devuelve el índice de la habilidad más alta."""
        return int(np.argmax(self.skills))

    def get_stats_dict(self) -> dict:
        """Devuelve un diccionario con todas las estadísticas para la UI."""
        return {
            "id": self.id,
            "sex": self.sex.value,
            "tribe_id": self.tribe_id,
            "life_stage": self.life_stage.name,
            "is_alive": self.is_alive,
            "position": (round(self.x, 1), round(self.y, 1)),
            "genetics": self.genetics.tolist(),
            "primordial_elements": self.genetics.tolist(),
            "skills": self.skills.tolist(),
            "faculties": self.skills.tolist(),
            "needs": self.needs.tolist(),
            "num_relationships": len(self.relationships),
            "parent_ids": self.parent_ids,
            "caretaker_id": self.caretaker_id,
            "dependent_id": self.dependent_id,
            "health": round(self.health, 1),
            "body_temperature": round(self.body_temperature, 1),
            "physical_traits": self.physical_traits,
            "personality": {
                "curiosity": round(self.personality_curiosity, 1),
                "aggression": round(self.personality_aggression, 1),
                "sociability": round(self.personality_sociability, 1),
                "courage": round(self.personality_courage, 1),
                "industriousness": round(self.personality_industriousness, 1),
            },
            "emotions": {
                "happiness": round(self.emotion_happiness, 1),
                "fear": round(self.emotion_fear, 1),
                "anger": round(self.emotion_anger, 1),
                "sadness": round(self.emotion_sadness, 1),
                "curiosity": round(self.emotion_curiosity, 1),
                "contentment": round(self.emotion_contentment, 1),
            },
            "diseases": [d.get("type", "?") for d in self.diseases],
            "current_role": self.current_role,
            "mourning": self.mourning_target_id is not None,
            "individual_params": {
                "hunger_decay": round(self.param_hunger_decay, 5),
                "thirst_decay": round(self.param_thirst_decay, 5),
                "sleep_decay": round(self.param_sleep_decay, 5),
                "hunger_threshold": round(self.param_hunger_threshold, 1),
                "move_speed": round(self.param_move_speed, 4),
            },
        }

    def __repr__(self) -> str:
        status = "ALIVE" if self.is_alive else "DEAD"
        return f"Individual({self.id}, {self.sex.value}, {self.life_stage.name}, {status})"
