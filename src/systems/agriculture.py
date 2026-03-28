"""Sistema de agricultura: cultivos, irrigación, plagas y cosechas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, TYPE_CHECKING

import numpy as np

from src.core.config import (
    CropType,
    CropStage,
    CROP_DEFS,
    Precipitation,
    Season,
    SEASON_FERTILITY_MOD,
    SimConfig,
)

if TYPE_CHECKING:
    from src.core.world import World
    from src.entities.tribe import Tribe
    from src.entities.individual import Individual
    from src.systems.building import Building


@dataclass
class CropPlot:
    """Una parcela de cultivo asociada a un huerto."""
    x: int
    y: int
    farm_x: int
    farm_y: int
    tribe_id: int
    crop_type: Optional[CropType] = None
    growth_stage: CropStage = CropStage.EMPTY
    growth_progress: float = 0.0        # 0-100
    soil_quality: float = 50.0          # 0-100
    water_level: float = 50.0           # 0-100
    planted_tick: int = 0
    last_watered_tick: int = 0
    pest_level: float = 0.0             # 0-100
    last_crop_type: Optional[CropType] = None  # para rotación


class AgricultureSystem:
    """Gestiona cultivos, parcelas, irrigación, plagas y cosechas."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 8888)
        self.crop_plots: list[CropPlot] = []
        self._plot_map: dict[tuple[int, int], CropPlot] = {}

    # ------------------------------------------------------------------
    # Descubrimiento de agricultura
    # ------------------------------------------------------------------

    def check_agriculture_discovery(
        self,
        tribe: Tribe,
        members: list[Individual],
        tick: int,
    ) -> bool:
        """Verifica si la tribu descubre la agricultura.

        Requiere F_avg >= farm_discovery_faculty_threshold entre los miembros vivos.
        Retorna True si acaba de descubrirse en esta llamada.
        """
        if tribe.agriculture_discovered:
            return False

        if not members:
            return False

        avg_faculty = float(np.mean([
            float(np.mean(m.faculties)) for m in members if m.is_alive
        ]))

        if avg_faculty >= self._config.farm_discovery_faculty_threshold:
            tribe.agriculture_discovered = True
            return True

        return False

    # ------------------------------------------------------------------
    # Creación de parcelas al completar un huerto
    # ------------------------------------------------------------------

    def on_farm_completed(self, farm_building: Building, world: World):
        """Crea 9 parcelas (3x3) alrededor del huerto completado."""
        fx, fy = farm_building.x, farm_building.y
        tid = farm_building.tribe_id

        for dy in range(-1, 2):
            for dx in range(-1, 2):
                px, py = fx + dx, fy + dy
                if (px, py) in self._plot_map:
                    continue  # Ya existe una parcela aquí

                tile = world.get_tile(px, py)
                soil = tile.effective_fertility if tile else 30.0

                plot = CropPlot(
                    x=px, y=py,
                    farm_x=fx, farm_y=fy,
                    tribe_id=tid,
                    soil_quality=soil,
                    water_level=40.0,
                )
                self.crop_plots.append(plot)
                self._plot_map[(px, py)] = plot

    # ------------------------------------------------------------------
    # Actualización por tick
    # ------------------------------------------------------------------

    def update(
        self,
        tick: int,
        season: Season,
        precipitation: Precipitation,
        world: World,
    ):
        """Actualiza todas las parcelas. Llamar cada ~10 ticks."""
        if not self.crop_plots:
            return

        cfg = self._config
        season_mod = SEASON_FERTILITY_MOD.get(season, 1.0)

        for plot in self.crop_plots:
            # --- Agua: decay ---
            plot.water_level = max(0.0, plot.water_level - cfg.crop_water_decay * 10)

            # --- Lluvia aporta agua ---
            if precipitation == Precipitation.LIGHT_RAIN:
                plot.water_level = min(100.0, plot.water_level + cfg.crop_water_rain_light * 0.1)
            elif precipitation == Precipitation.HEAVY_RAIN:
                plot.water_level = min(100.0, plot.water_level + cfg.crop_water_rain_heavy * 0.1)

            # --- Parcelas vacías: recuperación del suelo ---
            if plot.growth_stage == CropStage.EMPTY:
                plot.soil_quality = min(
                    100.0,
                    plot.soil_quality + cfg.crop_soil_fallow_recovery * 10,
                )
                continue

            # --- Crecimiento de cultivos (SEEDED / GROWING) ---
            if plot.crop_type is not None and plot.growth_stage in (CropStage.SEEDED, CropStage.GROWING):
                crop_def = CROP_DEFS[plot.crop_type]
                base_growth = (100.0 / crop_def["growth_ticks"]) * 10  # por 10 ticks

                # Modificadores
                water_mod = min(1.0, plot.water_level / max(1.0, cfg.crop_min_water_for_growth))
                soil_mod = plot.soil_quality / 100.0
                pest_mod = max(0.1, 1.0 - plot.pest_level / 100.0)

                growth = base_growth * season_mod * soil_mod * water_mod * pest_mod
                plot.growth_progress = min(100.0, plot.growth_progress + growth)

                # Transiciones de etapa
                if plot.growth_stage == CropStage.SEEDED and plot.growth_progress >= 25.0:
                    plot.growth_stage = CropStage.GROWING
                elif plot.growth_stage == CropStage.GROWING and plot.growth_progress >= 100.0:
                    plot.growth_stage = CropStage.MATURE

            # --- Plagas: crecimiento pasivo ---
            if plot.growth_stage != CropStage.EMPTY:
                plot.pest_level = min(
                    100.0,
                    plot.pest_level + cfg.crop_pest_growth_rate * 10,
                )

            # --- Infección espontánea de plagas (cada ~5000 ticks) ---
            if tick % 5000 == 0 and plot.growth_stage != CropStage.EMPTY:
                if self._rng.random() < cfg.crop_pest_chance_per_5000:
                    plot.pest_level = min(100.0, plot.pest_level + 15.0)

    # ------------------------------------------------------------------
    # Acciones de los individuos
    # ------------------------------------------------------------------

    def plant_crop(self, plot: CropPlot, crop_type: CropType, tick: int) -> bool:
        """Siembra un cultivo en una parcela vacía. Retorna True si tuvo éxito."""
        if plot.growth_stage != CropStage.EMPTY:
            return False
        if plot.soil_quality < self._config.crop_soil_min_for_planting:
            return False

        plot.crop_type = crop_type
        plot.growth_stage = CropStage.SEEDED
        plot.growth_progress = 0.0
        plot.planted_tick = tick
        plot.pest_level = 0.0
        return True

    def water_crop(self, plot: CropPlot, tick: int):
        """Riega una parcela manualmente."""
        plot.water_level = min(100.0, plot.water_level + self._config.crop_water_manual)
        plot.last_watered_tick = tick

    def treat_pests(self, plot: CropPlot):
        """Trata plagas en una parcela."""
        plot.pest_level = max(
            0.0,
            plot.pest_level - self._config.crop_pest_treatment_rate * 100,
        )

    def harvest_crop(self, plot: CropPlot, has_storage: bool, world: World) -> Optional[float]:
        """Cosecha un cultivo maduro. Crea un FoodItem y retorna su hunger_value.

        Retorna None si no se pudo cosechar.
        """
        if plot.growth_stage != CropStage.MATURE or plot.crop_type is None:
            return None

        crop_def = CROP_DEFS[plot.crop_type]
        base_value = crop_def["hunger_value"]

        # Modificadores de calidad
        soil_mod = plot.soil_quality / 100.0
        pest_mod = max(0.2, 1.0 - plot.pest_level / 100.0)
        storage_bonus = 1.0 + (self._config.storage_harvest_bonus if has_storage else 0.0)

        final_value = base_value * soil_mod * pest_mod * storage_bonus

        # Crear FoodItem en la posición de la parcela
        world.spawn_food_at(
            float(plot.x) + 0.5,
            float(plot.y) + 0.5,
            "cosecha",
            final_value,
        )

        # Penalizar suelo
        plot.soil_quality = max(
            0.0,
            plot.soil_quality - self._config.crop_soil_harvest_penalty,
        )

        # Bonus por rotación de cultivos
        if plot.last_crop_type is not None and plot.last_crop_type != plot.crop_type:
            plot.soil_quality = min(
                100.0,
                plot.soil_quality + self._config.crop_rotation_bonus,
            )

        # Resetear parcela
        plot.last_crop_type = plot.crop_type
        plot.crop_type = None
        plot.growth_stage = CropStage.EMPTY
        plot.growth_progress = 0.0
        plot.pest_level = 0.0

        return final_value

    # ------------------------------------------------------------------
    # Consultas para IA
    # ------------------------------------------------------------------

    def get_plots_needing_water(self, tribe_id: int) -> list[CropPlot]:
        """Parcelas que necesitan riego (water < 40, no vacías)."""
        return [
            p for p in self.crop_plots
            if p.tribe_id == tribe_id
            and p.growth_stage != CropStage.EMPTY
            and p.water_level < 40.0
        ]

    def get_plots_needing_harvest(self, tribe_id: int) -> list[CropPlot]:
        """Parcelas con cultivos maduros listos para cosechar."""
        return [
            p for p in self.crop_plots
            if p.tribe_id == tribe_id
            and p.growth_stage == CropStage.MATURE
        ]

    def get_plots_with_pests(self, tribe_id: int) -> list[CropPlot]:
        """Parcelas con nivel de plagas > 30."""
        return [
            p for p in self.crop_plots
            if p.tribe_id == tribe_id
            and p.growth_stage != CropStage.EMPTY
            and p.pest_level > 30.0
        ]

    def get_empty_plots(self, tribe_id: int) -> list[CropPlot]:
        """Parcelas vacías listas para sembrar (suelo >= mínimo)."""
        return [
            p for p in self.crop_plots
            if p.tribe_id == tribe_id
            and p.growth_stage == CropStage.EMPTY
            and p.soil_quality >= self._config.crop_soil_min_for_planting
        ]

    def get_tribe_plots(self, tribe_id: int) -> list[CropPlot]:
        """Todas las parcelas de una tribu."""
        return [p for p in self.crop_plots if p.tribe_id == tribe_id]

    # ------------------------------------------------------------------
    # Persistencia
    # ------------------------------------------------------------------

    def get_state_dict(self) -> dict:
        """Serializa el estado del sistema de agricultura."""
        plots_data = []
        for p in self.crop_plots:
            plots_data.append({
                "x": p.x,
                "y": p.y,
                "farm_x": p.farm_x,
                "farm_y": p.farm_y,
                "tribe_id": p.tribe_id,
                "crop_type": p.crop_type.value if p.crop_type is not None else None,
                "growth_stage": p.growth_stage.value,
                "growth_progress": p.growth_progress,
                "soil_quality": p.soil_quality,
                "water_level": p.water_level,
                "planted_tick": p.planted_tick,
                "last_watered_tick": p.last_watered_tick,
                "pest_level": p.pest_level,
                "last_crop_type": p.last_crop_type.value if p.last_crop_type is not None else None,
            })
        return {"crop_plots": plots_data}

    def load_state_dict(self, data: dict):
        """Restaura el estado del sistema de agricultura."""
        self.crop_plots.clear()
        self._plot_map.clear()

        for pd in data.get("crop_plots", []):
            crop_type_val = pd.get("crop_type")
            last_crop_val = pd.get("last_crop_type")
            plot = CropPlot(
                x=pd["x"],
                y=pd["y"],
                farm_x=pd["farm_x"],
                farm_y=pd["farm_y"],
                tribe_id=pd["tribe_id"],
                crop_type=CropType(crop_type_val) if crop_type_val is not None else None,
                growth_stage=CropStage(pd.get("growth_stage", 0)),
                growth_progress=pd.get("growth_progress", 0.0),
                soil_quality=pd.get("soil_quality", 50.0),
                water_level=pd.get("water_level", 50.0),
                planted_tick=pd.get("planted_tick", 0),
                last_watered_tick=pd.get("last_watered_tick", 0),
                pest_level=pd.get("pest_level", 0.0),
                last_crop_type=CropType(last_crop_val) if last_crop_val is not None else None,
            )
            self.crop_plots.append(plot)
            self._plot_map[(plot.x, plot.y)] = plot
