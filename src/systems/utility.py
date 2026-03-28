"""Sistema de Utility AI: puntuación de acciones para decisiones emergentes.

Reemplaza la cadena if-else del antiguo AISystem.decide() con un sistema
donde cada acción candidata recibe un puntaje basado en:
  - Necesidades del individuo (curvas de urgencia)
  - Personalidad (pesos por categoría de acción)
  - Emociones (moduladores dinámicos)
  - Contexto del mundo (distancia, disponibilidad, clima)
  - Memoria (recuerdos de comida, peligro, lugares seguros)

La acción con mayor puntaje gana, con ruido aleatorio para variedad.
"""

from __future__ import annotations

from typing import Optional

import numpy as np

from src.core.config import (
    CropType,
    LifeStage,
    Biome,
    ResourceType,
    SimConfig,
    NEED_HUNGER,
    NEED_SLEEP,
    NEED_REPRO,
    NEED_SOCIAL,
    NEED_THIRST,
    NUM_TOTAL_NEEDS,
    STAGE_MODIFIERS,
    SKILL_GATHERING,
    SKILL_HUNTING,
    SKILL_BUILDING,
    SKILL_CRAFTING,
    SKILL_SOCIAL,
    SKILL_FARMING,
)
from src.entities.individual import Individual
from src.entities.immortal import Immortal
from src.core.world import World


# ---------------------------------------------------------------------------
# Curvas de utilidad
# ---------------------------------------------------------------------------

def _urgency_curve(value: float, critical: float = 20.0, comfort: float = 75.0) -> float:
    """Curva de urgencia exponencial: 0 cuando value >= comfort, 1.0 en 0.

    Args:
        value: Nivel actual de la necesidad (0-100).
        critical: Punto donde la urgencia se dispara (~0.8+).
        comfort: Por encima de este punto, urgencia ≈ 0.
    Returns:
        float entre 0.0 y 1.0
    """
    if value >= comfort:
        return 0.0
    if value <= 0.0:
        return 1.0
    # Normalizar al rango [0, comfort]
    normalized = 1.0 - (value / comfort)
    # Exponencial para que valores bajos sean mucho más urgentes
    # Con exponente 2.5: a 50% → ~0.18, a 25% → ~0.54, a 10% → ~0.85
    return min(1.0, normalized ** 2.5)


def _distance_discount(dist: float, max_useful: float = 30.0) -> float:
    """Descuento hiperbólico por distancia: cosas lejanas valen menos.

    Returns:
        float entre 0.0 y 1.0 (1.0 = está aquí, 0.0 = infinitamente lejos)
    """
    if dist <= 0.5:
        return 1.0
    return max(0.05, 1.0 / (1.0 + (dist / max_useful) * 3.0))


def _sigmoid(x: float, center: float = 0.5, steepness: float = 10.0) -> float:
    """Sigmoide suave para transiciones graduales."""
    exp_val = -steepness * (x - center)
    if exp_val > 500:
        return 0.0
    if exp_val < -500:
        return 1.0
    return 1.0 / (1.0 + np.exp(exp_val))


# ---------------------------------------------------------------------------
# Candidato de acción
# ---------------------------------------------------------------------------

class ActionCandidate:
    """Una acción candidata con su puntaje de utilidad."""
    __slots__ = ('action_type', 'params', 'score', 'category')

    def __init__(self, action_type: str, params: dict, score: float, category: str = "misc"):
        self.action_type = action_type
        self.params = params
        self.score = score
        self.category = category

    def as_decision(self) -> dict:
        """Convierte a dict de decisión compatible con apply_decision."""
        d = {"type": self.action_type}
        d.update(self.params)
        return d


# ---------------------------------------------------------------------------
# Perfil emocional (calculado 1 vez por tick)
# ---------------------------------------------------------------------------

class EmotionalProfile:
    """Estado emocional normalizado para modular utilidades."""
    __slots__ = (
        'happiness', 'fear', 'anger', 'sadness', 'curiosity', 'contentment',
        'is_panicking', 'is_enraged', 'is_depressed', 'is_euphoric',
        'is_desperate_courage', 'is_apathetic',
        'speed_mult', 'wander_radius_mult',
    )

    def __init__(self, individual: Individual):
        # Valores crudos
        h = individual.emotion_happiness
        f = individual.emotion_fear
        a = individual.emotion_anger
        s = individual.emotion_sadness
        cu = individual.emotion_curiosity
        co = individual.emotion_contentment

        # Normalizados a [-1, +1] donde 0 = neutral (50)
        self.happiness = (h - 50.0) / 50.0
        self.fear = (f - 50.0) / 50.0
        self.anger = (a - 50.0) / 50.0
        self.sadness = (s - 50.0) / 50.0
        self.curiosity = (cu - 50.0) / 50.0
        self.contentment = (co - 50.0) / 50.0

        # Estados combinados
        self.is_panicking = f > 70 and h < 35
        self.is_enraged = a > 70 and f < 40
        self.is_depressed = s > 70 and h < 35 and co < 40
        self.is_euphoric = cu > 70 and h > 65
        self.is_desperate_courage = f > 60 and a > 60
        self.is_apathetic = all(40 <= e <= 60 for e in (h, f, a, s, cu, co))

        # Multiplicadores de velocidad derivados
        self.speed_mult = 1.0
        if self.is_panicking:
            self.speed_mult = 1.25
        elif self.is_enraged:
            self.speed_mult = 1.2
        elif self.is_depressed:
            self.speed_mult = 0.7
        elif self.is_euphoric:
            self.speed_mult = 1.1
        elif f > 65:
            self.speed_mult *= 1.15
        elif a > 65:
            self.speed_mult *= 1.1
        if s > 65:
            self.speed_mult *= 0.85
        if h > 65:
            self.speed_mult *= 1.05
        elif h < 35:
            self.speed_mult *= 0.9
        self.speed_mult = max(0.5, min(self.speed_mult, 1.5))

        # Radio de vagabundeo
        self.wander_radius_mult = 1.0
        if self.is_panicking:
            self.wander_radius_mult = 0.3
        elif self.is_euphoric:
            self.wander_radius_mult = 2.5
        elif cu > 80:
            self.wander_radius_mult *= 1.33
        elif cu < 35:
            self.wander_radius_mult *= 0.7
        if f > 65 and not self.is_panicking:
            self.wander_radius_mult *= 0.6
        self.wander_radius_mult = max(0.2, min(self.wander_radius_mult, 3.0))


# ---------------------------------------------------------------------------
# Perfil de personalidad (constante, se cachea por individuo)
# ---------------------------------------------------------------------------

