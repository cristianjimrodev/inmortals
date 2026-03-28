"""Persistencia: guardado, carga y progresión offline."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Optional

import numpy as np

from src.core.config import (
    SimConfig, Sex, LifeStage,
    NUM_GENETIC_TRAITS, NUM_SKILLS, NUM_TOTAL_NEEDS,
)


SAVES_DIR = Path(__file__).parent.parent / "data" / "saves"


class Persistence:
    """Gestiona el guardado y carga del estado de la simulación."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._last_save_time: float = time.time()
        SAVES_DIR.mkdir(parents=True, exist_ok=True)

    def should_autosave(self) -> bool:
        """¿Es momento de autoguardar?"""
        return (time.time() - self._last_save_time) >= self._config.autosave_interval_seconds

    def save(self, state: dict, filename: str = "autosave.json"):
        """Guarda el estado completo de la simulación."""
        filepath = SAVES_DIR / filename

        # Añadir timestamp
        state["save_timestamp"] = time.time()
        state["save_version"] = "1.0"

        # Convertir numpy arrays a listas para JSON
        serializable = self._make_serializable(state)

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(serializable, f, ensure_ascii=False, indent=2)

        self._last_save_time = time.time()

    def load(self, filename: str = "autosave.json") -> Optional[dict]:
        """Carga un estado guardado.

        Returns:
            dict con el estado o None si no existe.
        """
        filepath = SAVES_DIR / filename
        if not filepath.exists():
            return None

        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)

        return data

    def get_offline_ticks(self, save_data: dict) -> int:
        """Calcula cuántos ticks han pasado desde el último guardado."""
        save_time = save_data.get("save_timestamp", time.time())
        elapsed_seconds = time.time() - save_time
        ticks = int(elapsed_seconds * self._config.base_tps)
        return max(0, ticks)

    def save_exists(self, filename: str = "autosave.json") -> bool:
        """¿Existe un archivo de guardado?"""
        return (SAVES_DIR / filename).exists()

    def list_saves(self) -> list[str]:
        """Lista todos los archivos de guardado."""
        return [f.name for f in SAVES_DIR.glob("*.json")]

    def _make_serializable(self, obj):
        """Convierte recursivamente objetos a tipos serializables JSON."""
        if isinstance(obj, dict):
            return {k: self._make_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [self._make_serializable(v) for v in obj]
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, set):
            return list(obj)
        elif isinstance(obj, (Sex, LifeStage)):
            return obj.value
        elif hasattr(obj, "__dict__"):
            return self._make_serializable(obj.__dict__)
        return obj


def _resize_array(arr: np.ndarray, target_len: int, fill: float = 0.0) -> np.ndarray:
    """Truncate or pad a 1-D array to *target_len* elements."""
    if len(arr) == target_len:
        return arr
    out = np.full(target_len, fill, dtype=arr.dtype)
    n = min(len(arr), target_len)
    out[:n] = arr[:n]
    return out


