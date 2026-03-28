"""Sistema de liderazgo, roles emergentes y diplomacia inter-tribal."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from src.core.config import (
    LifeStage,
    ROLE_BUILDER,
    ROLE_CARETAKER,
    ROLE_CRAFTER,
    ROLE_FARMER,
    ROLE_GATHERER,
    ROLE_GUARDIAN,
    SimConfig,
)

if TYPE_CHECKING:
    from src.entities.individual import Individual
    from src.entities.tribe import Tribe

# Factores de edad para el cálculo de puntuación de líder.
# Individuos en plenitud son los más aptos; los muy jóvenes o ancianos, menos.
_LEADER_AGE_FACTOR: dict[LifeStage, float] = {
    LifeStage.GROWTH: 0.5,
    LifeStage.MATURATION: 0.7,
    LifeStage.FULLNESS: 1.0,
    LifeStage.DECLINE: 0.8,
    LifeStage.EXTINCTION: 0.3,
}


class LeadershipSystem:
    """Gestiona liderazgo tribal, asignación de roles y diplomacia entre tribus.

    Se actualiza en intervalos configurables (ticks) para evitar cómputo
    excesivo cada tick.
    """

    def __init__(self, config: SimConfig) -> None:
        self._config = config

    # ------------------------------------------------------------------
    # Liderazgo tribal
    # ------------------------------------------------------------------

    def update_leaders(
        self,
        tribes: list[Tribe],
        individuals_by_tribe: dict[int, list[Individual]],
        current_tick: int,
    ) -> None:
        """Recalcula el líder de cada tribu periódicamente.

        Se ejecuta cada ``leader_update_interval`` ticks.  La puntuación
        combina madurez (etapa vital), habilidad (media de facultades),
        carisma (media de relaciones interpersonales) y valentía
        (personalidad).

        Si el líder anterior ha muerto desde la última evaluación, la
        tribu entra en un periodo de desorganización.
        """
        if current_tick % self._config.leader_update_interval != 0:
            return

        for tribe in tribes:
            members = individuals_by_tribe.get(tribe.id, [])
            alive_members = [m for m in members if m.is_alive]

            if not alive_members:
                # Sin miembros vivos → sin líder
                tribe.leader_id = None
                tribe.leader_score = 0.0
                continue

            # Detectar si el líder anterior murió (desorganización)
            if tribe.leader_id is not None:
                leader_alive = any(
                    m.id == tribe.leader_id for m in alive_members
                )
                if not leader_alive:
                    tribe.disorganized_until = (
                        current_tick + self._config.leader_death_disorg_ticks
                    )
                    tribe.leader_id = None
                    tribe.leader_score = 0.0

            # Calcular puntuación de cada candidato vivo
            best_id: str | None = None
            best_score: float = -1.0

            for ind in alive_members:
                score = self._compute_leader_score(ind)
                if score > best_score:
                    best_score = score
                    best_id = ind.id

            tribe.leader_id = best_id
            tribe.leader_score = best_score

    def _compute_leader_score(self, ind: Individual) -> float:
        """Calcula la puntuación de liderazgo de un individuo.

        score = age_factor * avg_faculty * avg_relationship * courage_factor

        * age_factor: peso según etapa vital (plenitud = 1.0).
        * avg_faculty: media de las 20 facultades normalizada a [0, 1].
        * avg_relationship: media de relaciones interpersonales /100,
          o 0.5 si el individuo no tiene relaciones registradas.
        * courage_factor: personalidad de valentía /100.
        """
        age_factor = _LEADER_AGE_FACTOR.get(ind.life_stage, 0.5)

        avg_faculty = float(np.mean(ind.faculties)) / 100.0

        if ind.relationships:
            avg_relationship = (
                sum(ind.relationships.values()) / len(ind.relationships)
            ) / 100.0
        else:
            avg_relationship = 0.5

        courage_factor = ind.personality_courage / 100.0

        return age_factor * avg_faculty * avg_relationship * courage_factor

    # ------------------------------------------------------------------
    # Roles emergentes
    # ------------------------------------------------------------------

    def update_roles(
        self,
        tribes: list[Tribe],
        individuals_by_tribe: dict[int, list[Individual]],
        current_tick: int,
    ) -> None:
        """Asigna roles a los miembros de cada tribu periódicamente.

        Se ejecuta cada ``role_update_interval`` ticks.  Los roles son:

        * ROLE_CARETAKER – cualquier individuo con un dependiente activo.
        * ROLE_GUARDIAN – el individuo con mayor agresividad + valentía.
        * ROLE_BUILDER – el más industrioso en Maduración o Plenitud.
        * ROLE_GATHERER – los 1-2 más industriosos restantes.

        Los individuos que no encajan en ninguna categoría especial
        reciben el rol de recolector por defecto.
        """
        if current_tick % self._config.role_update_interval != 0:
            return

        for tribe in tribes:
            members = individuals_by_tribe.get(tribe.id, [])
            alive_members = [m for m in members if m.is_alive]

            if not alive_members:
                continue

            # Primero limpiar roles actuales
            for m in alive_members:
                m.current_role = None

            # --- Paso 1: Cuidadores (prioridad máxima, basado en estado) ---
            assigned_ids: set[str] = set()
            for m in alive_members:
                if m.dependent_id is not None:
                    m.current_role = ROLE_CARETAKER
                    assigned_ids.add(m.id)

            remaining = [m for m in alive_members if m.id not in assigned_ids]

            # --- Paso 2: Guardián – mayor agresividad + valentía ---
            if remaining:
                guardian_candidates = sorted(
                    remaining,
                    key=lambda m: m.personality_aggression + m.personality_courage,
                    reverse=True,
                )
                guardian = guardian_candidates[0]
                guardian.current_role = ROLE_GUARDIAN
                assigned_ids.add(guardian.id)
                remaining = [m for m in remaining if m.id not in assigned_ids]

            # --- Paso 2b: Granjero – si la tribu descubrió agricultura ---
            if remaining and getattr(tribe, "agriculture_discovered", False):
                farmer_candidates = [
                    m for m in remaining
                    if m.life_stage in (LifeStage.MATURATION, LifeStage.FULLNESS)
                ]
                if farmer_candidates:
                    # Los más industriosos + resistentes son mejores granjeros
                    farmer_candidates.sort(
                        key=lambda m: m.personality_industriousness + getattr(m, "physical_traits", {}).get("endurance", 50.0),
                        reverse=True,
                    )
                    # Asignar 1-2 granjeros
                    num_farmers = min(2, len(farmer_candidates))
                    for i in range(num_farmers):
                        farmer_candidates[i].current_role = ROLE_FARMER
                        assigned_ids.add(farmer_candidates[i].id)
                    remaining = [m for m in remaining if m.id not in assigned_ids]

            # --- Paso 2c: Crafter – más industrioso + curioso si hay recursos/herramientas ---
            if remaining:
                crafter_candidates = [
                    m for m in remaining
                    if m.life_stage in (LifeStage.MATURATION, LifeStage.FULLNESS)
                ]
                if crafter_candidates:
                    crafter_candidates.sort(
                        key=lambda m: m.personality_industriousness + m.personality_curiosity,
                        reverse=True,
                    )
                    crafter = crafter_candidates[0]
                    crafter.current_role = ROLE_CRAFTER
                    assigned_ids.add(crafter.id)
                    remaining = [m for m in remaining if m.id not in assigned_ids]

            # --- Paso 3: Constructor – más industrioso en Maduración/Plenitud ---
            if remaining:
                builder_candidates = [
                    m for m in remaining
                    if m.life_stage in (LifeStage.MATURATION, LifeStage.FULLNESS)
                ]
                if builder_candidates:
                    builder_candidates.sort(
                        key=lambda m: m.personality_industriousness,
                        reverse=True,
                    )
                    builder = builder_candidates[0]
                    builder.current_role = ROLE_BUILDER
                    assigned_ids.add(builder.id)
                    remaining = [m for m in remaining if m.id not in assigned_ids]

            # --- Paso 4: Recolectores – 1 o 2 más industriosos restantes ---
            if remaining:
                remaining.sort(
                    key=lambda m: m.personality_industriousness,
                    reverse=True,
                )
                num_gatherers = min(2, len(remaining))
                for i in range(num_gatherers):
                    remaining[i].current_role = ROLE_GATHERER
                    assigned_ids.add(remaining[i].id)

            # Los que quedan sin rol especial → recolectores por defecto
            for m in alive_members:
                if m.current_role is None:
                    m.current_role = ROLE_GATHERER

    # ------------------------------------------------------------------
    # Diplomacia inter-tribal
    # ------------------------------------------------------------------

    def update_diplomacy(
        self,
        tribes: list[Tribe],
        individuals_by_tribe: dict[int, list[Individual]],
        current_tick: int,
    ) -> None:
        """Actualiza las relaciones diplomáticas entre cada par de tribus.

        Se ejecuta cada ``diplomacy_update_interval`` ticks.  La relación
        tribal deriva (drift) hacia el promedio de las relaciones
        interpersonales entre los miembros de ambas tribus, escalado
        por 0.01 por actualización.

        El valor se mantiene acotado en [-100, 100].
        """
        if current_tick % self._config.diplomacy_update_interval != 0:
            return

        num_tribes = len(tribes)
        for i in range(num_tribes):
            for j in range(i + 1, num_tribes):
                tribe_a = tribes[i]
                tribe_b = tribes[j]

                # Calcular promedio de relaciones interpersonales cruzadas
                avg_interpersonal = self._avg_cross_relationships(
                    individuals_by_tribe.get(tribe_a.id, []),
                    individuals_by_tribe.get(tribe_b.id, []),
                )

                # Derivar relación tribal hacia ese promedio
                drift = avg_interpersonal * 0.01

                # Tribu A → Tribu B
                current_ab = tribe_a.tribe_relationships.get(tribe_b.id, 0.0)
                tribe_a.tribe_relationships[tribe_b.id] = float(
                    np.clip(current_ab + drift, -100.0, 100.0)
                )

                # Tribu B → Tribu A
                current_ba = tribe_b.tribe_relationships.get(tribe_a.id, 0.0)
                tribe_b.tribe_relationships[tribe_a.id] = float(
                    np.clip(current_ba + drift, -100.0, 100.0)
                )

    @staticmethod
    def _avg_cross_relationships(
        members_a: list[Individual],
        members_b: list[Individual],
    ) -> float:
        """Calcula el promedio de las relaciones interpersonales cruzadas
        entre los miembros vivos de dos tribus.

        Solo se consideran relaciones que un individuo de A tiene hacia
        algún individuo de B, y viceversa.  Si no hay relaciones registradas,
        retorna 0.0 (neutral).
        """
        total = 0.0
        count = 0

        alive_a = [m for m in members_a if m.is_alive]
        alive_b = [m for m in members_b if m.is_alive]

        b_ids = {m.id for m in alive_b}
        a_ids = {m.id for m in alive_a}

        # Relaciones de A hacia B
        for m in alive_a:
            for other_id, value in m.relationships.items():
                if other_id in b_ids:
                    total += value
                    count += 1

        # Relaciones de B hacia A
        for m in alive_b:
            for other_id, value in m.relationships.items():
                if other_id in a_ids:
                    total += value
                    count += 1

        if count == 0:
            return 0.0
        return total / count

    # ------------------------------------------------------------------
    # Consulta de postura diplomática
    # ------------------------------------------------------------------

    def get_stance(self, tribe: Tribe, other_tribe_id: int) -> str:
        """Devuelve la postura diplomática de *tribe* hacia otra tribu.

        Retorna:
        * ``"alliance"`` si la relación >= alliance_threshold
        * ``"war"``      si la relación <= war_threshold
        * ``"neutral"``  en caso contrario
        """
        rel = tribe.tribe_relationships.get(other_tribe_id, 0.0)
        if rel >= self._config.alliance_threshold:
            return "alliance"
        if rel <= self._config.war_threshold:
            return "war"
        return "neutral"

    # ------------------------------------------------------------------
    # Eventos diplomáticos puntuales
    # ------------------------------------------------------------------

    def on_trade(self, tribe1: Tribe, tribe2: Tribe) -> None:
        """Registra un intercambio comercial entre dos tribus.

        Ambas relaciones mejoran en ``diplomacy_trade_gain``.
        """
        gain = self._config.diplomacy_trade_gain

        val_12 = tribe1.tribe_relationships.get(tribe2.id, 0.0)
        tribe1.tribe_relationships[tribe2.id] = float(
            np.clip(val_12 + gain, -100.0, 100.0)
        )

        val_21 = tribe2.tribe_relationships.get(tribe1.id, 0.0)
        tribe2.tribe_relationships[tribe1.id] = float(
            np.clip(val_21 + gain, -100.0, 100.0)
        )

    def on_conflict(self, tribe1: Tribe, tribe2: Tribe) -> None:
        """Registra un conflicto entre dos tribus.

        Ambas relaciones empeoran en ``diplomacy_conflict_loss``.
        """
        loss = self._config.diplomacy_conflict_loss

        val_12 = tribe1.tribe_relationships.get(tribe2.id, 0.0)
        tribe1.tribe_relationships[tribe2.id] = float(
            np.clip(val_12 - loss, -100.0, 100.0)
        )

        val_21 = tribe2.tribe_relationships.get(tribe1.id, 0.0)
        tribe2.tribe_relationships[tribe1.id] = float(
            np.clip(val_21 - loss, -100.0, 100.0)
        )