class PersonalityProfile:
    """Pesos de personalidad para modular categorías de acción."""
    __slots__ = (
        'curiosity', 'aggression', 'sociability', 'courage',
        'industriousness',
        # Pesos derivados por categoría
        'w_survival', 'w_social', 'w_build', 'w_farm', 'w_craft',
        'w_explore', 'w_protect', 'w_reproduce',
    )

    def __init__(self, individual: Individual):
        self.curiosity = getattr(individual, 'personality_curiosity', 50.0) / 100.0
        self.aggression = getattr(individual, 'personality_aggression', 50.0) / 100.0
        self.sociability = getattr(individual, 'personality_sociability', 50.0) / 100.0
        self.courage = getattr(individual, 'personality_courage', 50.0) / 100.0
        self.industriousness = getattr(individual, 'personality_industriousness', 50.0) / 100.0

        # Pesos por categoría (1.0 = neutral, >1 = más inclinado)
        # Supervivencia es siempre alta pero individuos valientes la bajan ligeramente
        self.w_survival = 1.0 + (1.0 - self.courage) * 0.3  # 1.0-1.3
        self.w_social = 0.7 + self.sociability * 0.6          # 0.7-1.3
        self.w_build = 0.6 + self.industriousness * 0.8       # 0.6-1.4
        self.w_farm = 0.6 + self.industriousness * 0.6        # 0.6-1.2
        self.w_craft = 0.6 + self.industriousness * 0.5 + self.curiosity * 0.3  # 0.6-1.4
        self.w_explore = 0.5 + self.curiosity * 1.0           # 0.5-1.5
        self.w_protect = 0.5 + self.courage * 0.7 + self.aggression * 0.3  # 0.5-1.5
        self.w_reproduce = 0.8 + self.sociability * 0.4       # 0.8-1.2


# ---------------------------------------------------------------------------
# Scorers: cada uno genera candidatos para una categoría de acción
# ---------------------------------------------------------------------------

def score_eat(
    individual: Individual,
    world: World,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    building_system,
    memory_food: list,
) -> list[ActionCandidate]:
    """Genera candidatos de alimentación: almacén, comida en mapa, caza, memoria."""
    candidates = []
    hunger = individual.needs[NEED_HUNGER]

    # Urgencia base (curva exponencial)
    urgency = _urgency_curve(hunger, critical=20.0, comfort=80.0)
    if urgency < 0.01:
        return candidates

    # Personalidad: supervivencia pesa más para menos valientes
    urgency *= personality.w_survival

    # Emoción: miedo reduce búsqueda (huye en vez de comer) EXCEPTO si es crítico
    if emotions.fear > 0.3 and hunger > 25:
        urgency *= 0.6
    # Depresión reduce motivación para comer
    if emotions.is_depressed and hunger > 15:
        urgency *= 0.7

    base_score = urgency * 100.0

    # 1) Almacén tribal
    if building_system:
        storage = building_system.find_nearest_storage(
            individual.tribe_id, individual.x, individual.y,
        )
        if storage:
            sx = float(storage.x) + 0.5
            sy = float(storage.y) + 0.5
            dist = individual.distance_to_pos(sx, sy)
            if dist < config.storage_withdraw_range:
                candidates.append(ActionCandidate(
                    "withdraw_food", {"storage": storage},
                    base_score * 1.2,  # Bonus: almacén es inmediato
                    "survival",
                ))
            else:
                discount = _distance_discount(dist, 25.0)
                candidates.append(ActionCandidate(
                    "move_to_storage", {"storage": storage},
                    base_score * discount * 1.1,
                    "survival",
                ))

    # 2) Comida en mapa
    search_radius = 200.0 if hunger < 20 else (80.0 if hunger < 40 else 30.0)
    food = world.find_nearest_food(individual.x, individual.y, search_radius)
    if food:
        dist = individual.distance_to_pos(food.x, food.y)
        discount = _distance_discount(dist, 25.0)
        candidates.append(ActionCandidate(
            "move_to_food", {"food_item": food},
            base_score * discount,
            "survival",
        ))

    # 3) Cazar animal (requiere más esfuerzo, puntúa menos a menos que tenga habilidad)
    animal = world.find_nearest_animal(individual.x, individual.y, search_radius)
    if animal:
        dist = individual.distance_to_pos(animal.x, animal.y)
        discount = _distance_discount(dist, 25.0)
        hunt_skill_bonus = individual.skills[SKILL_HUNTING] / 100.0 * 0.3
        # Cazar vale menos que recolectar a menos que sea buen cazador
        candidates.append(ActionCandidate(
            "hunt_animal", {"animal": animal},
            base_score * discount * (0.7 + hunt_skill_bonus),
            "survival",
        ))

    # 4) Memoria de comida (ir a lugar recordado si no hay comida visible)
    if not food and memory_food:
        best_mem = None
        best_dist = float('inf')
        for mx, my, _ in memory_food:
            d = ((individual.x - mx) ** 2 + (individual.y - my) ** 2) ** 0.5
            if d < best_dist:
                best_dist = d
                best_mem = (mx, my)
        if best_mem and best_dist < 50.0:
            discount = _distance_discount(best_dist, 30.0)
            candidates.append(ActionCandidate(
                "wander", {"dx": best_mem[0] - individual.x, "dy": best_mem[1] - individual.y, "radius_mult": 1.0},
                base_score * discount * 0.6,
                "survival",
            ))

    # 5) Sin comida visible ni memoria: vagar buscando comida (urgencia alta)
    if not food and not animal and not memory_food and urgency > 0.2:
        angle = float(np.random.uniform(0, 6.28))
        candidates.append(ActionCandidate(
            "wander", {"dx": float(np.cos(angle)), "dy": float(np.sin(angle)), "radius_mult": 1.5},
            base_score * 0.7,  # Alta urgencia pero sin destino conocido
            "survival",
        ))

    return candidates


def score_drink(
    individual: Individual,
    world: World,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    building_system,
) -> list[ActionCandidate]:
    """Genera candidatos de hidratación."""
    candidates = []
    thirst = individual.needs[NEED_THIRST]

    urgency = _urgency_curve(thirst, critical=20.0, comfort=80.0)
    if urgency < 0.01:
        return candidates

    urgency *= personality.w_survival
    if emotions.fear > 0.3 and thirst > 25:
        urgency *= 0.6

    base_score = urgency * 100.0

    # Tile de agua natural
    water_tile = world.find_nearest_water(individual.x, individual.y, max_radius=25)
    water_dist = float("inf")
    if water_tile:
        tx = float(water_tile[0]) + 0.5
        ty = float(water_tile[1]) + 0.5
        water_dist = individual.distance_to_pos(tx, ty)

    # Pozo
    well_dist = float("inf")
    well = None
    if building_system:
        well = building_system.find_nearest_well(
            individual.tribe_id, individual.x, individual.y,
        )
        if well:
            well_dist = individual.distance_to_pos(
                float(well.x) + 0.5, float(well.y) + 0.5,
            )

    # Elegir la fuente más cercana
    if water_dist <= well_dist and water_tile:
        tx = float(water_tile[0]) + 0.5
        ty = float(water_tile[1]) + 0.5
        if individual.distance_to_pos(tx, ty) < config.water_drink_range:
            candidates.append(ActionCandidate(
                "drink_water", {"source": "tile"},
                base_score * 1.1,
                "survival",
            ))
        else:
            discount = _distance_discount(water_dist, 20.0)
            candidates.append(ActionCandidate(
                "move_to_water", {"target_x": tx, "target_y": ty},
                base_score * discount,
                "survival",
            ))
    elif well:
        tx = float(well.x) + 0.5
        ty = float(well.y) + 0.5
        if individual.distance_to_pos(tx, ty) < config.water_drink_range:
            candidates.append(ActionCandidate(
                "drink_water", {"source": "well"},
                base_score * 1.1,
                "survival",
            ))
        else:
            discount = _distance_discount(well_dist, 20.0)
            candidates.append(ActionCandidate(
                "move_to_water", {"target_x": tx, "target_y": ty},
                base_score * discount,
                "survival",
            ))

    return candidates


