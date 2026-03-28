"""Sistema genético: herencia de rasgos genéticos con mutación ambiental."""

from __future__ import annotations

import numpy as np

from src.core.config import (
    Biome,
    Season,
    SimConfig,
    NUM_GENETIC_TRAITS,
    SEASON_ENV_INTENSITY,
)
from src.entities.individual import Individual


class GeneticSystem:
    """Gestiona la herencia de rasgos genéticos (8 traits)."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 999)

        # Generar modificadores ambientales por bioma (fijos por simulación)
        self.biome_modifiers: dict[int, np.ndarray] = {}
        self._generate_biome_modifiers()

    def _generate_biome_modifiers(self):
        """Genera vectores de modificación ambiental para cada bioma."""
        rng = np.random.default_rng(self._config.world_seed + 7777)

        for biome in Biome:
            vec = np.zeros(NUM_GENETIC_TRAITS, dtype=np.float64)

            # 3-4 rasgos favorecidos, 3-4 penalizados
            indices = list(range(NUM_GENETIC_TRAITS))
            rng.shuffle(indices)

            num_favored = rng.integers(3, 5)
            num_penalized = rng.integers(3, 5)

            for i in range(num_favored):
                vec[indices[i]] = rng.uniform(2.0, 8.0)

            for i in range(num_favored, num_favored + num_penalized):
                if i < NUM_GENETIC_TRAITS:
                    vec[indices[i]] = rng.uniform(-8.0, -2.0)

            self.biome_modifiers[biome.value] = vec

    def inherit(
        self,
        parent1: Individual,
        parent2: Individual,
        biome: Biome,
        season: Season,
    ) -> np.ndarray:
        """Calcula los rasgos genéticos del descendiente basándose en padres + entorno."""
        child_pe = np.zeros(NUM_GENETIC_TRAITS, dtype=np.float64)

        for i in range(NUM_GENETIC_TRAITS):
            # Peso aleatorio entre padres
            w = self._rng.uniform(
                self._config.inheritance_weight_min,
                self._config.inheritance_weight_max,
            )
            base = parent1.primordial_elements[i] * w + parent2.primordial_elements[i] * (1 - w)

            # Modificador ambiental
            env_mod = self.biome_modifiers[biome.value][i]
            season_intensity = SEASON_ENV_INTENSITY[season]
            base += env_mod * season_intensity * 0.3  # Escalado para no ser demasiado fuerte

            # Mutación aleatoria
            mutation = self._rng.normal(0, self._config.mutation_stddev)
            base += mutation

            child_pe[i] = np.clip(base, 0.0, 100.0)

        return child_pe

    def generate_initial_pe(self) -> np.ndarray:
        """Genera rasgos genéticos para la primera generación."""
        return self._rng.uniform(
            self._config.pe_initial_min,
            self._config.pe_initial_max,
            size=NUM_GENETIC_TRAITS,
        )

    def get_env_modifier(self, biome: Biome, season: Season) -> np.ndarray:
        """Obtiene el modificador ambiental total para un bioma y estación."""
        base = self.biome_modifiers[biome.value]
        intensity = SEASON_ENV_INTENSITY[season]
        return base * intensity
