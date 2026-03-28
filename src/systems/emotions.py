"""Sistema emocional: 6 emociones dinámicas por individuo."""

from __future__ import annotations

from src.core.config import SimConfig


class EmotionSystem:
    """Gestiona las 6 emociones de cada individuo."""

    def __init__(self, config: SimConfig):
        self._config = config

    def update(self, individual, dt: float):
        """Decay emociones hacia neutral (50) cada tick.

        Valores extremos decaen más rápido (hasta 3x a distancia 50 del neutral),
        evitando que emociones se queden pegadas en 0 o 100.
        """
        base_decay = self._config.emotion_decay_rate * dt
        for attr in ('emotion_happiness', 'emotion_fear', 'emotion_anger',
                      'emotion_sadness', 'emotion_curiosity', 'emotion_contentment'):
            current = getattr(individual, attr)
            if current > 50.0:
                dist = current - 50.0
                decay = base_decay * (1.0 + dist / 25.0)
                setattr(individual, attr, max(50.0, current - decay))
            elif current < 50.0:
                dist = 50.0 - current
                decay = base_decay * (1.0 + dist / 25.0)
                setattr(individual, attr, min(50.0, current + decay))

    def on_food_found(self, individual):
        """Felicidad y contento al encontrar comida."""
        individual.emotion_happiness = min(100.0, individual.emotion_happiness + 3.0)
        individual.emotion_contentment = min(100.0, individual.emotion_contentment + 2.0)

    def on_conflict_loss(self, individual):
        """Enojo y tristeza al perder un conflicto."""
        individual.emotion_anger = min(100.0, individual.emotion_anger + 3.0)
        individual.emotion_happiness = max(0.0, individual.emotion_happiness - 2.0)

    def on_conflict_win(self, individual):
        """Felicidad sube, enojo baja al ganar."""
        individual.emotion_happiness = min(100.0, individual.emotion_happiness + 1.5)
        individual.emotion_anger = max(0.0, individual.emotion_anger - 1.0)

    def on_death_of_close(self, individual, relationship_strength: float):
        """Tristeza proporcional a la relación con el fallecido."""
        sadness_spike = min(15.0, relationship_strength * 0.15)
        individual.emotion_sadness = min(100.0, individual.emotion_sadness + sadness_spike)
        individual.emotion_happiness = max(0.0, individual.emotion_happiness - sadness_spike * 0.5)

    def on_social_interaction(self, individual):
        """Felicidad al interactuar socialmente."""
        individual.emotion_happiness = min(100.0, individual.emotion_happiness + 0.5)
        individual.emotion_contentment = min(100.0, individual.emotion_contentment + 0.4)

    def on_near_enemy(self, individual):
        """Miedo inversamente proporcional al coraje."""
        courage = getattr(individual, 'personality_courage', 50.0)
        fear_amount = max(0.5, 4.0 - courage * 0.03)
        individual.emotion_fear = min(100.0, individual.emotion_fear + fear_amount)

    def on_hunger_critical(self, individual):
        """Enojo y miedo cuando hambre/sed crítica.

        Valores calibrados para llamada cada tick: graduales, no instantáneos.
        Con decay_rate=0.008: enojo equilibra ~72, miedo ~72, felicidad ~44.
        """
        individual.emotion_anger = min(100.0, individual.emotion_anger + 0.015)
        individual.emotion_fear = min(100.0, individual.emotion_fear + 0.015)
        individual.emotion_happiness = max(0.0, individual.emotion_happiness - 0.01)

    def on_idle(self, individual):
        """Curiosidad sube cuando no hay nada que hacer."""
        individual.emotion_curiosity = min(100.0, individual.emotion_curiosity + 1.0)

    def on_safe_shelter(self, individual):
        """Contento al estar en refugio."""
        individual.emotion_contentment = min(100.0, individual.emotion_contentment + 2.5)
        individual.emotion_fear = max(0.0, individual.emotion_fear - 1.5)

    def on_action_success(self, individual):
        """Felicidad al completar una acción."""
        individual.emotion_happiness = min(100.0, individual.emotion_happiness + 1.5)
        individual.emotion_curiosity = max(0.0, individual.emotion_curiosity - 0.8)