def score_sleep(
    individual: Individual,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    building_system,
) -> list[ActionCandidate]:
    """Genera candidatos de descanso."""
    candidates = []
    sleep_val = individual.needs[NEED_SLEEP]

    urgency = _urgency_curve(sleep_val, critical=20.0, comfort=70.0)
    if urgency < 0.01:
        return candidates

    urgency *= personality.w_survival
    # Miedo dificulta dormir (pero si está exhausto, duerme igual)
    if emotions.fear > 0.3 and sleep_val > 30:
        urgency *= 0.5
    # Sueño extremo anula todo
    if sleep_val < 25:
        urgency = max(urgency, 0.85)

    base_score = urgency * 100.0

    # Buscar mejor lugar para dormir
    best_pos = None
    best_dist = float("inf")
    shelter_bonus = 1.0

    if building_system:
        shelter = building_system.find_nearest_shelter(
            individual.tribe_id, individual.x, individual.y,
        )
        gathering = building_system.find_nearest_gathering(
            individual.tribe_id, individual.x, individual.y,
        )

        if shelter:
            d = individual.distance_to_pos(shelter.x, shelter.y)
            if d < best_dist:
                best_dist = d
                best_pos = (shelter.x, shelter.y)
                shelter_bonus = 1.3  # Bonus por refugio

        if gathering:
            d = individual.distance_to_pos(gathering.x, gathering.y)
            if d < best_dist:
                best_dist = d
                best_pos = (gathering.x, gathering.y)
                shelter_bonus = 1.15

    if best_pos is not None and best_dist < 15.0:
        if best_dist < 0.8:
            candidates.append(ActionCandidate(
                "sleep", {"building_pos": best_pos},
                base_score * shelter_bonus,
                "survival",
            ))
        else:
            discount = _distance_discount(best_dist, 15.0)
            candidates.append(ActionCandidate(
                "move_to_shelter", {"target_pos": best_pos},
                base_score * discount * shelter_bonus,
                "survival",
            ))
    else:
        # Dormir en el suelo (siempre disponible)
        candidates.append(ActionCandidate(
            "sleep", {"building_pos": None},
            base_score * 0.7,  # Penalización por suelo
            "survival",
        ))

    return candidates


def score_social(
    individual: Individual,
    nearby: list[Individual],
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    rng: np.random.Generator,
) -> list[ActionCandidate]:
    """Genera candidatos de interacción social."""
    candidates = []

    if individual.life_stage == LifeStage.GROWTH:
        return candidates

    # Urgencia social (Social NO mata, así que urgencia es menor)
    social_val = individual.needs[NEED_SOCIAL]
    urgency = _urgency_curve(social_val, critical=15.0, comfort=70.0) * 0.6

    # Personalidad amplifica enormemente la urgencia social
    urgency *= personality.w_social

    # Tristeza extrema: buscar compañía urgentemente
    if emotions.sadness > 0.4:
        urgency += 0.3
    # Contentment alto reduce necesidad social
    if emotions.contentment > 0.3:
        urgency *= 0.7
    # Felicidad baja aumenta búsqueda de compañía
    if emotions.happiness < -0.2:
        urgency += 0.1

    # Componente espontáneo (independiente de NEED_SOCIAL)
    # Basado en proximidad: si hay gente cerca y estás bien, socializar
    spontaneous = 0.0
    if social_val > 45 and individual.needs[NEED_HUNGER] > 45 and individual.needs[NEED_SLEEP] > 40:
        spontaneous = personality.sociability * 0.25

    base_score = max(urgency, spontaneous) * 100.0
    if base_score < 3.0:
        return candidates

    # No socializar si supervivencia urgente
    if (individual.needs[NEED_HUNGER] < 35
            or individual.needs[NEED_SLEEP] < 30
            or individual.needs[NEED_THIRST] < 35):
        base_score *= 0.2

    available = [
        n for n in nearby
        if n.is_alive and not n.is_busy()
        and n.life_stage != LifeStage.GROWTH
    ]
    if not available:
        # Ir hacia la tribu para encontrar gente
        if urgency > 0.3:
            candidates.append(ActionCandidate(
                "move_to_tribe", {},
                base_score * 0.5,
                "social",
            ))
        return candidates

    # Separar por tribu
    other_tribe = [n for n in available if n.tribe_id != individual.tribe_id]
    same_tribe = [n for n in available if n.tribe_id == individual.tribe_id]

    # Inter-tribal: bonus por novedad + curiosidad
    if other_tribe:
        target = other_tribe[int(rng.integers(0, len(other_tribe)))]
        cross_bonus = 1.3 + personality.curiosity * 0.7  # 1.3-2.0
        dist = individual.distance_to(target)
        if dist < 2.5:
            candidates.append(ActionCandidate(
                "interact", {"target": target},
                base_score * cross_bonus,
                "social",
            ))
        else:
            discount = _distance_discount(dist, 15.0)
            candidates.append(ActionCandidate(
                "move_to_individual", {"target": target},
                base_score * cross_bonus * discount,
                "social",
            ))

    # Misma tribu: preferir mejor relación
    if same_tribe:
        best = max(
            same_tribe,
            key=lambda n: individual.relationships.get(n.id, 0.0),
        )
        rel_bonus = 1.0 + max(0.0, individual.relationships.get(best.id, 0.0)) / 200.0
        dist = individual.distance_to(best)
        if dist < 2.5:
            candidates.append(ActionCandidate(
                "interact", {"target": best},
                base_score * rel_bonus,
                "social",
            ))
        else:
            discount = _distance_discount(dist, 15.0)
            candidates.append(ActionCandidate(
                "move_to_individual", {"target": best},
                base_score * rel_bonus * discount,
                "social",
            ))

    return candidates


def score_build(
    individual: Individual,
    world: World,
    tribe,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    building_system,
    rng: np.random.Generator,
) -> list[ActionCandidate]:
    """Genera candidatos de construcción."""
    from src.systems.building import BUILDING_DEFS

    candidates = []

    if not tribe or not building_system:
        return candidates
    if individual.life_stage not in (LifeStage.MATURATION, LifeStage.FULLNESS):
        return candidates

    # Necesidades deben estar razonablemente cubiertas
    min_need = min(individual.needs[NEED_HUNGER], individual.needs[NEED_SLEEP], individual.needs[NEED_THIRST])
    if min_need < 45:
        return candidates

    # No construir si impulso reproductivo alto
    if individual.needs[NEED_REPRO] >= config.repro_threshold:
        return candidates

    # Puntaje base: industriousness + satisfacción de necesidades
    need_ok = min_need / 100.0
    base_score = personality.w_build * need_ok * 35.0  # Max ~49

    # Emociones modulan
    if emotions.is_depressed:
        base_score *= 0.2
    if emotions.contentment > 0.3:
        base_score *= 0.7  # Muy satisfecho: menos ganas de trabajar
    if emotions.anger > 0.2:
        base_score *= 0.8  # Enojado: menos enfocado
    if emotions.happiness > 0.2:
        base_score *= 1.15  # Feliz: más productivo

    # 1) Edificio incompleto existente
    incomplete = building_system.find_incomplete_building(individual.tribe_id)
    if incomplete:
        bdef = incomplete.definition
        avg_skill = float(np.mean(individual.skills))
        if avg_skill >= bdef["min_faculty_avg"] * 0.5:
            dist = individual.distance_to_pos(incomplete.x, incomplete.y)
            discount = _distance_discount(dist, 20.0)
            candidates.append(ActionCandidate(
                "work_on_building", {"target_pos": (incomplete.x, incomplete.y)},
                base_score * discount * 1.3,  # Bonus por completar lo empezado
                "building",
            ))

    # 2) Nuevo edificio necesario
    has_natural_water = world.find_nearest_water(
        tribe.territory_center_x, tribe.territory_center_y, max_radius=15,
    ) is not None
    ag_discovered = getattr(tribe, "agriculture_discovered", False)
    needed = building_system.get_village_needs(
        individual.tribe_id, tribe.size,
        has_natural_water=has_natural_water,
        agriculture_discovered=ag_discovered,
    )
    if needed is not None:
        bdef = BUILDING_DEFS[needed]
        avg_skill = float(np.mean(individual.skills))
        if avg_skill >= bdef["min_faculty_avg"] * 0.5:
            # Buscar posición válida
            tribe_center = (tribe.territory_center_x, tribe.territory_center_y)
            for _ in range(15):
                dx = int(rng.integers(-8, 9))
                dy = int(rng.integers(-8, 9))
                bx = int(tribe_center[0]) + dx
                by = int(tribe_center[1]) + dy
                if building_system.can_build_at(bx, by) and world.is_walkable(bx, by):
                    tile = world.get_tile(bx, by)
                    if tile and tile.effective_resources >= bdef["resource_cost"]:
                        candidates.append(ActionCandidate(
                            "start_building",
                            {"building_type": needed, "pos": (bx, by)},
                            base_score * 0.8,
                            "building",
                        ))
                        break

    return candidates


