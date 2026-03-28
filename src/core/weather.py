"""Sistema climático: temperatura, precipitación, viento."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.core.config import (
    Precipitation,
    Season,
    SEASON_TEMPERATURE_MOD,
    SimConfig,
)


@dataclass
class WeatherState:
    """Estado climático actual."""
    temperature_global_mod: float = 0.0
    precipitation: Precipitation = Precipitation.NONE
    wind_speed: float = 0.0
    wind_direction_x: float = 0.0
    wind_direction_y: float = 1.0
    ticks_until_change: int = 1000


class WeatherSystem:
    """Gestiona el clima global de la simulación."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 8888)
        self.state = WeatherState()

    def update(self, tick: int, season: Season):
        """Actualiza el clima cada tick (decrementa contador, cambia si toca)."""
        self.state.ticks_until_change -= 1
        if self.state.ticks_until_change <= 0:
            self._change_weather(season)

    def _change_weather(self, season: Season):
        """Genera nuevo estado climático según estación."""
        # Probabilidades de precipitación por estación
        rain_probs = {
            Season.SPRING: [0.4, 0.35, 0.2, 0.05],
            Season.SUMMER: [0.6, 0.25, 0.15, 0.0],
            Season.AUTUMN: [0.3, 0.3, 0.3, 0.1],
            Season.WINTER: [0.3, 0.15, 0.15, 0.4],
        }
        probs = rain_probs.get(season, [0.5, 0.25, 0.15, 0.1])
        self.state.precipitation = Precipitation(
            int(self._rng.choice(4, p=probs))
        )

        # Fluctuación de temperatura global
        self.state.temperature_global_mod = float(self._rng.uniform(-3.0, 3.0))

        # Viento
        self.state.wind_speed = float(self._rng.uniform(0.0, self._config.wind_max_speed))
        angle = float(self._rng.uniform(0, 6.28))
        self.state.wind_direction_x = float(np.cos(angle))
        self.state.wind_direction_y = float(np.sin(angle))

        # Duración hasta próximo cambio
        self.state.ticks_until_change = int(self._rng.integers(
            self._config.weather_change_min_ticks,
            self._config.weather_change_max_ticks + 1,
        ))

    def get_effective_temperature(
        self, base_biome_temp: float, season: Season, day_temp_mod: float,
    ) -> float:
        """Calcula temperatura efectiva combinando bioma + estación + hora + clima."""
        season_mod = SEASON_TEMPERATURE_MOD.get(season, 0.0)
        return base_biome_temp + season_mod + day_temp_mod + self.state.temperature_global_mod

    def get_speed_modifier(self) -> float:
        """Modificador de velocidad por precipitación."""
        precip = self.state.precipitation
        if precip == Precipitation.SNOW:
            return self._config.snow_speed_penalty
        elif precip == Precipitation.HEAVY_RAIN:
            return self._config.rain_speed_penalty
        elif precip == Precipitation.LIGHT_RAIN:
            return 0.95
        return 1.0

    def is_raining(self) -> bool:
        """¿Está lloviendo?"""
        return self.state.precipitation in (
            Precipitation.LIGHT_RAIN, Precipitation.HEAVY_RAIN,
        )

    def get_state_dict(self) -> dict:
        """Para persistencia."""
        return {
            "temperature_global_mod": self.state.temperature_global_mod,
            "precipitation": self.state.precipitation.value,
            "wind_speed": self.state.wind_speed,
            "wind_direction_x": self.state.wind_direction_x,
            "wind_direction_y": self.state.wind_direction_y,
            "ticks_until_change": self.state.ticks_until_change,
        }

    def load_state_dict(self, data: dict):
        """Carga estado desde persistencia."""
        self.state.temperature_global_mod = data.get("temperature_global_mod", 0.0)
        self.state.precipitation = Precipitation(data.get("precipitation", 0))
        self.state.wind_speed = data.get("wind_speed", 0.0)
        self.state.wind_direction_x = data.get("wind_direction_x", 0.0)
        self.state.wind_direction_y = data.get("wind_direction_y", 1.0)
        self.state.ticks_until_change = data.get("ticks_until_change", 1000)
