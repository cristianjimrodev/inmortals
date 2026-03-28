"""Clase Tribe: grupo tribal con métricas culturales."""

from __future__ import annotations

from typing import Optional

import numpy as np

from src.core.config import NUM_PRIMORDIAL_ELEMENTS


class Tribe:
    """Un grupo tribal con métricas culturales emergentes."""

    __slots__ = (
        "id", "name", "color", "member_ids",
        "territory_center_x", "territory_center_y",
        "avg_primordial", "prev_avg_primordial",
        "action_frequency", "ritual_actions", "known_actions",
        "cultural_drift", "generation_count",
        "total_births", "total_deaths",
        # Liderazgo y diplomacia
        "leader_id", "leader_score", "disorganized_until",
        "tribe_relationships", "tribe_mourning_until",
        # Agricultura
        "agriculture_discovered",
        # Fuego
        "fire_discovered", "campfire_fuel", "campfire_x", "campfire_y",
        # Domesticación
        "domestication_discovered",
        # Cultura avanzada
        "language_tokens", "language_next_token_id",
        "rituals", "ritual_cooldowns",
        "beliefs", "belief_events",
        "education_level",
        # Comercio
        "trade_history",
    )

    def __init__(self, tribe_id: int, color: tuple[int, int, int]):
        self.id = tribe_id
        self.name = f"Tribu {tribe_id + 1}"
        self.color = color
        self.member_ids: list[str] = []

        # Territorio
        self.territory_center_x: float = 0.0
        self.territory_center_y: float = 0.0

        # Métricas culturales
        self.avg_primordial = np.zeros(NUM_PRIMORDIAL_ELEMENTS, dtype=np.float64)
        self.prev_avg_primordial: Optional[np.ndarray] = None
        self.action_frequency: dict[int, float] = {}
        self.ritual_actions: set[int] = set()
        self.known_actions: set[int] = set()
        self.cultural_drift: float = 0.0

        # Demografía
        self.generation_count: int = 0
        self.total_births: int = 0
        self.total_deaths: int = 0

        # Liderazgo
        self.leader_id: Optional[str] = None
        self.leader_score: float = 0.0
        self.disorganized_until: int = 0

        # Diplomacia inter-tribal
        self.tribe_relationships: dict[int, float] = {}
        self.tribe_mourning_until: int = 0

        # Agricultura
        self.agriculture_discovered: bool = False

        # Fuego
        self.fire_discovered: bool = False
        self.campfire_fuel: float = 0.0
        self.campfire_x: float = self.territory_center_x
        self.campfire_y: float = self.territory_center_y

        # Domesticación
        self.domestication_discovered: bool = False

        # Cultura avanzada
        self.language_tokens: list[dict] = []
        self.language_next_token_id: int = 0
        self.rituals: list[dict] = []
        self.ritual_cooldowns: dict[str, int] = {}
        self.beliefs: list[dict] = []
        self.belief_events: list[dict] = []
        self.education_level: float = 0.0

        # Comercio
        self.trade_history: list[dict] = []

    def add_member(self, individual_id: str):
        """Añade un miembro a la tribu."""
        if individual_id not in self.member_ids:
            self.member_ids.append(individual_id)

    def remove_member(self, individual_id: str):
        """Elimina un miembro de la tribu."""
        if individual_id in self.member_ids:
            self.member_ids.remove(individual_id)

    @property
    def size(self) -> int:
        return len(self.member_ids)

    def get_stats_dict(self) -> dict:
        """Estadísticas de la tribu para la UI."""
        return {
            "id": self.id,
            "name": self.name,
            "color": self.color,
            "member_count": self.size,
            "territory_center": (
                round(self.territory_center_x, 1),
                round(self.territory_center_y, 1),
            ),
            "avg_primordial": self.avg_primordial.tolist(),
            "num_rituals": len(self.ritual_actions),
            "known_actions_count": len(self.known_actions),
            "cultural_drift": round(self.cultural_drift, 3),
            "generation_count": self.generation_count,
            "total_births": self.total_births,
            "total_deaths": self.total_deaths,
        }

    def __repr__(self) -> str:
        return f"Tribe({self.id}, members={self.size})"