def score_farm(
    individual: Individual,
    world: World,
    tribe,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    agriculture_system,
    rng: np.random.Generator,
) -> list[ActionCandidate]:
    """Genera candidatos de agricultura."""
    candidates = []

    if not tribe or not agriculture_system:
        return candidates
    if not tribe.agriculture_discovered:
        return candidates
    if individual.life_stage not in (LifeStage.MATURATION, LifeStage.FULLNESS):
        return candidates

    min_need = min(individual.needs[NEED_HUNGER], individual.needs[NEED_SLEEP], individual.needs[NEED_THIRST])
    if min_need < 45:
        return candidates

    is_farmer = getattr(individual, "current_role", None) == "farmer"
    role_bonus = 1.5 if is_farmer else 1.0
    farming_skill_bonus = 1.0 + individual.skills[SKILL_FARMING] / 200.0  # 1.0-1.5

    need_ok = min_need / 100.0
    base_score = personality.w_farm * need_ok * 30.0 * role_bonus * farming_skill_bonus

    if emotions.is_depressed:
        base_score *= 0.3

    tid = individual.tribe_id

    # Prioridad 1: cosechar (mayor utilidad — beneficio inmediato)
    mature = agriculture_system.get_plots_needing_harvest(tid)
    if mature:
        plot = min(mature, key=lambda p: individual.distance_to_pos(p.x + 0.5, p.y + 0.5))
        dist = individual.distance_to_pos(plot.x + 0.5, plot.y + 0.5)
        discount = _distance_discount(dist, 20.0)
        candidates.append(ActionCandidate(
            "farm_harvest", {"plot": plot},
            base_score * discount * 1.5,  # Cosechar es lo más valioso
            "farming",
        ))

    # Prioridad 2: regar
    dry = agriculture_system.get_plots_needing_water(tid)
    if dry:
        plot = min(dry, key=lambda p: individual.distance_to_pos(p.x + 0.5, p.y + 0.5))
        dist = individual.distance_to_pos(plot.x + 0.5, plot.y + 0.5)
        discount = _distance_discount(dist, 20.0)
        candidates.append(ActionCandidate(
            "farm_water", {"plot": plot},
            base_score * discount * 1.0,
            "farming",
        ))

    # Prioridad 3: tratar plagas
    pests = agriculture_system.get_plots_with_pests(tid)
    if pests:
        plot = min(pests, key=lambda p: individual.distance_to_pos(p.x + 0.5, p.y + 0.5))
        dist = individual.distance_to_pos(plot.x + 0.5, plot.y + 0.5)
        discount = _distance_discount(dist, 20.0)
        candidates.append(ActionCandidate(
            "farm_treat_pests", {"plot": plot},
            base_score * discount * 1.1,  # Plagas son urgentes
            "farming",
        ))

    # Prioridad 4: sembrar parcelas vacías
    empty = agriculture_system.get_empty_plots(tid)
    if empty:
        plot = min(empty, key=lambda p: individual.distance_to_pos(p.x + 0.5, p.y + 0.5))
        dist = individual.distance_to_pos(plot.x + 0.5, plot.y + 0.5)
        discount = _distance_discount(dist, 20.0)
        # Elegir tipo de cultivo con rotación
        options = list(CropType)
        if plot.last_crop_type is not None and len(options) > 1:
            options = [ct for ct in options if ct != plot.last_crop_type]
        crop_type = CropType(rng.choice([ct.value for ct in options]))
        candidates.append(ActionCandidate(
            "farm_plant", {"plot": plot, "crop_type": crop_type},
            base_score * discount * 0.6,  # Sembrar es menos urgente
            "farming",
        ))

    return candidates


def score_craft(
    individual: Individual,
    world: World,
    tribe,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    crafting_system,
    rng: np.random.Generator,
) -> list[ActionCandidate]:
    """Genera candidatos de crafting y recolección de recursos."""
    candidates = []

    if not tribe or not crafting_system:
        return candidates
    if individual.life_stage not in (LifeStage.MATURATION, LifeStage.FULLNESS):
        return candidates

    min_need = min(individual.needs[NEED_HUNGER], individual.needs[NEED_SLEEP], individual.needs[NEED_THIRST])
    if min_need < 45:
        return candidates

    is_crafter = getattr(individual, "current_role", None) == "crafter"
    role_bonus = 1.5 if is_crafter else 1.0
    craft_skill_bonus = 1.0 + individual.skills[SKILL_CRAFTING] / 200.0

    need_ok = min_need / 100.0
    base_score = personality.w_craft * need_ok * 25.0 * role_bonus * craft_skill_bonus

    if emotions.is_depressed:
        base_score *= 0.3

    # 1. Reabastecer hoguera
    if tribe.fire_discovered and tribe.campfire_fuel < 20:
        wood = individual.inventory_resources.get(int(ResourceType.WOOD), 0)
        if wood > 0:
            dist = individual.distance_to_pos(tribe.campfire_x, tribe.campfire_y)
            if dist < 1.5:
                candidates.append(ActionCandidate(
                    "refuel_campfire", {},
                    base_score * 2.0,  # Hoguera apagándose es urgente
                    "crafting",
                ))
            else:
                discount = _distance_discount(dist, 15.0)
                candidates.append(ActionCandidate(
                    "move_to_campfire",
                    {"target_x": tribe.campfire_x, "target_y": tribe.campfire_y},
                    base_score * discount * 1.8,
                    "crafting",
                ))

    # 2. Fabricar herramienta
    best_tool = crafting_system.get_best_tool_to_craft(individual)
    if best_tool is not None:
        candidates.append(ActionCandidate(
            "craft_tool", {"tool_type": best_tool},
            base_score * 1.2,
            "crafting",
        ))

    # 3. Fabricar vestimenta
    if individual.equipped_clothing is None:
        from src.core.config import ClothingType
        if crafting_system.can_craft_clothing(individual, ClothingType.BASIC_GARMENT):
            candidates.append(ActionCandidate(
                "craft_clothing", {"clothing_type": ClothingType.BASIC_GARMENT},
                base_score * 1.0,
                "crafting",
            ))

    # 4. Recolectar recursos necesarios
    needed_res = crafting_system.get_needed_resource(individual)
    if needed_res is not None:
        node = world.find_nearest_resource_node(
            individual.x, individual.y, needed_res, max_radius=25.0,
        )
        if node:
            dist = individual.distance_to_pos(node.x, node.y)
            discount = _distance_discount(dist, 20.0)
            candidates.append(ActionCandidate(
                "gather_resource", {"node": node},
                base_score * discount * 0.8,
                "crafting",
            ))

    return candidates


