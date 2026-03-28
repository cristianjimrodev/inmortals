"""Sistema de enfermedades y contagio."""

from __future__ import annotations

from typing import Optional

import numpy as np

from src.core.config import SimConfig, NUM_FACULTIES


# Tipos de enfermedad predefinidos
DISEASE_TYPES = {
    "fiebre": {
        "severity": 0.3,
        "contagion_radius": 3.0,
        "transmission_chance": 0.0005,
        "duration_range": (20000, 60000),
        "faculty_drain": 0.00005,
        "health_drain": 0.0005,
    },
    "peste": {
        "severity": 0.7,
        "contagion_radius": 5.0,
        "transmission_chance": 0.001,
        "duration_range": (40000, 120000),
        "faculty_drain": 0.0002,
        "health_drain": 0.002,
    },
    "escalofrios": {
        "severity": 0.2,
        "contagion_radius": 2.0,
        "transmission_chance": 0.0003,
        "duration_range": (10000, 30000),
        "faculty_drain": 0.00003,
        "health_drain": 0.0003,
    },
    "debilidad": {
        "severity": 0.4,
        "contagion_radius": 2.0,
        "transmission_chance": 0.0002,
        "duration_range": (30000, 80000),
        "faculty_drain": 0.0001,
        "health_drain": 0.0008,
    },
}


class DiseaseSystem:
    """Gestiona enfermedades, contagio e inmunidad."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 9999)

    def update(self, individual, nearby: list, current_tick: int, dt: float):
        """Procesa enfermedades: progresión, contagio, recuperación."""
        # 1. Progresión de enfermedades activas
        recovered = []
        for disease_dict in individual.diseases:
            elapsed = current_tick - disease_dict["start_tick"]
            if elapsed >= disease_dict["duration"]:
                recovered.append(disease_dict)
                individual.immunity[disease_dict["type"]] = current_tick
            else:
                dtype = DISEASE_TYPES.get(disease_dict["type"], {})
                individual.health -= dtype.get("health_drain", 0) * disease_dict["severity"] * dt
                individual.faculties -= dtype.get("faculty_drain", 0) * disease_dict["severity"] * dt
                individual.faculties = np.clip(individual.faculties, 0, 100)

        for r in recovered:
            individual.diseases.remove(r)

        # 2. Contagio desde vecinos
        if len(individual.diseases) < self._config.disease_max_concurrent:
            for neighbor in nearby:
                if not hasattr(neighbor, 'diseases'):
                    continue
                for disease_dict in neighbor.diseases:
                    dtype = DISEASE_TYPES.get(disease_dict["type"], {})
                    dist = individual.distance_to(neighbor)
                    if dist < dtype.get("contagion_radius", 3.0):
                        # Verificar inmunidad
                        if disease_dict["type"] in individual.immunity:
                            immune_since = individual.immunity[disease_dict["type"]]
                            if current_tick - immune_since < self._config.disease_immunity_duration:
                                continue
                        # Probabilidad de contagio (resiliencia reduce)
                        trans_chance = dtype.get("transmission_chance", 0.0005)
                        resilience = individual.physical_traits.get("resilience", 50.0)
                        trans_chance *= (1.0 - resilience / 200.0)
                        if self._rng.random() < trans_chance * dt:
                            self._infect(individual, disease_dict["type"], current_tick)
                            break

    def _infect(self, individual, disease_type: str, tick: int):
        """Infecta a un individuo con una enfermedad."""
        # No duplicar
        for d in individual.diseases:
            if d["type"] == disease_type:
                return
        dtype = DISEASE_TYPES[disease_type]
        dur_min, dur_max = dtype["duration_range"]
        duration = int(self._rng.integers(dur_min, dur_max + 1))
        individual.diseases.append({
            "type": disease_type,
            "start_tick": tick,
            "duration": duration,
            "severity": dtype["severity"] * float(self._rng.uniform(0.5, 1.5)),
        })

    def try_spontaneous_infection(self, individual, current_tick: int):
        """Intento espontáneo de infección (muy rara)."""
        if len(individual.diseases) >= self._config.disease_max_concurrent:
            return
        if self._rng.random() < self._config.disease_base_chance:
            disease_type = str(self._rng.choice(list(DISEASE_TYPES.keys())))
            if disease_type not in individual.immunity or \
               current_tick - individual.immunity[disease_type] >= self._config.disease_immunity_duration:
                self._infect(individual, disease_type, current_tick)

    def seed_plague(self, individual, current_tick: int):
        """Siembra peste (desde catástrofe PLAGUE)."""
        self._infect(individual, "peste", current_tick)
