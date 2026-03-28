"""Sistema temporal: gestión de ticks, estaciones, ciclo día/noche y progreso vital."""

from __future__ import annotations

import math

from src.core.config import (
    Season,
    LifeStage,
    LIFE_STAGE_THRESHOLDS,
    SimConfig,
)


class TimeSystem:
    """Gestiona el tiempo de simulación."""

    def __init__(self, config: SimConfig):
        self._config = config
        self.tick_count: int = 0
        self.speed_multiplier: float = 1.0
        self.paused: bool = False
        self._accumulator: float = 0.0  # Acumula fracciones de tick

    @property
    def season(self) -> Season:
        """Estación actual basada en ticks."""
        season_idx = (self.tick_count // self._config.ticks_per_season) % 4
        return Season(season_idx)

    @property
    def season_progress(self) -> float:
        """Progreso dentro de la estación actual (0.0 - 1.0)."""
        ticks_in_season = self.tick_count % self._config.ticks_per_season
        return ticks_in_season / self._config.ticks_per_season

    @property
    def time_of_day(self) -> float:
        """Hora del día como 0.0-1.0 (0=medianoche, 0.25=amanecer, 0.5=mediodía, 0.75=anochecer)."""
        return (self.tick_count % self._config.ticks_per_day) / self._config.ticks_per_day

    @property
    def is_night(self) -> bool:
        """Es de noche (entre ~8pm y ~5am)."""
        tod = self.time_of_day
        return tod < 0.20 or tod > 0.80

    @property
    def is_dawn_dusk(self) -> bool:
        """Periodo de transición (amanecer 0.20-0.30, anochecer 0.70-0.80)."""
        tod = self.time_of_day
        return (0.20 <= tod <= 0.30) or (0.70 <= tod <= 0.80)

    @property
    def daylight_factor(self) -> float:
        """Factor de luz solar: 0.0=noche oscura, 1.0=mediodía pleno. Sinusoidal."""
        tod = self.time_of_day
        return max(0.0, math.sin(tod * math.pi))

    @property
    def day_temperature_mod(self) -> float:
        """Modificador de temperatura por hora: +5 mediodía, -5 medianoche."""
        return (self.daylight_factor - 0.5) * 10.0

    @property
    def world_age_days(self) -> float:
        """Edad del mundo en días reales equivalentes."""
        return self.tick_count / 86400.0

    @property
    def total_seasons_elapsed(self) -> int:
        """Número total de estaciones completadas."""
        return self.tick_count // self._config.ticks_per_season

    def advance(self, dt_real: float) -> int:
        """Avanza el tiempo de simulación.

        Args:
            dt_real: Tiempo real transcurrido en segundos.

        Returns:
            Número de ticks avanzados.
        """
        if self.paused:
            return 0

        self._accumulator += dt_real * self._config.base_tps * self.speed_multiplier
        ticks = int(self._accumulator)
        self._accumulator -= ticks
        # No incrementar tick_count aquí — el caller lo hace tick a tick
        # para que _process_one_tick() vea valores consecutivos correctos
        return ticks

    def advance_ticks(self, num_ticks: int):
        """Avanza un número fijo de ticks (para offline catchup)."""
        self.tick_count += num_ticks

    def get_life_progress(self, birth_tick: int) -> float:
        """Progreso vital de un individuo (0.0 a 1.0)."""
        elapsed = self.tick_count - birth_tick
        return min(max(elapsed / self._config.ticks_per_lifecycle, 0.0), 1.0)

    def get_life_stage(self, birth_tick: int) -> LifeStage:
        """Etapa vital de un individuo."""
        progress = self.get_life_progress(birth_tick)
        for stage, (low, high) in LIFE_STAGE_THRESHOLDS.items():
            if low <= progress < high:
                return stage
        return LifeStage.EXTINCTION

    def should_die_naturally(self, birth_tick: int) -> bool:
        """¿El individuo ha alcanzado el final de su vida?"""
        return self.get_life_progress(birth_tick) >= 1.0

    def set_speed(self, multiplier: float):
        """Cambia la velocidad de simulación."""
        self.speed_multiplier = max(0.0, min(multiplier, 200.0))

    def toggle_pause(self):
        """Alterna pausa."""
        self.paused = not self.paused

    def get_elapsed_ticks_since(self, timestamp_seconds: float, current_time: float) -> int:
        """Calcula ticks que habrían pasado entre dos timestamps reales."""
        elapsed_real = current_time - timestamp_seconds
        return int(elapsed_real * self._config.base_tps)

    def get_state(self) -> dict:
        """Estado para guardado."""
        return {
            "tick_count": self.tick_count,
            "speed_multiplier": self.speed_multiplier,
        }

    def load_state(self, state: dict):
        """Carga estado desde guardado."""
        self.tick_count = state["tick_count"]
        self.speed_multiplier = state.get("speed_multiplier", 1.0)
