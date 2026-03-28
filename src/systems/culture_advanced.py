"""Sistema de cultura avanzada: proto-lenguaje, rituales, creencias, educación, funerales."""

from __future__ import annotations

from typing import TYPE_CHECKING, Optional

import numpy as np

from src.core.config import SimConfig

if TYPE_CHECKING:
    from src.entities.individual import Individual
    from src.entities.tribe import Tribe


class CultureAdvancedSystem:
    """Gestiona proto-lenguaje, rituales, creencias, educación y tradiciones funerarias."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 9000)

    # ------------------------------------------------------------------
    # Proto-lenguaje
    # ------------------------------------------------------------------

    def generate_token(self, tribe: Tribe, category: int, tick: int):
        """Genera un nuevo token de lenguaje para la tribu.

        Categorías: 0=comida, 1=peligro, 2=refugio, 3=agua, 4=amigo,
                    5=enemigo, 6=estación, 7=animal, 8=territorio,
                    9=saludo, 10=emoción, 11=acción
        """
        tokens = getattr(tribe, "language_tokens", [])
        next_id = getattr(tribe, "language_next_token_id", 0)

        # Máx 30 tokens por tribu
        if len(tokens) >= 30:
            return

        token = {
            "id": next_id,
            "category": category,
            "strength": 0.5,
            "created_tick": tick,
        }
        tokens.append(token)
        tribe.language_tokens = tokens
        tribe.language_next_token_id = next_id + 1

    def spread_token(self, speaker: Individual, listener: Individual, tribe: Tribe):
        """Transmite un token del hablante al oyente durante interacción social."""
        tokens = getattr(tribe, "language_tokens", [])
        if not tokens:
            return

        speaker_known = getattr(speaker, "known_tokens", set())
        listener_known = getattr(listener, "known_tokens", set())

        # Intentar transmitir tokens que el hablante conoce y el oyente no
        for token in tokens:
            tid = token["id"]
            if tid in speaker_known and tid not in listener_known:
                if self._rng.random() < 0.15:
                    listener_known.add(tid)
                    listener.known_tokens = listener_known
                    token["strength"] = min(1.0, token["strength"] + 0.05)
                    break  # Máximo 1 token por interacción

    def get_linguistic_overlap(self, tribe_a: Tribe, tribe_b: Tribe) -> float:
        """Calcula el solapamiento lingüístico entre dos tribus (0-1)."""
        tokens_a = {t["id"] for t in getattr(tribe_a, "language_tokens", [])}
        tokens_b = {t["id"] for t in getattr(tribe_b, "language_tokens", [])}
        if not tokens_a or not tokens_b:
            return 0.0
        intersection = tokens_a & tokens_b
        union = tokens_a | tokens_b
        return len(intersection) / max(len(union), 1)

    def update_language(self, tribes: dict, individuals_by_tribe: dict, tick: int):
        """Actualiza proto-lenguaje: genera tokens basados en experiencias."""
        if tick % 500 != 0:
            return

        for tid, tribe in tribes.items():
            members = individuals_by_tribe.get(tid, [])
            alive = [m for m in members if m.is_alive]
            if not alive:
                continue

            # Generar tokens basados en situación tribal
            if not hasattr(tribe, "language_tokens"):
                tribe.language_tokens = []
                tribe.language_next_token_id = 0

            # Auto-generar tokens según contexto (1 por update)
            category = int(self._rng.integers(0, 12))
            if self._rng.random() < 0.3:
                self.generate_token(tribe, category, tick)

            # Los miembros aprenden tokens de su tribu
            for m in alive:
                if not hasattr(m, "known_tokens"):
                    m.known_tokens = set()
                for token in tribe.language_tokens:
                    if self._rng.random() < 0.1:
                        m.known_tokens.add(token["id"])

    # ------------------------------------------------------------------
    # Rituales
    # ------------------------------------------------------------------

    def check_rituals(self, tribes: dict, individuals_by_tribe: dict, tick: int):
        """Verifica y ejecuta rituales tribales."""
        if tick % 1000 != 0:
            return

        for tid, tribe in tribes.items():
            if not hasattr(tribe, "rituals"):
                tribe.rituals = []
                tribe.ritual_cooldowns = {}

            members = individuals_by_tribe.get(tid, [])
            alive = [m for m in members if m.is_alive]
            if len(alive) < 2:
                continue

            # Ritual estacional (cada 20000 ticks aprox)
            cooldown = tribe.ritual_cooldowns.get("seasonal", 0)
            if tick > cooldown and self._rng.random() < 0.05:
                self._perform_ritual(tribe, alive, "seasonal", tick)
                tribe.ritual_cooldowns["seasonal"] = tick + 20000

    def trigger_funeral_ritual(self, tribe: Tribe, members: list, tick: int):
        """Dispara un ritual funerario."""
        if not hasattr(tribe, "ritual_cooldowns"):
            tribe.ritual_cooldowns = {}
        cooldown = tribe.ritual_cooldowns.get("funeral", 0)
        if tick > cooldown:
            self._perform_ritual(tribe, members, "funeral", tick)
            tribe.ritual_cooldowns["funeral"] = tick + 5000

    def trigger_birth_ritual(self, tribe: Tribe, members: list, tick: int):
        """Dispara un ritual de nacimiento."""
        if not hasattr(tribe, "ritual_cooldowns"):
            tribe.ritual_cooldowns = {}
        cooldown = tribe.ritual_cooldowns.get("birth", 0)
        if tick > cooldown:
            self._perform_ritual(tribe, members, "birth", tick)
            tribe.ritual_cooldowns["birth"] = tick + 10000

    def _perform_ritual(
        self, tribe: Tribe, members: list, ritual_type: str, tick: int,
    ):
        """Ejecuta un ritual: boost de felicidad y relaciones."""
        cx = tribe.territory_center_x
        cy = tribe.territory_center_y

        participants = [
            m for m in members
            if m.is_alive and m.distance_to_pos(cx, cy) < 8.0
        ]

        for p in participants:
            p.emotion_happiness = min(100.0, p.emotion_happiness + 8.0)
            p.emotion_contentment = min(100.0, p.emotion_contentment + 5.0)
            # Refuerzo de relaciones entre participantes
            for other in participants:
                if other.id != p.id:
                    p.relationships[other.id] = min(
                        100.0, p.relationships.get(other.id, 0.0) + 3.0,
                    )

        if not hasattr(tribe, "rituals"):
            tribe.rituals = []
        tribe.rituals.append({"type": ritual_type, "tick": tick, "count": len(participants)})

    # ------------------------------------------------------------------
    # Creencias / Supersticiones
    # ------------------------------------------------------------------

    def update_beliefs(self, tribes: dict, individuals_by_tribe: dict, tick: int):
        """Analiza eventos y genera/refuerza creencias tribales."""
        if tick % 500 != 0:
            return

        for tid, tribe in tribes.items():
            if not hasattr(tribe, "beliefs"):
                tribe.beliefs = []
                tribe.belief_events = []

            # Decaimiento de creencias
            for belief in tribe.beliefs:
                belief["strength"] = max(0.0, belief["strength"] - 0.0001)
            tribe.beliefs = [b for b in tribe.beliefs if b["strength"] > 0.01]

            # Analizar buffer de eventos
            if len(tribe.belief_events) >= 3:
                self._analyze_events(tribe, tick)

    def record_belief_event(self, tribe: Tribe, event_type: str, context: dict, tick: int):
        """Registra un evento para análisis de creencias."""
        if not hasattr(tribe, "belief_events"):
            tribe.belief_events = []
        tribe.belief_events.append({
            "type": event_type,
            "context": context,
            "tick": tick,
        })
        # Máximo 50 eventos en buffer
        if len(tribe.belief_events) > 50:
            tribe.belief_events = tribe.belief_events[-50:]

    def _analyze_events(self, tribe: Tribe, tick: int):
        """Analiza correlaciones en eventos para generar creencias."""
        events = tribe.belief_events
        if len(events) < 3:
            return

        # Correlación: muertes en bioma específico → "temen al bioma"
        death_biomes: dict[str, int] = {}
        for e in events:
            if e["type"] == "death":
                biome = e["context"].get("biome", "unknown")
                death_biomes[biome] = death_biomes.get(biome, 0) + 1

        for biome, count in death_biomes.items():
            if count >= 3:
                # Ya existe?
                existing = [b for b in tribe.beliefs if b.get("type") == "fear_biome" and b.get("biome") == biome]
                if existing:
                    existing[0]["strength"] = min(1.0, existing[0]["strength"] + 0.2)
                else:
                    if len(tribe.beliefs) < 10:
                        tribe.beliefs.append({
                            "type": "fear_biome",
                            "biome": biome,
                            "strength": 0.5,
                            "created_tick": tick,
                        })

        # Limpiar buffer después de análisis
        tribe.belief_events = tribe.belief_events[-20:]

    def get_feared_biomes(self, tribe: Tribe) -> list[str]:
        """Obtiene lista de biomas temidos por la tribu."""
        if not hasattr(tribe, "beliefs"):
            return []
        return [
            b["biome"] for b in tribe.beliefs
            if b.get("type") == "fear_biome" and b.get("strength", 0) > 0.3
        ]

    # ------------------------------------------------------------------
    # Educación
    # ------------------------------------------------------------------

    def update_education(self, tribes: dict, individuals_by_tribe: dict, tick: int):
        """Actualiza el nivel educativo de las tribus."""
        if tick % 2000 != 0:
            return

        for tid, tribe in tribes.items():
            members = individuals_by_tribe.get(tid, [])
            alive = [m for m in members if m.is_alive]
            if not alive:
                continue

            # Nivel educativo = promedio de facultades de la tribu
            avg_f = float(np.mean([np.mean(m.faculties) for m in alive]))
            tribe.education_level = avg_f

    # ------------------------------------------------------------------
    # Tradiciones funerarias
    # ------------------------------------------------------------------

    def determine_funeral_style(self, tribe: Tribe) -> str:
        """Determina el estilo funerario basado en el perfil cultural."""
        # Basado en avg PE de la tribu
        avg_pe = getattr(tribe, "avg_primordial", None)
        if avg_pe is None or len(avg_pe) == 0:
            return "mixto"

        avg = float(np.mean(avg_pe))
        if avg > 55:
            return "celebracion"
        elif avg < 45:
            return "solemne"
        return "mixto"

    def apply_funeral_effects(
        self, tribe: Tribe, members: list, style: str,
    ):
        """Aplica efectos de funeral según estilo."""
        for m in members:
            if not m.is_alive:
                continue
            if style == "solemne":
                # Duelo más largo, pero contento después
                m.emotion_sadness = min(100.0, m.emotion_sadness + 10.0)
                m.emotion_contentment = min(100.0, m.emotion_contentment + 3.0)
            elif style == "celebracion":
                # Duelo más corto, boost felicidad
                m.emotion_happiness = min(100.0, m.emotion_happiness + 6.0)
                m.emotion_sadness = max(40.0, m.emotion_sadness - 5.0)
            else:  # mixto
                m.emotion_sadness = min(100.0, m.emotion_sadness + 5.0)
                m.emotion_happiness = min(100.0, m.emotion_happiness + 3.0)