def score_protect(
    individual: Individual,
    nearby: list[Individual],
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
) -> list[ActionCandidate]:
    """Genera candidatos de protección tribal."""
    candidates = []

    if individual.life_stage not in (LifeStage.MATURATION, LifeStage.FULLNESS):
        return candidates

    enemies = [
        n for n in nearby
        if n.is_alive and n.tribe_id != individual.tribe_id
    ]
    if not enemies:
        return candidates

    tribe_mates = [
        n for n in nearby
        if n.is_alive and n.tribe_id == individual.tribe_id
        and n.id != individual.id
    ]

    base_score = personality.w_protect * 45.0

    # Furia: protección agresiva
    if emotions.is_enraged:
        base_score *= 1.8
    # Miedo reduce protección (a menos que sea coraje desesperado)
    if emotions.fear > 0.3 and not emotions.is_desperate_courage:
        base_score *= 0.4
    # Coraje desesperado
    if emotions.is_desperate_courage and personality.courage > 0.5:
        base_score *= 1.5

    # Rage attack: buscar enemigo directamente
    if emotions.is_enraged:
        closest_enemy = min(enemies, key=lambda e: individual.distance_to(e))
        dist = individual.distance_to(closest_enemy)
        discount = _distance_discount(dist, 15.0)
        candidates.append(ActionCandidate(
            "protect", {"target": individual, "threat": closest_enemy},
            base_score * discount,
            "protect",
        ))
        return candidates

    # Proteger compañeros vulnerables
    for mate in tribe_mates:
        for enemy in enemies:
            if mate.distance_to(enemy) < 5.0:
                vulnerable = (
                    mate.life_stage in (LifeStage.GROWTH, LifeStage.DECLINE, LifeStage.EXTINCTION)
                    or float(np.mean(mate.needs[:4])) < 30
                )
                enemy_rel = individual.relationships.get(enemy.id, 0.0)
                protect_threshold = -17.5 + personality.aggression * 15.0
                if emotions.anger > 0:
                    protect_threshold += emotions.anger * 15.0

                if vulnerable or enemy_rel < protect_threshold:
                    dist = individual.distance_to(enemy)
                    discount = _distance_discount(dist, 15.0)
                    vuln_bonus = 1.5 if vulnerable else 1.0
                    candidates.append(ActionCandidate(
                        "protect", {"target": mate, "threat": enemy},
                        base_score * discount * vuln_bonus,
                        "protect",
                    ))

    # Si hay enemigos cerca y compañeros, chance de reagruparse
    if enemies and tribe_mates:
        candidates.append(ActionCandidate(
            "move_to_tribe", {},
            base_score * 0.3,
            "protect",
        ))

    return candidates


def score_reproduce(
    individual: Individual,
    nearby: list[Individual],
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
) -> list[ActionCandidate]:
    """Genera candidatos de reproducción."""
    candidates = []

    if isinstance(individual, Immortal):
        return candidates
    if not STAGE_MODIFIERS[individual.life_stage]["can_reproduce"]:
        return candidates

    repro = individual.needs[NEED_REPRO]
    repro_threshold = config.repro_threshold

    # Personalidad modula umbral
    repro_threshold *= (1.0 - personality.sociability * 0.2)  # Sociables empiezan antes
    # Emociones modulan
    if emotions.fear > 0.3:
        repro_threshold += 15.0  # Miedo dificulta reproducción
    if emotions.happiness > 0.3:
        repro_threshold -= 10.0  # Felicidad facilita

    if repro < repro_threshold:
        return candidates

    # Urgencia proporcional al exceso sobre umbral
    urgency = (repro - repro_threshold) / (100.0 - repro_threshold)
    base_score = urgency * personality.w_reproduce * 50.0

    # Depresión reduce motivación reproductiva
    if emotions.is_depressed:
        base_score *= 0.2

    viable = [
        n for n in nearby
        if n.is_alive
        and n.life_stage == LifeStage.FULLNESS
        and n.sex != individual.sex
        and n.needs[NEED_REPRO] > config.repro_threshold * 0.5
        and (not n.is_busy() or n.current_action_id == -2)
    ]
    if viable:
        candidates.append(ActionCandidate(
            "seek_mate", {"candidates": viable},
            base_score,
            "reproduce",
        ))

    return candidates


def score_explore(
    individual: Individual,
    world: World,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    rng: np.random.Generator,
) -> list[ActionCandidate]:
    """Genera candidatos de exploración/vagabundeo."""
    candidates = []

    # Exploración tiene utilidad moderada — es la actividad por defecto cuando
    # no hay nada más urgente que hacer
    base_score = personality.w_explore * 18.0

    # Euforia exploradora: gran bonus
    if emotions.is_euphoric:
        base_score *= 3.0
    # Curiosidad alta
    if emotions.curiosity > 0.2:
        base_score *= (1.0 + emotions.curiosity * 0.8)
    # Depresión reduce exploración
    if emotions.is_depressed:
        base_score *= 0.2
    # Apatía reduce
    if emotions.is_apathetic:
        base_score *= 0.7
    # Contentment alto reduce motivación para explorar
    if emotions.contentment > 0.3:
        base_score *= 0.85

    # Necesidades bajas reducen exploración (pero no la eliminan)
    min_need = min(individual.needs[NEED_HUNGER], individual.needs[NEED_SLEEP], individual.needs[NEED_THIRST])
    if min_need < 40:
        base_score *= max(0.15, min_need / 40.0)

    pe = individual.primordial_elements
    angle = float(
        (pe[0] - pe[1] + pe[2] * 0.5) * 0.05
        + rng.uniform(-1.5, 1.5),
    )
    dx = float(np.cos(angle))
    dy = float(np.sin(angle))

    candidates.append(ActionCandidate(
        "wander",
        {"dx": dx, "dy": dy, "radius_mult": emotions.wander_radius_mult},
        base_score,
        "explore",
    ))

    return candidates


