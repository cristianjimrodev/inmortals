"""Motor principal de simulación: orquesta todos los sistemas."""

from __future__ import annotations

from typing import Optional

import numpy as np

from src.core.config import (
    Biome,
    LifeStage,
    Precipitation,
    ResourceType,
    Season,
    Sex,
    SimConfig,
    NEED_HUNGER,
    NEED_SLEEP,
    NEED_SOCIAL,
    NEED_THIRST,
    SEASON_TEMPERATURE_MOD,
)
from src.core.world import World
from src.core.time_system import TimeSystem
from src.core.environment import Environment
from src.core.weather import WeatherSystem
from src.core.persistence import Persistence, serialize_simulation_state, deserialize_simulation_state
from src.entities.individual import Individual
from src.entities.immortal import Immortal
from src.entities.tribe import Tribe
from src.entities.genetics import GeneticSystem
from src.systems.needs import NeedsSystem
from src.systems.actions import ActionSystem
from src.systems.lifecycle import LifecycleSystem
from src.systems.ai import AISystem
from src.systems.social import SocialSystem
from src.systems.culture import CultureSystem
from src.systems.technology import CraftingSystem
from src.systems.building import BuildingSystem, BuildingType
from src.systems.emotions import EmotionSystem
from src.systems.memory import MemorySystem
from src.systems.disease import DiseaseSystem
from src.systems.leadership import LeadershipSystem
from src.systems.agriculture import AgricultureSystem
from src.systems.ecology import EcologySystem
from src.systems.domestication import DomesticationSystem
from src.systems.culture_advanced import CultureAdvancedSystem
from src.systems.trade import TradeSystem
from src.rendering.renderer import Renderer
from src.rendering.ui import EventLog


