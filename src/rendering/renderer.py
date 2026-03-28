"""Renderer principal: orquesta el renderizado de tiles, sprites y UI."""

from __future__ import annotations

from typing import Optional

import pygame

from src.core.config import Season, SimConfig
from src.core.world import World
from src.entities.individual import Individual
from src.entities.tribe import Tribe
from src.rendering.camera import Camera
from src.rendering.sprite_loader import SpriteLoader
from src.rendering.tiles import TileRenderer
from src.rendering.sprites import SpriteRenderer
from src.rendering.ui import UIManager


class Renderer:
    """Motor de renderizado principal."""

    def __init__(self, config: SimConfig):
        self._config = config

        # Inicializar Pygame
        pygame.init()
        pygame.display.set_caption("INMORTALS - Simulación de Civilización")

        self.screen = pygame.display.set_mode(
            (config.screen_width, config.screen_height),
            pygame.RESIZABLE,
        )

        # Cargar sprites
        self.sprite_loader = SpriteLoader()
        self.sprite_loader.load_all()

        # Sub-renderers (reciben sprite_loader)
        self.camera = Camera(config)
        self.tile_renderer = TileRenderer(config, self.sprite_loader)
        self.sprite_renderer = SpriteRenderer(config, self.sprite_loader)
        self.ui = UIManager(config)
        self.ui.init_fonts()

        # Clock
        self.clock = pygame.time.Clock()
        self._bg_color = (10, 10, 15)
        self._last_zoom_key = 0

    def handle_events(self) -> list[dict]:
        """Procesa todos los eventos de Pygame.

        Returns:
            Lista de comandos generados por la UI.
        """
        commands = []

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                commands.append({"command": "quit"})
                continue

            if event.type == pygame.VIDEORESIZE:
                self._config.screen_width = event.w
                self._config.screen_height = event.h
                self.screen = pygame.display.set_mode(
                    (event.w, event.h), pygame.RESIZABLE,
                )
                self.camera.screen_w = event.w
                self.camera.screen_h = event.h

            # Pasar eventos a la UI primero
            ui_cmd = self.ui.handle_event(event)
            if ui_cmd:
                commands.append(ui_cmd)

            # Determinar si el evento cae sobre UI (para bloquear arrastre)
            on_ui = False
            if hasattr(event, "pos"):
                on_ui = bool(ui_cmd) or self._is_click_on_ui(event.pos)

            # Click izquierdo: seleccionar individuo (solo si no arrastró y no es UI)
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if not on_ui and not self.camera._did_drag:
                    commands.append({
                        "command": "click",
                        "pos": event.pos,
                    })

            # Pasar eventos a la cámara
            self.camera.handle_event(event, on_ui=on_ui)

        return commands

    def _is_click_on_ui(self, pos: tuple[int, int]) -> bool:
        """Comprueba si un click cae sobre algún elemento de UI."""
        ui = self.ui
        # Barra superior (32px de alto)
        if pos[1] < 32:
            return True
        # Panel de opciones abierto
        if ui.show_options and ui._options_panel_rect:
            if ui._options_panel_rect.collidepoint(pos):
                return True
        return False

    def render(
        self,
        world: World,
        individuals: list[Individual],
        tribes: dict[int, Tribe],
        tick: int,
        season: Season,
        speed: float,
        paused: bool,
        buildings: list | None = None,
        daylight_factor: float = 1.0,
        weather_info: dict | None = None,
        crop_plots: list | None = None,
    ):
        """Renderiza un frame completo."""
        dt = self.clock.get_time() / 1000.0

        # Actualizar cámara
        self.camera.update(dt)

        # Limpiar cachés de zoom si cambió significativamente
        tile_w, _ = self.camera.get_tile_screen_size()
        zoom_key = int(tile_w * 2)
        if zoom_key != self._last_zoom_key:
            self.sprite_loader.on_zoom_changed(tile_w)
            self._last_zoom_key = zoom_key

        # Limpiar pantalla
        self.screen.fill(self._bg_color)

        # 1. Tiles (terreno)
        self.tile_renderer.render(self.screen, world, self.camera, season)

        # 2. Objetos decorativos (entre terreno y edificios)
        # Bloquear tiles de edificios Y de hogueras para no superponer objetos
        building_positions = None
        if buildings:
            building_positions = {(b.x, b.y) for b in buildings}
        campfire_positions: set[tuple[int, int]] = set()
        for tribe in tribes.values():
            if getattr(tribe, "fire_discovered", False) and getattr(tribe, "campfire_fuel", 0.0) > 0:
                campfire_positions.add((int(tribe.campfire_x), int(tribe.campfire_y)))
        self.tile_renderer.render_objects(
            self.screen, world, self.camera,
            building_positions=building_positions,
            campfire_positions=campfire_positions,
        )

        # 2b. Cestas de fruta
        if world.food_items:
            self.tile_renderer.render_food_items(
                self.screen, world.food_items, self.camera,
            )

        # 2c. Parcelas de cultivo
        if crop_plots:
            self.tile_renderer.render_crop_plots(
                self.screen, crop_plots, self.camera,
            )

        # 2d. Animales cazables
        if world.animals:
            self.tile_renderer.render_animals(
                self.screen, world.animals, self.camera,
            )

        # 2e. Recursos recolectables
        if world.resource_nodes:
            self.tile_renderer.render_resource_nodes(
                self.screen, world.resource_nodes, self.camera,
            )

        # 2f. Hogueras tribales
        self.tile_renderer.render_campfires(
            self.screen, tribes, self.camera,
        )

        # 3. Edificios
        if buildings:
            self.tile_renderer.render_buildings(
                self.screen, buildings, self.camera, tribes,
                selected_building=self.ui.selected_building,
            )

        # 4. Sprites (individuos)
        self.sprite_renderer.render(
            self.screen, individuals, tribes, self.camera, tick,
        )

        # 5. Tinte día/noche (overlay semitransparente)
        if daylight_factor < 0.95:
            darkness = int((1.0 - daylight_factor) * 120)  # 0 a 120 de oscuridad
            night_overlay = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
            night_overlay.fill((10, 10, 40, darkness))
            self.screen.blit(night_overlay, (0, 0))

        # 5b. Halo luminoso de hogueras (sobre el overlay nocturno)
        self.tile_renderer.render_campfire_glow(
            self.screen, tribes, self.camera, daylight_factor,
        )

        # 6. UI (superpuesta)
        alive_count = sum(1 for i in individuals if i.is_alive)
        self.ui.render(
            self.screen, tick, season, speed, paused, tribes, alive_count,
            weather_info=weather_info,
            daylight_factor=daylight_factor,
        )

        # Flip
        pygame.display.flip()
        self.clock.tick(self._config.target_fps)

    def _clear_all_selections(self):
        """Limpia todas las selecciones de UI."""
        self.sprite_renderer.set_selected(None)
        self.ui.selected_individual = None
        self.ui.selected_building = None
        self.ui.selected_animal = None
        self.ui.selected_food = None
        self.ui.selected_resource = None
        self.ui.selected_crop_plot = None
        self.ui.selected_tile = None

    def select_at(
        self,
        screen_pos: tuple[int, int],
        individuals: list[Individual],
        buildings: list | None = None,
        world=None,
        crop_plots: list | None = None,
    ):
        """Selecciona un elemento en una posición de pantalla.

        Prioridad: Individual > Edificio > Animal > Comida > Recurso > Parcela > Tile
        """
        self._clear_all_selections()

        # 1. Individuos
        ind = self.sprite_renderer.get_individual_at_screen_pos(
            screen_pos[0], screen_pos[1], individuals, self.camera,
        )
        if ind:
            self.sprite_renderer.set_selected(ind.id)
            self.ui.selected_individual = ind
            return

        # 2. Edificios
        if buildings:
            building = self._get_building_at_screen_pos(screen_pos, buildings)
            if building:
                self.ui.selected_building = building
                return

        # 3. Animales
        if world and world.animals:
            animal = self._get_animal_at_screen_pos(screen_pos, world)
            if animal:
                self.ui.selected_animal = animal
                return

        # 4. Comida
        if world and world.food_items:
            food = self._get_food_at_screen_pos(screen_pos, world)
            if food:
                self.ui.selected_food = food
                return

        # 5. Recursos
        if world and world.resource_nodes:
            resource = self._get_resource_at_screen_pos(screen_pos, world)
            if resource:
                self.ui.selected_resource = resource
                return

        # 6. Parcelas de cultivo
        if crop_plots:
            plot = self._get_crop_plot_at_screen_pos(screen_pos, crop_plots)
            if plot:
                self.ui.selected_crop_plot = plot
                return

        # 7. Tile (fallback)
        if world:
            tile_info = self._get_tile_at_screen_pos(screen_pos, world)
            if tile_info:
                self.ui.selected_tile = tile_info

    def _get_building_at_screen_pos(
        self,
        screen_pos: tuple[int, int],
        buildings: list,
    ):
        """Busca un edificio en la posición de pantalla."""
        wx, wy = self.camera.screen_to_world(screen_pos[0], screen_pos[1])
        tile_x = int(wx)
        tile_y = int(wy)
        # Buscar en el tile clickeado y vecinos (para tolerancia)
        for b in buildings:
            if b.x == tile_x and b.y == tile_y:
                return b
        return None

    def _get_entity_at_screen_pos(
        self,
        screen_pos: tuple[int, int],
        entities,
        get_xy,
    ):
        """Busca la entidad más cercana al click dentro de un radio."""
        tile_w, tile_h = self.camera.get_tile_screen_size()
        half_tw = tile_w / 2
        half_th = tile_h / 2
        click_radius = tile_w * 0.45
        best = None
        best_dist = float("inf")
        for ent in entities:
            ex, ey = get_xy(ent)
            sx, sy = self.camera.world_to_screen(ex, ey)
            # Centro del rombo isometrico
            cx = sx + half_tw
            cy = sy + half_th
            dx = cx - screen_pos[0]
            dy = cy - screen_pos[1]
            dist = (dx * dx + dy * dy) ** 0.5
            if dist < click_radius and dist < best_dist:
                best = ent
                best_dist = dist
        return best

    def _get_animal_at_screen_pos(self, screen_pos, world):
        return self._get_entity_at_screen_pos(
            screen_pos, world.animals, lambda a: (a.x, a.y),
        )

    def _get_food_at_screen_pos(self, screen_pos, world):
        return self._get_entity_at_screen_pos(
            screen_pos, world.food_items, lambda f: (f.x, f.y),
        )

    def _get_resource_at_screen_pos(self, screen_pos, world):
        return self._get_entity_at_screen_pos(
            screen_pos, world.resource_nodes, lambda r: (r.x, r.y),
        )

    def _get_crop_plot_at_screen_pos(self, screen_pos, crop_plots):
        """Busca parcela de cultivo en el tile clickeado."""
        wx, wy = self.camera.screen_to_world(screen_pos[0], screen_pos[1])
        tile_x = int(wx)
        tile_y = int(wy)
        for p in crop_plots:
            if p.x == tile_x and p.y == tile_y:
                return p
        return None

    def _get_tile_at_screen_pos(self, screen_pos, world):
        """Devuelve (Tile, x, y) para el tile clickeado."""
        wx, wy = self.camera.screen_to_world(screen_pos[0], screen_pos[1])
        tile_x = int(wx)
        tile_y = int(wy)
        tile = world.get_tile(tile_x, tile_y)
        if tile:
            return (tile, tile_x, tile_y)
        return None

    # Compatibilidad con código que llame al método antiguo
    def select_individual_at(
        self,
        screen_pos: tuple[int, int],
        individuals: list[Individual],
    ) -> Optional[Individual]:
        """Selecciona un individuo en una posición de pantalla."""
        self.select_at(screen_pos, individuals)
        return self.ui.selected_individual

    def get_fps(self) -> float:
        """FPS actual."""
        return self.clock.get_fps()

    def cleanup(self):
        """Limpia recursos de Pygame."""
        pygame.quit()
