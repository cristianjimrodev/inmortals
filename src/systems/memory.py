"""Sistema de memoria individual: comida, peligro, lugares seguros."""

from __future__ import annotations

from typing import Optional

from src.core.config import SimConfig


class MemorySystem:
    """Gestiona la memoria de cada individuo."""

    def __init__(self, config: SimConfig):
        self._config = config

    def remember_food(self, individual, x: float, y: float, tick: int):
        """Registra una ubicación de comida."""
        individual.food_memory.append((x, y, tick))
        if len(individual.food_memory) > self._config.max_food_memories:
            individual.food_memory.pop(0)

    def remember_danger(self, individual, x: float, y: float, tick: int, danger_type: str):
        """Registra una zona peligrosa."""
        individual.danger_memory.append((x, y, tick, danger_type))
        if len(individual.danger_memory) > self._config.max_danger_memories:
            individual.danger_memory.pop(0)

    def remember_safe_spot(self, individual, x: float, y: float):
        """Registra un lugar seguro (donde se satisfacieron necesidades)."""
        for sx, sy in individual.safe_spots:
            if (sx - x) ** 2 + (sy - y) ** 2 < 4.0:
                return
        individual.safe_spots.append((x, y))
        if len(individual.safe_spots) > self._config.max_safe_spots:
            individual.safe_spots.pop(0)

    def update_trusted(self, individual):
        """Actualiza la lista de individuos de confianza (top 5 por relación)."""
        sorted_rels = sorted(
            individual.relationships.items(),
            key=lambda kv: kv[1],
            reverse=True,
        )
        individual.trusted_individuals = [rid for rid, val in sorted_rels[:5] if val > 0]

    def expire_old_memories(self, individual, current_tick: int):
        """Elimina memorias antiguas."""
        expiry = self._config.memory_expiry_ticks
        individual.food_memory = [
            (x, y, t) for x, y, t in individual.food_memory
            if current_tick - t < expiry
        ]
        individual.danger_memory = [
            (x, y, t, dtype) for x, y, t, dtype in individual.danger_memory
            if current_tick - t < expiry
        ]

    def find_remembered_food(self, individual) -> Optional[tuple[float, float]]:
        """Devuelve la ubicación de comida recordada más cercana."""
        if not individual.food_memory:
            return None
        best = None
        best_dist = float('inf')
        for x, y, _ in individual.food_memory:
            dist = (individual.x - x) ** 2 + (individual.y - y) ** 2
            if dist < best_dist:
                best_dist = dist
                best = (x, y)
        return best

    def is_danger_zone(self, individual, x: float, y: float, radius: float = 5.0) -> bool:
        """Verifica si una posición está cerca de una zona de peligro recordada."""
        for dx, dy, _, _ in individual.danger_memory:
            if (dx - x) ** 2 + (dy - y) ** 2 < radius * radius:
                return True
        return False
