"""UI: paneles de información, estadísticas, controles, logs y menú de opciones."""

from __future__ import annotations

from typing import Optional
from collections import deque

import pygame

from src.core.config import (
    Season,
    SEASON_NAMES,
    LifeStage,
    SimConfig,
    NEED_HUNGER,
    NEED_SLEEP,
    NEED_REPRO,
    NEED_SOCIAL,
    NEED_THIRST,
    NUM_BASIC_NEEDS,
    NUM_PRIMORDIAL_NEEDS,
    NUM_FACULTY_NEEDS,
    NUM_PRIMORDIAL_ELEMENTS,
    NUM_FACULTIES,
    FACULTY_NAMES,
    PRIMORDIAL_NEED_NAMES,
    GENETIC_TRAIT_NAMES,
)
from src.entities.individual import Individual
from src.entities.immortal import Immortal
from src.entities.tribe import Tribe
from src.systems.building import Building, BuildingType, BUILDING_DEFS
from src.core.world import FoodItem, Animal, ResourceNode, Tile
from src.core.config import (
    Biome,
    BIOME_NAMES,
    AnimalCategory,
    AnimalType,
    ANIMAL_DEFS,
    ResourceType,
    RESOURCE_NAMES,
    CropType,
    CropStage,
    CROP_DEFS,
)


class EventLog:
    """Registro de eventos significativos."""

    def __init__(self, max_entries: int = 500):
        self.entries: deque[dict] = deque(maxlen=max_entries)

    def add(self, tick: int, message: str, category: str = "info"):
        self.entries.append({"tick": tick, "message": message, "category": category})

    def get_recent(self, count: int = 10) -> list[dict]:
        return list(self.entries)[-count:]

    def get_filtered(self, categories: set[str] | None = None) -> list[dict]:
        """Devuelve entradas filtradas por categorías (None = todas)."""
        if categories is None:
            return list(self.entries)
        return [e for e in self.entries if e["category"] in categories]


# Categorías de log con colores y etiquetas
LOG_CATEGORIES = {
    "all":          {"label": "Todos",      "color": (180, 180, 200)},
    "birth":        {"label": "Nacim.",     "color": (100, 255, 100)},
    "death":        {"label": "Muerte",     "color": (255, 100, 100)},
    "conflict":     {"label": "Conflicto",  "color": (255, 140, 80)},
    "building":     {"label": "Edificio",   "color": (180, 140, 80)},
    "agriculture":  {"label": "Agric.",     "color": (100, 200, 80)},
    "social":       {"label": "Social",     "color": (120, 180, 255)},
    "lifecycle":    {"label": "Ciclo vida", "color": (180, 160, 220)},
    "childcare":    {"label": "Cuidado",    "color": (200, 170, 220)},
    "catastrophe":  {"label": "Catastrofe", "color": (255, 200, 50)},
    "revelation":   {"label": "Revelacion", "color": (255, 215, 0)},
}


# Definición de parámetros ajustables en el menú de opciones
# (attr, label, min, max, step, format_str)
OPTIONS_PARAMS = [
    ("hunger_decay_rate",  "Decaimiento Hambre",  0.0005, 0.01,  0.0005, "{:.4f}"),
    ("sleep_decay_rate",   "Decaimiento Suenio",  0.0005, 0.01,  0.0005, "{:.4f}"),
    ("social_decay_rate",  "Decaimiento Social",  0.0002, 0.005, 0.0002, "{:.4f}"),
    ("repro_growth_rate",  "Crecim. Reproductivo", 0.0001, 0.002, 0.0001, "{:.4f}"),
    ("base_move_speed",    "Velocidad Movimiento", 0.02,  0.20,  0.01,   "{:.2f}"),
    ("max_wander_radius",  "Radio Vagabundeo",     5,     50,    5,      "{:.0f}"),
    ("need_critical_threshold", "Umbral Critico",  5.0,   40.0,  5.0,    "{:.0f}"),
    ("need_initial_value", "Necesidades Iniciales", 50.0, 100.0, 5.0,    "{:.0f}"),
    ("perspective_ratio",  "Angulo Isometrico",    0.3,   0.8,   0.05,   "{:.2f}"),
]


