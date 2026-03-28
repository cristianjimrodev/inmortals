"""Sistema de IA: toma de decisiones para cada individuo.

Usa UtilityEngine (Utility AI) para puntuar acciones candidatas y elegir
la de mayor utilidad. Mantiene apply_decision() y movimiento intactos.
"""

from __future__ import annotations

from typing import Optional

import numpy as np

from src.core.config import (
    CropType,
    LifeStage,
    Biome,
    ResourceType,
    STAGE_MODIFIERS,
    BIOME_SPEED_MODIFIER,
    SimConfig,
    NEED_HUNGER,
    NEED_SLEEP,
    NEED_REPRO,
    NEED_SOCIAL,
    NEED_THIRST,
    NUM_TOTAL_NEEDS,
)
from src.entities.individual import Individual
from src.entities.immortal import Immortal
from src.core.world import World
from src.systems.actions import ActionSystem
from src.systems.needs import NeedsSystem
from src.systems.building import BuildingSystem, BuildingType, BUILDING_DEFS
from src.systems.utility import UtilityEngine


class AISystem:
    """Toma de decisiones para cada individuo usando Utility AI."""

    def __init__(
        self,
        config: SimConfig,
        action_system: ActionSystem,
        needs_system: NeedsSystem,
        building_system: BuildingSystem | None = None,
        emotion_system=None,
        agriculture_system=None,
    ):
        self._config = config
        self._actions = action_system
        self._needs = needs_system
        self._building = building_system
        self._emotions = emotion_system
        self._agriculture = agriculture_system
        self._crafting = None  # Set after creation in simulation.py
        self._rng = np.random.default_rng(config.world_seed + 2222)
        # Motor de Utility AI
        self._utility = UtilityEngine(config, seed=config.world_seed + 5555)

    # ------------------------------------------------------------------
    # Decisión principal — delegada a UtilityEngine
    # ------------------------------------------------------------------

    def decide(
        self,
        individual: Individual,
        world: World,
        nearby: list[Individual],
        current_tick: int,
        tribe=None,
        individual_index: dict[str, Individual] | None = None,
    ) -> Optional[dict]:
        """Decide la siguiente acción usando Utility AI (puntuación de candidatos)."""
        return self._utility.decide(
            individual, world, nearby, current_tick,
            tribe=tribe,
            individual_index=individual_index,
            building_system=self._building,
            agriculture_system=self._agriculture,
            crafting_system=self._crafting,
            emotion_system=self._emotions,
        )

    # ------------------------------------------------------------------
    # Debug / inspection
    # ------------------------------------------------------------------

    def enable_debug(self, enabled: bool = True):
        """Enable/disable decision debug context tracking."""
        self._utility._debug_enabled = enabled

    def get_decision_context(self, individual_id: str):
        """Get debug context for an individual's last decision."""
        return self._utility.get_decision_context(individual_id)

    def _wander(self, individual: Individual, world: World, mods: dict | None = None) -> dict:
        """Movimiento exploratorio limitado al radio tribal."""
        pe = individual.primordial_elements
        angle = float(
            (pe[0] - pe[1] + pe[2] * 0.5) * 0.05
            + self._rng.uniform(-1.5, 1.5),
        )
        dx = float(np.cos(angle))
        dy = float(np.sin(angle))
        # Emociones modulan radio de vagabundeo (guardado en decisión para _apply_wander)
        radius_mult = mods["wander_radius_mult"] if mods else 1.0
        return {"type": "wander", "dx": dx, "dy": dy, "radius_mult": radius_mult}

    # ------------------------------------------------------------------
    # Aplicar decisiones
    # ------------------------------------------------------------------

    def apply_decision(
        self,
        individual: Individual,
        decision: dict,
        world: World,
        tribe_center: tuple[float, float],
        current_tick: int,
        individual_index: dict[str, Individual] | None = None,
    ):
        decision_type = decision["type"]

        if decision_type == "move_to_food":
            food = decision["food_item"]
            self._move_towards(individual, food.x, food.y, world)
            # Si llegó al alimento, recogerlo
            if individual.distance_to_pos(food.x, food.y) < 1.2:
                if world.consume_food(food.item_id):
                    # Compartir comida con bebé dependiente si está cerca
                    if individual.dependent_id and individual_index:
                        baby = individual_index.get(individual.dependent_id)
                        if (baby and baby.is_alive
                                and baby.life_stage == LifeStage.GROWTH
                                and individual.distance_to(baby) <= 3.0):
                            # Ambos reciben 60% del valor
                            shared_value = food.hunger_value * 0.6
                            individual.needs[NEED_HUNGER] = min(
                                individual.needs[NEED_HUNGER] + shared_value, 100.0,
                            )
                            baby.needs[NEED_HUNGER] = min(
                                baby.needs[NEED_HUNGER] + shared_value, 100.0,
                            )
                        else:
                            # Bebé lejos: cuidador come todo
                            individual.needs[NEED_HUNGER] = min(
                                individual.needs[NEED_HUNGER] + food.hunger_value, 100.0,
                            )
                    else:
                        individual.needs[NEED_HUNGER] = min(
                            individual.needs[NEED_HUNGER] + food.hunger_value, 100.0,
                        )
                # Emoción: felicidad al encontrar comida
                if self._emotions:
                    self._emotions.on_food_found(individual)
                # Si hambre queda alta, depositar exceso en almacén
                if (individual.needs[NEED_HUNGER] > self._config.storage_deposit_hunger_threshold
                        and self._building):
                    self._try_deposit_excess(individual, food.hunger_value)

        elif decision_type == "hunt_animal":
            animal = decision["animal"]
            self._move_towards(individual, animal.x, animal.y, world)
            # Si llegó al animal, cazarlo
            if individual.distance_to_pos(animal.x, animal.y) < self._config.animal_catch_range:
                if world.remove_animal(animal.animal_id):
                    food_value = animal.hunger_value
                    # Compartir con bebé si aplica
                    if individual.dependent_id and individual_index:
                        baby = individual_index.get(individual.dependent_id)
                        if (baby and baby.is_alive
                                and baby.life_stage == LifeStage.GROWTH
                                and individual.distance_to(baby) <= 3.0):
                            shared = food_value * 0.6
                            individual.needs[NEED_HUNGER] = min(
                                individual.needs[NEED_HUNGER] + shared, 100.0,
                            )
                            baby.needs[NEED_HUNGER] = min(
                                baby.needs[NEED_HUNGER] + shared, 100.0,
                            )
                        else:
                            individual.needs[NEED_HUNGER] = min(
                                individual.needs[NEED_HUNGER] + food_value, 100.0,
                            )
                    else:
                        individual.needs[NEED_HUNGER] = min(
                            individual.needs[NEED_HUNGER] + food_value, 100.0,
                        )
                    if self._emotions:
                        self._emotions.on_food_found(individual)
                    # Obtener pieles del animal cazado
                    from src.core.config import ANIMAL_DEFS, ToolType
                    adef = ANIMAL_DEFS.get(animal.animal_type, {})
                    hide_yield = adef.get("hide_yield", 0)
                    if hide_yield > 0:
                        # Cuchillo duplica pieles
                        if self._crafting and self._crafting.has_tool(individual, ToolType.STONE_KNIFE):
                            hide_yield *= self._config.tool_knife_hide_mult
                            self._crafting.use_tool(individual, ToolType.STONE_KNIFE, 1.0)
                        current_hide = individual.inventory_resources.get(int(ResourceType.HIDE), 0)
                        individual.inventory_resources[int(ResourceType.HIDE)] = current_hide + hide_yield
                    # Si hambre queda alta, depositar exceso en almacén
                    if (individual.needs[NEED_HUNGER] > self._config.storage_deposit_hunger_threshold
                            and self._building):
                        self._try_deposit_excess(individual, food_value)

        elif decision_type == "move_to_storage":
            storage = decision["storage"]
            self._move_towards(
                individual, float(storage.x) + 0.5, float(storage.y) + 0.5, world,
            )

        elif decision_type == "withdraw_food":
            storage = decision["storage"]
            if self._building:
                # Retirar lo necesario para llenar hambre
                needed = 100.0 - individual.needs[NEED_HUNGER]
                withdrawn = self._building.withdraw_food(storage, min(needed, 50.0))
                if withdrawn > 0:
                    individual.needs[NEED_HUNGER] = min(
                        individual.needs[NEED_HUNGER] + withdrawn, 100.0,
                    )
                    if self._emotions:
                        self._emotions.on_food_found(individual)

        elif decision_type == "move_to_water":
            self._move_towards(
                individual, decision["target_x"], decision["target_y"], world,
            )
            # Si llegó al agua, beber
            if individual.distance_to_pos(decision["target_x"], decision["target_y"]) < self._config.water_drink_range:
                individual.needs[NEED_THIRST] = min(
                    individual.needs[NEED_THIRST] + self._config.thirst_drink_amount, 100.0,
                )

        elif decision_type == "drink_water":
            individual.needs[NEED_THIRST] = min(
                individual.needs[NEED_THIRST] + self._config.thirst_drink_amount, 100.0,
            )

        elif decision_type == "move_to_shelter":
            target = decision["target_pos"]
            self._move_towards(
                individual,
                float(target[0]) + 0.5,
                float(target[1]) + 0.5,
                world,
            )

        elif decision_type == "rest":
            individual.needs[NEED_SLEEP] = min(
                individual.needs[NEED_SLEEP] + 0.1, 100.0,
            )

        elif decision_type == "sleep":
            # Dormir: el individuo entra al edificio y se queda quieto
            building_pos = decision.get("building_pos")
            if building_pos:
                individual.x = float(building_pos[0]) + 0.5
                individual.y = float(building_pos[1]) + 0.5
            individual.current_action_id = -1  # Acción especial: dormir
            individual.action_progress = 999999  # Se despierta al llegar a sueño >= 95
            # Emoción: contento y seguro en refugio
            if self._emotions:
                self._emotions.on_safe_shelter(individual)

        elif decision_type == "move_to_tribe":
            self._move_towards(
                individual, tribe_center[0], tribe_center[1], world,
            )

        elif decision_type == "wander":
            self._apply_wander(individual, decision, world, tribe_center)

        elif decision_type == "execute_action":
            action_id = decision["action_id"]
            target = decision.get("target")
            self._actions.execute_action(individual, action_id, target, world)
            # Emoción: satisfacción al completar acción
            if self._emotions:
                self._emotions.on_action_success(individual)

        elif decision_type == "work_on_building":
            self._apply_work_on_building(individual, decision, world)

        elif decision_type == "start_building":
            self._apply_start_building(individual, decision, world)

        elif decision_type == "protect":
            self._apply_protect(individual, decision, world)

        elif decision_type == "follow_caretaker":
            self._move_towards(
                individual, decision["target_x"], decision["target_y"], world,
            )

        elif decision_type == "wander_near_caretaker":
            self._move_towards(
                individual, decision["target_x"], decision["target_y"], world,
            )

        elif decision_type == "move_to_baby":
            self._move_towards(
                individual, decision["target_x"], decision["target_y"], world,
            )

        elif decision_type in ("farm_harvest", "farm_water", "farm_treat_pests", "farm_plant"):
            self._apply_farming(individual, decision, world, current_tick)

        elif decision_type == "gather_resource":
            self._apply_gather_resource(individual, decision, world)

        elif decision_type == "craft_tool":
            self._apply_craft_tool(individual, decision)

        elif decision_type == "craft_clothing":
            self._apply_craft_clothing(individual, decision)

        elif decision_type == "refuel_campfire":
            # Handled in simulation.py (needs access to tribe)
            pass

        elif decision_type == "move_to_campfire":
            self._move_towards(
                individual, decision["target_x"], decision["target_y"], world,
            )

    def _apply_wander(
        self,
        individual: Individual,
        decision: dict,
        world: World,
        tribe_center: tuple[float, float],
    ):
        """Aplica movimiento de vagabundeo con pull tribal elástico."""
        dx = decision["dx"]
        dy = decision["dy"]

        tc_dx = tribe_center[0] - individual.x
        tc_dy = tribe_center[1] - individual.y
        dist_to_tribe = (tc_dx ** 2 + tc_dy ** 2) ** 0.5

        # Pull tribal elástico (emociones modulan el radio efectivo)
        radius_mult = decision.get("radius_mult", 1.0)
        max_radius = self._config.max_wander_radius * radius_mult
        if dist_to_tribe > max_radius * 0.5:
            pull = min((dist_to_tribe / max_radius) ** 2, 1.0)
        else:
            pull = self._config.tribe_pull_strength * 0.3

        if dist_to_tribe > max_radius:
            pull = 0.9

        # Normalizar dirección tribal
        if dist_to_tribe > 0.1:
            ntc_dx = tc_dx / dist_to_tribe
            ntc_dy = tc_dy / dist_to_tribe
        else:
            ntc_dx, ntc_dy = 0.0, 0.0

        # Mezclar wander con pull tribal
        desired_dx = dx * (1.0 - pull) + ntc_dx * pull
        desired_dy = dy * (1.0 - pull) + ntc_dy * pull

        speed = self._get_movement_speed(individual, world)
        # Wandering uses slow turning for smooth, natural paths
        self._apply_smoothed_movement(
            individual, desired_dx, desired_dy, speed, world, turning_speed=0.12,
        )

    def _apply_work_on_building(
        self, individual: Individual, decision: dict, world: World,
    ):
        """Trabaja en un edificio en construcción.

        Cuando llega al edificio, se marca como ocupado (action_id=-2)
        durante un bloque de ticks para no distraerse cada tick.
        """
        target = decision["target_pos"]
        if individual.distance_to_pos(target[0], target[1]) < 1.5:
            if self._building:
                building = self._building.get_building_at(
                    int(target[0]), int(target[1]),
                )
                if building and not building.completed:
                    # Marcar como ocupado construyendo por un bloque de ticks
                    individual.current_action_id = -2  # Acción especial: construir
                    individual.action_progress = int(self._rng.integers(40, 80))
                    individual.action_target_pos = (float(target[0]), float(target[1]))
        else:
            self._move_towards(
                individual,
                float(target[0]) + 0.5,
                float(target[1]) + 0.5,
                world,
            )

    def _apply_start_building(
        self, individual: Individual, decision: dict, world: World,
    ):
        """Inicia la construcción de un nuevo edificio."""
        btype = decision["building_type"]
        pos = decision["pos"]
        if individual.distance_to_pos(pos[0], pos[1]) < 1.5:
            if self._building and self._building.can_build_at(pos[0], pos[1]):
                bdef = BUILDING_DEFS[btype]
                tile = world.get_tile(pos[0], pos[1])
                if tile and tile.effective_resources >= bdef["resource_cost"]:
                    world.consume_resources(
                        pos[0], pos[1], bdef["resource_cost"],
                    )
                    self._building.start_building(
                        btype, pos[0], pos[1], individual.tribe_id,
                    )
        else:
            self._move_towards(
                individual,
                float(pos[0]) + 0.5,
                float(pos[1]) + 0.5,
                world,
            )

    def _apply_protect(
        self, individual: Individual, decision: dict, world: World,
    ):
        """Protege a un compañero de tribu de una amenaza."""
        target = decision["target"]
        threat = decision["threat"]

        # Moverse entre la amenaza y el compañero
        mid_x = (target.x + threat.x) / 2
        mid_y = (target.y + threat.y) / 2
        self._move_towards(individual, mid_x, mid_y, world)

        # Si está cerca de la amenaza, reforzar vínculo con el protegido
        if individual.distance_to(threat) < 2.0:
            individual.relationships[target.id] = min(
                100.0,
                individual.relationships.get(target.id, 0.0) + 2.0,
            )
            target.relationships[individual.id] = min(
                100.0,
                target.relationships.get(individual.id, 0.0) + 2.0,
            )
            # Relación negativa con la amenaza
            individual.relationships[threat.id] = max(
                -100.0,
                individual.relationships.get(threat.id, 0.0) - 3.0,
            )

    # ------------------------------------------------------------------
    # Agricultura: aplicar decisiones
    # ------------------------------------------------------------------

    def _apply_farming(
        self,
        individual: Individual,
        decision: dict,
        world: World,
        current_tick: int,
    ):
        """Aplica una decisión de agricultura: moverse a parcela y ejecutar tarea."""
        plot = decision["plot"]
        target_x = float(plot.x) + 0.5
        target_y = float(plot.y) + 0.5

        if individual.distance_to_pos(target_x, target_y) < 1.2:
            # Llegó a la parcela: marcar como busy para trabajar
            individual.current_action_id = -3  # Acción especial: agricultura
            individual.action_progress = int(self._rng.integers(20, 40))
            individual.action_target_pos = (float(plot.x), float(plot.y))
            # Guardar tipo de tarea agrícola en un atributo temporal
            individual._farm_task = decision["type"]
            if decision["type"] == "farm_plant":
                individual._farm_crop_type = decision.get("crop_type")
        else:
            self._move_towards(individual, target_x, target_y, world)

    def complete_farm_task(
        self,
        individual: Individual,
        world: World,
        current_tick: int,
    ):
        """Completa una tarea agrícola cuando action_progress llega a 0."""
        if not self._agriculture:
            return

        pos = individual.action_target_pos
        if pos is None:
            return

        plot = self._agriculture._plot_map.get((int(pos[0]), int(pos[1])))
        if plot is None:
            return

        task_type = getattr(individual, "_farm_task", None)
        if task_type == "farm_harvest":
            has_storage = False
            if self._building:
                has_storage = self._building.count_type(
                    individual.tribe_id, BuildingType.STORAGE,
                ) > 0
            self._agriculture.harvest_crop(plot, has_storage, world)
        elif task_type == "farm_water":
            self._agriculture.water_crop(plot, current_tick)
        elif task_type == "farm_treat_pests":
            self._agriculture.treat_pests(plot)
        elif task_type == "farm_plant":
            crop_type = getattr(individual, "_farm_crop_type", CropType.GRANO)
            self._agriculture.plant_crop(plot, crop_type, current_tick)

        # Limpiar atributos temporales
        individual._farm_task = None
        individual._farm_crop_type = None

    # ------------------------------------------------------------------
    # Crafting: aplicar decisiones
    # ------------------------------------------------------------------

    def _apply_gather_resource(
        self, individual: Individual, decision: dict, world: World,
    ):
        """Recolectar un nodo de recursos: moverse y recoger."""
        node = decision["node"]
        if individual.distance_to_pos(node.x, node.y) < 1.2:
            # Recoger recurso
            gathered = world.consume_resource_node(node.node_id, 1)
            if gathered > 0:
                res_type = int(node.resource_type)
                current = individual.inventory_resources.get(res_type, 0)
                individual.inventory_resources[res_type] = current + gathered
        else:
            self._move_towards(individual, node.x, node.y, world)

    def _apply_craft_tool(self, individual: Individual, decision: dict):
        """Inicia fabricación de herramienta (busy action -4)."""
        if not self._crafting:
            return
        tool_type = decision["tool_type"]
        if self._crafting.can_craft_tool(individual, tool_type):
            ticks = self._crafting.start_craft_tool(individual, tool_type)
            individual.current_action_id = -4
            individual.action_progress = ticks
            individual.action_target_pos = None

    def _apply_craft_clothing(self, individual: Individual, decision: dict):
        """Inicia fabricación de vestimenta (busy action -4)."""
        if not self._crafting:
            return
        clothing_type = decision["clothing_type"]
        if self._crafting.can_craft_clothing(individual, clothing_type):
            ticks = self._crafting.start_craft_clothing(individual, clothing_type)
            individual.current_action_id = -4
            individual.action_progress = ticks
            individual.action_target_pos = None

    # ------------------------------------------------------------------
    # Almacenamiento de comida
    # ------------------------------------------------------------------

    def _try_deposit_excess(self, individual: Individual, food_value: float):
        """Si hay un almacén cerca con espacio, deposita parte de la comida recogida."""
        storage = self._building.find_nearest_storage_with_space(
            individual.tribe_id, individual.x, individual.y,
            self._config.storage_max_capacity,
        )
        if storage is None:
            return
        dist = individual.distance_to_pos(float(storage.x) + 0.5, float(storage.y) + 0.5)
        if dist > self._config.storage_deposit_range * 5:
            return  # Almacén demasiado lejos
        # Depositar una fracción del valor (el exceso sobre 80)
        excess = individual.needs[NEED_HUNGER] - self._config.storage_deposit_hunger_threshold
        if excess > 0:
            deposit = min(excess, food_value * 0.5)
            deposited = self._building.deposit_food(
                storage, deposit, self._config.storage_max_capacity,
            )
            individual.needs[NEED_HUNGER] -= deposited

    # ------------------------------------------------------------------
    # Movimiento
    # ------------------------------------------------------------------

    def _move_towards(
        self, individual: Individual, tx: float, ty: float, world: World,
    ):
        dx = tx - individual.x
        dy = ty - individual.y
        dist = max((dx ** 2 + dy ** 2) ** 0.5, 0.01)
        speed = self._get_movement_speed(individual, world)
        if dist < speed:
            # Verificar que el destino sea transitable
            if not world.is_walkable_pos(tx, ty):
                return
            individual.x = tx
            individual.y = ty
        else:
            # Targeted movement uses faster turning for responsiveness
            self._apply_smoothed_movement(
                individual, dx, dy, speed, world, turning_speed=0.25,
            )

    def _apply_smoothed_movement(
        self,
        individual: Individual,
        desired_dx: float,
        desired_dy: float,
        speed: float,
        world: World,
        turning_speed: float = 0.15,
    ):
        """Move individual with heading smoothing for natural trajectories.

        Instead of instantly facing the desired direction, the heading
        is interpolated towards it, producing curved, natural paths.
        """
        # Normalize desired direction
        mag = (desired_dx ** 2 + desired_dy ** 2) ** 0.5
        if mag < 0.001:
            return
        desired_dx /= mag
        desired_dy /= mag

        hx = individual.heading_x
        hy = individual.heading_y

        # If heading is unset (first move), snap to desired direction
        if abs(hx) < 0.001 and abs(hy) < 0.001:
            hx = desired_dx
            hy = desired_dy
        else:
            # Lerp towards desired direction
            hx += (desired_dx - hx) * turning_speed
            hy += (desired_dy - hy) * turning_speed

        # Re-normalize heading
        hmag = (hx ** 2 + hy ** 2) ** 0.5
        if hmag < 0.001:
            return
        hx /= hmag
        hy /= hmag

        # Store the new heading
        individual.heading_x = hx
        individual.heading_y = hy

        # Apply movement along the smoothed heading
        new_x = individual.x + hx * speed
        new_y = individual.y + hy * speed
        clamped_x, clamped_y = world.clamp_position(new_x, new_y)

        # Verificar que el tile destino sea transitable (no agua)
        if not world.is_walkable_pos(clamped_x, clamped_y):
            # Reflejar heading para alejarse del agua
            individual.heading_x = -hx
            individual.heading_y = -hy
            return

        # If clamped (hit boundary), reflect heading away from wall
        if abs(clamped_x - new_x) > 0.001:
            individual.heading_x = -hx
        if abs(clamped_y - new_y) > 0.001:
            individual.heading_y = -hy

        individual.x = clamped_x
        individual.y = clamped_y

    def _get_movement_speed(
        self, individual: Individual, world: World,
    ) -> float:
        base = self._config.base_move_speed
        stage_mod = STAGE_MODIFIERS[individual.life_stage]["movement_speed"]
        tile = world.get_tile_at_pos(individual.x, individual.y)
        biome_mod = BIOME_SPEED_MODIFIER.get(tile.biome, 1.0) if tile else 1.0
        hunger_mod = max(individual.needs[NEED_HUNGER] / 100.0, 0.3)
        sleep_mod = max(individual.needs[NEED_SLEEP] / 100.0, 0.3)
        # Emociones modulan velocidad directamente
        emotion_speed = 1.0
        fear = individual.emotion_fear
        anger = individual.emotion_anger
        sadness = individual.emotion_sadness
        happiness = individual.emotion_happiness
        # Fear alta → más rápido (huida)
        if fear > 65:
            emotion_speed *= 1.15
        # Anger alta → más rápido (agresión)
        if anger > 65:
            emotion_speed *= 1.1
        # Sadness alta → más lento
        if sadness > 65:
            emotion_speed *= 0.85
        # Happiness alta → ligeramente más rápido
        if happiness > 65:
            emotion_speed *= 1.05
        elif happiness < 35:
            emotion_speed *= 0.9
        # Combos extremos
        if fear > 70 and happiness < 35:
            emotion_speed = 1.25  # Pánico
        elif sadness > 70 and happiness < 35:
            emotion_speed = min(emotion_speed, 0.7)  # Depresión
        emotion_speed = max(0.5, min(emotion_speed, 1.5))
        return base * stage_mod * biome_mod * min(hunger_mod, sleep_mod) * emotion_speed
