"""Sistema de comercio inter-tribal."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from src.core.config import SimConfig

if TYPE_CHECKING:
    from src.entities.individual import Individual
    from src.entities.tribe import Tribe
    from src.systems.building import BuildingSystem


class TradeSystem:
    """Gestiona el comercio de comida entre tribus aliadas."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 9500)

    def update(
        self,
        tribes: dict[int, Tribe],
        individuals_by_tribe: dict[int, list[Individual]],
        building_system: BuildingSystem,
        tick: int,
    ):
        """Comprueba y ejecuta comercio entre tribus aliadas cada N ticks."""
        if tick % self._config.trade_check_interval != 0:
            return []

        events: list[str] = []
        tribe_list = list(tribes.values())

        for i, tribe_a in enumerate(tribe_list):
            for tribe_b in tribe_list[i + 1:]:
                result = self._try_trade(
                    tribe_a, tribe_b,
                    individuals_by_tribe, building_system, tick,
                )
                if result:
                    events.append(result)

        return events

    def _try_trade(
        self,
        tribe_a: Tribe,
        tribe_b: Tribe,
        individuals_by_tribe: dict[int, list[Individual]],
        building_system: BuildingSystem,
        tick: int,
    ) -> str | None:
        """Intenta un comercio entre dos tribus.

        Requisitos:
        - Alianza > trade_alliance_threshold
        - Ambas tribus tienen almacén con comida
        - Al menos un individuo de cada tribu a < trade_max_distance tiles
        """
        # Verificar alianza
        rel = tribe_a.tribe_relationships.get(tribe_b.id, 0.0)
        if rel < self._config.trade_alliance_threshold:
            return None

        # Buscar almacenes con comida
        storage_a = building_system.find_nearest_storage(
            tribe_a.id,
            tribe_a.territory_center_x,
            tribe_a.territory_center_y,
        )
        storage_b = building_system.find_nearest_storage(
            tribe_b.id,
            tribe_b.territory_center_x,
            tribe_b.territory_center_y,
        )
        if storage_a is None or storage_b is None:
            return None
        if storage_a.food_stored < self._config.trade_food_amount:
            return None
        if storage_b.food_stored < self._config.trade_food_amount:
            return None

        # Verificar proximidad entre individuos
        members_a = individuals_by_tribe.get(tribe_a.id, [])
        members_b = individuals_by_tribe.get(tribe_b.id, [])
        alive_a = [m for m in members_a if m.is_alive]
        alive_b = [m for m in members_b if m.is_alive]
        if not alive_a or not alive_b:
            return None

        # ¿Hay individuos cercanos?
        max_dist = self._config.trade_max_distance
        trader_a = None
        trader_b = None
        for a in alive_a:
            for b in alive_b:
                dist = ((a.x - b.x) ** 2 + (a.y - b.y) ** 2) ** 0.5
                if dist < max_dist:
                    trader_a = a
                    trader_b = b
                    break
            if trader_a:
                break

        if trader_a is None:
            return None

        # Ejecutar intercambio: ambos almacenes pierden y ganan
        amount = self._config.trade_food_amount
        building_system.withdraw_food(storage_a, amount)
        building_system.withdraw_food(storage_b, amount)
        building_system.deposit_food(storage_a, amount, self._config.storage_max_capacity)
        building_system.deposit_food(storage_b, amount, self._config.storage_max_capacity)

        # Mejorar diplomacia
        gain = self._config.trade_diplomacy_gain
        tribe_a.tribe_relationships[tribe_b.id] = min(
            100.0, tribe_a.tribe_relationships.get(tribe_b.id, 0.0) + gain,
        )
        tribe_b.tribe_relationships[tribe_a.id] = min(
            100.0, tribe_b.tribe_relationships.get(tribe_a.id, 0.0) + gain,
        )

        # Mejorar relaciones personales entre comerciantes
        trader_a.relationships[trader_b.id] = min(
            100.0, trader_a.relationships.get(trader_b.id, 0.0) + 5.0,
        )
        trader_b.relationships[trader_a.id] = min(
            100.0, trader_b.relationships.get(trader_a.id, 0.0) + 5.0,
        )

        # Registrar historial
        if not hasattr(tribe_a, "trade_history"):
            tribe_a.trade_history = []
        if not hasattr(tribe_b, "trade_history"):
            tribe_b.trade_history = []
        trade_record = {"partner": tribe_b.id, "tick": tick, "amount": amount}
        tribe_a.trade_history.append(trade_record)
        tribe_b.trade_history.append(
            {"partner": tribe_a.id, "tick": tick, "amount": amount},
        )
        # Mantener max 20 registros
        tribe_a.trade_history = tribe_a.trade_history[-20:]
        tribe_b.trade_history = tribe_b.trade_history[-20:]

        return (
            f"Comercio: {tribe_a.name} ↔ {tribe_b.name} "
            f"({trader_a.id} ↔ {trader_b.id}, {amount:.0f} comida)"
        )