def score_flee(
    individual: Individual,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    building_system,
) -> list[ActionCandidate]:
    """Genera candidatos de huida al refugio (pánico)."""
    candidates = []

    if not emotions.is_panicking:
        return candidates

    # Supervivencia crítica anula el pánico
    if individual.needs[NEED_HUNGER] < 20 or individual.needs[NEED_THIRST] < 20:
        return candidates

    base_score = 85.0  # Pánico es muy alto, pero no insuperable

    # Buscar refugio
    if building_system:
        shelter = building_system.find_nearest_shelter(
            individual.tribe_id, individual.x, individual.y,
        )
        if shelter:
            dist = individual.distance_to_pos(shelter.x, shelter.y)
            if dist < 0.8:
                candidates.append(ActionCandidate(
                    "sleep", {"building_pos": (shelter.x, shelter.y)},
                    base_score,
                    "flee",
                ))
            else:
                discount = _distance_discount(dist, 20.0)
                candidates.append(ActionCandidate(
                    "move_to_shelter", {"target_pos": (shelter.x, shelter.y)},
                    base_score * discount,
                    "flee",
                ))
        else:
            # Correr al campamento
            candidates.append(ActionCandidate(
                "move_to_tribe", {},
                base_score * 0.7,
                "flee",
            ))
    else:
        candidates.append(ActionCandidate(
            "move_to_tribe", {},
            base_score * 0.7,
            "flee",
        ))

    return candidates


def score_childcare(
    individual: Individual,
    world: World,
    emotions: EmotionalProfile,
    config: SimConfig,
    individual_index: dict,
    building_system,
) -> list[ActionCandidate]:
    """Genera candidatos de cuidado parental."""
    candidates = []

    if individual.dependent_id is None or individual_index is None:
        return candidates

    baby = individual_index.get(individual.dependent_id)
    if baby is None or not baby.is_alive or baby.life_stage != LifeStage.GROWTH:
        individual.dependent_id = None
        return candidates

    # Cuidado parental tiene prioridad alta (después de supervivencia propia)
    base_score = 70.0

    # Bebé con hambre crítica: máxima urgencia
    if baby.needs[NEED_HUNGER] < 20:
        food = world.find_nearest_food(individual.x, individual.y, 200.0)
        if food:
            candidates.append(ActionCandidate(
                "move_to_food", {"food_item": food},
                base_score * 1.3,
                "childcare",
            ))
    elif baby.needs[NEED_HUNGER] < 60:
        search_radius = 80.0 if baby.needs[NEED_HUNGER] < 40 else 40.0
        food = world.find_nearest_food(individual.x, individual.y, search_radius)
        if food:
            candidates.append(ActionCandidate(
                "move_to_food", {"food_item": food},
                base_score * 0.9,
                "childcare",
            ))

    # Bebé lejos: acercarse
    dist_to_baby = individual.distance_to(baby)
    if dist_to_baby > 5.0:
        candidates.append(ActionCandidate(
            "move_to_baby", {"target_x": baby.x, "target_y": baby.y},
            base_score * 0.8,
            "childcare",
        ))

    # Bebé con sueño: ir a refugio
    if baby.needs[NEED_SLEEP] < 55 and building_system:
        shelter = building_system.find_nearest_shelter(
            individual.tribe_id, individual.x, individual.y,
        )
        if shelter:
            dist = individual.distance_to_pos(shelter.x, shelter.y)
            if dist < 0.8:
                candidates.append(ActionCandidate(
                    "sleep", {"building_pos": (shelter.x, shelter.y)},
                    base_score * 0.7,
                    "childcare",
                ))
            else:
                discount = _distance_discount(dist, 15.0)
                candidates.append(ActionCandidate(
                    "move_to_shelter", {"target_pos": (shelter.x, shelter.y)},
                    base_score * 0.7 * discount,
                    "childcare",
                ))

    return candidates


def score_return_to_camp(
    individual: Individual,
    tribe,
    emotions: EmotionalProfile,
    config: SimConfig,
) -> list[ActionCandidate]:
    """Puntúa la acción de volver al campamento si está lejos."""
    candidates = []

    if not tribe:
        return candidates

    dist_to_camp = individual.distance_to_pos(
        tribe.territory_center_x, tribe.territory_center_y,
    )
    camp_radius = config.max_wander_radius * (
        0.8 + max(0.0, emotions.wander_radius_mult - 1.0) * 0.15
    )

    if dist_to_camp > camp_radius:
        # Cuánto más lejos, más urgente
        overshoot = (dist_to_camp - camp_radius) / camp_radius
        score = min(65.0, 30.0 + overshoot * 40.0)
        candidates.append(ActionCandidate(
            "move_to_tribe", {},
            score,
            "camp_return",
        ))
    elif dist_to_camp > camp_radius * 0.8:
        # Ligeramente fuera: leve atracción
        candidates.append(ActionCandidate(
            "move_to_tribe", {},
            10.0,
            "camp_return",
        ))

    return candidates


def score_idle(
    individual: Individual,
    emotions: EmotionalProfile,
    config: SimConfig,
) -> list[ActionCandidate]:
    """Puntúa quedarse quieto (idle)."""
    candidates = []

    avg_need = float(np.mean(individual.needs[:4]))
    if avg_need < 55:
        return candidates  # No idle si necesidades no cubiertas

    # Idle es el fallback de menor puntaje — debe perder ante explorar normalmente
    base_score = 3.0 + (avg_need / 100.0) * 6.0

    # Contentment alto favorece idle
    if emotions.contentment > 0.3:
        base_score *= 1.5
    # Apatía favorece idle
    if emotions.is_apathetic:
        base_score *= 1.3
    # Depresión: mucho idle
    if emotions.is_depressed:
        base_score *= 2.0
    # Curiosidad reduce idle
    if emotions.curiosity > 0.3:
        base_score *= 0.5

    candidates.append(ActionCandidate(
        None,  # None = quedarse quieto
        {},
        base_score,
        "idle",
    ))

    return candidates


def score_skill_activity(
    individual: Individual,
    world: World,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
) -> list[ActionCandidate]:
    """Actividad productiva basada en la mejor habilidad del individuo."""
    candidates = []

    min_need = min(individual.needs[NEED_HUNGER], individual.needs[NEED_SLEEP], individual.needs[NEED_THIRST])
    if min_need < 55:
        return candidates

    best_skill = individual.get_best_skill()
    skill_val = individual.skills[best_skill] / 100.0

    base_score = 15.0 * skill_val * (1.0 + personality.industriousness * 0.5)

    if emotions.is_depressed:
        base_score *= 0.3

    if best_skill == SKILL_GATHERING:
        food = world.find_nearest_food(individual.x, individual.y, 20.0)
        if food:
            dist = individual.distance_to_pos(food.x, food.y)
            discount = _distance_discount(dist, 15.0)
            candidates.append(ActionCandidate(
                "move_to_food", {"food_item": food},
                base_score * discount,
                "skill_activity",
            ))
    elif best_skill == SKILL_HUNTING:
        animal = world.find_nearest_animal(individual.x, individual.y, 20.0)
        if animal:
            dist = individual.distance_to_pos(animal.x, animal.y)
            discount = _distance_discount(dist, 15.0)
            candidates.append(ActionCandidate(
                "hunt_animal", {"animal": animal},
                base_score * discount,
                "skill_activity",
            ))

    return candidates


# ---------------------------------------------------------------------------
# Danger avoidance scorer
# ---------------------------------------------------------------------------

