"""Camara con zoom, pan y proyeccion isometrica 3/4."""

from __future__ import annotations

import pygame

from src.core.config import SimConfig


class Camera:
    """Camara 2D con proyeccion isometrica 3/4, zoom y pan."""

    def __init__(self, config: SimConfig):
        self._config = config
        self.x: float = config.world_width / 2.0
        self.y: float = config.world_height / 2.0
        self.zoom: float = 1.0
        self._target_zoom: float = 1.0
        self.perspective: float = config.perspective_ratio  # 0.5 = isometrico 2:1

        self.screen_w = config.screen_width
        self.screen_h = config.screen_height

        self._dragging = False
        self._drag_button: int = 0
        self._drag_start: tuple[int, int] = (0, 0)
        self._cam_start: tuple[float, float] = (0, 0)
        self._drag_threshold = 5
        self._did_drag = False
        self._key_speed = 8.0
        self._user_moved = False

    def handle_event(self, event: pygame.event.Event, on_ui: bool = False):
        if event.type == pygame.MOUSEWHEEL:
            zoom_delta = event.y * self._config.zoom_speed
            self._target_zoom = max(
                self._config.min_zoom,
                min(self._config.max_zoom, self._target_zoom + zoom_delta),
            )
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button in (1, 2, 3) and not on_ui:
                self._dragging = True
                self._drag_button = event.button
                self._drag_start = event.pos
                self._cam_start = (self.x, self.y)
                self._did_drag = False
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == self._drag_button:
                self._dragging = False
                self._drag_button = 0
        elif event.type == pygame.MOUSEMOTION:
            if self._dragging:
                dx = event.pos[0] - self._drag_start[0]
                dy = event.pos[1] - self._drag_start[1]
                dist_sq = dx * dx + dy * dy
                if dist_sq >= self._drag_threshold ** 2:
                    self._did_drag = True
                if self._did_drag:
                    self._user_moved = True
                    tile_w = self._config.tile_size * self.zoom
                    tile_h = tile_w * self.perspective
                    half_w = tile_w / 2
                    half_h = tile_h / 2
                    if half_w > 0 and half_h > 0:
                        # Inversa isometrica: delta pantalla -> delta mundo
                        dwx = (dx / half_w + dy / half_h) / 2
                        dwy = (dy / half_h - dx / half_w) / 2
                        self.x = self._cam_start[0] - dwx
                        self.y = self._cam_start[1] - dwy

    def update(self, dt: float):
        # Sincronizar perspectiva (puede cambiar desde opciones)
        self.perspective = self._config.perspective_ratio

        diff = self._target_zoom - self.zoom
        self.zoom += diff * min(dt * 10, 1.0)

        keys = pygame.key.get_pressed()
        speed = self._key_speed / max(self.zoom, 0.1)

        # Movimiento en direcciones de pantalla, convertido a mundo
        screen_dx = 0.0
        screen_dy = 0.0
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            screen_dx += 1.0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            screen_dx -= 1.0
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            screen_dy += 1.0
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            screen_dy -= 1.0

        if screen_dx != 0 or screen_dy != 0:
            self._user_moved = True
            # Convertir direccion de pantalla a direccion de mundo
            self.x += (screen_dx + screen_dy) * speed * dt * 0.5
            self.y += (screen_dy - screen_dx) * speed * dt * 0.5

    def world_to_screen(self, wx: float, wy: float) -> tuple[int, int]:
        """Convierte coordenadas mundo a pantalla (proyeccion isometrica 3/4).

        Retorna la esquina superior-izquierda del bounding box del rombo.
        El rombo tiene vertices en:
          top:    (sx + half_w, sy)
          right:  (sx + tile_w, sy + half_h)
          bottom: (sx + half_w, sy + tile_h)
          left:   (sx, sy + half_h)
        """
        tile_w = self._config.tile_size * self.zoom
        tile_h = tile_w * self.perspective
        half_w = tile_w / 2
        half_h = tile_h / 2
        # Transformacion isometrica
        iso_x = (wx - wy) * half_w
        iso_y = (wx + wy) * half_h
        # Offset de camara (tambien en espacio isometrico)
        cam_iso_x = (self.x - self.y) * half_w
        cam_iso_y = (self.x + self.y) * half_h
        # Top-left del bounding box del rombo (desplazar -half_w en X)
        screen_x = int(iso_x - cam_iso_x + self.screen_w / 2 - half_w)
        screen_y = int(iso_y - cam_iso_y + self.screen_h / 2)
        return (screen_x, screen_y)

    def screen_to_world(self, sx: int, sy: int) -> tuple[float, float]:
        """Convierte coordenadas pantalla a mundo (inversa isometrica 3/4)."""
        tile_w = self._config.tile_size * self.zoom
        tile_h = tile_w * self.perspective
        half_w = tile_w / 2
        half_h = tile_h / 2
        if half_w == 0 or half_h == 0:
            return (self.x, self.y)
        # Quitar centro de pantalla + offset bbox, sumar offset de camara
        cam_iso_x = (self.x - self.y) * half_w
        cam_iso_y = (self.x + self.y) * half_h
        iso_x = sx - self.screen_w / 2 + cam_iso_x + half_w
        iso_y = sy - self.screen_h / 2 + cam_iso_y
        # Inversa isometrica
        wx = (iso_x / half_w + iso_y / half_h) / 2
        wy = (iso_y / half_h - iso_x / half_w) / 2
        return (wx, wy)

    def get_visible_bounds(self) -> tuple[int, int, int, int]:
        """Retorna (min_x, min_y, max_x, max_y) de tiles visibles."""
        # Obtener coordenadas mundo de las 4 esquinas de pantalla
        corners = [
            self.screen_to_world(0, 0),
            self.screen_to_world(self.screen_w, 0),
            self.screen_to_world(0, self.screen_h),
            self.screen_to_world(self.screen_w, self.screen_h),
        ]
        min_x = int(min(c[0] for c in corners)) - 2
        max_x = int(max(c[0] for c in corners)) + 3
        min_y = int(min(c[1] for c in corners)) - 2
        max_y = int(max(c[1] for c in corners)) + 3
        return (min_x, min_y, max_x, max_y)

    def get_tile_screen_size(self) -> tuple[float, float]:
        """Retorna (ancho, alto) del tile isometrico en pantalla."""
        tile_w = self._config.tile_size * self.zoom
        tile_h = tile_w * self.perspective
        return (tile_w, tile_h)

    def center_on(self, wx: float, wy: float):
        self.x = wx
        self.y = wy

    def consume_user_moved(self) -> bool:
        """Devuelve True si el usuario movio la camara manualmente y resetea el flag."""
        if self._user_moved:
            self._user_moved = False
            return True
        return False