class UIManager:
    """Gestiona toda la interfaz de usuario superpuesta al mapa."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._font: Optional[pygame.font.Font] = None
        self._font_small: Optional[pygame.font.Font] = None
        self._font_title: Optional[pygame.font.Font] = None

        self.selected_individual: Optional[Individual] = None
        self.selected_building: Optional[Building] = None
        self.selected_tribe: Optional[Tribe] = None
        self.selected_animal: Optional[Animal] = None
        self.selected_food: Optional[FoodItem] = None
        self.selected_resource: Optional[ResourceNode] = None
        self.selected_crop_plot = None  # CropPlot
        self.selected_tile = None       # (Tile, x, y)
        self.show_panel = True
        self.show_logs = True
        self.show_minimap = True
        self.show_options = False
        self.following = False  # True si la cámara sigue a un individuo

        self.event_log = EventLog()
        self.crop_plots: list = []  # Referencia a parcelas para panel de FARM

        # Log expandido
        self.show_log_expanded = False
        self._log_scroll = 0  # Posición de scroll (0 = más reciente)
        self._log_active_filters: set[str] = set()  # Vacío = "todos"
        self._log_filter_rects: list[tuple[pygame.Rect, str]] = []

        # Velocidades disponibles
        self.speed_options = [0.0, 0.5, 1.0, 2.0, 5.0, 10.0, 25.0, 50.0, 100.0]
        self.current_speed_idx = 5  # x10

        # Estado del panel
        self._panel_scroll = 0

        # Rectángulos de botones (se calculan en render)
        self._restart_btn_rect: Optional[pygame.Rect] = None
        self._options_btn_rect: Optional[pygame.Rect] = None
        self._pause_btn_rect: Optional[pygame.Rect] = None
        self._speed_btn_rects: list[tuple[pygame.Rect, int]] = []  # (rect, speed_idx)
        self._option_btn_rects: list[tuple[pygame.Rect, str, float]] = []  # (rect, attr, delta)
        self._options_panel_rect: Optional[pygame.Rect] = None
        self._follow_btn_rect: Optional[pygame.Rect] = None
        self._follow_prev_btn_rect: Optional[pygame.Rect] = None
        self._follow_next_btn_rect: Optional[pygame.Rect] = None

        # Botón y diálogo "Ir a día"
        self._goto_day_btn_rect: Optional[pygame.Rect] = None
        self.show_goto_day = False
        self._goto_day_input: str = ""
        self._goto_day_go_rect: Optional[pygame.Rect] = None
        self._goto_day_panel_rect: Optional[pygame.Rect] = None

        # Estado de avance rápido
        self.fast_forwarding = False
        self.fast_forward_target_tick: int = 0
        self.fast_forward_start_tick: int = 0

    def init_fonts(self):
        """Inicializa fuentes (llamar después de pygame.init)."""
        pygame.font.init()
        self._font = pygame.font.SysFont("consolas", 14)
        self._font_small = pygame.font.SysFont("consolas", 11)
        self._font_title = pygame.font.SysFont("consolas", 16, bold=True)

    def handle_event(self, event: pygame.event.Event) -> Optional[dict]:
        """Procesa eventos de UI. Devuelve comandos si aplica."""
        # --- Avance rápido: solo ESC para cancelar ---
        if self.fast_forwarding:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.fast_forwarding = False
            return None

        # --- Diálogo "Ir a día" abierto: absorbe todos los eventos ---
        if self.show_goto_day:
            return self._handle_goto_day_event(event)

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_TAB:
                self.show_panel = not self.show_panel
            elif event.key == pygame.K_l:
                self.show_log_expanded = not self.show_log_expanded
                if self.show_log_expanded:
                    self._log_scroll = 0
            elif event.key == pygame.K_m:
                self.show_minimap = not self.show_minimap
            elif event.key == pygame.K_o:
                if not self.show_log_expanded:
                    self.show_options = not self.show_options
            elif event.key == pygame.K_g:
                if not self.show_log_expanded and not self.show_options:
                    self.show_goto_day = True
                    self._goto_day_input = ""
            elif event.key == pygame.K_f:
                if event.mod & pygame.KMOD_SHIFT:
                    return {"command": "follow_prev"}
                return {"command": "follow_next"}
            elif event.key == pygame.K_SPACE:
                return {"command": "toggle_pause"}
            elif event.key == pygame.K_PLUS or event.key == pygame.K_KP_PLUS:
                return self._speed_up()
            elif event.key == pygame.K_MINUS or event.key == pygame.K_KP_MINUS:
                return self._speed_down()
            elif event.key == pygame.K_ESCAPE:
                if self.show_log_expanded:
                    self.show_log_expanded = False
                elif self.show_options:
                    self.show_options = False
                elif self.following:
                    self.following = False
                else:
                    self.selected_individual = None
                    self.selected_building = None
                    self.selected_tribe = None
                    self.selected_animal = None
                    self.selected_food = None
                    self.selected_resource = None
                    self.selected_crop_plot = None
                    self.selected_tile = None

        # Scroll del log expandido
        if self.show_log_expanded and event.type == pygame.MOUSEWHEEL:
            self._log_scroll = max(0, self._log_scroll - event.y * 3)
            return None

        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos

            # Log expandido: absorber clicks y procesar filtros
            if self.show_log_expanded:
                for rect, cat_key in self._log_filter_rects:
                    if rect.collidepoint(pos):
                        if cat_key == "all":
                            self._log_active_filters.clear()
                        elif cat_key in self._log_active_filters:
                            self._log_active_filters.discard(cat_key)
                        else:
                            self._log_active_filters.add(cat_key)
                        self._log_scroll = 0
                return None  # Absorber todo click mientras el log está abierto

            # Botones seguir
            if self._follow_prev_btn_rect and self._follow_prev_btn_rect.collidepoint(pos):
                return {"command": "follow_prev"}
            if self._follow_btn_rect and self._follow_btn_rect.collidepoint(pos):
                return {"command": "follow_next"}
            if self._follow_next_btn_rect and self._follow_next_btn_rect.collidepoint(pos):
                return {"command": "follow_next"}

            # Botón reiniciar
            if self._restart_btn_rect and self._restart_btn_rect.collidepoint(pos):
                return {"command": "restart"}

            # Botón "Ir a día"
            if self._goto_day_btn_rect and self._goto_day_btn_rect.collidepoint(pos):
                self.show_goto_day = True
                self._goto_day_input = ""
                return None

            # Botón opciones
            if self._options_btn_rect and self._options_btn_rect.collidepoint(pos):
                self.show_options = not self.show_options
                return None

            # Botón pausa (en barra superior)
            if self._pause_btn_rect and self._pause_btn_rect.collidepoint(pos):
                return {"command": "toggle_pause"}

            # Botones de velocidad (en barra superior)
            for rect, spd_idx in self._speed_btn_rects:
                if rect.collidepoint(pos):
                    self.current_speed_idx = spd_idx
                    return {
                        "command": "set_speed",
                        "value": self.speed_options[spd_idx],
                    }

            # Panel de opciones: absorber click y procesar botones +/-
            if self.show_options and self._options_panel_rect:
                if self._options_panel_rect.collidepoint(pos):
                    for rect, attr, delta in self._option_btn_rects:
                        if rect.collidepoint(pos):
                            self._adjust_config_param(attr, delta)
                    return None  # Absorber click dentro del panel

        return None

    def _handle_goto_day_event(self, event: pygame.event.Event) -> Optional[dict]:
        """Maneja eventos cuando el diálogo 'Ir a día' está abierto."""
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.show_goto_day = False
                return None
            elif event.key == pygame.K_RETURN or event.key == pygame.K_KP_ENTER:
                return self._confirm_goto_day()
            elif event.key == pygame.K_BACKSPACE:
                self._goto_day_input = self._goto_day_input[:-1]
            elif event.unicode and event.unicode.isdigit():
                if len(self._goto_day_input) < 6:  # Max 999999 días
                    self._goto_day_input += event.unicode
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pos = event.pos
            # Botón "Ir"
            if self._goto_day_go_rect and self._goto_day_go_rect.collidepoint(pos):
                return self._confirm_goto_day()
            # Click fuera del panel cierra el diálogo
            if self._goto_day_panel_rect and not self._goto_day_panel_rect.collidepoint(pos):
                self.show_goto_day = False
        return None

    def _confirm_goto_day(self) -> Optional[dict]:
        """Confirma el avance rápido al día indicado."""
        if self._goto_day_input:
            target_day = int(self._goto_day_input)
            if target_day > 0:
                self.show_goto_day = False
                return {"command": "goto_day", "day": target_day}
        return None

    def _speed_up(self) -> Optional[dict]:
        if self.current_speed_idx < len(self.speed_options) - 1:
            self.current_speed_idx += 1
            return {
                "command": "set_speed",
                "value": self.speed_options[self.current_speed_idx],
            }
        return None

    def _speed_down(self) -> Optional[dict]:
        if self.current_speed_idx > 0:
            self.current_speed_idx -= 1
            return {
                "command": "set_speed",
                "value": self.speed_options[self.current_speed_idx],
            }
        return None

    def _adjust_config_param(self, attr: str, delta: float):
        """Ajusta un parámetro de configuración directamente."""
        for p_attr, _, p_min, p_max, _, _ in OPTIONS_PARAMS:
            if p_attr == attr:
                current = getattr(self._config, attr)
                new_val = max(p_min, min(p_max, current + delta))
                setattr(self._config, attr, new_val)
                break

    def is_options_open(self) -> bool:
        """Devuelve True si algún overlay modal está abierto (para bloquear clicks al mapa)."""
        return self.show_options or self.show_log_expanded or self.show_goto_day or self.fast_forwarding

    # ------------------------------------------------------------------
    # Render principal
    # ------------------------------------------------------------------

    def render(
        self,
        surface: pygame.Surface,
        tick: int,
        season: Season,
        speed: float,
        paused: bool,
        tribes: dict[int, Tribe],
        individual_count: int,
        weather_info: dict | None = None,
        daylight_factor: float = 1.0,
    ):
        """Renderiza toda la UI."""
        if not self._font:
            self.init_fonts()

        # Barra superior: info + controles de velocidad + clima
        self._draw_top_bar(
            surface, tick, season, speed, paused, individual_count,
            weather_info=weather_info, daylight_factor=daylight_factor,
        )

        # Panel lateral derecho: elemento seleccionado (prioridad)
        if self.show_panel and self.selected_individual:
            self._draw_individual_panel(surface, self.selected_individual, tick)
        elif self.show_panel and self.selected_building:
            self._draw_building_panel(surface, self.selected_building, tribes)
        elif self.show_panel and self.selected_animal:
            self._draw_animal_panel(surface, self.selected_animal)
        elif self.show_panel and self.selected_food:
            self._draw_food_panel(surface, self.selected_food)
        elif self.show_panel and self.selected_resource:
            self._draw_resource_panel(surface, self.selected_resource)
        elif self.show_panel and self.selected_crop_plot:
            self._draw_crop_plot_panel(surface, self.selected_crop_plot)
        elif self.show_panel and self.selected_tile:
            self._draw_tile_panel(surface, self.selected_tile)

        # Logs: mini-panel o expandido
        if self.show_log_expanded:
            self._draw_log_expanded(surface)
        elif self.show_logs:
            self._draw_log_panel(surface)

        # Info de tribus en esquina superior derecha
        if not self.show_log_expanded:
            self._draw_tribe_summary(surface, tribes)

        # Controles
        self._draw_controls_hint(surface, paused)

        # Menú de opciones (encima de todo)
        if self.show_options and not self.show_log_expanded:
            self._draw_options_panel(surface)

        # Diálogo "Ir a día"
        if self.show_goto_day:
            self._draw_goto_day_dialog(surface, tick)

        # Overlay de avance rápido
        if self.fast_forwarding:
            self._draw_fast_forward_overlay(surface, tick)

    # ------------------------------------------------------------------
    # Barra superior
    # ------------------------------------------------------------------

    def _draw_top_bar(
        self,
        surface: pygame.Surface,
        tick: int,
        season: Season,
        speed: float,
        paused: bool,
        individual_count: int,
        weather_info: dict | None = None,
        daylight_factor: float = 1.0,
    ):
        """Barra superior con información general, clima y controles de velocidad."""
        bar_height = 32
        bar = pygame.Surface((surface.get_width(), bar_height))
        bar.fill((20, 20, 30))
        bar.set_alpha(220)
        surface.blit(bar, (0, 0))

        if not self._font or not self._font_small:
            return

        mouse_pos = pygame.mouse.get_pos()
        self._speed_btn_rects.clear()

        # --- Info lado izquierdo ---
        day = tick // 86400
        season_name = SEASON_NAMES[season]
        # Hora del día
        hour_frac = (tick % 86400) / 86400.0
        hour = int(hour_frac * 24)
        minute = int((hour_frac * 24 - hour) * 60)
        time_str = f"{hour:02d}:{minute:02d}"
        # Clima
        weather_str = ""
        if weather_info:
            precip = weather_info.get("precipitation", "")
            temp = weather_info.get("temperature", 20.0)
            weather_str = f"  {precip} {temp:.0f}C"
        day_night = "Dia" if daylight_factor > 0.3 else "Noche"
        info_text = f"  {time_str} {day_night}  |  Dia: {day}  |  {season_name}{weather_str}  |  Pob: {individual_count}"
        rendered = self._font.render(info_text, True, (200, 200, 220))
        surface.blit(rendered, (5, 8))
        info_end_x = 5 + rendered.get_width() + 15

        # --- Controles de velocidad (centro) ---
        speed_x = info_end_x

        # Botón pausa
        pause_label = "||" if not paused else ">"
        pause_color = (200, 180, 50) if paused else (150, 150, 170)
        self._pause_btn_rect = self._draw_small_button(
            surface, speed_x, 5, pause_label, mouse_pos,
            bg=(60, 60, 30) if paused else (40, 40, 55),
            border=pause_color, text_color=pause_color,
        )
        speed_x += self._pause_btn_rect.width + 4

        # Botones de velocidad: cada opción como botón
        for i, spd in enumerate(self.speed_options):
            if spd == 0.0:
                continue  # Skip pausa, ya tiene su botón
            if spd >= 1.0 and spd == int(spd):
                label = f"x{int(spd)}"
            else:
                label = f"x{spd:.1f}"
            is_current = (i == self.current_speed_idx and not paused)
            if is_current:
                bg = (40, 60, 100)
                border = (80, 140, 255)
                text_color = (120, 180, 255)
            else:
                bg = (35, 35, 50)
                border = (70, 70, 90)
                text_color = (150, 150, 170)
            rect = self._draw_small_button(
                surface, speed_x, 5, label, mouse_pos,
                bg=bg, border=border, text_color=text_color,
            )
            self._speed_btn_rects.append((rect, i))
            speed_x += rect.width + 2

        # --- Botones lado derecho ---
        right_x = surface.get_width() - 8

        # Botón Reiniciar
        btn_text = self._font.render("Reiniciar", True, (255, 255, 255))
        btn_w = btn_text.get_width() + 16
        btn_h = 22
        btn_x = right_x - btn_w
        btn_y = 5
        self._restart_btn_rect = pygame.Rect(btn_x, btn_y, btn_w, btn_h)
        hover = self._restart_btn_rect.collidepoint(mouse_pos)
        btn_color = (180, 60, 60) if hover else (120, 40, 40)
        pygame.draw.rect(surface, btn_color, self._restart_btn_rect, border_radius=4)
        pygame.draw.rect(surface, (200, 80, 80), self._restart_btn_rect, 1, border_radius=4)
        surface.blit(btn_text, (btn_x + 8, btn_y + 3))
        right_x = btn_x - 6

        # Botón Opciones
        opt_text = self._font.render("Opciones", True, (255, 255, 255))
        opt_w = opt_text.get_width() + 16
        opt_x = right_x - opt_w
        opt_y = 5
        self._options_btn_rect = pygame.Rect(opt_x, opt_y, opt_w, btn_h)
        hover = self._options_btn_rect.collidepoint(mouse_pos)
        if self.show_options:
            opt_color = (50, 90, 140)
            opt_border = (80, 150, 255)
        elif hover:
            opt_color = (60, 80, 110)
            opt_border = (100, 140, 200)
        else:
            opt_color = (40, 55, 80)
            opt_border = (70, 100, 150)
        pygame.draw.rect(surface, opt_color, self._options_btn_rect, border_radius=4)
        pygame.draw.rect(surface, opt_border, self._options_btn_rect, 1, border_radius=4)
        surface.blit(opt_text, (opt_x + 8, opt_y + 3))
        right_x = opt_x - 6

        # Grupo Seguir: [<] [Seguir F] [>]
        follow_y = 5
        # Colores base según estado
        if self.following:
            fc_bg = (40, 110, 60)
            fc_border = (80, 200, 100)
        else:
            fc_bg = (35, 55, 45)
            fc_border = (60, 100, 80)

        # Botón [>] (siguiente)
        next_rect = self._draw_small_button(
            surface, right_x - 22, follow_y, ">", mouse_pos,
            bg=fc_bg, border=fc_border, text_color=(200, 220, 200),
        )
        self._follow_next_btn_rect = next_rect
        right_x = right_x - 22 - next_rect.width - 1

        # Botón central [Seguir F]
        follow_label = "Siguiendo" if self.following else "Seguir (F)"
        follow_text = self._font.render(follow_label, True, (255, 255, 255))
        follow_w = follow_text.get_width() + 16
        follow_x = right_x - follow_w
        self._follow_btn_rect = pygame.Rect(follow_x, follow_y, follow_w, btn_h)
        hover = self._follow_btn_rect.collidepoint(mouse_pos)
        actual_bg = tuple(min(255, c + 20) for c in fc_bg) if hover else fc_bg
        pygame.draw.rect(surface, actual_bg, self._follow_btn_rect, border_radius=4)
        pygame.draw.rect(surface, fc_border, self._follow_btn_rect, 1, border_radius=4)
        surface.blit(follow_text, (follow_x + 8, follow_y + 3))
        right_x = follow_x - 1

        # Botón [<] (anterior)
        prev_rect = self._draw_small_button(
            surface, right_x - 22, follow_y, "<", mouse_pos,
            bg=fc_bg, border=fc_border, text_color=(200, 220, 200),
        )
        self._follow_prev_btn_rect = prev_rect
        right_x = prev_rect.x - 6

        # Botón "Ir a dia (G)"
        goto_text = self._font.render("Ir a dia (G)", True, (255, 255, 255))
        goto_w = goto_text.get_width() + 16
        goto_x = right_x - goto_w
        goto_y = 5
        self._goto_day_btn_rect = pygame.Rect(goto_x, goto_y, goto_w, btn_h)
        hover = self._goto_day_btn_rect.collidepoint(mouse_pos)
        goto_bg = (60, 70, 100) if hover else (40, 50, 75)
        goto_border = (90, 110, 170)
        pygame.draw.rect(surface, goto_bg, self._goto_day_btn_rect, border_radius=4)
        pygame.draw.rect(surface, goto_border, self._goto_day_btn_rect, 1, border_radius=4)
        surface.blit(goto_text, (goto_x + 8, goto_y + 3))

    def _draw_small_button(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        label: str,
        mouse_pos: tuple[int, int],
        bg: tuple[int, int, int] = (40, 40, 55),
        border: tuple[int, int, int] = (70, 70, 90),
        text_color: tuple[int, int, int] = (150, 150, 170),
    ) -> pygame.Rect:
        """Dibuja un botón pequeño y devuelve su rect."""
        if not self._font_small:
            return pygame.Rect(x, y, 0, 0)
        rendered = self._font_small.render(label, True, text_color)
        btn_w = rendered.get_width() + 10
        btn_h = 22
        rect = pygame.Rect(x, y, btn_w, btn_h)
        hover = rect.collidepoint(mouse_pos)
        # Fondo con hover
        actual_bg = tuple(min(255, c + 20) for c in bg) if hover else bg
        pygame.draw.rect(surface, actual_bg, rect, border_radius=3)
        pygame.draw.rect(surface, border, rect, 1, border_radius=3)
        surface.blit(rendered, (x + 5, y + 5))
        return rect

    # ------------------------------------------------------------------
    # Panel de opciones
    # ------------------------------------------------------------------

    def _draw_options_panel(self, surface: pygame.Surface):
        """Dibuja el menú de opciones centrado en pantalla."""
        if not self._font or not self._font_small or not self._font_title:
            return

        mouse_pos = pygame.mouse.get_pos()
        self._option_btn_rects.clear()

        panel_w = 420
        row_h = 28
        padding = 16
        title_h = 35
        panel_h = title_h + padding + len(OPTIONS_PARAMS) * row_h + padding + 20
        panel_x = (surface.get_width() - panel_w) // 2
        panel_y = (surface.get_height() - panel_h) // 2

        self._options_panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)

        # Overlay oscuro detrás
        overlay = pygame.Surface(surface.get_size())
        overlay.fill((0, 0, 0))
        overlay.set_alpha(100)
        surface.blit(overlay, (0, 0))

        # Fondo del panel
        pygame.draw.rect(surface, (25, 25, 40), self._options_panel_rect, border_radius=8)
        pygame.draw.rect(surface, (70, 100, 160), self._options_panel_rect, 2, border_radius=8)

        # Título
        title = self._font_title.render("Opciones de Simulacion", True, (180, 200, 255))
        surface.blit(title, (panel_x + (panel_w - title.get_width()) // 2, panel_y + 10))

        # Separador
        sep_y = panel_y + title_h
        pygame.draw.line(
            surface, (60, 70, 100),
            (panel_x + 12, sep_y), (panel_x + panel_w - 12, sep_y),
        )

        # Parámetros
        y = sep_y + 10
        label_w = 190
        val_w = 70

        for attr, label, p_min, p_max, step, fmt in OPTIONS_PARAMS:
            current_val = getattr(self._config, attr)
            row_x = panel_x + padding

            # Label
            rendered = self._font.render(label, True, (180, 180, 200))
            surface.blit(rendered, (row_x, y + 5))

            # Botón [-]
            btn_x = row_x + label_w
            minus_rect = self._draw_option_button(
                surface, btn_x, y + 1, "-", mouse_pos,
                enabled=current_val > p_min,
            )
            self._option_btn_rects.append((minus_rect, attr, -step))

            # Valor
            val_text = fmt.format(current_val)
            val_rendered = self._font.render(val_text, True, (220, 220, 240))
            val_x = btn_x + minus_rect.width + 6
            # Centrar valor en el espacio
            val_offset = (val_w - val_rendered.get_width()) // 2
            surface.blit(val_rendered, (val_x + val_offset, y + 5))

            # Botón [+]
            plus_x = val_x + val_w + 6
            plus_rect = self._draw_option_button(
                surface, plus_x, y + 1, "+", mouse_pos,
                enabled=current_val < p_max,
            )
            self._option_btn_rects.append((plus_rect, attr, step))

            # Barra visual de rango
            bar_x = plus_x + plus_rect.width + 10
            bar_w = panel_x + panel_w - padding - bar_x
            if bar_w > 20:
                bar_y = y + 9
                bar_h = 6
                pygame.draw.rect(surface, (40, 40, 55), (bar_x, bar_y, bar_w, bar_h), border_radius=3)
                fill_ratio = (current_val - p_min) / (p_max - p_min) if p_max > p_min else 0
                fill_w = int(bar_w * max(0, min(1, fill_ratio)))
                if fill_w > 0:
                    pygame.draw.rect(
                        surface, (70, 130, 220),
                        (bar_x, bar_y, fill_w, bar_h), border_radius=3,
                    )

            y += row_h

        # Hint al fondo
        hint = self._font_small.render("Pulsa [O] o [Esc] para cerrar", True, (100, 100, 130))
        surface.blit(hint, (panel_x + (panel_w - hint.get_width()) // 2, y + 5))

    def _draw_option_button(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        label: str,
        mouse_pos: tuple[int, int],
        enabled: bool = True,
    ) -> pygame.Rect:
        """Dibuja un botón +/- para opciones."""
        if not self._font:
            return pygame.Rect(x, y, 0, 0)
        btn_w = 26
        btn_h = 24
        rect = pygame.Rect(x, y, btn_w, btn_h)
        hover = rect.collidepoint(mouse_pos) and enabled

        if not enabled:
            bg = (30, 30, 40)
            border = (50, 50, 60)
            text_color = (70, 70, 80)
        elif hover:
            bg = (60, 80, 120)
            border = (90, 140, 220)
            text_color = (200, 220, 255)
        else:
            bg = (45, 50, 70)
            border = (70, 80, 110)
            text_color = (170, 180, 210)

        pygame.draw.rect(surface, bg, rect, border_radius=4)
        pygame.draw.rect(surface, border, rect, 1, border_radius=4)
        rendered = self._font.render(label, True, text_color)
        surface.blit(
            rendered,
            (x + (btn_w - rendered.get_width()) // 2, y + (btn_h - rendered.get_height()) // 2),
        )
        return rect

    # ------------------------------------------------------------------
    # Diálogo "Ir a día"
    # ------------------------------------------------------------------

    def _draw_goto_day_dialog(self, surface: pygame.Surface, current_tick: int):
        """Dibuja el diálogo para ir a un día específico."""
        if not self._font or not self._font_small or not self._font_title:
            return

        mouse_pos = pygame.mouse.get_pos()
        current_day = current_tick // 86400

        panel_w = 320
        panel_h = 160
        panel_x = (surface.get_width() - panel_w) // 2
        panel_y = (surface.get_height() - panel_h) // 2

        self._goto_day_panel_rect = pygame.Rect(panel_x, panel_y, panel_w, panel_h)

        # Overlay oscuro
        overlay = pygame.Surface(surface.get_size())
        overlay.fill((0, 0, 0))
        overlay.set_alpha(120)
        surface.blit(overlay, (0, 0))

        # Fondo del panel
        pygame.draw.rect(surface, (25, 25, 40), self._goto_day_panel_rect, border_radius=8)
        pygame.draw.rect(surface, (70, 100, 170), self._goto_day_panel_rect, 2, border_radius=8)

        x = panel_x + 16
        y = panel_y + 14

        # Título
        title = self._font_title.render("Ir a dia", True, (180, 200, 255))
        surface.blit(title, (panel_x + (panel_w - title.get_width()) // 2, y))
        y += 28

        # Día actual
        info = self._font_small.render(f"Dia actual: {current_day}", True, (140, 140, 160))
        surface.blit(info, (x, y))
        y += 22

        # Campo de entrada
        label = self._font.render("Dia destino:", True, (180, 180, 200))
        surface.blit(label, (x, y + 2))

        input_x = x + label.get_width() + 10
        input_w = 100
        input_h = 24
        input_rect = pygame.Rect(input_x, y, input_w, input_h)
        pygame.draw.rect(surface, (15, 15, 25), input_rect, border_radius=4)
        pygame.draw.rect(surface, (100, 120, 180), input_rect, 1, border_radius=4)

        # Texto del input (o placeholder)
        if self._goto_day_input:
            input_text = self._font.render(self._goto_day_input, True, (220, 220, 240))
        else:
            input_text = self._font.render("_", True, (80, 80, 100))
        surface.blit(input_text, (input_x + 6, y + 4))

        # Cursor parpadeante
        if self._goto_day_input:
            cursor_x = input_x + 6 + input_text.get_width() + 2
            if (pygame.time.get_ticks() // 500) % 2 == 0:
                pygame.draw.line(surface, (180, 200, 255), (cursor_x, y + 4), (cursor_x, y + 18))

        y += 32

        # Botón "Ir"
        go_text = self._font.render("Avanzar", True, (255, 255, 255))
        go_w = go_text.get_width() + 24
        go_h = 26
        go_x = panel_x + (panel_w - go_w) // 2
        self._goto_day_go_rect = pygame.Rect(go_x, y, go_w, go_h)
        hover = self._goto_day_go_rect.collidepoint(mouse_pos)
        has_valid_input = bool(self._goto_day_input) and int(self._goto_day_input) > current_day
        if has_valid_input:
            go_bg = (50, 100, 60) if not hover else (70, 130, 80)
            go_border = (80, 180, 100)
        else:
            go_bg = (35, 35, 45)
            go_border = (60, 60, 75)
        pygame.draw.rect(surface, go_bg, self._goto_day_go_rect, border_radius=5)
        pygame.draw.rect(surface, go_border, self._goto_day_go_rect, 1, border_radius=5)
        text_color = (220, 240, 220) if has_valid_input else (80, 80, 90)
        go_rendered = self._font.render("Avanzar", True, text_color)
        surface.blit(go_rendered, (go_x + 12, y + 5))

        # Hint
        hint = self._font_small.render("Escribe el dia y pulsa Enter  |  Esc: cancelar", True, (90, 90, 110))
        surface.blit(hint, (panel_x + (panel_w - hint.get_width()) // 2, panel_y + panel_h - 20))

    def _draw_fast_forward_overlay(self, surface: pygame.Surface, current_tick: int):
        """Dibuja el overlay de progreso durante el avance rápido."""
        if not self._font or not self._font_small or not self._font_title:
            return

        # Overlay semitransparente
        overlay = pygame.Surface(surface.get_size())
        overlay.fill((0, 0, 10))
        overlay.set_alpha(160)
        surface.blit(overlay, (0, 0))

        cx = surface.get_width() // 2
        cy = surface.get_height() // 2

        # Progreso
        total = max(1, self.fast_forward_target_tick - self.fast_forward_start_tick)
        done = current_tick - self.fast_forward_start_tick
        progress = min(1.0, done / total)

        target_day = self.fast_forward_target_tick // 86400
        current_day = current_tick // 86400

        # Título
        title = self._font_title.render(f"Avanzando al dia {target_day}...", True, (180, 200, 255))
        surface.blit(title, (cx - title.get_width() // 2, cy - 40))

        # Info día actual
        info = self._font.render(f"Dia actual: {current_day}", True, (160, 170, 200))
        surface.blit(info, (cx - info.get_width() // 2, cy - 15))

        # Barra de progreso
        bar_w = 300
        bar_h = 16
        bar_x = cx - bar_w // 2
        bar_y = cy + 10
        pygame.draw.rect(surface, (30, 30, 45), (bar_x, bar_y, bar_w, bar_h), border_radius=6)
        fill_w = int(bar_w * progress)
        if fill_w > 0:
            pygame.draw.rect(surface, (60, 140, 220), (bar_x, bar_y, fill_w, bar_h), border_radius=6)
        pygame.draw.rect(surface, (80, 110, 170), (bar_x, bar_y, bar_w, bar_h), 1, border_radius=6)

        # Porcentaje
        pct = self._font.render(f"{progress * 100:.0f}%", True, (220, 230, 255))
        surface.blit(pct, (cx - pct.get_width() // 2, bar_y + bar_h + 6))

        # Hint
        hint = self._font_small.render("Esc: cancelar avance", True, (120, 120, 150))
        surface.blit(hint, (cx - hint.get_width() // 2, bar_y + bar_h + 28))

    # ------------------------------------------------------------------
    # Panel de individuo
    # ------------------------------------------------------------------

    def _draw_individual_panel(
        self,
        surface: pygame.Surface,
        individual: Individual,
        tick: int,
    ):
        """Panel derecho con estadísticas del individuo seleccionado."""
        panel_w = 280
        panel_h = surface.get_height() - 40
        panel_x = surface.get_width() - panel_w - 5
        panel_y = 38

        # Fondo
        panel = pygame.Surface((panel_w, panel_h))
        panel.fill((15, 15, 25))
        panel.set_alpha(220)
        surface.blit(panel, (panel_x, panel_y))

        if not self._font or not self._font_small or not self._font_title:
            return

        x = panel_x + 8
        y = panel_y + 8

        # Título
        is_imm = isinstance(individual, Immortal)
        title = f"{'[INMORTAL] ' if is_imm else ''}{individual.id}"
        rendered = self._font_title.render(title, True, (255, 220, 100) if is_imm else (220, 220, 255))
        surface.blit(rendered, (x, y))
        y += 22

        # Info básica
        info_lines = [
            f"Sexo: {individual.sex.value}  |  Tribu: {individual.tribe_id}",
            f"Etapa: {individual.life_stage.name}",
            f"Progreso: {individual.get_life_progress(tick)*100:.1f}%",
            f"Pos: ({individual.x:.1f}, {individual.y:.1f})",
        ]
        if is_imm and individual.is_revealed:
            info_lines.append("** REVELADO **")

        for line in info_lines:
            rendered = self._font_small.render(line, True, (180, 180, 200))
            surface.blit(rendered, (x, y))
            y += 14

        y += 5

        # Salud + Temperatura
        self._draw_stat_bar(
            surface, x, y, panel_w - 16,
            "Salud", individual.health, 100, (220, 50, 50),
        )
        y += 14
        temp = individual.body_temperature
        temp_color = (50, 150, 255) if temp < 35 else ((50, 200, 50) if temp < 39 else (255, 80, 50))
        self._draw_stat_bar(
            surface, x, y, panel_w - 16,
            f"Temp {temp:.1f}C", temp, 45, temp_color,
        )
        y += 14

        # Rol actual
        role_str = individual.current_role or "Ninguno"
        mourning = " [DUELO]" if individual.mourning_target_id else ""
        rendered = self._font_small.render(f"Rol: {role_str}{mourning}", True, (180, 180, 200))
        surface.blit(rendered, (x, y))
        y += 16

        # Necesidades básicas (5)
        rendered = self._font.render("Necesidades Basicas", True, (100, 200, 255))
        surface.blit(rendered, (x, y))
        y += 16
        need_names = ["Hambre", "Suenio", "Reprod.", "Social", "Sed"]
        need_colors = [(200, 50, 50), (80, 80, 220), (220, 100, 200), (50, 200, 150), (50, 180, 220)]
        for i in range(5):
            self._draw_stat_bar(
                surface, x, y, panel_w - 16,
                need_names[i], individual.needs[i], 100, need_colors[i],
            )
            y += 14

        y += 3

        # Personalidad (compacta)
        rendered = self._font_small.render("Personalidad", True, (255, 200, 100))
        surface.blit(rendered, (x, y))
        y += 14
        p_names = ["Curios.", "Agresiv.", "Social.", "Coraje", "Indust."]
        p_vals = [
            individual.personality_curiosity, individual.personality_aggression,
            individual.personality_sociability, individual.personality_courage,
            individual.personality_industriousness,
        ]
        for name, val in zip(p_names, p_vals):
            self._draw_stat_bar(surface, x, y, panel_w - 16, name, val, 100, (200, 180, 100))
            y += 12

        y += 3

        # Emociones (compacta)
        rendered = self._font_small.render("Emociones", True, (255, 150, 200))
        surface.blit(rendered, (x, y))
        y += 14
        e_names = ["Felicid.", "Miedo", "Enojo", "Tristeza", "Curios.", "Content."]
        e_vals = [
            individual.emotion_happiness, individual.emotion_fear,
            individual.emotion_anger, individual.emotion_sadness,
            individual.emotion_curiosity, individual.emotion_contentment,
        ]
        for name, val in zip(e_names, e_vals):
            self._draw_stat_bar(surface, x, y, panel_w - 16, name, val, 100, (200, 130, 180))
            y += 12

        y += 5

        # Rasgos Geneticos
        rendered = self._font_small.render("Rasgos Geneticos", True, (255, 180, 100))
        surface.blit(rendered, (x, y))
        y += 14
        for i in range(NUM_PRIMORDIAL_ELEMENTS):
            self._draw_stat_bar(
                surface, x, y, panel_w - 16,
                GENETIC_TRAIT_NAMES[i], individual.primordial_elements[i], 100, (200, 160, 80),
            )
            y += 12

        y += 5

        # Habilidades
        rendered = self._font_small.render("Habilidades", True, (180, 255, 100))
        surface.blit(rendered, (x, y))
        y += 14
        max_faculties = min(NUM_FACULTIES, (panel_h - (y - panel_y) - 30) // 12)
        for i in range(max_faculties):
            self._draw_stat_bar(
                surface, x, y, panel_w - 16,
                FACULTY_NAMES[i], individual.faculties[i], 100, (120, 200, 80),
                label_w=75,
            )
            y += 12

        if max_faculties < NUM_FACULTIES:
            remaining = NUM_FACULTIES - max_faculties
            rendered = self._font_small.render(f"(+{remaining} mas...)", True, (120, 120, 140))
            surface.blit(rendered, (x, y))

    # ------------------------------------------------------------------
    # Panel de edificio
    # ------------------------------------------------------------------

    def _draw_building_panel(
        self,
        surface: pygame.Surface,
        building: Building,
        tribes: dict[int, Tribe],
    ):
        """Panel derecho con información del edificio seleccionado."""
        panel_w = 260
        is_storage = building.building_type == BuildingType.STORAGE
        is_farm = building.building_type == BuildingType.FARM
        panel_h = 320 if is_farm else (250 if is_storage else 220)
        panel_x = surface.get_width() - panel_w - 5
        panel_y = 38

        # Fondo
        panel = pygame.Surface((panel_w, panel_h))
        panel.fill((15, 15, 25))
        panel.set_alpha(220)
        surface.blit(panel, (panel_x, panel_y))

        if not self._font or not self._font_small or not self._font_title:
            return

        x = panel_x + 8
        y = panel_y + 8

        bdef = building.definition
        tribe = tribes.get(building.tribe_id)
        tribe_name = tribe.name if tribe else f"Tribu {building.tribe_id}"

        # Título: nombre del edificio
        title_color = (220, 190, 120) if building.completed else (200, 180, 100)
        rendered = self._font_title.render(bdef["name"], True, title_color)
        surface.blit(rendered, (x, y))
        y += 22

        # Estado
        if building.completed:
            status = "Completado"
            status_color = (100, 220, 100)
        else:
            status = "En construccion"
            status_color = (220, 180, 60)
        rendered = self._font.render(status, True, status_color)
        surface.blit(rendered, (x, y))
        y += 18

        # Info
        info_lines = [
            (f"Tribu: {tribe_name}", (180, 180, 200)),
            (f"Pos: ({building.x}, {building.y})", (150, 150, 170)),
        ]
        for text, color in info_lines:
            rendered = self._font_small.render(text, True, color)
            surface.blit(rendered, (x, y))
            y += 14

        y += 6

        # Barra de progreso
        rendered = self._font_small.render("Progreso", True, (100, 200, 255))
        surface.blit(rendered, (x, y))
        y += 14
        bar_w = panel_w - 16 - 50
        bar_h = 10
        bar_x = x
        # Fondo
        pygame.draw.rect(surface, (40, 40, 55), (bar_x, y, bar_w, bar_h), border_radius=3)
        # Relleno
        fill = building.build_progress / 100.0
        fill_w = int(bar_w * fill)
        if fill_w > 0:
            fill_color = (80, 200, 80) if building.completed else (200, 180, 50)
            pygame.draw.rect(surface, fill_color, (bar_x, y, fill_w, bar_h), border_radius=3)
        # Texto %
        pct = self._font_small.render(f"{building.build_progress:.1f}%", True, (220, 220, 240))
        surface.blit(pct, (bar_x + bar_w + 6, y - 1))
        y += 18

        # Barra de salud
        rendered = self._font_small.render("Salud", True, (100, 200, 255))
        surface.blit(rendered, (x, y))
        y += 14
        max_hp = bdef["max_health"]
        hp_ratio = building.health / max_hp if max_hp > 0 else 0
        pygame.draw.rect(surface, (40, 40, 55), (bar_x, y, bar_w, bar_h), border_radius=3)
        hp_w = int(bar_w * hp_ratio)
        if hp_w > 0:
            if hp_ratio > 0.5:
                hp_color = (80, 200, 80)
            elif hp_ratio > 0.25:
                hp_color = (220, 180, 50)
            else:
                hp_color = (220, 60, 60)
            pygame.draw.rect(surface, hp_color, (bar_x, y, hp_w, bar_h), border_radius=3)
        hp_text = self._font_small.render(f"{building.health:.0f}/{max_hp}", True, (220, 220, 240))
        surface.blit(hp_text, (bar_x + bar_w + 6, y - 1))
        y += 18

        # Características
        rendered = self._font_small.render("Caracteristicas", True, (100, 200, 255))
        surface.blit(rendered, (x, y))
        y += 14

        details = [
            f"Altura: {bdef['height']:.1f}",
            f"Coste recursos: {bdef['resource_cost']:.0f}",
            f"Facultad min: {bdef['min_faculty_avg']:.0f}",
            f"Ticks construir: {bdef['build_ticks']:,}",
        ]
        for detail in details:
            rendered = self._font_small.render(detail, True, (160, 160, 180))
            surface.blit(rendered, (x, y))
            y += 13

        # Barra de comida almacenada (solo STORAGE)
        if is_storage and building.completed:
            y += 4
            rendered = self._font_small.render("Comida almacenada", True, (220, 180, 60))
            surface.blit(rendered, (x, y))
            y += 14
            max_cap = 300.0  # storage_max_capacity
            food_ratio = building.food_stored / max_cap if max_cap > 0 else 0
            pygame.draw.rect(surface, (40, 40, 55), (bar_x, y, bar_w, bar_h), border_radius=3)
            food_w = int(bar_w * min(1.0, food_ratio))
            if food_w > 0:
                pygame.draw.rect(surface, (220, 180, 50), (bar_x, y, food_w, bar_h), border_radius=3)
            food_text = self._font_small.render(
                f"{building.food_stored:.0f} / {max_cap:.0f}", True, (220, 220, 240),
            )
            surface.blit(food_text, (bar_x + bar_w + 6, y - 1))
            y += 18

        # Info adicional para huertos (FARM)
        if building.building_type == BuildingType.FARM and building.completed and self.crop_plots:
            y += 6
            farm_plots = [
                p for p in self.crop_plots
                if p.farm_x == building.x and p.farm_y == building.y
            ]
            if farm_plots:
                from src.core.config import CropStage
                rendered = self._font_small.render("Parcelas de cultivo", True, (100, 200, 100))
                surface.blit(rendered, (x, y))
                y += 14
                stage_names = {0: "Vacia", 1: "Sembrada", 2: "Creciendo", 3: "Madura"}
                stages_count = {}
                total_soil = 0.0
                total_water = 0.0
                total_pests = 0.0
                for p in farm_plots:
                    sname = stage_names.get(p.growth_stage, "?")
                    stages_count[sname] = stages_count.get(sname, 0) + 1
                    total_soil += p.soil_quality
                    total_water += p.water_level
                    total_pests += p.pest_level
                n = len(farm_plots)
                for sname, count in stages_count.items():
                    rendered = self._font_small.render(f"  {sname}: {count}", True, (160, 180, 140))
                    surface.blit(rendered, (x, y))
                    y += 12
                rendered = self._font_small.render(
                    f"  Suelo: {total_soil/n:.0f}  Agua: {total_water/n:.0f}",
                    True, (140, 160, 180),
                )
                surface.blit(rendered, (x, y))
                y += 12
                if total_pests / n > 10:
                    rendered = self._font_small.render(
                        f"  Plagas: {total_pests/n:.0f}%", True, (220, 100, 100),
                    )
                    surface.blit(rendered, (x, y))

    # ------------------------------------------------------------------
    # Panel de animal
    # ------------------------------------------------------------------

    def _draw_animal_panel(self, surface: pygame.Surface, animal: Animal):
        """Panel derecho con información del animal seleccionado."""
        panel_w = 260
        panel_h = 280
        panel_x = surface.get_width() - panel_w - 5
        panel_y = 38

        bg = pygame.Surface((panel_w, panel_h))
        bg.fill((15, 15, 25))
        bg.set_alpha(220)
        surface.blit(bg, (panel_x, panel_y))

        if not self._font or not self._font_small or not self._font_title:
            return

        x = panel_x + 8
        y = panel_y + 8

        adef = ANIMAL_DEFS.get(animal.animal_type, {})
        name = adef.get("name", f"Animal {animal.animal_id}")
        category = adef.get("category", AnimalCategory.PREY)

        cat_names = {
            AnimalCategory.PREY: ("Presa", (100, 200, 100)),
            AnimalCategory.PREDATOR: ("Depredador", (220, 80, 80)),
            AnimalCategory.DOMESTIC: ("Domestico", (100, 180, 220)),
        }
        cat_label, cat_color = cat_names.get(category, ("?", (180, 180, 180)))

        # Título
        rendered = self._font_title.render(name, True, cat_color)
        surface.blit(rendered, (x, y))
        y += 22

        # Categoría
        rendered = self._font_small.render(f"Categoria: {cat_label}", True, cat_color)
        surface.blit(rendered, (x, y))
        y += 16

        # Info
        info = [
            (f"Pos: ({animal.x:.1f}, {animal.y:.1f})", (150, 150, 170)),
            (f"Velocidad: {adef.get('speed', 0):.3f}", (150, 150, 170)),
            (f"Valor comida: +{adef.get('hunger_value', 0):.0f}", (200, 180, 100)),
            (f"Peligro: {adef.get('danger_level', 0)}", (180, 150, 150)),
            (f"Daño ataque: {adef.get('attack_damage', 0)}", (180, 150, 150)),
            (f"Piel: {adef.get('hide_yield', 0)} unid.", (180, 160, 120)),
        ]
        for text, color in info:
            rendered = self._font_small.render(text, True, color)
            surface.blit(rendered, (x, y))
            y += 14

        y += 4

        # Salud
        max_hp = adef.get("health", 50.0)
        hp = animal.health if animal.health >= 0 else max_hp
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Salud", hp, max_hp, (220, 80, 80))
        y += 16

        # Estado
        y += 4
        if animal.is_hibernating:
            state = "Hibernando"
            state_color = (120, 160, 220)
        elif animal.tribe_id >= 0:
            state = f"Domestico (Tribu {animal.tribe_id})"
            state_color = (100, 200, 220)
        else:
            state = "Salvaje"
            state_color = (180, 180, 180)
        rendered = self._font_small.render(f"Estado: {state}", True, state_color)
        surface.blit(rendered, (x, y))
        y += 16

        # Biomas donde habita
        biomes = adef.get("spawn_biomes", set())
        if biomes:
            rendered = self._font_small.render("Habita en:", True, (100, 200, 255))
            surface.blit(rendered, (x, y))
            y += 14
            biome_str = ", ".join(BIOME_NAMES.get(b, "?") for b in biomes)
            rendered = self._font_small.render(f"  {biome_str[:40]}", True, (150, 170, 150))
            surface.blit(rendered, (x, y))

    # ------------------------------------------------------------------
    # Panel de comida
    # ------------------------------------------------------------------

    def _draw_food_panel(self, surface: pygame.Surface, food: FoodItem):
        """Panel derecho con información del alimento seleccionado."""
        panel_w = 240
        panel_h = 140
        panel_x = surface.get_width() - panel_w - 5
        panel_y = 38

        bg = pygame.Surface((panel_w, panel_h))
        bg.fill((15, 15, 25))
        bg.set_alpha(220)
        surface.blit(bg, (panel_x, panel_y))

        if not self._font or not self._font_small or not self._font_title:
            return

        x = panel_x + 8
        y = panel_y + 8

        type_names = {
            "cesta_frutas": ("Cesta de frutas", (200, 180, 80)),
            "seta": ("Seta", (180, 140, 200)),
            "cosecha": ("Cosecha", (100, 200, 100)),
        }
        name, title_color = type_names.get(food.food_type, (food.food_type, (180, 180, 180)))

        # Título
        rendered = self._font_title.render(name, True, title_color)
        surface.blit(rendered, (x, y))
        y += 24

        # Info
        lines = [
            (f"Pos: ({food.x:.1f}, {food.y:.1f})", (150, 150, 170)),
            (f"Valor nutricional: +{food.hunger_value:.0f}", (200, 200, 100)),
        ]
        for text, color in lines:
            rendered = self._font_small.render(text, True, color)
            surface.blit(rendered, (x, y))
            y += 16

        y += 8

        # Barra visual del valor
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Valor", food.hunger_value, 100, (200, 180, 80))

    # ------------------------------------------------------------------
    # Panel de recurso
    # ------------------------------------------------------------------

    def _draw_resource_panel(self, surface: pygame.Surface, resource: ResourceNode):
        """Panel derecho con información del recurso seleccionado."""
        panel_w = 240
        panel_h = 140
        panel_x = surface.get_width() - panel_w - 5
        panel_y = 38

        bg = pygame.Surface((panel_w, panel_h))
        bg.fill((15, 15, 25))
        bg.set_alpha(220)
        surface.blit(bg, (panel_x, panel_y))

        if not self._font or not self._font_small or not self._font_title:
            return

        x = panel_x + 8
        y = panel_y + 8

        res_name = RESOURCE_NAMES.get(resource.resource_type, f"Recurso {resource.resource_type}")
        res_colors = {
            ResourceType.WOOD: (140, 100, 50),
            ResourceType.STONE: (160, 160, 170),
            ResourceType.FIBER: (100, 180, 80),
            ResourceType.CLAY: (180, 120, 70),
            ResourceType.HIDE: (180, 150, 100),
        }
        title_color = res_colors.get(resource.resource_type, (180, 180, 180))

        # Título
        rendered = self._font_title.render(res_name, True, title_color)
        surface.blit(rendered, (x, y))
        y += 24

        # Info
        lines = [
            (f"Pos: ({resource.x:.1f}, {resource.y:.1f})", (150, 150, 170)),
            (f"Cantidad restante: {resource.amount}", (200, 200, 100)),
        ]
        for text, color in lines:
            rendered = self._font_small.render(text, True, color)
            surface.blit(rendered, (x, y))
            y += 16

        y += 8

        # Barra de cantidad
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Cant.", resource.amount, 5, title_color)

    # ------------------------------------------------------------------
    # Panel de parcela de cultivo
    # ------------------------------------------------------------------

    def _draw_crop_plot_panel(self, surface: pygame.Surface, crop_plot):
        """Panel derecho con información de la parcela de cultivo."""
        panel_w = 260
        panel_h = 300
        panel_x = surface.get_width() - panel_w - 5
        panel_y = 38

        bg = pygame.Surface((panel_w, panel_h))
        bg.fill((15, 15, 25))
        bg.set_alpha(220)
        surface.blit(bg, (panel_x, panel_y))

        if not self._font or not self._font_small or not self._font_title:
            return

        x = panel_x + 8
        y = panel_y + 8

        # Título
        rendered = self._font_title.render("Parcela de cultivo", True, (100, 200, 100))
        surface.blit(rendered, (x, y))
        y += 24

        # Tipo de cultivo
        if crop_plot.crop_type is not None:
            cdef = CROP_DEFS.get(crop_plot.crop_type, {})
            crop_name = cdef.get("name", "?")
        else:
            crop_name = "Ninguno"
        rendered = self._font_small.render(f"Cultivo: {crop_name}", True, (200, 200, 100))
        surface.blit(rendered, (x, y))
        y += 16

        # Etapa
        stage_names = {
            CropStage.EMPTY: "Vacia",
            CropStage.SEEDED: "Sembrada",
            CropStage.GROWING: "Creciendo",
            CropStage.MATURE: "Madura",
        }
        stage_colors = {
            CropStage.EMPTY: (120, 120, 140),
            CropStage.SEEDED: (180, 180, 100),
            CropStage.GROWING: (100, 200, 80),
            CropStage.MATURE: (220, 200, 50),
        }
        stage_name = stage_names.get(crop_plot.growth_stage, "?")
        stage_color = stage_colors.get(crop_plot.growth_stage, (180, 180, 180))
        rendered = self._font_small.render(f"Etapa: {stage_name}", True, stage_color)
        surface.blit(rendered, (x, y))
        y += 16

        # Info
        lines = [
            (f"Pos: ({crop_plot.x}, {crop_plot.y})", (150, 150, 170)),
            (f"Huerto: ({crop_plot.farm_x}, {crop_plot.farm_y})", (150, 150, 170)),
            (f"Tribu: {crop_plot.tribe_id}", (150, 150, 170)),
        ]
        for text, color in lines:
            rendered = self._font_small.render(text, True, color)
            surface.blit(rendered, (x, y))
            y += 14

        y += 6

        # Barras
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Progreso", crop_plot.growth_progress, 100, (100, 200, 80))
        y += 16
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Suelo", crop_plot.soil_quality, 100, (140, 120, 80))
        y += 16
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Agua", crop_plot.water_level, 100, (80, 140, 220))
        y += 16

        pest_color = (220, 80, 80) if crop_plot.pest_level > 30 else (180, 160, 100)
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Plagas", crop_plot.pest_level, 100, pest_color)
        y += 18

        # Último cultivo (rotación)
        if crop_plot.last_crop_type is not None:
            ldef = CROP_DEFS.get(crop_plot.last_crop_type, {})
            last_name = ldef.get("name", "?")
            rendered = self._font_small.render(f"Ult. cultivo: {last_name}", True, (140, 140, 160))
            surface.blit(rendered, (x, y))

    # ------------------------------------------------------------------
    # Panel de tile (terreno)
    # ------------------------------------------------------------------

    def _draw_tile_panel(self, surface: pygame.Surface, tile_info: tuple):
        """Panel derecho con información del tile de terreno."""
        tile, tx, ty = tile_info

        panel_w = 260
        panel_h = 280
        panel_x = surface.get_width() - panel_w - 5
        panel_y = 38

        bg = pygame.Surface((panel_w, panel_h))
        bg.fill((15, 15, 25))
        bg.set_alpha(220)
        surface.blit(bg, (panel_x, panel_y))

        if not self._font or not self._font_small or not self._font_title:
            return

        x = panel_x + 8
        y = panel_y + 8

        biome_name = BIOME_NAMES.get(tile.biome, f"Bioma {tile.biome}")
        biome_colors = {
            Biome.FOREST: (60, 160, 60),
            Biome.JUNGLE: (30, 180, 80),
            Biome.DESERT: (220, 200, 100),
            Biome.TUNDRA: (180, 200, 220),
            Biome.PRAIRIE: (160, 200, 80),
            Biome.MOUNTAIN: (160, 150, 140),
            Biome.COAST: (100, 180, 220),
            Biome.SWAMP: (100, 130, 80),
            Biome.RIVER: (60, 120, 220),
            Biome.VOLCANIC: (200, 80, 60),
        }
        title_color = biome_colors.get(tile.biome, (180, 180, 180))

        # Título
        rendered = self._font_title.render(biome_name, True, title_color)
        surface.blit(rendered, (x, y))
        y += 24

        # Posición
        rendered = self._font_small.render(f"Pos: ({tx}, {ty})", True, (150, 150, 170))
        surface.blit(rendered, (x, y))
        y += 16

        # Temperatura
        temp = tile.effective_temperature
        temp_color = (50, 150, 255) if temp < 10 else ((50, 200, 50) if temp < 30 else (255, 120, 50))
        rendered = self._font_small.render(f"Temperatura: {temp:.1f} C", True, temp_color)
        surface.blit(rendered, (x, y))
        y += 16

        # Agua
        water_text = "Si" if tile.has_water else "No"
        water_color = (80, 160, 255) if tile.has_water else (120, 120, 140)
        rendered = self._font_small.render(f"Agua: {water_text}", True, water_color)
        surface.blit(rendered, (x, y))
        y += 16

        # Estado especial
        if tile.is_scorched:
            rendered = self._font_small.render("QUEMADO", True, (255, 100, 50))
            surface.blit(rendered, (x, y))
            y += 14
        if tile.temp_water_ticks > 0:
            rendered = self._font_small.render("INUNDADO", True, (80, 140, 255))
            surface.blit(rendered, (x, y))
            y += 14

        y += 6

        # Barras
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Fertil.", tile.effective_fertility, 100, (100, 200, 80))
        y += 16
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Peligro", tile.effective_danger, 100, (220, 80, 80))
        y += 16
        self._draw_stat_bar(surface, x, y, panel_w - 16, "Recursos", tile.effective_resources, 100, (180, 160, 80))
        y += 16

        if tile.has_water:
            self._draw_stat_bar(surface, x, y, panel_w - 16, "Niv.agua", tile.water_level, 100, (80, 140, 220))

    # ------------------------------------------------------------------
    # Componentes reutilizables
    # ------------------------------------------------------------------

    def _draw_stat_bar(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        width: int,
        label: str,
        value: float,
        max_val: float,
        color: tuple[int, int, int],
        label_w: int = 55,
    ):
        """Dibuja una barra de estadística con etiqueta."""
        if not self._font_small:
            return
        bar_x = x + label_w
        bar_w = width - label_w - 40
        bar_h = 8

        # Label
        rendered = self._font_small.render(label, True, (160, 160, 180))
        surface.blit(rendered, (x, y))

        # Barra de fondo
        pygame.draw.rect(surface, (40, 40, 50), (bar_x, y + 1, bar_w, bar_h))

        # Barra de valor
        fill = max(0, min(1, value / max_val))
        if fill > 0:
            pygame.draw.rect(surface, color, (bar_x, y + 1, int(bar_w * fill), bar_h))

        # Valor numérico
        val_text = self._font_small.render(f"{value:.1f}", True, (180, 180, 200))
        surface.blit(val_text, (bar_x + bar_w + 4, y))

    # ------------------------------------------------------------------
    # Paneles secundarios
    # ------------------------------------------------------------------

    def _draw_log_panel(self, surface: pygame.Surface):
        """Dibuja el panel de logs en la esquina inferior izquierda."""
        if not self._font_small:
            return

        panel_w = 350
        panel_h = 150
        panel_x = 5
        panel_y = surface.get_height() - panel_h - 5

        bg = pygame.Surface((panel_w, panel_h))
        bg.fill((10, 10, 20))
        bg.set_alpha(180)
        surface.blit(bg, (panel_x, panel_y))

        entries = self.event_log.get_recent(10)
        y = panel_y + 5
        for entry in entries:
            color = (150, 150, 170)
            if entry["category"] == "birth":
                color = (100, 255, 100)
            elif entry["category"] == "death":
                color = (255, 100, 100)
            elif entry["category"] == "catastrophe":
                color = (255, 200, 50)
            elif entry["category"] == "revelation":
                color = (255, 215, 0)
            elif entry["category"] == "building":
                color = (180, 140, 80)
            elif entry["category"] == "agriculture":
                color = (100, 200, 80)

            text = f"[{entry['tick']:,}] {entry['message']}"
            rendered = self._font_small.render(text[:55], True, color)
            surface.blit(rendered, (panel_x + 5, y))
            y += 13

    def _draw_log_expanded(self, surface: pygame.Surface):
        """Dibuja el panel de log expandido como overlay completo."""
        if not self._font or not self._font_small or not self._font_title:
            return

        mouse_pos = pygame.mouse.get_pos()
        sw, sh = surface.get_size()
        self._log_filter_rects.clear()

        # Overlay oscuro
        overlay = pygame.Surface((sw, sh))
        overlay.fill((0, 0, 0))
        overlay.set_alpha(160)
        surface.blit(overlay, (0, 0))

        # Panel central
        margin_x = 60
        margin_top = 45
        margin_bottom = 30
        panel_x = margin_x
        panel_y = margin_top
        panel_w = sw - margin_x * 2
        panel_h = sh - margin_top - margin_bottom

        pygame.draw.rect(surface, (15, 15, 28), (panel_x, panel_y, panel_w, panel_h), border_radius=8)
        pygame.draw.rect(surface, (60, 80, 140), (panel_x, panel_y, panel_w, panel_h), 2, border_radius=8)

        # Titulo
        title = self._font_title.render("Registro de Eventos", True, (180, 200, 255))
        surface.blit(title, (panel_x + 12, panel_y + 8))

        # Hint cerrar
        hint = self._font_small.render("[L] o [Esc] cerrar  |  Scroll: desplazar", True, (100, 100, 140))
        surface.blit(hint, (panel_x + panel_w - hint.get_width() - 12, panel_y + 12))

        # Separador
        sep_y = panel_y + 30
        pygame.draw.line(surface, (50, 60, 90), (panel_x + 8, sep_y), (panel_x + panel_w - 8, sep_y))

        # Filtros
        filter_y = sep_y + 6
        filter_x = panel_x + 10
        no_filters = len(self._log_active_filters) == 0

        for cat_key, cat_info in LOG_CATEGORIES.items():
            label = cat_info["label"]
            cat_color = cat_info["color"]

            if cat_key == "all":
                is_active = no_filters
            else:
                is_active = cat_key in self._log_active_filters

            rendered = self._font_small.render(label, True, cat_color if is_active else (80, 80, 100))
            btn_w = rendered.get_width() + 10
            btn_h = 18
            btn_rect = pygame.Rect(filter_x, filter_y, btn_w, btn_h)

            # Fondo
            if is_active:
                bg = (35, 40, 60)
                border = cat_color
            elif btn_rect.collidepoint(mouse_pos):
                bg = (30, 35, 50)
                border = (80, 80, 110)
            else:
                bg = (20, 22, 35)
                border = (50, 50, 65)

            pygame.draw.rect(surface, bg, btn_rect, border_radius=3)
            pygame.draw.rect(surface, border, btn_rect, 1, border_radius=3)
            surface.blit(rendered, (filter_x + 5, filter_y + 2))

            self._log_filter_rects.append((btn_rect, cat_key))
            filter_x += btn_w + 4

        # Area de contenido
        content_y = filter_y + 26
        pygame.draw.line(surface, (40, 45, 70), (panel_x + 8, content_y - 4), (panel_x + panel_w - 8, content_y - 4))
        content_h = panel_y + panel_h - content_y - 8
        line_h = 16
        visible_lines = content_h // line_h

        # Obtener entradas filtradas
        filter_set = self._log_active_filters if self._log_active_filters else None
        entries = self.event_log.get_filtered(filter_set)
        total = len(entries)

        # Limitar scroll
        max_scroll = max(0, total - visible_lines)
        self._log_scroll = min(self._log_scroll, max_scroll)

        # Clip de dibujo
        clip_rect = pygame.Rect(panel_x + 4, content_y, panel_w - 8, content_h)
        old_clip = surface.get_clip()
        surface.set_clip(clip_rect)

        # Dibujar entradas (las más recientes abajo)
        start_idx = max(0, total - visible_lines - self._log_scroll)
        end_idx = total - self._log_scroll
        draw_y = content_y

        for i in range(start_idx, end_idx):
            if i < 0 or i >= total:
                continue
            entry = entries[i]
            cat = entry["category"]
            cat_info = LOG_CATEGORIES.get(cat, LOG_CATEGORIES["all"])
            color = cat_info["color"]

            # Tick
            tick_text = f"[{entry['tick']:>9,}]"
            tick_rendered = self._font_small.render(tick_text, True, (90, 90, 110))
            surface.blit(tick_rendered, (panel_x + 10, draw_y))

            # Categoría (abreviada)
            cat_label = cat_info.get("label", cat)[:8]
            cat_rendered = self._font_small.render(cat_label, True, color)
            surface.blit(cat_rendered, (panel_x + 95, draw_y))

            # Mensaje (sin truncar tanto)
            max_msg_w = panel_w - 200
            msg = entry["message"]
            msg_rendered = self._font_small.render(msg, True, (200, 200, 220))
            if msg_rendered.get_width() > max_msg_w:
                # Truncar con ...
                while msg and self._font_small.render(msg + "...", True, color).get_width() > max_msg_w:
                    msg = msg[:-1]
                msg_rendered = self._font_small.render(msg + "...", True, (200, 200, 220))
            surface.blit(msg_rendered, (panel_x + 175, draw_y))

            draw_y += line_h

        surface.set_clip(old_clip)

        # Indicador de scroll
        if total > visible_lines:
            scrollbar_x = panel_x + panel_w - 12
            scrollbar_h = content_h
            scrollbar_y = content_y

            # Fondo barra
            pygame.draw.rect(surface, (30, 30, 45), (scrollbar_x, scrollbar_y, 6, scrollbar_h), border_radius=3)

            # Thumb
            thumb_h = max(20, int(scrollbar_h * visible_lines / total))
            if max_scroll > 0:
                thumb_pos = int((max_scroll - self._log_scroll) / max_scroll * (scrollbar_h - thumb_h))
            else:
                thumb_pos = 0
            pygame.draw.rect(
                surface, (80, 100, 150),
                (scrollbar_x, scrollbar_y + thumb_pos, 6, thumb_h),
                border_radius=3,
            )

        # Contador de entradas
        count_text = f"{total} eventos" if filter_set is None else f"{total} eventos (filtrado)"
        count_rendered = self._font_small.render(count_text, True, (90, 90, 120))
        surface.blit(count_rendered, (panel_x + 12, panel_y + panel_h - 16))

    def _draw_tribe_summary(self, surface: pygame.Surface, tribes: dict[int, Tribe]):
        """Resumen de tribus en la esquina superior derecha (si no hay panel)."""
        has_selection = (
            self.selected_individual or self.selected_building
            or self.selected_animal or self.selected_food
            or self.selected_resource or self.selected_crop_plot
            or self.selected_tile
        )
        if self.show_panel and has_selection:
            return

        if not self._font_small:
            return

        x = surface.get_width() - 180
        y = 40

        for tid, tribe in tribes.items():
            color = tribe.color
            pygame.draw.rect(surface, color, (x, y, 12, 12))
            ag_str = " [Agri]" if getattr(tribe, "agriculture_discovered", False) else ""
            text = f"{tribe.name}: {tribe.size}{ag_str}"
            rendered = self._font_small.render(text, True, (200, 200, 220))
            surface.blit(rendered, (x + 16, y))
            y += 16

    def _draw_controls_hint(self, surface: pygame.Surface, paused: bool):
        """Dibuja hints de controles en la parte inferior."""
        if not self._font_small:
            return

        controls = "WASD:Mover  Scroll:Zoom  Click:Seleccionar  Space:Pausa  F:Seguir  G:Ir a dia  L:Log  O:Opciones  Tab:Panel"
        rendered = self._font_small.render(controls, True, (100, 100, 120))
        y = surface.get_height() - 18
        surface.blit(rendered, (5, y))