def score_danger_avoidance(
    individual: Individual,
    world: World,
    nearby: list[Individual],
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
) -> list[ActionCandidate]:
    """Evitar zonas de peligro recordadas y depredadores cercanos.

    Usa danger_memory del individuo y detecta depredadores en nearby.
    """
    candidates = []

    # 1) Depredadores cercanos — huir en dirección opuesta
    from src.core.config import AnimalCategory
    predators = []
    for n in nearby:
        # Los "nearby" son individuos, no animales.
        # Los depredadores se manejan en ecology.py
        pass

    # 2) Enemigos hostiles muy cerca (relación < -50)
    hostile_enemies = [
        n for n in nearby
        if n.is_alive and n.tribe_id != individual.tribe_id
        and individual.relationships.get(n.id, 0.0) < -50.0
        and individual.distance_to(n) < 6.0
    ]

    if hostile_enemies and not emotions.is_enraged:
        # Huir del enemigo hostil más cercano
        closest = min(hostile_enemies, key=lambda e: individual.distance_to(e))
        dist = individual.distance_to(closest)

        # Dirección opuesta al enemigo
        dx = individual.x - closest.x
        dy = individual.y - closest.y
        mag = max((dx ** 2 + dy ** 2) ** 0.5, 0.1)
        dx /= mag
        dy /= mag

        fear_factor = 1.0 + max(0, emotions.fear) * 0.5
        cowardice = 1.0 - personality.courage  # Más cobarde = más urgencia
        score = 40.0 * cowardice * fear_factor * (1.0 - dist / 8.0)

        if score > 5.0:
            candidates.append(ActionCandidate(
                "wander", {"dx": dx, "dy": dy, "radius_mult": 0.5},
                score,
                "danger_avoidance",
            ))

    # 3) Zona de peligro recordada — evitar acercarse
    #    (esto no genera una acción, pero penaliza candidatos que van ahí)
    #    Se aplica como post-procesamiento en el engine

    return candidates


# ---------------------------------------------------------------------------
# Night behavior scorer
# ---------------------------------------------------------------------------

def score_night_behavior(
    individual: Individual,
    personality: PersonalityProfile,
    emotions: EmotionalProfile,
    config: SimConfig,
    building_system,
    current_tick: int,
) -> list[ActionCandidate]:
    """De noche: mayor tendencia a dormir, buscar refugio, quedarse quieto.

    Simula el ritmo circadiano natural.
    """
    candidates = []

    # Calcular hora del día
    time_of_day = (current_tick % config.ticks_per_day) / config.ticks_per_day
    is_night = time_of_day < 0.20 or time_of_day > 0.80
    is_dusk = 0.70 <= time_of_day <= 0.80

    if not is_night and not is_dusk:
        return candidates

    sleep_val = individual.needs[NEED_SLEEP]

    # De noche el cuerpo quiere dormir — bonus al sueño proporcional al cansancio
    if is_night:
        # Incluso con sueño alto, de noche hay tendencia a descansar
        night_sleep_urgency = max(0.15, (100.0 - sleep_val) / 100.0)
        base_score = night_sleep_urgency * 35.0

        # Valentía reduce el bonus nocturno (no le importa la noche)
        base_score *= (1.0 - personality.courage * 0.3)

        # Buscar refugio para dormir
        if building_system:
            shelter = building_system.find_nearest_shelter(
                individual.tribe_id, individual.x, individual.y,
            )
            if shelter:
                dist = individual.distance_to_pos(shelter.x, shelter.y)
                if dist < 0.8:
                    candidates.append(ActionCandidate(
                        "sleep", {"building_pos": (shelter.x, shelter.y)},
                        base_score * 1.3,
                        "night",
                    ))
                else:
                    discount = _distance_discount(dist, 15.0)
                    candidates.append(ActionCandidate(
                        "move_to_shelter", {"target_pos": (shelter.x, shelter.y)},
                        base_score * discount,
                        "night",
                    ))
            else:
                # Dormir en el suelo de noche
                candidates.append(ActionCandidate(
                    "sleep", {"building_pos": None},
                    base_score * 0.6,
                    "night",
                ))
        else:
            candidates.append(ActionCandidate(
                "sleep", {"building_pos": None},
                base_score * 0.6,
                "night",
            ))

    elif is_dusk:
        # Al anochecer: tendencia a volver al campamento
        candidates.append(ActionCandidate(
            "move_to_tribe", {},
            15.0 * (1.0 - personality.courage * 0.4),
            "night",
        ))

    return candidates


# ---------------------------------------------------------------------------
# Mourning scorer
# ---------------------------------------------------------------------------

def score_mourning(
    individual: Individual,
    emotions: EmotionalProfile,
    config: SimConfig,
    current_tick: int,
) -> list[ActionCandidate]:
    """Comportamiento durante el duelo: idle, buscar compañía, visitar lugar."""
    candidates = []

    if individual.mourning_target_id is None:
        return candidates
    if current_tick > individual.mourning_end_tick:
        return candidates

    intensity = individual.mourning_intensity
    if intensity < 0.1:
        return candidates

    # Durante el duelo: gran tendencia al idle/quietud
    mourning_score = intensity * 30.0 * config.mourning_productivity_penalty

    candidates.append(ActionCandidate(
        None,  # idle
        {},
        mourning_score,
        "mourning",
    ))

    # También mayor tendencia a buscar compañía (consuelo)
    candidates.append(ActionCandidate(
        "move_to_tribe", {},
        mourning_score * 0.5,
        "mourning",
    ))

    return candidates


# ---------------------------------------------------------------------------
# Motor de decisión principal
# ---------------------------------------------------------------------------

class DecisionContext:
    """Debug info about the last decision made by an individual.

    Stored on the individual for UI inspection. Contains the top N
    candidates with their scores and categories.
    """
    __slots__ = ('candidates_summary', 'chosen_action', 'chosen_score',
                 'chosen_category', 'emotional_state', 'personality_weights')

    def __init__(self):
        self.candidates_summary: list[tuple[str, float, str]] = []  # (action, score, category)
        self.chosen_action: str = "idle"
        self.chosen_score: float = 0.0
        self.chosen_category: str = "idle"
        self.emotional_state: str = "neutral"
        self.personality_weights: dict = {}


