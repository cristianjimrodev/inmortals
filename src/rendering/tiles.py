"""Renderizado de tiles con sprites, edificios y objetos decorativos."""

from __future__ import annotations

import pygame

from src.core.config import (
    AnimalCategory,
    AnimalType,
    ANIMAL_DEFS,
    Biome,
    BIOME_COLORS,
    CropStage,
    RESOURCE_COLORS,
    RESOURCE_NAMES,
    ResourceType,
    Season,
    SimConfig,
)
from src.core.world import World, FoodItem, Animal, ResourceNode
from src.rendering.camera import Camera
from src.rendering.sprite_loader import SpriteLoader, BIOME_OBJECTS, OBJECT_SCALE
from src.systems.building import Building, BUILDING_DEFS


# Tinte estacional para aplicar como overlay (RGBA)
_SEASON_TINT = {
    Season.SPRING: (230, 255, 230, 20),
    Season.SUMMER: (255, 250, 220, 15),
    Season.AUTUMN: (255, 230, 200, 25),
    Season.WINTER: (220, 230, 255, 20),
}


class TileRenderer:
    """Renderiza terreno isometrico 3/4 con sprites, edificios y objetos decorativos."""

    def __init__(self, config: SimConfig, sprite_loader: SpriteLoader):
        self._config = config
        self._sprite_loader = sprite_loader
        self._font_progress: pygame.font.Font | None = None
        self._season_color_mods = {
            Season.SPRING: (10, 20, 5),
            Season.SUMMER: (15, 10, -5),
            Season.AUTUMN: (20, -5, -15),
            Season.WINTER: (-10, -5, 20),
        }
        self._resource_colors = [
            None,
            (180, 160, 60, 80),
            (200, 180, 40, 120),
            (100, 220, 60, 140),
            (60, 255, 80, 180),
        ]
        # Caché de tinte estacional por tamaño de tile
        self._tint_cache: dict[tuple[int, int, Season], pygame.Surface] = {}

    @staticmethod
    def _diamond(sx: int, sy: int, tw: int, th: int) -> list[tuple[int, int]]:
        """Vertices del rombo isometrico dentro del bounding box (sx, sy, tw, th)."""
        hw = tw // 2
        hh = th // 2
        return [
            (sx + hw, sy),       # arriba
            (sx + tw, sy + hh),  # derecha
            (sx + hw, sy + th),  # abajo
            (sx, sy + hh),       # izquierda
        ]

    @staticmethod
    def _diamond_local(tw: int, th: int) -> list[tuple[int, int]]:
        """Vertices del rombo en coordenadas locales (0,0) para surfaces de overlay."""
        hw = tw // 2
        hh = th // 2
        return [(hw, 0), (tw, hh), (hw, th), (0, hh)]

    def _get_season_tint(self, tw: int, th: int, season: Season) -> pygame.Surface:
        """Obtiene una superficie de tinte estacional cacheada (forma de rombo)."""
        key = (tw, th, season)
        cached = self._tint_cache.get(key)
        if cached is not None:
            return cached
        r, g, b, a = _SEASON_TINT[season]
        tint = pygame.Surface((tw, th), pygame.SRCALPHA)
        pygame.draw.polygon(tint, (r, g, b, a), self._diamond_local(tw, th))
        self._tint_cache[key] = tint
        # Limitar caché
        if len(self._tint_cache) > 20:
            oldest = next(iter(self._tint_cache))
            del self._tint_cache[oldest]
        return tint

    def render(
        self,
        surface: pygame.Surface,
        world: World,
        camera: Camera,
        season: Season,
    ):
        min_x, min_y, max_x, max_y = camera.get_visible_bounds()
        tile_w, tile_h = camera.get_tile_screen_size()

        if tile_w < 1 or tile_h < 1:
            return

        sw = surface.get_width()
        sh = surface.get_height()
        tw = int(tile_w) + 1
        th = int(tile_h) + 1

        s_mod = self._season_color_mods[season]
        use_sprites = tile_w >= 6  # Fallback a colores si muy alejado

        for wy in range(max(0, min_y), min(world.height, max_y + 1)):
            for wx in range(max(0, min_x), min(world.width, max_x + 1)):
                tile = world.get_tile(wx, wy)
                if tile is None:
                    continue

                sx, sy = camera.world_to_screen(wx, wy)

                # Culling
                if sx + tw < 0 or sx > sw or sy + th < 0 or sy > sh:
                    continue

                if use_sprites:
                    # Blit sprite de tile
                    spr = self._sprite_loader.get_tile_sprite(
                        tile.biome, tile.effective_fertility,
                        wx, wy, tile_w, tile_h,
                    )
                    if spr is not None:
                        # Fallback debajo para que transparencia muestre color bioma
                        self._draw_fallback_tile(
                            surface, tile, sx, sy, tw, th, s_mod,
                        )
                        surface.blit(spr, (sx, sy))
                    else:
                        # Solo fallback si no hay sprite
                        self._draw_fallback_tile(
                            surface, tile, sx, sy, tw, th, s_mod,
                        )

                    # Tinte estacional sutil
                    if tile_w > 8:
                        tint = self._get_season_tint(tw, th, season)
                        surface.blit(tint, (sx, sy))
                else:
                    # Zoom muy lejano: rectángulos coloreados
                    self._draw_fallback_tile(
                        surface, tile, sx, sy, tw, th, s_mod,
                    )

                # Tinte catástrofe (rombo)
                if tile.danger_modifier > 10:
                    d = min(tile.danger_modifier / 50, 1.0)
                    alpha = int(60 * d)
                    danger_overlay = pygame.Surface((tw, th), pygame.SRCALPHA)
                    pygame.draw.polygon(
                        danger_overlay, (200, 30, 30, alpha),
                        self._diamond_local(tw, th),
                    )
                    surface.blit(danger_overlay, (sx, sy))

                # Indicador de recursos
                res = tile.effective_resources
                if res >= 20 and tile_w > 4:
                    level = min(int(res / 20), 4)
                    if level > 0:
                        self._draw_resource(surface, sx, sy, tw, th, res, tile_w)

    def _draw_fallback_tile(self, surface, tile, sx, sy, tw, th, s_mod):
        """Dibuja tile como rombo isometrico coloreado (fallback sin sprites)."""
        bc = BIOME_COLORS[tile.biome]
        color = (
            max(0, min(255, bc[0] + s_mod[0])),
            max(0, min(255, bc[1] + s_mod[1])),
            max(0, min(255, bc[2] + s_mod[2])),
        )
        v = ((int(tile.fertility) * 7 + int(tile.danger) * 13) % 15) - 7
        color = (
            max(0, min(255, color[0] + v)),
            max(0, min(255, color[1] + v)),
            max(0, min(255, color[2] + v)),
        )
        pygame.draw.polygon(surface, color, self._diamond(sx, sy, tw, th))

    def _draw_resource(
        self,
        surface: pygame.Surface,
        sx: int, sy: int,
        tw: int, th: int,
        resource_level: float,
        tile_w: float,
    ):
        """Dibuja indicador de recursos en el tile."""
        ratio = resource_level / 100.0
        dot_size = max(2, int(min(tw, th) * 0.2 * ratio))
        cx = sx + tw // 2
        cy = sy + th // 2

        r = int(200 - 140 * ratio)
        g = int(160 + 95 * ratio)
        b = int(40 + 20 * ratio)
        color = (r, g, b)

        pygame.draw.circle(surface, color, (cx, cy), dot_size)

        if tile_w > 20 and resource_level > 50:
            small = max(1, dot_size // 2)
            offset = int(tw * 0.2)
            pygame.draw.circle(surface, color, (cx - offset, cy - int(offset * 0.6)), small)
            pygame.draw.circle(surface, color, (cx + offset, cy + int(offset * 0.4)), small)

    def render_objects(
        self,
        surface: pygame.Surface,
        world: World,
        camera: Camera,
        building_positions: set[tuple[int, int]] | None = None,
        campfire_positions: set[tuple[int, int]] | None = None,
    ):
        """Renderiza objetos decorativos multi-tile sobre el terreno."""
        tile_w, tile_h = camera.get_tile_screen_size()
        if tile_w < 8:
            return

        min_x, min_y, max_x, max_y = camera.get_visible_bounds()
        sw = surface.get_width()
        sh = surface.get_height()
        tw = int(tile_w) + 1
        th = int(tile_h) + 1

        # Construir set de tiles bloqueados por edificios y hogueras
        blocked: set[tuple[int, int]] = set()
        if building_positions:
            for bx, by in building_positions:
                for dy in range(-1, 2):
                    for dx in range(-1, 2):
                        blocked.add((bx + dx, by + dy))
        if campfire_positions:
            for fx, fy in campfire_positions:
                for dy in range(-1, 2):
                    for dx in range(-1, 2):
                        blocked.add((fx + dx, fy + dy))

        # Recopilar objetos visibles con su posición y sprite
        objects_to_draw: list[tuple[int, int, int, pygame.Surface]] = []

        for wy in range(max(0, min_y), min(world.height, max_y + 1)):
            for wx in range(max(0, min_x), min(world.width, max_x + 1)):
                # No dibujar objetos decorativos cerca de edificios
                if (wx, wy) in blocked:
                    continue

                tile = world.get_tile(wx, wy)
                if tile is None:
                    continue

                obj_name = self._sprite_loader.get_objects_for_tile(
                    tile.biome, wx, wy,
                )
                if obj_name is None:
                    continue

                sx, sy = camera.world_to_screen(wx, wy)

                spr = self._sprite_loader.get_object_sprite(
                    obj_name, tile_w, tile_h,
                )
                if spr is None:
                    continue

                spr_w = spr.get_width()
                spr_h = spr.get_height()

                # Centrar horizontalmente en el tile ancla, anclado al pie
                ox = sx + tw // 2 - spr_w // 2
                oy = sy + th - spr_h

                # Culling con el tamaño real del sprite
                if ox + spr_w < 0 or ox > sw or oy + spr_h < 0 or oy > sh:
                    continue

                # Ordenar por Y del pie para dibujo correcto atrás→adelante
                objects_to_draw.append((sy + th, ox, oy, spr))

        # Dibujar ordenados por Y (de atrás a adelante)
        objects_to_draw.sort(key=lambda o: o[0])
        for _, ox, oy, spr in objects_to_draw:
            surface.blit(spr, (ox, oy))

    def render_buildings(
        self,
        surface: pygame.Surface,
        buildings: list[Building],
        camera: Camera,
        tribes: dict,
        selected_building: Building | None = None,
    ):
        """Renderiza edificios como sprites."""
        tile_w, tile_h = camera.get_tile_screen_size()
        if tile_w < 3:
            return

        # Inicializar fuente para el % si no existe
        if self._font_progress is None:
            pygame.font.init()
            self._font_progress = pygame.font.SysFont("consolas", 11, bold=True)

        tw = int(tile_w) + 1
        th = int(tile_h) + 1
        sw = surface.get_width()
        sh = surface.get_height()

        sorted_buildings = sorted(buildings, key=lambda b: b.y)

        for building in sorted_buildings:
            sx, sy = camera.world_to_screen(building.x, building.y)

            if sx + tw < -20 or sx > sw + 20 or sy + th < -60 or sy > sh + 20:
                continue

            bdef = BUILDING_DEFS[building.building_type]
            progress = building.build_progress / 100.0

            # Intentar usar sprite
            spr = self._sprite_loader.get_building_sprite(
                building.building_type, tile_w, tile_h,
            )

            if spr is not None:
                # Anclar sprite al pie del tile
                blit_x = sx + (tw - spr.get_width()) // 2
                blit_y = sy + th - spr.get_height()

                if not building.completed:
                    # En construcción: semi-transparente
                    ghost = spr.copy()
                    ghost.set_alpha(int(80 + 120 * progress))
                    surface.blit(ghost, (blit_x, blit_y))

                    # Barra de progreso
                    self._draw_progress_bar(surface, sx, sy, tw, th, progress, tile_w)
                else:
                    surface.blit(spr, (blit_x, blit_y))
            else:
                # Fallback a renderizado geométrico 3D
                bh = max(2, int(th * bdef["height"] * max(progress, 0.3)))
                base_r, base_g, base_b = bdef["color_base"]
                tribe = tribes.get(building.tribe_id)
                if tribe:
                    tc = tribe.color
                    base_r = (base_r * 2 + tc[0]) // 3
                    base_g = (base_g * 2 + tc[1]) // 3
                    base_b = (base_b * 2 + tc[2]) // 3
                base_color = (base_r, base_g, base_b)
                dark_color = (
                    max(0, base_r - 35),
                    max(0, base_g - 35),
                    max(0, base_b - 35),
                )
                roof_r, roof_g, roof_b = bdef["color_roof"]
                if tribe:
                    tc = tribe.color
                    roof_r = (roof_r * 2 + tc[0]) // 3
                    roof_g = (roof_g * 2 + tc[1]) // 3
                    roof_b = (roof_b * 2 + tc[2]) // 3
                roof_color = (roof_r, roof_g, roof_b)

                if not building.completed:
                    self._draw_building_scaffold(
                        surface, sx, sy, tw, th, bh,
                        base_color, dark_color, progress, tile_w,
                    )
                else:
                    self._draw_building_3d(
                        surface, sx, sy, tw, th, bh,
                        base_color, dark_color, roof_color, tile_w,
                    )

            # Indicador de selección (rombo)
            if selected_building is building:
                sel_diamond = self._diamond(sx - 2, sy - 2, tw + 4, th + 4)
                pygame.draw.polygon(surface, (255, 220, 80), sel_diamond, 2)

    def _draw_progress_bar(
        self,
        surface: pygame.Surface,
        sx: int, sy: int,
        tw: int, th: int,
        progress: float,
        tile_w: float,
    ):
        """Dibuja barra de progreso y texto de % sobre un edificio en construcción."""
        bar_w = int(tw * progress)
        bar_h = max(2, int(th * 0.08))
        bar_y = sy + th + 2

        # Fondo de la barra
        pygame.draw.rect(surface, (40, 40, 40), (sx, bar_y, tw, bar_h))
        # Barra de progreso
        if bar_w > 0:
            pygame.draw.rect(surface, (80, 180, 80), (sx, bar_y, bar_w, bar_h))

        # Texto de porcentaje (solo si hay espacio)
        if tile_w >= 12 and self._font_progress:
            pct_text = f"{progress * 100:.0f}%"
            rendered = self._font_progress.render(pct_text, True, (255, 255, 255))
            # Sombra para legibilidad
            shadow = self._font_progress.render(pct_text, True, (0, 0, 0))
            text_x = sx + (tw - rendered.get_width()) // 2
            text_y = bar_y + bar_h + 1
            surface.blit(shadow, (text_x + 1, text_y + 1))
            surface.blit(rendered, (text_x, text_y))

    def _draw_building_scaffold(
        self,
        surface: pygame.Surface,
        sx: int, sy: int,
        tw: int, th: int, bh: int,
        base_color: tuple, dark_color: tuple,
        progress: float,
        tile_w: float,
    ):
        """Dibuja un edificio en construcción (andamiaje) — fallback."""
        front_rect = pygame.Rect(sx, sy + th - bh, tw, bh)
        pygame.draw.rect(surface, base_color, front_rect, 2)

        if tile_w > 8:
            pygame.draw.line(
                surface, dark_color,
                (sx, sy + th), (sx + tw, sy + th - bh), 1,
            )
            pygame.draw.line(
                surface, dark_color,
                (sx + tw, sy + th), (sx, sy + th - bh), 1,
            )

        self._draw_progress_bar(surface, sx, sy, tw, th, progress, tile_w)

    def _draw_building_3d(
        self,
        surface: pygame.Surface,
        sx: int, sy: int,
        tw: int, th: int, bh: int,
        base_color: tuple, dark_color: tuple, roof_color: tuple,
        tile_w: float,
    ):
        """Dibuja un edificio completo con efecto 3D — fallback."""
        ox = max(1, int(tile_w * 0.1))
        oy = max(1, int(tile_w * 0.065))

        edge_color = (
            max(0, dark_color[0] - 20),
            max(0, dark_color[1] - 20),
            max(0, dark_color[2] - 20),
        )

        front_rect = pygame.Rect(sx, sy + th - bh, tw, bh)
        pygame.draw.rect(surface, base_color, front_rect)

        roof_pts = [
            (sx, sy + th - bh),
            (sx + ox, sy + th - bh - oy),
            (sx + tw + ox, sy + th - bh - oy),
            (sx + tw, sy + th - bh),
        ]
        pygame.draw.polygon(surface, roof_color, roof_pts)

        side_pts = [
            (sx + tw, sy + th - bh),
            (sx + tw + ox, sy + th - bh - oy),
            (sx + tw + ox, sy + th - oy),
            (sx + tw, sy + th),
        ]
        pygame.draw.polygon(surface, dark_color, side_pts)

        pygame.draw.rect(surface, edge_color, front_rect, 1)
        pygame.draw.polygon(surface, edge_color, roof_pts, 1)
        pygame.draw.polygon(surface, edge_color, side_pts, 1)

        if tile_w > 15:
            door_w = max(2, tw // 4)
            door_h = max(3, bh // 2)
            door_x = sx + (tw - door_w) // 2
            door_y = sy + th - door_h
            door_color = (
                max(0, base_color[0] - 50),
                max(0, base_color[1] - 50),
                max(0, base_color[2] - 50),
            )
            pygame.draw.rect(surface, door_color, (door_x, door_y, door_w, door_h))

    def render_food_items(
        self,
        surface: pygame.Surface,
        food_items: list[FoodItem],
        camera: Camera,
    ):
        """Renderiza las cestas de fruta en el mapa."""
        tile_w, tile_h = camera.get_tile_screen_size()
        if tile_w < 4:
            return

        sw = surface.get_width()
        sh = surface.get_height()
        tw = int(tile_w) + 1
        th = int(tile_h) + 1

        items_to_draw: list[tuple[int, int, int, pygame.Surface]] = []

        # Colores de fallback por tipo de alimento
        _fallback_colors = {
            "cesta_frutas": (220, 140, 40),
            "seta": (180, 120, 80),
            "cosecha": (200, 180, 60),
        }

        for food in food_items:
            sx, sy = camera.world_to_screen(food.x - 0.5, food.y - 0.5)

            # Culling
            if sx + tw < 0 or sx > sw or sy + th < 0 or sy > sh:
                continue

            spr = self._sprite_loader.get_object_sprite(
                food.food_type, tile_w, tile_h,
            )
            if spr is None:
                # Fallback: dibujar círculo coloreado
                cx = int(sx + tw // 2)
                cy = int(sy + th // 2)
                radius = max(2, int(tile_w * 0.3))
                color = _fallback_colors.get(food.food_type, (220, 140, 40))
                pygame.draw.circle(surface, color, (cx, cy), radius)
                continue

            spr_w = spr.get_width()
            spr_h = spr.get_height()
            ox = sx + tw // 2 - spr_w // 2
            oy = sy + th - spr_h

            items_to_draw.append((sy + th, ox, oy, spr))

        # Dibujar ordenados por Y
        items_to_draw.sort(key=lambda o: o[0])
        for _, ox, oy, spr in items_to_draw:
            surface.blit(spr, (ox, oy))

    def render_crop_plots(
        self,
        surface: pygame.Surface,
        crop_plots: list,
        camera: Camera,
    ):
        """Renderiza parcelas de cultivo en el mapa."""
        tile_w, tile_h = camera.get_tile_screen_size()
        if tile_w < 4:
            return

        sw = surface.get_width()
        sh = surface.get_height()
        tw = int(tile_w) + 1
        th = int(tile_h) + 1

        # Colores por etapa de crecimiento
        stage_colors = {
            CropStage.EMPTY: (120, 90, 50),
            CropStage.SEEDED: (90, 130, 70),
            CropStage.GROWING: (50, 160, 50),
            CropStage.MATURE: (200, 180, 50),
        }

        for plot in crop_plots:
            sx, sy = camera.world_to_screen(plot.x, plot.y)

            # Culling
            if sx + tw < 0 or sx > sw or sy + th < 0 or sy > sh:
                continue

            color = stage_colors.get(plot.growth_stage, (120, 90, 50))

            # Fondo de parcela (rombo)
            plot_surf = pygame.Surface((tw, th), pygame.SRCALPHA)
            pygame.draw.polygon(
                plot_surf, (*color, 140), self._diamond_local(tw, th),
            )
            surface.blit(plot_surf, (sx, sy))

            # Indicador de crecimiento (líneas verticales verdes)
            if plot.growth_stage in (CropStage.SEEDED, CropStage.GROWING, CropStage.MATURE):
                num_lines = max(1, int(plot.growth_progress / 25.0))
                line_spacing = tw // (num_lines + 1)
                for i in range(num_lines):
                    lx = sx + line_spacing * (i + 1)
                    line_h = max(2, int(th * 0.3 * (plot.growth_progress / 100.0)))
                    pygame.draw.line(
                        surface, (30, 180, 30),
                        (lx, sy + th - 1),
                        (lx, sy + th - 1 - line_h),
                        max(1, tw // 12),
                    )

            # Overlay rojo para plagas (rombo)
            if plot.pest_level > 20 and tile_w > 6:
                pest_alpha = min(100, int(plot.pest_level * 1.2))
                pest_surf = pygame.Surface((tw, th), pygame.SRCALPHA)
                pygame.draw.polygon(
                    pest_surf, (200, 40, 40, pest_alpha),
                    self._diamond_local(tw, th),
                )
                surface.blit(pest_surf, (sx, sy))

            # Barra de agua en la base
            if tile_w > 8 and plot.growth_stage != CropStage.EMPTY:
                bar_h = max(2, th // 8)
                bar_w_fill = int(tw * (plot.water_level / 100.0))
                pygame.draw.rect(
                    surface, (30, 30, 60),
                    (sx, sy + th - bar_h, tw, bar_h),
                )
                if bar_w_fill > 0:
                    pygame.draw.rect(
                        surface, (50, 120, 220),
                        (sx, sy + th - bar_h, bar_w_fill, bar_h),
                    )

    def render_animals(
        self,
        surface: pygame.Surface,
        animals: list[Animal],
        camera: Camera,
    ):
        """Renderiza los animales cazables en el mapa."""
        tile_w, tile_h = camera.get_tile_screen_size()
        if tile_w < 4:
            return

        sw = surface.get_width()
        sh = surface.get_height()
        tw = int(tile_w) + 1
        th = int(tile_h) + 1

        # Nombre de sprite por tipo de animal
        _animal_sprite_names = {
            AnimalType.CONEJO: "conejo",
            AnimalType.CIERVO: "ciervo",
            AnimalType.JABALI: "jabali",
        }

        items_to_draw: list[tuple[int, int, int, pygame.Surface]] = []

        for animal in animals:
            sx, sy = camera.world_to_screen(animal.x - 0.5, animal.y - 0.5)

            # Culling
            if sx + tw < 0 or sx > sw or sy + th < 0 or sy > sh:
                continue

            sprite_name = _animal_sprite_names.get(animal.animal_type)
            spr = None
            if sprite_name:
                spr = self._sprite_loader.get_object_sprite(
                    sprite_name, tile_w, tile_h,
                )

            if spr is None:
                # Fallback: triángulo coloreado
                adef = ANIMAL_DEFS.get(animal.animal_type, {})
                color = adef.get("color_fallback", (180, 180, 180))
                is_predator = adef.get("category") == AnimalCategory.PREDATOR
                cx = int(sx + tw // 2)
                cy = int(sy + th // 2)
                size = max(3, int(tile_w * (0.5 if is_predator else 0.35)))
                # Hibernando: semi-transparente
                if getattr(animal, "is_hibernating", False):
                    alpha_surf = pygame.Surface((size * 3, size * 3), pygame.SRCALPHA)
                    acx, acy = size * 3 // 2, size * 3 // 2
                    pygame.draw.circle(alpha_surf, (*color, 80), (acx, acy), size)
                    surface.blit(alpha_surf, (cx - size * 3 // 2, cy - size * 3 // 2))
                    continue
                # Triángulo apuntando en dirección del heading
                hx = animal.heading_x if abs(animal.heading_x) > 0.01 else 0.0
                hy = animal.heading_y if abs(animal.heading_y) > 0.01 else 1.0
                px = cx + int(hx * size)
                py = cy + int(hy * size)
                bx1 = cx + int(-hy * size * 0.5)
                by1 = cy + int(hx * size * 0.5)
                bx2 = cx - int(-hy * size * 0.5)
                by2 = cy - int(hx * size * 0.5)
                pygame.draw.polygon(surface, color, [(px, py), (bx1, by1), (bx2, by2)])
                # Depredadores: borde rojo
                if is_predator and tile_w > 8:
                    pygame.draw.polygon(surface, (220, 40, 40), [(px, py), (bx1, by1), (bx2, by2)], 2)
                continue

            spr_w = spr.get_width()
            spr_h = spr.get_height()
            ox = sx + tw // 2 - spr_w // 2
            oy = sy + th - spr_h

            items_to_draw.append((sy + th, ox, oy, spr))

        # Dibujar ordenados por Y
        items_to_draw.sort(key=lambda o: o[0])
        for _, ox, oy, spr in items_to_draw:
            surface.blit(spr, (ox, oy))

    def render_resource_nodes(
        self,
        surface: pygame.Surface,
        resource_nodes: list[ResourceNode],
        camera: Camera,
    ):
        """Renderiza nodos de recursos recolectables en el mapa."""
        tile_w, tile_h = camera.get_tile_screen_size()
        if tile_w < 4:
            return

        sw = surface.get_width()
        sh = surface.get_height()
        tw = int(tile_w) + 1
        th = int(tile_h) + 1

        for node in resource_nodes:
            sx, sy = camera.world_to_screen(node.x - 0.3, node.y - 0.3)

            # Culling
            if sx + tw < 0 or sx > sw or sy + th < 0 or sy > sh:
                continue

            color = RESOURCE_COLORS.get(node.resource_type, (180, 180, 180))
            cx = int(sx + tw // 2)
            cy = int(sy + th // 2)
            size = max(3, int(tile_w * 0.25))

            if node.resource_type == ResourceType.WOOD:
                # Cuadrado marrón
                rect = pygame.Rect(cx - size // 2, cy - size // 2, size, size)
                pygame.draw.rect(surface, color, rect)
                if tile_w > 10:
                    pygame.draw.rect(surface, (60, 30, 10), rect, 1)
            elif node.resource_type == ResourceType.STONE:
                # Rombo gris
                pts = [
                    (cx, cy - size),
                    (cx + size, cy),
                    (cx, cy + size),
                    (cx - size, cy),
                ]
                pygame.draw.polygon(surface, color, pts)
                if tile_w > 10:
                    pygame.draw.polygon(surface, (80, 80, 80), pts, 1)
            elif node.resource_type == ResourceType.FIBER:
                # Triángulo verde apuntando arriba
                pts = [
                    (cx, cy - size),
                    (cx - size, cy + size),
                    (cx + size, cy + size),
                ]
                pygame.draw.polygon(surface, color, pts)
                if tile_w > 10:
                    pygame.draw.polygon(surface, (30, 80, 20), pts, 1)
            elif node.resource_type == ResourceType.CLAY:
                # Círculo naranja
                pygame.draw.circle(surface, color, (cx, cy), size)
                if tile_w > 10:
                    pygame.draw.circle(surface, (120, 60, 20), (cx, cy), size, 1)

            # Indicador de cantidad (puntitos blancos debajo)
            if tile_w > 12 and node.amount > 1:
                dot_size = max(1, size // 4)
                for i in range(min(node.amount, 3)):
                    dx = (i - 1) * (dot_size + 2)
                    pygame.draw.circle(
                        surface, (255, 255, 255),
                        (cx + dx, cy + size + dot_size + 2), dot_size,
                    )

    def render_campfires(
        self,
        surface: pygame.Surface,
        tribes: dict,
        camera: Camera,
    ):
        """Renderiza hogueras tribales con sprite y brillo cálido sutil."""
        tile_w, tile_h = camera.get_tile_screen_size()
        if tile_w < 4:
            return

        tw = int(tile_w) + 1
        th = int(tile_h) + 1

        for tribe in tribes.values():
            if not getattr(tribe, "fire_discovered", False):
                continue
            fuel = getattr(tribe, "campfire_fuel", 0.0)
            if fuel <= 0:
                continue

            cx = getattr(tribe, "campfire_x", 0.0)
            cy = getattr(tribe, "campfire_y", 0.0)
            sx, sy = camera.world_to_screen(cx - 0.5, cy - 0.5)

            intensity = min(fuel / 50.0, 1.0)

            # Brillo cálido sutil debajo del sprite (siempre visible)
            glow_r = max(6, int(tile_w * 0.8))
            fire_cx = int(sx + tw // 2)
            fire_cy = int(sy + th // 2)
            ambient_surf = pygame.Surface(
                (glow_r * 4, glow_r * 4), pygame.SRCALPHA,
            )
            pygame.draw.circle(
                ambient_surf,
                (255, 160, 40, int(35 * intensity)),
                (glow_r * 2, glow_r * 2),
                glow_r * 2,
            )
            pygame.draw.circle(
                ambient_surf,
                (255, 200, 80, int(55 * intensity)),
                (glow_r * 2, glow_r * 2),
                glow_r,
            )
            surface.blit(
                ambient_surf,
                (fire_cx - glow_r * 2, fire_cy - glow_r * 2),
            )

            # Sprite de fogata
            spr = self._sprite_loader.get_object_sprite(
                "fogata", tile_w, tile_h,
            )
            if spr is not None:
                spr_w = spr.get_width()
                spr_h = spr.get_height()
                ox = sx + tw // 2 - spr_w // 2
                oy = sy + th - spr_h
                surface.blit(spr, (ox, oy))

    def render_campfire_glow(
        self,
        surface: pygame.Surface,
        tribes: dict,
        camera: Camera,
        daylight_factor: float,
    ):
        """Renderiza el halo luminoso de hogueras (se dibuja DESPUÉS del overlay nocturno)."""
        tile_w, tile_h = camera.get_tile_screen_size()
        if tile_w < 4:
            return

        # El brillo solo es significativo cuando oscurece
        night_strength = max(0.0, 1.0 - daylight_factor)
        if night_strength < 0.05:
            return

        tw = int(tile_w) + 1
        th = int(tile_h) + 1

        for tribe in tribes.values():
            if not getattr(tribe, "fire_discovered", False):
                continue
            fuel = getattr(tribe, "campfire_fuel", 0.0)
            if fuel <= 0:
                continue

            cx = getattr(tribe, "campfire_x", 0.0)
            cy = getattr(tribe, "campfire_y", 0.0)
            sx, sy = camera.world_to_screen(cx - 0.5, cy - 0.5)

            intensity = min(fuel / 50.0, 1.0)
            fire_cx = int(sx + tw // 2)
            fire_cy = int(sy + th // 2)

            # Radio grande del halo luminoso (proporcional al zoom)
            halo_r = max(10, int(tile_w * 3.0))
            halo_surf = pygame.Surface(
                (halo_r * 2, halo_r * 2), pygame.SRCALPHA,
            )

            # Múltiples anillos concéntricos para un degradado suave
            steps = 5
            for i in range(steps, 0, -1):
                frac = i / steps
                r = int(halo_r * frac)
                alpha = int(40 * intensity * night_strength * (1.0 - frac + 0.2))
                color = (
                    255,
                    int(180 + 60 * (1.0 - frac)),
                    int(60 + 60 * (1.0 - frac)),
                    min(255, alpha),
                )
                pygame.draw.circle(halo_surf, color, (halo_r, halo_r), r)

            surface.blit(
                halo_surf,
                (fire_cx - halo_r, fire_cy - halo_r),
            )