def serialize_simulation_state(sim) -> dict:
    """Serializa el estado completo de la simulación."""
    from src.entities.immortal import Immortal

    individuals_data = []
    for ind in sim.individuals:
        ind_data = {
            "id": ind.id,
            "is_immortal": isinstance(ind, Immortal),
            "sex": ind.sex.value,
            "tribe_id": ind.tribe_id,
            "birth_tick": ind.birth_tick,
            "x": ind.x,
            "y": ind.y,
            "primordial_elements": ind.primordial_elements.tolist(),
            "faculties": ind.faculties.tolist(),
            "needs": ind.needs.tolist(),
            "discovered_actions": list(ind.discovered_actions),
            "current_action_id": ind.current_action_id,
            "action_progress": ind.action_progress,
            "is_alive": ind.is_alive,
            "death_tick": ind.death_tick,
            "death_cause": ind.death_cause,
            "life_stage": ind.life_stage.value,
            "action_history": list(ind.action_history),
            "relationships": ind.relationships,
            "parent_ids": ind.parent_ids,
            "caretaker_id": ind.caretaker_id,
            "dependent_id": ind.dependent_id,
            # Nuevos campos hiper-realistas
            "body_temperature": ind.body_temperature,
            "health": ind.health,
            "diseases": ind.diseases,
            "immunity": ind.immunity,
            "physical_traits": ind.physical_traits,
            "personality_curiosity": ind.personality_curiosity,
            "personality_aggression": ind.personality_aggression,
            "personality_sociability": ind.personality_sociability,
            "personality_courage": ind.personality_courage,
            "personality_industriousness": ind.personality_industriousness,
            "emotion_happiness": ind.emotion_happiness,
            "emotion_fear": ind.emotion_fear,
            "emotion_anger": ind.emotion_anger,
            "emotion_sadness": ind.emotion_sadness,
            "emotion_curiosity": ind.emotion_curiosity,
            "emotion_contentment": ind.emotion_contentment,
            "food_memory": ind.food_memory,
            "danger_memory": ind.danger_memory,
            "safe_spots": ind.safe_spots,
            "trusted_individuals": ind.trusted_individuals,
            "mourning_target_id": ind.mourning_target_id,
            "mourning_end_tick": ind.mourning_end_tick,
            "mourning_intensity": ind.mourning_intensity,
            "current_role": ind.current_role,
            "faculty_ceilings": ind.faculty_ceilings.tolist(),
        }
        if isinstance(ind, Immortal):
            ind_data["is_revealed"] = ind.is_revealed
            ind_data["reveal_tick"] = ind.reveal_tick
        individuals_data.append(ind_data)

    tribes_data = {}
    for tid, tribe in sim.tribes.items():
        tribes_data[str(tid)] = {
            "id": tribe.id,
            "name": tribe.name,
            "color": list(tribe.color),
            "member_ids": tribe.member_ids,
            "territory_center_x": tribe.territory_center_x,
            "territory_center_y": tribe.territory_center_y,
            "avg_primordial": tribe.avg_primordial.tolist(),
            "action_frequency": tribe.action_frequency,
            "ritual_actions": list(tribe.ritual_actions),
            "known_actions": list(tribe.known_actions),
            "cultural_drift": tribe.cultural_drift,
            "generation_count": tribe.generation_count,
            "total_births": tribe.total_births,
            "total_deaths": tribe.total_deaths,
            "leader_id": tribe.leader_id,
            "leader_score": tribe.leader_score,
            "disorganized_until": tribe.disorganized_until,
            "tribe_relationships": tribe.tribe_relationships,
            "tribe_mourning_until": tribe.tribe_mourning_until,
            "agriculture_discovered": tribe.agriculture_discovered,
        }

    return {
        "config_seed": sim.config.world_seed,
        "time": sim.time_system.get_state(),
        "individuals": individuals_data,
        "dead_individuals": [
            {
                "id": d.id,
                "death_tick": d.death_tick,
                "death_cause": d.death_cause,
                "parent_ids": d.parent_ids,
                "tribe_id": d.tribe_id,
            }
            for d in sim.dead_individuals
        ],
        "tribes": tribes_data,
        "needs_matrices": sim.needs_system.get_weight_matrices(),
        "environment": {
            "last_catastrophe_tick": sim.environment.last_catastrophe_tick,
            "catastrophe_history": sim.environment.catastrophe_history,
        },
        "weather": sim.weather_system.get_state_dict(),
        "buildings": [
            {
                "building_type": b.building_type.value,
                "x": b.x,
                "y": b.y,
                "tribe_id": b.tribe_id,
                "build_progress": b.build_progress,
                "health": b.health,
                "builder_ids": b.builder_ids,
                "food_stored": b.food_stored,
            }
            for b in sim.building_system.buildings
        ],
        "animals": [
            {
                "animal_id": a.animal_id,
                "animal_type": a.animal_type.value,
                "x": a.x,
                "y": a.y,
                "origin_x": a.origin_x,
                "origin_y": a.origin_y,
                "heading_x": a.heading_x,
                "heading_y": a.heading_y,
            }
            for a in sim.world.animals
        ],
        "agriculture": sim.agriculture_system.get_state_dict(),
        "event_log": [dict(e) for e in sim.renderer.ui.event_log.entries] if sim.renderer else [],
    }