class UtilityEngine:
    """Motor de Utility AI que coordina todos los scorers."""

    def __init__(self, config: SimConfig, seed: int = 0):
        self._config = config
        self._rng = np.random.default_rng(seed)
        # Noise añadido a cada candidato para romper empates y crear variedad
        self._noise_scale = 3.0
        # Debug: almacena contexto de la última decisión para cada individuo
        self._debug_enabled = False
        self._last_contexts: dict[str, DecisionContext] = {}

    def decide(
        self,
        individual: Individual,
        world: World,
        nearby: list[Individual],
        current_tick: int,
        tribe=None,
        individual_index: dict | None = None,
        building_system=None,
        agriculture_system=None,
        crafting_system=None,
        emotion_system=None,
    ) -> Optional[dict]:
        """Decide la siguiente acción evaluando todos los scorers.

        Returns:
            dict de decisión compatible con AISystem.apply_decision(), o None (idle).
        """
        # Socialización es interrumpible por supervivencia urgente
        if individual.is_busy():
            if individual.current_action_id == -5:
                if (individual.needs[NEED_HUNGER] < 25
                        or individual.needs[NEED_THIRST] < 25
                        or individual.needs[NEED_SLEEP] < 20):
                    individual.current_action_id = None
                    individual.action_progress = 0
                    individual._social_target = None
                else:
                    return None
            else:
                return None

        # Bebé con cuidador: IA simplificada sin utility
        if (individual.life_stage == LifeStage.GROWTH
                and individual.caretaker_id is not None
                and individual_index is not None):
            return self._decide_baby(individual, world, individual_index)

        # Calcular perfiles (1 vez por tick)
        emotions = EmotionalProfile(individual)
        personality = PersonalityProfile(individual)

        # Trigger emocional: hambre/sed crítica
        if emotion_system and (individual.needs[NEED_HUNGER] < 30 or individual.needs[NEED_THIRST] < 30):
            emotion_system.on_hunger_critical(individual)

        # Recopilar todos los candidatos
        candidates: list[ActionCandidate] = []

        # --- Supervivencia ---
        candidates.extend(score_eat(
            individual, world, personality, emotions, self._config,
            building_system, individual.food_memory,
        ))
        candidates.extend(score_drink(
            individual, world, personality, emotions, self._config,
            building_system,
        ))
        candidates.extend(score_sleep(
            individual, personality, emotions, self._config,
            building_system,
        ))

        # --- Huida (pánico) ---
        candidates.extend(score_flee(
            individual, personality, emotions, self._config,
            building_system,
        ))

        # --- Cuidado parental ---
        candidates.extend(score_childcare(
            individual, world, emotions, self._config,
            individual_index or {}, building_system,
        ))

        # --- Social ---
        candidates.extend(score_social(
            individual, nearby, personality, emotions, self._config,
            self._rng,
        ))

        # --- Construcción ---
        candidates.extend(score_build(
            individual, world, tribe, personality, emotions, self._config,
            building_system, self._rng,
        ))

        # --- Agricultura ---
        candidates.extend(score_farm(
            individual, world, tribe, personality, emotions, self._config,
            agriculture_system, self._rng,
        ))

        # --- Crafting ---
        candidates.extend(score_craft(
            individual, world, tribe, personality, emotions, self._config,
            crafting_system, self._rng,
        ))

        # --- Protección ---
        candidates.extend(score_protect(
            individual, nearby, personality, emotions, self._config,
        ))

        # --- Reproducción ---
        candidates.extend(score_reproduce(
            individual, nearby, personality, emotions, self._config,
        ))

        # --- Actividad por habilidad ---
        candidates.extend(score_skill_activity(
            individual, world, personality, emotions, self._config,
        ))

        # --- Volver al campamento ---
        candidates.extend(score_return_to_camp(
            individual, tribe, emotions, self._config,
        ))

        # --- Exploración/vagabundeo ---
        candidates.extend(score_explore(
            individual, world, personality, emotions, self._config,
            self._rng,
        ))

        # --- Evitar peligro ---
        candidates.extend(score_danger_avoidance(
            individual, world, nearby, personality, emotions, self._config,
        ))

        # --- Comportamiento nocturno ---
        candidates.extend(score_night_behavior(
            individual, personality, emotions, self._config,
            building_system, current_tick,
        ))

        # --- Duelo ---
        candidates.extend(score_mourning(
            individual, emotions, self._config, current_tick,
        ))

        # --- Idle (quedarse quieto) ---
        candidates.extend(score_idle(
            individual, emotions, self._config,
        ))

        if not candidates:
            return None

        # === Post-procesamiento: penalizar candidatos que van a zonas peligrosas ===
        if individual.danger_memory:
            for c in candidates:
                if c.action_type in ("move_to_food", "wander", "move_to_individual",
                                     "hunt_animal", "gather_resource"):
                    # Estimar destino
                    target_x, target_y = individual.x, individual.y
                    if "food_item" in c.params:
                        fi = c.params["food_item"]
                        target_x, target_y = fi.x, fi.y
                    elif "target" in c.params and hasattr(c.params["target"], "x"):
                        target_x = c.params["target"].x
                        target_y = c.params["target"].y
                    elif "dx" in c.params:
                        target_x = individual.x + c.params["dx"] * 5
                        target_y = individual.y + c.params["dy"] * 5
                    elif "node" in c.params:
                        target_x = c.params["node"].x
                        target_y = c.params["node"].y

                    # Verificar si el destino está en zona peligrosa
                    for dx, dy, _, _ in individual.danger_memory:
                        danger_dist_sq = (target_x - dx) ** 2 + (target_y - dy) ** 2
                        if danger_dist_sq < 25.0:  # Radio 5 tiles
                            # Penalizar proporcionalmente a la cercanía del peligro
                            penalty = 1.0 - (danger_dist_sq / 25.0)
                            c.score *= max(0.2, 1.0 - penalty * 0.6)

        # Añadir ruido para variedad
        for c in candidates:
            noise = float(self._rng.normal(0, self._noise_scale))
            c.score = max(0.0, c.score + noise)

        # Elegir el mejor candidato
        best = max(candidates, key=lambda c: c.score)

        # Debug: guardar contexto de decisión
        if self._debug_enabled:
            ctx = DecisionContext()
            sorted_c = sorted(candidates, key=lambda c: c.score, reverse=True)
            ctx.candidates_summary = [
                (c.action_type or "idle", round(c.score, 1), c.category)
                for c in sorted_c[:8]
            ]
            ctx.chosen_action = best.action_type or "idle"
            ctx.chosen_score = round(best.score, 1)
            ctx.chosen_category = best.category
            # Emotional state label
            if emotions.is_panicking:
                ctx.emotional_state = "panic"
            elif emotions.is_enraged:
                ctx.emotional_state = "rage"
            elif emotions.is_depressed:
                ctx.emotional_state = "depression"
            elif emotions.is_euphoric:
                ctx.emotional_state = "euphoria"
            elif emotions.is_apathetic:
                ctx.emotional_state = "apathy"
            else:
                ctx.emotional_state = "normal"
            ctx.personality_weights = {
                "survival": round(personality.w_survival, 2),
                "social": round(personality.w_social, 2),
                "build": round(personality.w_build, 2),
                "explore": round(personality.w_explore, 2),
                "protect": round(personality.w_protect, 2),
            }
            self._last_contexts[individual.id] = ctx

        # None action_type = idle
        if best.action_type is None:
            if emotion_system:
                emotion_system.on_idle(individual)
            return None

        return best.as_decision()

    def get_decision_context(self, individual_id: str) -> Optional[DecisionContext]:
        """Get the debug context for the last decision of an individual."""
        return self._last_contexts.get(individual_id)

    def _decide_baby(
        self,
        individual: Individual,
        world: World,
        individual_index: dict,
    ) -> Optional[dict]:
        """IA simplificada para bebés: supervivencia + seguir al cuidador."""
        if individual.needs[NEED_SLEEP] < 55:
            # Buscar refugio cercano
            return {"type": "sleep", "building_pos": None}

        if individual.needs[NEED_HUNGER] < 50:
            food = world.find_nearest_food(individual.x, individual.y, 5.0)
            if food and individual.distance_to_pos(food.x, food.y) < 1.2:
                return {"type": "move_to_food", "food_item": food}

        caretaker = individual_index.get(individual.caretaker_id)
        if caretaker is None or not caretaker.is_alive:
            return None

        dist = individual.distance_to(caretaker)
        if dist > 1.5:
            return {"type": "follow_caretaker", "target_x": caretaker.x, "target_y": caretaker.y}

        if self._rng.random() < 0.7:
            return None
        angle = float(self._rng.uniform(0, 6.28))
        dx = float(np.cos(angle)) * 0.5
        dy = float(np.sin(angle)) * 0.5
        return {"type": "wander_near_caretaker", "target_x": caretaker.x + dx, "target_y": caretaker.y + dy}