class Simulation:
    """Motor principal que orquesta toda la simulación."""

    def __init__(self, config: SimConfig):
        self.config = config

        # Core
        self.time_system = TimeSystem(config)
        self.world = World(config)
        self.environment = Environment(config)
        self.persistence = Persistence(config)

        # Entidades
        self.genetics = GeneticSystem(config)
        self.individuals: list[Individual] = []
        self.individual_index: dict[str, Individual] = {}
        self.tribes: dict[int, Tribe] = {}
        self.dead_individuals: list[Individual] = []

        # Sistemas
        self.needs_system = NeedsSystem(config)
        self.action_system = ActionSystem(config)
        self.lifecycle_system = LifecycleSystem(config)
        self.social_system = SocialSystem(config, self.genetics)
        self.building_system = BuildingSystem(config)
        self.emotion_system = EmotionSystem(config)
        self.ai_system = AISystem(
            config, self.action_system, self.needs_system, self.building_system,
            self.emotion_system, agriculture_system=None,  # set after agriculture_system created
        )
        self.culture_system = CultureSystem(config)
        self.tech_system = CraftingSystem(config)

        # Nuevos sistemas hiper-realistas
        self.weather_system = WeatherSystem(config)
        self.memory_system = MemorySystem(config)
        self.disease_system = DiseaseSystem(config)
        self.leadership_system = LeadershipSystem(config)
        self.agriculture_system = AgricultureSystem(config)
        self.ecology_system = EcologySystem(config)
        self.domestication_system = DomesticationSystem(config)
        self.culture_advanced = CultureAdvancedSystem(config)
        self.trade_system = TradeSystem(config)

        # Conectar agricultura y crafting al sistema de IA
        self.ai_system._agriculture = self.agriculture_system
        self.ai_system._crafting = self.tech_system

        # Rendering (se inicializa después)
        self.renderer: Optional[Renderer] = None

        # Estado
        self.running = True
        self._sim_rng = np.random.default_rng(config.world_seed + 9999)

    def initialize_new(self):
        """Inicializa una simulación nueva desde cero."""
        # Generar mundo
        self.world.generate(self.genetics.biome_modifiers)

        # Crear tribus
        self._create_initial_tribes()

        # Crear individuos
        self._create_initial_individuals()

        # Spawn inicial de cestas de fruta: cerca de cada tribu + aleatorias por el mapa
        for tribe in self.tribes.values():
            for _ in range(5):
                self.world.spawn_food_near(
                    tribe.territory_center_x, tribe.territory_center_y, radius=15.0,
                )
        for _ in range(15):
            self.world.spawn_food_item()

        # Spawn inicial de setas (distribuidas por el mapa)
        for _ in range(10):
            self.world.spawn_mushroom()

        # Spawn inicial de animales
        for _ in range(self.config.animal_initial_count):
            self.world.spawn_animal()

        # Spawn inicial de depredadores
        for _ in range(self.config.predator_initial_count):
            self.world.spawn_predator()

        # Spawn inicial de recursos recolectables
        for rtype in ResourceType:
            if rtype == ResourceType.HIDE:
                continue  # HIDE se obtiene cazando
            for _ in range(self.config.resource_initial_per_type):
                self.world.spawn_resource(rtype)

    def _create_initial_tribes(self):
        """Crea las 3 tribus iniciales en posiciones separadas."""
        rng = np.random.default_rng(self.config.world_seed + 100)

        # Buscar posiciones iniciales en biomas habitables
        positions = []
        attempts = 0
        while len(positions) < self.config.num_tribes and attempts < 1000:
            x = rng.integers(10, self.config.world_width - 10)
            y = rng.integers(10, self.config.world_height - 10)
            tile = self.world.get_tile(int(x), int(y))
            if tile and tile.biome not in (Biome.RIVER, Biome.VOLCANIC, Biome.MOUNTAIN):
                # Verificar distancia mínima a otras tribus
                min_dist = min(
                    [((x - px)**2 + (y - py)**2)**0.5 for px, py in positions] or [999],
                )
                if min_dist > 20:
                    positions.append((float(x), float(y)))
            attempts += 1

        # Fallback si no encuentra suficientes posiciones
        while len(positions) < self.config.num_tribes:
            sector = len(positions)
            x = self.config.world_width * (0.25 + 0.25 * sector)
            y = self.config.world_height * (0.25 + 0.25 * (sector % 2))
            positions.append((x, y))

        for i in range(self.config.num_tribes):
            color = self.config.tribe_colors[i] if i < len(self.config.tribe_colors) else (200, 200, 200)
            tribe = Tribe(i, color)
            tribe.territory_center_x = positions[i][0]
            tribe.territory_center_y = positions[i][1]
            self.tribes[i] = tribe

            # Colocar punto de reunión ya construido en el centro tribal
            gx, gy = int(positions[i][0]), int(positions[i][1])
            gathering = self.building_system.start_building(
                BuildingType.GATHERING, gx, gy, i,
            )
            gathering.build_progress = 100.01  # Completado (> 100 para no loggear)

    def _create_initial_individuals(self):
        """Crea los 15 individuos iniciales (5 por tribu: 2M + 2F + 1 inmortal).

        Todos nacen en Plenitud (birth_tick negativo para que al tick 0
        estén al 45% de su ciclo vital).
        """
        rng = np.random.default_rng(self.config.world_seed + 200)

        # birth_tick para que al tick 0 estén al 45% de vida (mitad de Plenitud)
        fullness_birth = -int(0.45 * self.config.ticks_per_lifecycle)

        # Sexos forzados: 2 machos + 2 hembras (el inmortal es asexual)
        mortal_sexes = [Sex.MALE, Sex.MALE, Sex.FEMALE, Sex.FEMALE]

        for tribe_id, tribe in self.tribes.items():
            # Determinar cuál será el inmortal (posición aleatoria)
            immortal_idx = rng.integers(0, self.config.individuals_per_tribe)

            mortal_count = 0
            for i in range(self.config.individuals_per_tribe):
                # Posición cerca del centro tribal (evitar agua)
                for _attempt in range(20):
                    x = tribe.territory_center_x + rng.uniform(-5, 5)
                    y = tribe.territory_center_y + rng.uniform(-5, 5)
                    x, y = self.world.clamp_position(x, y)
                    if self.world.is_walkable_pos(x, y):
                        break

                # PE aleatorios
                pe = self.genetics.generate_initial_pe()

                if i == immortal_idx:
                    # Crear inmortal
                    ind_id = f"T{tribe_id}-G0-{len(self.individuals):03d}"
                    individual = Immortal(
                        individual_id=ind_id,
                        tribe_id=tribe_id,
                        birth_tick=fullness_birth,
                        x=x,
                        y=y,
                        primordial_elements=pe,
                        config=self.config,
                    )
                else:
                    # Crear mortal con sexo garantizado (2M + 2F)
                    sex = mortal_sexes[mortal_count]
                    mortal_count += 1
                    ind_id = f"T{tribe_id}-G0-{len(self.individuals):03d}"
                    individual = Individual(
                        individual_id=ind_id,
                        sex=sex,
                        tribe_id=tribe_id,
                        birth_tick=fullness_birth,
                        x=x,
                        y=y,
                        primordial_elements=pe,
                        config=self.config,
                    )

                # Forzar etapa de Plenitud
                individual.life_stage = LifeStage.FULLNESS

                self.individuals.append(individual)
                self.individual_index[individual.id] = individual
                tribe.add_member(individual.id)

        self.social_system.set_initial_id_counter(len(self.individuals))

    def tick(self, dt: float):
        """Ejecuta pasos de simulación para los ticks avanzados."""
        ticks_advanced = self.time_system.advance(dt)
        if ticks_advanced == 0:
            return

        # Procesar cada tick individualmente (máx 200 por frame para no bloquear)
        ticks_to_process = min(ticks_advanced, 200)
        for _ in range(ticks_to_process):
            self.time_system.tick_count += 1
            self._process_one_tick()

    def _process_one_tick(self):
        """Procesa exactamente 1 tick de simulación."""
        tick = self.time_system.tick_count
        season = self.time_system.season

        # Actualizar clima
        self.weather_system.update(tick, season)

        # Actualizar entorno (cada 50 ticks para no sobrecargar)
        if tick % 50 == 0:
            self.environment.update(tick, self.world, season, self.building_system)
            # Actualizar temperaturas del mapa
            season_temp = SEASON_TEMPERATURE_MOD.get(season, 0.0)
            day_temp = self.time_system.day_temperature_mod
            weather_temp = self.weather_system.state.temperature_global_mod
            self.world.update_tile_temperatures(season_temp, day_temp, weather_temp)

        # Agua de lluvia / evaporación (cada 100 ticks)
        if tick % 100 == 0:
            is_heavy = self.weather_system.state.precipitation == Precipitation.HEAVY_RAIN
            self.world.update_water_from_rain(self.weather_system.is_raining(), is_heavy)
            self.world.evaporate_water()

        # Spawn de cestas de fruta (cada 150 ticks, máx 60 cestas)
        # Multiplicadores estacionales por tipo de comida
        season_idx = {Season.SPRING: 0, Season.SUMMER: 1, Season.AUTUMN: 2, Season.WINTER: 3}.get(season, 1)
        cesta_mult = self.config.seasonal_food_cesta.get(season_idx, 1.0)
        seta_mult = self.config.seasonal_food_seta.get(season_idx, 1.0)
        # Reducción por tribus agrícolas
        num_ag_tribes = sum(
            1 for t in self.tribes.values() if t.agriculture_discovered
        )
        ag_reduction = 1.0
        if num_ag_tribes > 0:
            ag_reduction = max(
                0.3, 1.0 - num_ag_tribes * self.config.farm_food_spawn_reduction,
            )
        if tick % 80 == 0 and self.world.count_food_by_type("cesta_frutas") < 120:
            if self._rng_food_check(cesta_mult * ag_reduction):
                self.world.spawn_food_item()

        # Spawn de setas (cada 120 ticks, máx 60 setas)
        if tick % 120 == 0 and self.world.count_food_by_type("seta") < 60:
            if self._rng_food_check(seta_mult * ag_reduction):
                self.world.spawn_mushroom()

        # Animales: spawn periódico y movimiento
        if (tick % self.config.animal_spawn_interval == 0
                and len(self.world.animals) < self.config.animal_max_count):
            self.world.spawn_animal()
        if tick % 2 == 0:  # Movimiento cada 2 ticks
            self.world.update_animals()

        # Recursos recolectables: spawn periódico
        if tick % self.config.resource_spawn_interval == 0:
            for rtype in ResourceType:
                if rtype == ResourceType.HIDE:
                    continue
                if self.world.count_resources_by_type(rtype) < self.config.resource_max_per_type:
                    self.world.spawn_resource(rtype)

        # Depredadores: spawn periódico
        predator_count = sum(
            1 for a in self.world.animals
            if a.animal_type in (3, 4)  # LOBO=3, OSO=4
        )
        if (tick % self.config.predator_spawn_interval == 0
                and predator_count < self.config.predator_max_count):
            self.world.spawn_predator()

        # Ecología: depredadores y presas (cada 2 ticks)
        if tick % 2 == 0:
            alive_for_eco = [ind for ind in self.individuals if ind.is_alive]
            self.ecology_system.update_predators(
                self.world, alive_for_eco, season, tick,
            )
            self.ecology_system.update_prey_behavior(self.world, alive_for_eco)

        # Agricultura: actualizar parcelas (cada 10 ticks)
        if tick % 10 == 0 and self.agriculture_system.crop_plots:
            self.agriculture_system.update(
                tick, season,
                self.weather_system.state.precipitation,
                self.world,
            )

        # Agricultura y fuego: descubrimiento (cada 1000 ticks)
        if tick % 1000 == 0:
            for tribe_id, tribe_obj in self.tribes.items():
                members = [
                    self.individual_index[mid]
                    for mid in tribe_obj.member_ids
                    if mid in self.individual_index and self.individual_index[mid].is_alive
                ]
                if self.agriculture_system.check_agriculture_discovery(tribe_obj, members, tick):
                    self._log_event(
                        tick,
                        f"Tribu {tribe_obj.name}: Descubre la AGRICULTURA!",
                        "agriculture",
                    )
                if self.tech_system.check_fire_discovery(tribe_obj, members, tick, self.building_system.buildings):
                    self._log_event(
                        tick,
                        f"Tribu {tribe_obj.name}: Descubre el FUEGO!",
                        "technology",
                    )
                if self.domestication_system.check_domestication_discovery(tribe_obj, members, tick):
                    self._log_event(
                        tick,
                        f"Tribu {tribe_obj.name}: Descubre la DOMESTICACIÓN!",
                        "domestication",
                    )

        # Recopilar individuos vivos
        alive = [ind for ind in self.individuals if ind.is_alive]

        # Procesar cada individuo
        for individual in alive:
            # Vecinos cercanos
            nearby = self._get_nearby(individual, alive, radius=8.0)

            # 1. Decaimiento de necesidades (con penalización por distancia al campamento)
            tribe = self.tribes.get(individual.tribe_id)
            tribe_cx = tribe.territory_center_x if tribe else individual.x
            tribe_cy = tribe.territory_center_y if tribe else individual.y
            self.needs_system.decay(individual, 1.0, tribe_cx, tribe_cy, self.individual_index)
            self.needs_system.reduce_social_decay(individual, len(nearby), 1.0)

            # 1b. Emociones
            self.emotion_system.update(individual, 1.0)

            # 1c. Temperatura corporal y salud
            tile = self.world.get_tile_at_pos(individual.x, individual.y)
            tile_temp = tile.effective_temperature if tile else 20.0
            in_shelter = False
            shelter = self.building_system.find_nearest_shelter(
                individual.tribe_id, individual.x, individual.y,
            )
            if shelter and individual.distance_to_pos(shelter.x, shelter.y) < 1.2:
                in_shelter = True
            # Bonus de temperatura por vestimenta y hoguera
            clothing_temp_bonus = self.tech_system.get_clothing_temp_bonus(individual)
            campfire_effects = self.tech_system.get_campfire_effects(
                individual, self.tribes.get(individual.tribe_id, tribe),
            )
            effective_tile_temp = tile_temp + clothing_temp_bonus + campfire_effects["temp_bonus"]
            self.needs_system.update_body_temperature(individual, effective_tile_temp, in_shelter)
            self.needs_system.check_temperature_damage(individual)
            self.needs_system.update_health(individual, in_shelter)

            # Desgaste de vestimenta
            self.tech_system.update_clothing_wear(individual)

            # Reducción de miedo por hoguera de noche
            if campfire_effects["fear_reduction"] > 0 and individual.emotion_fear > 50:
                individual.emotion_fear = max(
                    50.0, individual.emotion_fear - campfire_effects["fear_reduction"] * 0.01,
                )

            # 2. Ciclo de vida
            old_stage = individual.life_stage
            self.lifecycle_system.update(individual, tick)

            # Detectar transición GROWTH → MATURATION: independizar bebé
            if (old_stage == LifeStage.GROWTH
                    and individual.life_stage != LifeStage.GROWTH
                    and individual.caretaker_id is not None):
                caretaker = self.individual_index.get(individual.caretaker_id)
                if caretaker and caretaker.dependent_id == individual.id:
                    caretaker.dependent_id = None
                individual.caretaker_id = None
                self._log_event(tick, f"{individual.id} se independiza (fin GROWTH)", "lifecycle")

            # 3. Verificar muerte por necesidades
            if not isinstance(individual, Immortal):
                death_cause = self.needs_system.check_death(individual)
                if death_cause:
                    self._kill_individual(individual, tick, death_cause)
                    continue

            # 4. Verificar muerte natural
            if not individual.is_alive:
                continue

            # 5. Inmortales: aplicar reglas + verificar revelación
            if isinstance(individual, Immortal):
                individual.enforce_immortal_rules()
                if tick % 1000 == 0:
                    tribe_members = [
                        self.individual_index.get(mid)
                        for mid in self.tribes[individual.tribe_id].member_ids
                        if mid in self.individual_index
                    ]
                    tribe_members = [m for m in tribe_members if m is not None]
                    individual.check_revelation(tribe_members, tick)
                    if individual.is_revealed and individual.reveal_tick == tick:
                        self._log_event(tick, f"{individual.id} REVELADO como INMORTAL!", "revelation")

            # 6. Avanzar acción actual (o dormir)
            if individual.is_busy():
                if individual.current_action_id == -1:
                    # Acción especial: dormir — quieto e inactivo hasta recuperarse
                    # Verificar si está cerca de un refugio o punto de reunión
                    shelter = self.building_system.find_nearest_shelter(
                        individual.tribe_id, individual.x, individual.y,
                    )
                    near_shelter = (
                        shelter is not None
                        and individual.distance_to_pos(shelter.x, shelter.y) < 1.2
                    )
                    gathering = self.building_system.find_nearest_gathering(
                        individual.tribe_id, individual.x, individual.y,
                    )
                    near_gathering = (
                        gathering is not None
                        and individual.distance_to_pos(gathering.x, gathering.y) < 1.2
                    )
                    # Recuperación de sueño según lugar de descanso
                    # Dormir en el suelo FUNCIONA (antes era casi nada)
                    if near_shelter:
                        sleep_recovery = self.config.sleep_recovery_shelter
                    elif near_gathering:
                        sleep_recovery = self.config.sleep_recovery_gathering
                    else:
                        sleep_recovery = self.config.sleep_recovery_ground
                    individual.needs[NEED_SLEEP] = min(
                        individual.needs[NEED_SLEEP] + sleep_recovery, 100.0,
                    )
                    # Despertar cuando el sueño esté suficientemente recuperado
                    if individual.needs[NEED_SLEEP] >= 95.0:
                        individual.current_action_id = None
                        individual.action_progress = 0
                elif individual.current_action_id == -2:
                    # Acción especial: construir — avanza el edificio cada tick
                    individual.action_progress -= 1
                    if individual.action_target_pos:
                        bx = int(individual.action_target_pos[0])
                        by = int(individual.action_target_pos[1])
                        building = self.building_system.get_building_at(bx, by)
                        if building and not building.completed:
                            self.building_system.work_on_building(building)
                        else:
                            # Edificio completado o eliminado, dejar de construir
                            individual.action_progress = 0
                    # Interrumpir si hambre o sueño críticos
                    if (individual.needs[NEED_HUNGER] < 40
                            or individual.needs[NEED_SLEEP] < 35):
                        individual.action_progress = 0
                    if individual.action_progress <= 0:
                        individual.current_action_id = None
                        individual.action_progress = 0
                        individual.action_target_pos = None
                elif individual.current_action_id == -3:
                    # Acción especial: agricultura — decrementar progress
                    individual.action_progress -= 1
                    if individual.action_progress <= 0:
                        self.ai_system.complete_farm_task(individual, self.world, tick)
                        individual.current_action_id = None
                        individual.action_progress = 0
                        individual.action_target_pos = None
                elif individual.current_action_id == -4:
                    # Acción especial: fabricación (crafting)
                    individual.action_progress -= 1
                    if individual.action_progress <= 0:
                        if individual._craft_target is not None:
                            craft_type = individual._craft_target.get("type")
                            if craft_type == "tool":
                                if self.tech_system.complete_craft_tool(individual):
                                    from src.core.config import ToolType, TOOL_RECIPES
                                    tt = ToolType(individual.inventory_tools[-1]["type"])
                                    self._log_event(tick, f"{individual.id} fabricó {tt.name}", "technology")
                            elif craft_type == "clothing":
                                if self.tech_system.complete_craft_clothing(individual):
                                    self._log_event(tick, f"{individual.id} fabricó vestimenta", "technology")
                            individual._craft_target = None
                        individual.current_action_id = None
                        individual.action_progress = 0
                        individual.action_target_pos = None
                elif individual.current_action_id == -5:
                    # Acción especial: socializar (recuperación progresiva)
                    target_id = individual._social_target
                    target = self.individual_index.get(target_id) if target_id else None
                    # Interrumpir si el compañero murió, se alejó o está ocupado en otra cosa
                    if (target is None or not target.is_alive
                            or individual.distance_to(target) > 3.0
                            or (target.is_busy() and target.current_action_id != -5)):
                        individual.current_action_id = None
                        individual.action_progress = 0
                        individual._social_target = None
                    else:
                        cross_tribe = individual.tribe_id != target.tribe_id
                        # Recuperación gradual: inter-tribal más estimulante
                        social_recovery = 0.004 if cross_tribe else 0.003
                        individual.needs[NEED_SOCIAL] = min(
                            individual.needs[NEED_SOCIAL] + social_recovery, 100.0,
                        )
                        individual.action_progress -= 1
                        # Terminar cuando social alta o se acabó el tiempo
                        if individual.needs[NEED_SOCIAL] >= 90.0 or individual.action_progress <= 0:
                            individual.current_action_id = None
                            individual.action_progress = 0
                            individual._social_target = None
                else:
                    self.action_system.tick_action(individual)
                continue

            # 7. Decay de habilidades por edad (cada 10 ticks)
            if tick % 10 == 0:
                self.action_system.decay_skills(individual)

            # 8. Enseñanza social de habilidades (cada 100 ticks)
            if tick % 100 == 0:
                for neighbor in nearby[:3]:
                    learned = self.action_system.check_social_discovery(individual, neighbor)
                    for skill_idx in learned:
                        from src.core.config import SKILL_NAMES
                        self._log_event(tick, f"{individual.id} mejoró {SKILL_NAMES[skill_idx]} de {neighbor.id}", "social")

            # 9. Obtener centro tribal para movimiento
            tribe = self.tribes.get(individual.tribe_id)
            tribe_center = (
                (tribe.territory_center_x, tribe.territory_center_y)
                if tribe else (individual.x, individual.y)
            )

            # 10. IA: decidir siguiente acción
            decision = self.ai_system.decide(
                individual, self.world, nearby, tick,
                tribe=tribe, individual_index=self.individual_index,
            )
            if decision:
                if decision["type"] == "seek_mate":
                    mate = self.social_system.seek_mate(individual, nearby)
                    if mate:
                        # Interrumpir construcción de la pareja si estaba construyendo
                        if mate.is_busy() and mate.current_action_id == -2:
                            mate.current_action_id = None
                            mate.action_progress = 0
                            mate.action_target_pos = None
                        child = self.social_system.reproduce(
                            individual, mate, self.world, self.time_system, self.tribes,
                        )
                        if child:
                            self.individuals.append(child)
                            self.individual_index[child.id] = child
                            caretaker_id = child.caretaker_id or "?"
                            self._log_event(tick, f"{child.id} nace de {individual.id} + {mate.id} (cuidador: {caretaker_id})", "birth")
                            # Ritual de nacimiento
                            child_tribe = self.tribes.get(child.tribe_id)
                            if child_tribe:
                                birth_members = [
                                    self.individual_index[mid]
                                    for mid in child_tribe.member_ids
                                    if mid in self.individual_index and self.individual_index[mid].is_alive
                                ]
                                self.culture_advanced.trigger_birth_ritual(
                                    child_tribe, birth_members, tick,
                                )
                    else:
                        # No encontró pareja, vagar
                        self.ai_system.apply_decision(
                            individual, self.ai_system._wander(individual, self.world),
                            self.world, tribe_center, tick,
                            individual_index=self.individual_index,
                        )
                elif decision["type"] == "refuel_campfire":
                    # Reabastecer hoguera (necesita acceso a tribu)
                    tribe_for_fire = self.tribes.get(individual.tribe_id)
                    if tribe_for_fire and self.tech_system.refuel_campfire(tribe_for_fire, individual):
                        self._log_event(tick, f"{individual.id} reabastece la hoguera", "technology")
                elif decision["type"] == "move_to_individual" and "target" in decision:
                    target = decision["target"]
                    if target.is_alive:
                        self.ai_system._move_towards(
                            individual, target.x, target.y, self.world,
                        )
                elif decision["type"] == "interact" and "target" in decision:
                    target = decision["target"]
                    # Relaciones y compatibilidad (instantáneo)
                    self.social_system.interact(individual, target)
                    self.emotion_system.on_social_interaction(individual)
                    self.emotion_system.on_social_interaction(target)
                    # Propagar tokens de lenguaje
                    speaker_tribe = self.tribes.get(individual.tribe_id)
                    if speaker_tribe:
                        self.culture_advanced.spread_token(individual, target, speaker_tribe)
                    # Inter-tribal: también propagar desde la tribu del interlocutor
                    if individual.tribe_id != target.tribe_id:
                        target_tribe = self.tribes.get(target.tribe_id)
                        if target_tribe:
                            self.culture_advanced.spread_token(target, individual, target_tribe)
                        self._log_event(
                            tick,
                            f"{individual.id} interactúa con {target.id} (inter-tribal)",
                            "social",
                        )
                    conflict = self.social_system.check_conflict(individual, target)
                    if conflict:
                        if conflict == "ind1_wins":
                            self.emotion_system.on_conflict_win(individual)
                            self.emotion_system.on_conflict_loss(target)
                        else:
                            self.emotion_system.on_conflict_loss(individual)
                            self.emotion_system.on_conflict_win(target)
                        self._log_event(tick, f"Conflicto: {individual.id} vs {target.id} -> {conflict}", "conflict")
                    else:
                        # Sin conflicto: iniciar socialización continua
                        # Duración ~500-1500 ticks, proporcional a sociabilidad
                        sociability = getattr(individual, "personality_sociability", 50.0)
                        duration = int(500 + sociability * 10)
                        individual.current_action_id = -5
                        individual.action_progress = duration
                        individual._social_target = target.id
                        # El compañero también entra en modo socialización
                        if not target.is_busy():
                            target.current_action_id = -5
                            target.action_progress = duration
                            target._social_target = individual.id
                else:
                    self.ai_system.apply_decision(
                        individual, decision, self.world, tribe_center, tick,
                        individual_index=self.individual_index,
                    )
            else:
                # Sin decisión: vagar siempre (no quedarse quieto)
                self.ai_system.apply_decision(
                    individual, self.ai_system._wander(individual, self.world),
                    self.world, tribe_center, tick,
                    individual_index=self.individual_index,
                )

            # 11. Verificar cambio de tribu (cada 500 ticks)
            if tick % 500 == 0:
                self.social_system.check_tribe_change(individual, self.tribes, alive)

        # Log de edificios completados
        for building in self.building_system.buildings:
            if building.completed and building.build_progress == 100.0:
                bdef = building.definition
                self._log_event(
                    tick,
                    f"Tribu {building.tribe_id}: {bdef['name']} completado en ({building.x},{building.y})",
                    "building",
                )
                # Si es un huerto, crear parcelas de cultivo
                if building.building_type == BuildingType.FARM:
                    self.agriculture_system.on_farm_completed(building, self.world)
                    self._log_event(
                        tick,
                        f"Tribu {building.tribe_id}: Parcelas de cultivo creadas en ({building.x},{building.y})",
                        "agriculture",
                    )
                # Marcar como ya logueado añadiendo un epsilon
                building.build_progress = 100.01

        # Actualizar cultura (cada N ticks)
        self.culture_system.update(self.tribes, self.individual_index, tick)

        # Actualizar hogueras (consumo de combustible)
        for tribe_obj in self.tribes.values():
            self.tech_system.update_campfire(tribe_obj)

        # Actualizar tecnología
        if tick % 200 == 0:
            self.tech_system.update_tech_levels(self.tribes)

        # Enfermedades (cada 10 ticks)
        if tick % 10 == 0:
            for ind in alive:
                nearby = self._get_nearby(ind, alive, radius=6.0)
                self.disease_system.update(ind, nearby, tick, 1.0)
                self.disease_system.try_spontaneous_infection(ind, tick)

        # Liderazgo, roles y diplomacia
        individuals_by_tribe = {}
        for tribe_id, tribe_obj in self.tribes.items():
            individuals_by_tribe[tribe_id] = [
                self.individual_index[mid]
                for mid in tribe_obj.member_ids
                if mid in self.individual_index and self.individual_index[mid].is_alive
            ]
        self.leadership_system.update_leaders(
            list(self.tribes.values()), individuals_by_tribe, tick,
        )
        self.leadership_system.update_roles(
            list(self.tribes.values()), individuals_by_tribe, tick,
        )
        self.leadership_system.update_diplomacy(
            list(self.tribes.values()), individuals_by_tribe, tick,
        )

        # Domesticación: animales domésticos y cría (cada 10 ticks)
        if tick % 10 == 0:
            self.domestication_system.update_domestic_animals(
                self.world, self.tribes, tick,
            )
        # Cría en corrales (cada corral_breed_interval ticks)
        if tick % self.config.corral_breed_interval == 0:
            for tribe_obj in self.tribes.values():
                if self.domestication_system.try_breed(self.world, tribe_obj, tick):
                    self._log_event(
                        tick,
                        f"Tribu {tribe_obj.name}: Animal doméstico nacido!",
                        "domestication",
                    )

        # Cultura avanzada: proto-lenguaje, rituales, creencias, educación
        self.culture_advanced.update_language(self.tribes, individuals_by_tribe, tick)
        self.culture_advanced.check_rituals(self.tribes, individuals_by_tribe, tick)
        self.culture_advanced.update_beliefs(self.tribes, individuals_by_tribe, tick)
        self.culture_advanced.update_education(self.tribes, individuals_by_tribe, tick)

        # Comercio inter-tribal
        trade_events = self.trade_system.update(
            self.tribes, individuals_by_tribe, self.building_system, tick,
        )
        for evt in trade_events:
            self._log_event(tick, evt, "trade")

        # Memoria: expirar cada 500 ticks
        if tick % 500 == 0:
            for ind in alive:
                self.memory_system.expire_old_memories(ind, tick)
                self.memory_system.update_trusted(ind)

        # Duelo
        for ind in alive:
            self.social_system.update_mourning(ind, tick)

        # Catástrofes log
        for cat in self.environment.active_catastrophes:
            if cat.start_tick == tick:
                self._log_event(tick, f"{cat.cat_type.value.upper()} en ({cat.center_x},{cat.center_y})!", "catastrophe")

        # Autoguardado
        if self.persistence.should_autosave():
            self.save()

    def _rng_food_check(self, mult: float) -> bool:
        """Verifica spawn de comida con multiplicador estacional."""
        return self._sim_rng.random() < mult

    def _get_nearby(
        self, individual: Individual, alive: list[Individual], radius: float,
    ) -> list[Individual]:
        """Obtiene individuos cercanos (excluyendo al propio)."""
        return [
            other for other in alive
            if other.id != individual.id
            and individual.distance_to(other) <= radius
        ]

    def _kill_individual(self, individual: Individual, tick: int, cause: str):
        """Mata a un individuo y gestiona las consecuencias."""
        individual.die(tick, cause)
        self.dead_individuals.append(individual)

        # Si tenía un bebé a cargo: reasignar cuidador o liberar
        if individual.dependent_id:
            baby = self.individual_index.get(individual.dependent_id)
            if baby and baby.is_alive and baby.life_stage == LifeStage.GROWTH:
                # Buscar otro adulto de la tribu sin dependiente
                new_caretaker = None
                tribe = self.tribes.get(individual.tribe_id)
                if tribe:
                    for mid in tribe.member_ids:
                        candidate = self.individual_index.get(mid)
                        if (candidate and candidate.is_alive
                                and candidate.id != individual.id
                                and candidate.dependent_id is None
                                and candidate.life_stage in (
                                    LifeStage.MATURATION, LifeStage.FULLNESS)):
                            new_caretaker = candidate
                            break
                if new_caretaker:
                    new_caretaker.dependent_id = baby.id
                    baby.caretaker_id = new_caretaker.id
                    self._log_event(tick, f"{new_caretaker.id} adopta a {baby.id}", "childcare")
                else:
                    baby.caretaker_id = None
                    self._log_event(tick, f"{baby.id} queda sin cuidador", "childcare")
            individual.dependent_id = None

        # Si era bebé con cuidador: liberar al cuidador
        if individual.caretaker_id:
            caretaker = self.individual_index.get(individual.caretaker_id)
            if caretaker and caretaker.dependent_id == individual.id:
                caretaker.dependent_id = None
            individual.caretaker_id = None

        # Eliminar de la tribu
        tribe = self.tribes.get(individual.tribe_id)
        if tribe:
            tribe.remove_member(individual.id)
            tribe.total_deaths += 1

            # Duelo y pérdida de conocimiento
            tribe_members = [
                self.individual_index[mid]
                for mid in tribe.member_ids
                if mid in self.individual_index and self.individual_index[mid].is_alive
            ]
            self.culture_system.on_elder_death(individual, tribe, tribe_members)
            for member in tribe_members:
                self.social_system.start_mourning(member, individual.id, tick)
                rel = member.relationships.get(individual.id, 0.0)
                self.emotion_system.on_death_of_close(member, rel)

            # Ritual funerario y tradiciones
            if tribe_members:
                self.culture_advanced.trigger_funeral_ritual(tribe, tribe_members, tick)
                style = self.culture_advanced.determine_funeral_style(tribe)
                self.culture_advanced.apply_funeral_effects(tribe, tribe_members, style)
                # Registrar evento para creencias
                tile = self.world.get_tile_at_pos(individual.x, individual.y)
                biome_name = tile.biome.name if tile else "unknown"
                self.culture_advanced.record_belief_event(
                    tribe, "death", {"biome": biome_name}, tick,
                )

        self._log_event(tick, f"{individual.id} murió: {cause}", "death")

    def _log_event(self, tick: int, message: str, category: str):
        """Registra un evento en el log."""
        if self.renderer:
            self.renderer.ui.event_log.add(tick, message, category)

    def run_offline_catchup(self, ticks_to_simulate: int):
        """Simula ticks offline sin renderizado."""
        # Limitar para evitar tiempos de carga excesivos
        max_offline_ticks = 86400 * 3  # Max 3 días de simulación
        ticks = min(ticks_to_simulate, max_offline_ticks)

        # Simular tick a tick para valores consecutivos correctos
        for _ in range(ticks):
            self.time_system.tick_count += 1
            self._offline_tick()

    def _offline_tick(self):
        """Tick simplificado para simulación offline (sin rendering)."""
        tick = self.time_system.tick_count
        season = self.time_system.season

        alive = [ind for ind in self.individuals if ind.is_alive]
        for individual in alive:
            self.needs_system.decay(individual, 1.0)
            self.lifecycle_system.update(individual, tick)

            if not isinstance(individual, Immortal):
                death_cause = self.needs_system.check_death(individual)
                if death_cause:
                    self._kill_individual(individual, tick, death_cause)

            if isinstance(individual, Immortal):
                individual.enforce_immortal_rules()

    def save(self):
        """Guarda el estado actual."""
        state = serialize_simulation_state(self)
        self.persistence.save(state)

    def load(self) -> bool:
        """Intenta cargar un guardado.

        Returns:
            True si cargó exitosamente.
        """
        data = self.persistence.load()
        if data is None:
            return False

        # Regenerar mundo (es determinista con el seed)
        self.world.generate(self.genetics.biome_modifiers)

        # Restaurar estado
        deserialize_simulation_state(data, self)

        # Calcular progresión offline
        offline_ticks = self.persistence.get_offline_ticks(data)
        if offline_ticks > 0:
            self.run_offline_catchup(offline_ticks)

        return True

    def reset(self):
        """Reinicia la simulación: nuevo seed, nuevos biomas, nuevas tribus."""
        import random
        self.config.world_seed = random.randint(0, 2**31 - 1)

        # Resetear tiempo
        self.time_system.tick_count = 0
        self.time_system._accumulator = 0.0
        self.time_system.paused = False

        # Limpiar entidades
        self.individuals.clear()
        self.individual_index.clear()
        self.tribes.clear()
        self.dead_individuals.clear()

        # Limpiar sistemas
        self.building_system.buildings.clear()
        self.building_system._building_map.clear()
        self.environment.active_catastrophes.clear()
        self.weather_system = WeatherSystem(self.config)
        self.world.animals.clear()
        self.world.resource_nodes.clear()
        self.agriculture_system = AgricultureSystem(self.config)
        self.ai_system._agriculture = self.agriculture_system
        self.tech_system = CraftingSystem(self.config)
        self.ai_system._crafting = self.tech_system
        self.ecology_system = EcologySystem(self.config)
        self.domestication_system = DomesticationSystem(self.config)
        self.culture_advanced = CultureAdvancedSystem(self.config)
        self.trade_system = TradeSystem(self.config)

        # Regenerar mundo (nuevo seed = nuevos biomas) e individuos
        self.initialize_new()

        # Log
        if self.renderer:
            self.renderer.ui.event_log = EventLog()
            alive = self.get_alive_individuals()
            self.renderer.ui.event_log.add(
                0, f"Simulación reiniciada: {len(alive)} individuos, {len(self.tribes)} tribus", "info",
            )
            self.renderer.ui.selected_individual = None
            self.renderer.sprite_renderer.set_selected(None)

    def get_alive_individuals(self) -> list[Individual]:
        """Devuelve solo los individuos vivos."""
        return [ind for ind in self.individuals if ind.is_alive]

    def get_population_stats(self) -> dict:
        """Estadísticas generales de población."""
        alive = self.get_alive_individuals()
        return {
            "total_alive": len(alive),
            "total_dead": len(self.dead_individuals),
            "total_born": len(self.individuals),
            "tribes": {
                tid: {
                    "alive": sum(1 for i in alive if i.tribe_id == tid),
                    "immortal_revealed": any(
                        isinstance(i, Immortal) and i.is_revealed
                        for i in alive if i.tribe_id == tid
                    ),
                }
                for tid in self.tribes
            },
        }