def deserialize_simulation_state(state: dict, sim):
    """Restaura el estado de la simulación desde datos guardados."""
    from src.entities.individual import Individual
    from src.entities.immortal import Immortal
    from collections import deque

    # Tiempo
    sim.time_system.load_state(state["time"])

    # Matrices de necesidades
    sim.needs_system.load_weight_matrices(state["needs_matrices"])

    # Individuos
    sim.individuals = []
    for ind_data in state["individuals"]:
        pe = np.array(ind_data["primordial_elements"], dtype=np.float64)
        pe = _resize_array(pe, NUM_GENETIC_TRAITS)

        if ind_data.get("is_immortal", False):
            ind = Immortal(
                individual_id=ind_data["id"],
                tribe_id=ind_data["tribe_id"],
                birth_tick=ind_data["birth_tick"],
                x=ind_data["x"],
                y=ind_data["y"],
                primordial_elements=pe,
                config=sim.config,
            )
            ind.is_revealed = ind_data.get("is_revealed", False)
            ind.reveal_tick = ind_data.get("reveal_tick")
        else:
            ind = Individual(
                individual_id=ind_data["id"],
                sex=Sex(ind_data["sex"]),
                tribe_id=ind_data["tribe_id"],
                birth_tick=ind_data["birth_tick"],
                x=ind_data["x"],
                y=ind_data["y"],
                primordial_elements=pe,
                config=sim.config,
                parent_ids=tuple(ind_data["parent_ids"]) if ind_data.get("parent_ids") else None,
            )

        raw_faculties = np.array(ind_data["faculties"], dtype=np.float64)
        resized_skills = _resize_array(raw_faculties, NUM_SKILLS, fill=1.0)
        ind.skills = resized_skills
        ind.faculties = resized_skills  # keep alias in sync
        raw_needs = np.array(ind_data["needs"], dtype=np.float64)
        ind.needs = _resize_array(raw_needs, NUM_TOTAL_NEEDS, fill=sim.config.need_initial_value)
        ind.discovered_actions = set(ind_data["discovered_actions"])
        ind.current_action_id = ind_data.get("current_action_id")
        ind.action_progress = ind_data.get("action_progress", 0)
        ind.is_alive = ind_data["is_alive"]
        ind.death_tick = ind_data.get("death_tick")
        ind.death_cause = ind_data.get("death_cause")
        ind.life_stage = LifeStage(ind_data["life_stage"])
        ind.action_history = deque(ind_data.get("action_history", []), maxlen=200)
        ind.relationships = ind_data.get("relationships", {})
        ind.caretaker_id = ind_data.get("caretaker_id")
        ind.dependent_id = ind_data.get("dependent_id")

        # Nuevos campos (retrocompatible con saves antiguos)
        ind.body_temperature = ind_data.get("body_temperature", sim.config.body_temp_normal)
        ind.health = ind_data.get("health", sim.config.health_initial)
        ind.diseases = ind_data.get("diseases", [])
        ind.immunity = ind_data.get("immunity", {})
        if "physical_traits" in ind_data:
            ind.physical_traits = ind_data["physical_traits"]
        if "personality_curiosity" in ind_data:
            ind.personality_curiosity = ind_data["personality_curiosity"]
            ind.personality_aggression = ind_data["personality_aggression"]
            ind.personality_sociability = ind_data["personality_sociability"]
            ind.personality_courage = ind_data["personality_courage"]
            ind.personality_industriousness = ind_data["personality_industriousness"]
        ind.emotion_happiness = ind_data.get("emotion_happiness", 50.0)
        ind.emotion_fear = ind_data.get("emotion_fear", 50.0)
        ind.emotion_anger = ind_data.get("emotion_anger", 50.0)
        ind.emotion_sadness = ind_data.get("emotion_sadness", 50.0)
        ind.emotion_curiosity = ind_data.get("emotion_curiosity", 50.0)
        ind.emotion_contentment = ind_data.get("emotion_contentment", 50.0)
        ind.food_memory = ind_data.get("food_memory", [])
        ind.danger_memory = ind_data.get("danger_memory", [])
        ind.safe_spots = ind_data.get("safe_spots", [])
        ind.trusted_individuals = ind_data.get("trusted_individuals", [])
        ind.mourning_target_id = ind_data.get("mourning_target_id")
        ind.mourning_end_tick = ind_data.get("mourning_end_tick")
        ind.mourning_intensity = ind_data.get("mourning_intensity", 0.0)
        ind.current_role = ind_data.get("current_role")

        # Skill ceilings (retrocompatible: recalcular si no existe en save)
        if "faculty_ceilings" in ind_data:
            raw_ceilings = np.array(ind_data["faculty_ceilings"], dtype=np.float64)
            resized_ceilings = _resize_array(raw_ceilings, NUM_SKILLS, fill=60.0)
            ind.skill_ceilings = resized_ceilings
            ind.faculty_ceilings = resized_ceilings  # keep alias in sync
        else:
            ind.skill_ceilings = ind._compute_skill_ceilings()
            ind.faculty_ceilings = ind.skill_ceilings

        sim.individuals.append(ind)

    # Índice
    sim.individual_index = {ind.id: ind for ind in sim.individuals}

    # Tribus
    sim.tribes = {}
    for tid_str, tribe_data in state["tribes"].items():
        from src.entities.tribe import Tribe
        tribe = Tribe(tribe_data["id"], tuple(tribe_data["color"]))
        tribe.name = tribe_data["name"]
        tribe.member_ids = tribe_data["member_ids"]
        tribe.territory_center_x = tribe_data["territory_center_x"]
        tribe.territory_center_y = tribe_data["territory_center_y"]
        raw_avg = np.array(tribe_data["avg_primordial"], dtype=np.float64)
        tribe.avg_primordial = _resize_array(raw_avg, NUM_GENETIC_TRAITS)
        tribe.action_frequency = {int(k): v for k, v in tribe_data.get("action_frequency", {}).items()}
        tribe.ritual_actions = set(tribe_data.get("ritual_actions", []))
        tribe.known_actions = set(tribe_data.get("known_actions", []))
        tribe.cultural_drift = tribe_data.get("cultural_drift", 0.0)
        tribe.generation_count = tribe_data.get("generation_count", 0)
        tribe.total_births = tribe_data.get("total_births", 0)
        tribe.total_deaths = tribe_data.get("total_deaths", 0)
        tribe.leader_id = tribe_data.get("leader_id")
        tribe.leader_score = tribe_data.get("leader_score", 0.0)
        tribe.disorganized_until = tribe_data.get("disorganized_until", 0)
        tribe.tribe_relationships = {
            int(k): v for k, v in tribe_data.get("tribe_relationships", {}).items()
        }
        tribe.tribe_mourning_until = tribe_data.get("tribe_mourning_until", 0)
        tribe.agriculture_discovered = tribe_data.get("agriculture_discovered", False)
        sim.tribes[tribe.id] = tribe

    # Entorno
    env_data = state.get("environment", {})
    sim.environment.last_catastrophe_tick = env_data.get("last_catastrophe_tick", 0)
    sim.environment.catastrophe_history = env_data.get("catastrophe_history", [])

    # Clima
    weather_data = state.get("weather")
    if weather_data:
        sim.weather_system.load_state_dict(weather_data)

    # Edificios
    from src.systems.building import Building, BuildingType
    sim.building_system.buildings.clear()
    sim.building_system._building_map.clear()
    for b_data in state.get("buildings", []):
        building = Building(
            building_type=BuildingType(b_data["building_type"]),
            x=b_data["x"],
            y=b_data["y"],
            tribe_id=b_data["tribe_id"],
            build_progress=b_data.get("build_progress", 100.0),
            health=b_data.get("health", 100.0),
            builder_ids=b_data.get("builder_ids", []),
            food_stored=b_data.get("food_stored", 0.0),
        )
        sim.building_system.buildings.append(building)
        sim.building_system._building_map[(building.x, building.y)] = building

    # Si no había buildings guardados (save antiguo), crear puntos de reunión iniciales
    if not state.get("buildings") and sim.tribes:
        for tribe_id, tribe in sim.tribes.items():
            gx, gy = int(tribe.territory_center_x), int(tribe.territory_center_y)
            gathering = sim.building_system.start_building(
                BuildingType.GATHERING, gx, gy, tribe_id,
            )
            gathering.build_progress = 100.01

    # Agricultura
    ag_data = state.get("agriculture")
    if ag_data:
        sim.agriculture_system.load_state_dict(ag_data)

    # Animales
    from src.core.world import Animal
    from src.core.config import AnimalType
    sim.world.animals.clear()
    for a_data in state.get("animals", []):
        animal = Animal(
            animal_id=a_data["animal_id"],
            animal_type=AnimalType(a_data["animal_type"]),
            x=a_data["x"],
            y=a_data["y"],
            origin_x=a_data["origin_x"],
            origin_y=a_data["origin_y"],
            heading_x=a_data.get("heading_x", 0.0),
            heading_y=a_data.get("heading_y", 0.0),
        )
        sim.world.animals.append(animal)
    if sim.world.animals:
        sim.world._next_animal_id = max(a.animal_id for a in sim.world.animals) + 1

    # Muertos
    sim.dead_individuals = []
    for d in state.get("dead_individuals", []):
        # Crear individuos mínimos para registro genealógico
        dead_ind = Individual(
            individual_id=d["id"],
            sex=Sex.MALE,
            tribe_id=d.get("tribe_id", 0),
            birth_tick=0,
            x=0, y=0,
            primordial_elements=np.zeros(NUM_GENETIC_TRAITS),
            config=sim.config,
            parent_ids=tuple(d["parent_ids"]) if d.get("parent_ids") else None,
        )
        dead_ind.is_alive = False
        dead_ind.death_tick = d.get("death_tick")
        dead_ind.death_cause = d.get("death_cause")
        sim.dead_individuals.append(dead_ind)
