"""Sistema de tecnología: crafting de herramientas, vestimenta y descubrimiento de fuego."""

from __future__ import annotations

from typing import Optional

import numpy as np

from src.core.config import (
    ResourceType,
    SimConfig,
    ToolType,
    ClothingType,
    TOOL_RECIPES,
    CLOTHING_RECIPES,
)
from src.entities.individual import Individual
from src.entities.tribe import Tribe


class CraftingSystem:
    """Gestiona la fabricación de herramientas y vestimenta."""

    def __init__(self, config: SimConfig):
        self._config = config
        self._rng = np.random.default_rng(config.world_seed + 6666)

    # --- Herramientas ---

    def can_craft_tool(self, individual: Individual, tool_type: ToolType) -> bool:
        """Verifica si un individuo puede fabricar una herramienta."""
        recipe = TOOL_RECIPES.get(tool_type)
        if recipe is None:
            return False

        # Max 2 herramientas
        if len(individual.inventory_tools) >= 2:
            return False

        # Ya tiene una de este tipo?
        for t in individual.inventory_tools:
            if t["type"] == int(tool_type):
                return False

        # Verificar facultades
        avg_faculty = float(np.mean(individual.faculties))
        if avg_faculty < recipe["min_faculty_avg"]:
            return False

        # Verificar recursos
        for res_type, amount in recipe["resources"].items():
            if individual.inventory_resources.get(res_type, 0) < amount:
                return False

        return True

    def start_craft_tool(self, individual: Individual, tool_type: ToolType) -> int:
        """Inicia la fabricación de una herramienta.

        Returns:
            Número de ticks que tarda la acción.
        """
        recipe = TOOL_RECIPES[tool_type]
        individual._craft_target = {"type": "tool", "id": int(tool_type)}
        return recipe["craft_ticks"]

    def complete_craft_tool(self, individual: Individual) -> bool:
        """Completa la fabricación de una herramienta.

        Returns:
            True si se fabricó correctamente.
        """
        if individual._craft_target is None or individual._craft_target["type"] != "tool":
            return False

        tool_type = ToolType(individual._craft_target["id"])
        recipe = TOOL_RECIPES.get(tool_type)
        if recipe is None:
            individual._craft_target = None
            return False

        # Consumir recursos
        for res_type, amount in recipe["resources"].items():
            current = individual.inventory_resources.get(res_type, 0)
            if current < amount:
                individual._craft_target = None
                return False
            individual.inventory_resources[res_type] = current - amount
            # Limpiar entradas a 0
            if individual.inventory_resources[res_type] <= 0:
                del individual.inventory_resources[res_type]

        # Crear herramienta
        individual.inventory_tools.append({
            "type": int(tool_type),
            "durability": recipe["durability"],
        })

        individual._craft_target = None
        return True

    def has_tool(self, individual: Individual, tool_type: ToolType) -> bool:
        """Verifica si un individuo tiene una herramienta de un tipo."""
        for t in individual.inventory_tools:
            if t["type"] == int(tool_type):
                return True
        return False

    def use_tool(self, individual: Individual, tool_type: ToolType, wear: float = 1.0):
        """Desgasta una herramienta al usarla."""
        for t in individual.inventory_tools:
            if t["type"] == int(tool_type):
                t["durability"] -= wear
                if t["durability"] <= 0:
                    individual.inventory_tools.remove(t)
                return

    def get_tool_durability(self, individual: Individual, tool_type: ToolType) -> float:
        """Obtiene la durabilidad de una herramienta."""
        for t in individual.inventory_tools:
            if t["type"] == int(tool_type):
                return t["durability"]
        return 0.0

    # --- Vestimenta ---

    def can_craft_clothing(self, individual: Individual, clothing_type: ClothingType) -> bool:
        """Verifica si un individuo puede fabricar vestimenta."""
        recipe = CLOTHING_RECIPES.get(clothing_type)
        if recipe is None:
            return False

        # Ya tiene vestimenta?
        if individual.equipped_clothing is not None:
            return False

        # Verificar facultades
        avg_faculty = float(np.mean(individual.faculties))
        if avg_faculty < recipe["min_faculty_avg"]:
            return False

        # Verificar que tiene cuchillo (requisito para coser pieles)
        if recipe.get("requires_tool") is not None:
            if not self.has_tool(individual, ToolType(recipe["requires_tool"])):
                return False

        # Verificar recursos
        for res_type, amount in recipe["resources"].items():
            if individual.inventory_resources.get(res_type, 0) < amount:
                return False

        return True

    def start_craft_clothing(self, individual: Individual, clothing_type: ClothingType) -> int:
        """Inicia la fabricación de vestimenta.

        Returns:
            Número de ticks para completar.
        """
        recipe = CLOTHING_RECIPES[clothing_type]
        individual._craft_target = {"type": "clothing", "id": int(clothing_type)}
        return recipe["craft_ticks"]

    def complete_craft_clothing(self, individual: Individual) -> bool:
        """Completa la fabricación de vestimenta.

        Returns:
            True si se fabricó correctamente.
        """
        if individual._craft_target is None or individual._craft_target["type"] != "clothing":
            return False

        clothing_type = ClothingType(individual._craft_target["id"])
        recipe = CLOTHING_RECIPES.get(clothing_type)
        if recipe is None:
            individual._craft_target = None
            return False

        # Consumir recursos
        for res_type, amount in recipe["resources"].items():
            current = individual.inventory_resources.get(res_type, 0)
            if current < amount:
                individual._craft_target = None
                return False
            individual.inventory_resources[res_type] = current - amount
            if individual.inventory_resources[res_type] <= 0:
                del individual.inventory_resources[res_type]

        # Equipar vestimenta
        individual.equipped_clothing = int(clothing_type)
        individual.clothing_durability = recipe["durability"]

        individual._craft_target = None
        return True

    def update_clothing_wear(self, individual: Individual, dt: float = 1.0):
        """Desgasta la vestimenta equipada con el tiempo."""
        if individual.equipped_clothing is not None:
            individual.clothing_durability -= self._config.clothing_durability_decay * dt
            if individual.clothing_durability <= 0:
                individual.equipped_clothing = None
                individual.clothing_durability = 0.0

    def get_clothing_temp_bonus(self, individual: Individual) -> float:
        """Obtiene el bonus de temperatura de la vestimenta equipada."""
        if individual.equipped_clothing is None:
            return 0.0
        clothing_type = ClothingType(individual.equipped_clothing)
        recipe = CLOTHING_RECIPES.get(clothing_type)
        if recipe is None:
            return 0.0
        # Escalar bonus por durabilidad restante
        dur_ratio = individual.clothing_durability / recipe["durability"]
        return recipe["temp_resistance"] * min(dur_ratio, 1.0)

    # --- Fuego ---

    def check_fire_discovery(
        self, tribe: Tribe, members: list[Individual], tick: int,
        buildings: list | None = None,
    ) -> bool:
        """Verifica si una tribu descubre el fuego.

        Requiere: avg faculty >= fire_discovery_threshold.
        Evita colocar la hoguera sobre un edificio existente.
        """
        if tribe.fire_discovered:
            return False

        if not members:
            return False

        avg_faculty = float(np.mean([np.mean(m.faculties) for m in members]))
        if avg_faculty >= self._config.fire_discovery_faculty_threshold:
            tribe.fire_discovered = True
            # Buscar posición libre cerca del centro del territorio
            cx, cy = self._find_clear_campfire_pos(
                tribe.territory_center_x,
                tribe.territory_center_y,
                buildings,
            )
            tribe.campfire_x = cx
            tribe.campfire_y = cy
            tribe.campfire_fuel = 50.0  # Combustible inicial
            return True

        return False

    def _find_clear_campfire_pos(
        self,
        center_x: float,
        center_y: float,
        buildings: list | None,
    ) -> tuple[float, float]:
        """Busca una posición libre de edificios cerca del centro dado."""
        if not buildings:
            return center_x, center_y

        building_tiles: set[tuple[int, int]] = set()
        for b in buildings:
            # Bloquear el tile del edificio y sus adyacentes
            for dy in range(-1, 2):
                for dx in range(-1, 2):
                    building_tiles.add((int(b.x) + dx, int(b.y) + dy))

        ix, iy = int(center_x), int(center_y)
        if (ix, iy) not in building_tiles:
            return center_x, center_y

        # Búsqueda en espiral alrededor del centro
        for radius in range(1, 8):
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    if abs(dx) != radius and abs(dy) != radius:
                        continue
                    nx, ny = ix + dx, iy + dy
                    if (nx, ny) not in building_tiles:
                        return float(nx), float(ny)

        # Fallback: centro original
        return center_x, center_y

    def update_campfire(self, tribe: Tribe, dt: float = 1.0):
        """Actualiza el consumo de combustible de la hoguera."""
        if not tribe.fire_discovered:
            return
        if tribe.campfire_fuel > 0:
            tribe.campfire_fuel = max(
                0.0,
                tribe.campfire_fuel - self._config.fire_fuel_consumption * dt,
            )

    def refuel_campfire(self, tribe: Tribe, individual: Individual) -> bool:
        """Un individuo añade madera a la hoguera.

        Returns:
            True si se añadió combustible.
        """
        wood = individual.inventory_resources.get(int(ResourceType.WOOD), 0)
        if wood <= 0:
            return False

        individual.inventory_resources[int(ResourceType.WOOD)] = wood - 1
        if individual.inventory_resources[int(ResourceType.WOOD)] <= 0:
            del individual.inventory_resources[int(ResourceType.WOOD)]

        tribe.campfire_fuel = min(100.0, tribe.campfire_fuel + 30.0)
        return True

    def is_near_campfire(self, individual: Individual, tribe: Tribe) -> bool:
        """Verifica si un individuo está cerca de la hoguera encendida."""
        if not tribe.fire_discovered or tribe.campfire_fuel <= 0:
            return False
        dist = individual.distance_to_pos(tribe.campfire_x, tribe.campfire_y)
        return dist <= self._config.fire_warmth_radius

    def get_campfire_effects(self, individual: Individual, tribe: Tribe) -> dict:
        """Obtiene los efectos de la hoguera sobre un individuo.

        Returns:
            dict con keys: temp_bonus, food_mult, fear_reduction
        """
        if not self.is_near_campfire(individual, tribe):
            return {"temp_bonus": 0.0, "food_mult": 1.0, "fear_reduction": 0.0}

        return {
            "temp_bonus": self._config.fire_warmth_bonus,
            "food_mult": self._config.fire_cook_food_mult,
            "fear_reduction": self._config.fire_fear_reduction,
        }

    # --- Utilidades ---

    def get_best_tool_to_craft(self, individual: Individual) -> Optional[ToolType]:
        """Determina la mejor herramienta que el individuo puede fabricar."""
        # Prioridad: cuchillo (para pieles) > cesta > hacha > lanza
        priority = [ToolType.STONE_KNIFE, ToolType.GATHERING_BASKET,
                     ToolType.STONE_AXE, ToolType.SPEAR]
        for tt in priority:
            if self.can_craft_tool(individual, tt):
                return tt
        return None

    def get_needed_resource(self, individual: Individual) -> Optional[int]:
        """Determina qué recurso necesita el individuo para crafting.

        Returns:
            ResourceType (int) o None si no necesita nada.
        """
        # Revisar qué herramientas podría fabricar si tuviera recursos
        avg_faculty = float(np.mean(individual.faculties))

        for tool_type, recipe in TOOL_RECIPES.items():
            if avg_faculty < recipe["min_faculty_avg"]:
                continue
            # Ya tiene esta herramienta?
            has_it = any(t["type"] == int(tool_type) for t in individual.inventory_tools)
            if has_it:
                continue
            if len(individual.inventory_tools) >= 2:
                continue
            # Qué recurso le falta?
            for res_type, amount in recipe["resources"].items():
                if individual.inventory_resources.get(res_type, 0) < amount:
                    return res_type

        # Revisar vestimenta
        if individual.equipped_clothing is None:
            for clothing_type, recipe in CLOTHING_RECIPES.items():
                if avg_faculty < recipe["min_faculty_avg"]:
                    continue
                req_tool = recipe.get("requires_tool")
                if req_tool is not None and not self.has_tool(individual, ToolType(req_tool)):
                    continue
                for res_type, amount in recipe["resources"].items():
                    if individual.inventory_resources.get(res_type, 0) < amount:
                        return res_type

        return None

    # --- Compatibilidad con simulation.py (reemplaza TechnologySystem) ---

    def update_tech_levels(self, tribes: dict[int, Tribe]):
        """Actualiza el nivel tecnológico de cada tribu (placeholder)."""
        pass
