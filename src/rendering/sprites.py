"""Renderizado de sprites animados direccionales para individuos."""

from __future__ import annotations

import pygame
import math

from src.core.config import (
    LifeStage,
    Sex,
    STAGE_MODIFIERS,
    SimConfig,
)
from src.entities.individual import Individual
from src.entities.immortal import Immortal
from src.entities.tribe import Tribe
from src.rendering.camera import Camera
from src.rendering.sprite_loader import SpriteLoader


# Tamaños de sprite por etapa vital (relativo a tile)
STAGE_SPRITE_SCALE = {
    LifeStage.GROWTH: 0.4,
    LifeStage.MATURATION: 0.7,
    LifeStage.FULLNESS: 1.0,
    LifeStage.DECLINE: 0.9,
    LifeStage.EXTINCTION: 0.6,
}

# Ticks entre cambios de frame de animación
ANIMATION_SPEED = 6


class SpriteRenderer:
    """Renderiza individuos como sprites animados sobre el mapa."""

    def __init__(self, config: SimConfig, sprite_loader: SpriteLoader):
        self._config = config
        self._sprite_loader = sprite_loader
        self._selected_id: str | None = None
        self._animation_tick = 0

    def set_selected(self, individual_id: str | None):
        """Establece el individuo seleccionado."""
        self._selected_id = individual_id

    def render(
        self,
        surface: pygame.Surface,
        individuals: list[Individual],
        tribes: dict[int, Tribe],
        camera: Camera,
        tick: int,
    ):
        """Renderiza todos los individuos visibles."""
        self._animation_tick = tick
        tile_w, tile_h = camera.get_tile_screen_size()

        sorted_individuals = sorted(
            [ind for ind in individuals if ind.is_alive],
            key=lambda i: i.x + i.y,
        )

        half_tile_w = int(tile_w / 2)
        half_tile_h = int(tile_h / 2)
        for individual in sorted_individuals:
            sx, sy = camera.world_to_screen(individual.x, individual.y)
            sx += half_tile_w
            sy += half_tile_h

            if (sx < -50 or sx > surface.get_width() + 50
                    or sy < -50 or sy > surface.get_height() + 50):
                continue

            tribe = tribes.get(individual.tribe_id)
            self._draw_individual(surface, individual, sx, sy, tile_w, tile_h, tribe, tick)

    def _get_direction_and_flip(self, individual: Individual) -> tuple[str, bool]:
        """Determina dirección de sprite y si hay que flipear.

        Sistema de 2 direcciones: frontal (mirando cámara) y trasera (de espaldas).
        Movimiento lateral usa flip horizontal del sprite frontal.

        Returns:
            (direction, flip): direction es "frontal"/"trasera",
                               flip es True si debe voltear horizontalmente.
        """
        hx = individual.heading_x
        hy = individual.heading_y

        # Si no se mueve, mirar frontal
        if abs(hx) < 0.01 and abs(hy) < 0.01:
            return ("frontal", False)

        # Si predomina movimiento vertical
        if abs(hy) > abs(hx) * 0.8:
            if hy > 0:
                return ("frontal", False)
            else:
                return ("trasera", False)
        else:
            # Movimiento lateral: usa frontal con flip si va a la izquierda
            return ("frontal", hx < 0)

    def _get_frame(self, individual: Individual, tick: int) -> int:
        """Calcula el frame de animación actual.

        3 frames: 0=pierna derecha, 1=idle, 2=pierna izquierda.
        Ciclo caminando: 0→1→2→1→0→1→2→...
        """
        is_moving = abs(individual.heading_x) > 0.01 or abs(individual.heading_y) > 0.01

        if not is_moving:
            return 1  # Idle = frame 1 (ambas piernas iguales)

        # Ciclo de 4 pasos: derecha(0)→idle(1)→izquierda(2)→idle(1)
        walk_sequence = [0, 1, 2, 1]
        # Offset por individuo para desincronizar
        offset = hash(individual.id) % 4
        idx = ((tick // ANIMATION_SPEED) + offset) % 4
        return walk_sequence[idx]

    def _is_sleeping(self, individual: Individual) -> bool:
        """Comprueba si el individuo está durmiendo."""
        return individual.current_action_id == -1 and individual.action_progress > 0

    def _draw_individual(
        self,
        surface: pygame.Surface,
        individual: Individual,
        sx: int,
        sy: int,
        tile_w: float,
        tile_h: float,
        tribe: Tribe | None,
        tick: int,
    ):
        """Dibuja un individuo con sprite animado."""
        is_immortal = isinstance(individual, Immortal)
        scale = STAGE_SPRITE_SCALE.get(individual.life_stage, 1.0)
        sleeping = self._is_sleeping(individual)

        # Tamaño base del sprite: ancho ~60% del tile, alto proporcional
        base_w = max(3, int(tile_w * 0.6 * scale))
        base_h = max(4, int(tile_h * 1.2 * scale))

        # Dirección y frame (durmiendo = quieto, mirando frontal)
        if sleeping:
            direction = "frontal"
            flip = False
            frame = 1  # idle frame
        else:
            direction, flip = self._get_direction_and_flip(individual)
            frame = self._get_frame(individual, tick)

        # Sexo
        sex_value = individual.sex.value

        # Obtener sprite
        spr = self._sprite_loader.get_individual_sprite(
            is_immortal=is_immortal,
            sex_value=sex_value,
            tribe_id=individual.tribe_id,
            direction=direction,
            frame=frame,
            target_w=base_w,
            target_h=base_h,
            flip=flip,
            life_stage=int(individual.life_stage),
        )

        if spr is not None:
            if sleeping:
                # Tumbado: rotar 90° y posicionar horizontal sobre el suelo
                spr = pygame.transform.rotate(spr, 90)
                blit_x = sx - spr.get_width() // 2
                blit_y = sy - spr.get_height()
                surface.blit(spr, (blit_x, blit_y))
                sprite_center_y = sy - spr.get_height() // 2
            else:
                # Centrar sprite en la posición, anclado al pie
                blit_x = sx - spr.get_width() // 2
                blit_y = sy - spr.get_height()
                surface.blit(spr, (blit_x, blit_y))
                sprite_center_y = sy - spr.get_height() // 2
        else:
            # Fallback a formas geométricas
            sprite_center_y = sy
            self._draw_fallback(surface, individual, sx, sy, tile_w, tribe, is_immortal, tick, sleeping)

        # Aura dorada pulsante para inmortales revelados
        if is_immortal and individual.is_revealed:
            aura_size = base_w // 2 + 4 + int(math.sin(tick * 0.1) * 2)
            pygame.draw.circle(
                surface, (255, 215, 0), (sx, sprite_center_y), aura_size, 2,
            )

        # Indicadores de necesidades
        if tile_w > 15:
            self._draw_indicators(surface, individual, sx, sprite_center_y, base_w // 2)

        # Selección
        if individual.id == self._selected_id:
            sel_size = base_w // 2 + 6
            pulse = int(math.sin(tick * 0.15) * 2)
            pygame.draw.circle(
                surface, (255, 255, 0), (sx, sprite_center_y),
                sel_size + pulse, 2,
            )

        # Label con zoom suficiente
        if tile_w > 40:
            self._draw_label(surface, individual, sx, sy + 5)

    def _draw_fallback(
        self,
        surface: pygame.Surface,
        individual: Individual,
        sx: int,
        sy: int,
        tile_size: float,
        tribe: Tribe | None,
        is_immortal: bool,
        tick: int,
        sleeping: bool = False,
    ):
        """Dibuja individuo con formas geométricas (fallback)."""
        scale = STAGE_SPRITE_SCALE.get(individual.life_stage, 1.0)
        base_size = max(3, int(tile_size * 0.3 * scale))
        body_color = tribe.color if tribe else (200, 200, 200)

        if sleeping:
            # Tumbado: dibujar horizontal sin bobbing
            if is_immortal:
                points = [
                    (sx - base_size, sy),
                    (sx, sy - base_size),
                    (sx + base_size, sy),
                    (sx, sy + base_size),
                ]
                pygame.draw.polygon(surface, body_color, points)
                if individual.is_revealed:
                    aura_size = base_size + 4
                    pygame.draw.circle(
                        surface, (255, 215, 0), (sx, sy), aura_size, 2,
                    )
                else:
                    pygame.draw.polygon(surface, (255, 255, 255), points, 1)
            else:
                head_radius = max(2, base_size // 2)
                head_color = (
                    min(255, body_color[0] + 40),
                    min(255, body_color[1] + 40),
                    min(255, body_color[2] + 40),
                )
                # Cuerpo horizontal (triángulo tumbado)
                body_points = [
                    (sx - base_size, sy),
                    (sx + base_size // 2, sy - base_size // 3),
                    (sx + base_size // 2, sy + base_size // 3),
                ]
                pygame.draw.polygon(surface, body_color, body_points)
                # Cabeza al lado derecho
                pygame.draw.circle(
                    surface, head_color,
                    (sx + base_size // 2 + head_radius, sy), head_radius,
                )
            return

        bob = math.sin(tick * 0.05 + hash(individual.id) % 100) * 2
        sprite_y = int(sy - base_size + bob)

        if is_immortal:
            points = [
                (sx, sprite_y - base_size),
                (sx + base_size, sprite_y),
                (sx, sprite_y + base_size),
                (sx - base_size, sprite_y),
            ]
            pygame.draw.polygon(surface, body_color, points)
            if individual.is_revealed:
                aura_size = base_size + 4 + int(math.sin(tick * 0.1) * 2)
                pygame.draw.circle(
                    surface, (255, 215, 0), (sx, sprite_y), aura_size, 2,
                )
            else:
                pygame.draw.polygon(surface, (255, 255, 255), points, 1)
        else:
            head_radius = max(2, base_size // 2)
            head_y = sprite_y - head_radius
            body_points = [
                (sx, head_y + head_radius),
                (sx - base_size // 2, sprite_y + base_size),
                (sx + base_size // 2, sprite_y + base_size),
            ]
            pygame.draw.polygon(surface, body_color, body_points)
            head_color = (
                min(255, body_color[0] + 40),
                min(255, body_color[1] + 40),
                min(255, body_color[2] + 40),
            )
            pygame.draw.circle(surface, head_color, (sx, head_y), head_radius)

    def _draw_indicators(
        self,
        surface: pygame.Surface,
        individual: Individual,
        sx: int,
        sy: int,
        size: int,
    ):
        """Dibuja indicadores de estado (barras de necesidades)."""
        bar_w = max(4, size * 2)
        bar_h = 2
        bar_y = sy - size - 8

        # Barra de hambre (rojo/verde)
        hunger = individual.needs[0] / 100.0
        bar_x = sx - bar_w // 2
        pygame.draw.rect(surface, (80, 0, 0), (bar_x, bar_y, bar_w, bar_h))
        pygame.draw.rect(
            surface, (0, 180, 0), (bar_x, bar_y, int(bar_w * hunger), bar_h),
        )

        # Barra de sueño (azul)
        sleep = individual.needs[1] / 100.0
        bar_y -= 3
        pygame.draw.rect(surface, (0, 0, 80), (bar_x, bar_y, bar_w, bar_h))
        pygame.draw.rect(
            surface, (100, 100, 255), (bar_x, bar_y, int(bar_w * sleep), bar_h),
        )

        # Indicador de acción actual
        if individual.is_busy():
            pygame.draw.circle(
                surface, (255, 200, 0), (sx + size + 3, sy - size), 3,
            )

    def _draw_label(
        self,
        surface: pygame.Surface,
        individual: Individual,
        sx: int,
        sy: int,
    ):
        """Dibuja el ID del individuo."""
        font = pygame.font.SysFont(None, 14)
        label = individual.id.split("-")[-1]
        text = font.render(label, True, (255, 255, 255))
        rect = text.get_rect(center=(sx, sy))

        bg = pygame.Surface((rect.width + 4, rect.height + 2))
        bg.fill((0, 0, 0))
        bg.set_alpha(120)
        surface.blit(bg, (rect.x - 2, rect.y - 1))
        surface.blit(text, rect)

    def get_individual_at_screen_pos(
        self,
        screen_x: int,
        screen_y: int,
        individuals: list[Individual],
        camera: Camera,
    ) -> Individual | None:
        """Devuelve el individuo bajo una posición de pantalla."""
        best = None
        best_dist = float("inf")

        tile_w, tile_h = camera.get_tile_screen_size()
        half_tw = tile_w / 2
        half_th = tile_h / 2

        for ind in individuals:
            if not ind.is_alive:
                continue
            sx, sy = camera.world_to_screen(ind.x, ind.y)
            sx += half_tw
            sy += half_th
            dist = ((screen_x - sx) ** 2 + (screen_y - sy) ** 2) ** 0.5
            click_radius = max(10, tile_w * 0.3)
            if dist < click_radius and dist < best_dist:
                best_dist = dist
                best = ind

        return best
