# Configuracion Completa - INMORTALS

## Enums (`src/core/config.py`)

### Sex
`MALE("M")`, `FEMALE("F")`, `ASEXUAL("A")`

### LifeStage (IntEnum)
| Valor | Nombre | Rango de Progreso |
|---|---|---|
| 0 | GROWTH | 0% - 20% |
| 1 | MATURATION | 20% - 40% |
| 2 | FULLNESS | 40% - 65% |
| 3 | DECLINE | 65% - 85% |
| 4 | EXTINCTION | 85% - 100% |

### Biome (IntEnum): Temp / Velocidad / Fertilidad / Peligro
`FOREST(0)` 18C/0.8/70/20, `JUNGLE(1)` 30C/0.6/85/50, `DESERT(2)` 38C/0.7/10/40, `TUNDRA(3)` -5C/0.6/15/45, `PRAIRIE(4)` 20C/1.2/60/10, `MOUNTAIN(5)` 5C/0.4/20/55, `COAST(6)` 22C/1.0/40/15, `SWAMP(7)` 25C/0.5/50/35, `RIVER(8)` 18C/0.3/75/10, `VOLCANIC(9)` 35C/0.3/5/80

### Season (IntEnum): Temp Mod / Fertilidad / Env Intensity
`SPRING(0)` 0C/x1.3/0.8, `SUMMER(1)` +8C/x1.1/1.0, `AUTUMN(2)` -3C/x0.8/0.8, `WINTER(3)` -10C/x0.5/1.5

### Otros Enums
- **CatastropheType**: DROUGHT, FLOOD, EARTHQUAKE, ERUPTION, STORM, PLAGUE, WILDFIRE
- **Precipitation**: NONE(0), LIGHT_RAIN(1), HEAVY_RAIN(2), SNOW(3)
- **BuildingType**: SHELTER(0), HUT(1), GATHERING(2), STORAGE(3), WATCHTOWER(4), WALL(5), WELL(6), FARM(7)
- **AnimalType**: CONEJO(0), CIERVO(1), JABALI(2), LOBO(3), OSO(4), CONEJO_DOMESTICO(10), CIERVO_DOMESTICO(11), LOBO_DOMESTICO(12)
- **AnimalCategory**: PREY(0), PREDATOR(1), DOMESTIC(2)
- **ResourceType**: WOOD(0), STONE(1), FIBER(2), CLAY(3), HIDE(4)
- **ToolType**: STONE_AXE(0), SPEAR(1), GATHERING_BASKET(2), STONE_KNIFE(3)
- **ClothingType**: BASIC_GARMENT(0)
- **CropType**: GRANO(0), TUBERCULO(1), FRUTA_CULTIVADA(2)
- **CropStage**: EMPTY(0), SEEDED(1), GROWING(2), MATURE(3)

---

## Constantes

```python
NEED_HUNGER = 0
NEED_SLEEP = 1
NEED_REPRO = 2
NEED_SOCIAL = 3
NEED_THIRST = 4
NUM_BASIC_NEEDS = 5
NUM_PRIMORDIAL_NEEDS = 6
NUM_FACULTY_NEEDS = 5
NUM_TOTAL_NEEDS = 16
NUM_PRIMORDIAL_ELEMENTS = 10
NUM_FACULTIES = 20
NUM_ACTIONS = 50
```

### FACULTY_NAMES (20)
```
Percepcion, Destreza, Vigor, Intuicion, Resolucion,
Armonia, Tenacidad, Empatia, Astucia, Fortaleza,
Adaptacion, Creatividad, Voluntad, Comunion, Sigilo,
Expresion, Templanza, Vitalidad, Sagacidad, Instinto
```

### PRIMORDIAL_NEED_NAMES (6)
```
Equilibrio, Arraigo, Plenitud, Resonancia, Impulso, Esencia
```

### WATER_BIOMES
`{Biome.RIVER, Biome.COAST, Biome.SWAMP}`

### RESOURCE_SPAWN_BIOMES
| Recurso | Biomas |
|---|---|
| WOOD | FOREST, JUNGLE |
| STONE | MOUNTAIN, PRAIRIE |
| FIBER | PRAIRIE, SWAMP |
| CLAY | RIVER, COAST |
| HIDE | No spawna (se obtiene al cazar) |

### Roles Emergentes
`ROLE_GATHERER, ROLE_BUILDER, ROLE_GUARDIAN, ROLE_CARETAKER, ROLE_FARMER, ROLE_CRAFTER, ROLE_HUNTER, ROLE_TEACHER`

---

## STAGE_MODIFIERS

| Etapa | faculty_growth | faculty_decay | max_faculty_cap | action_bonus | need_decay_mult | can_reproduce | speed |
|---|---|---|---|---|---|---|---|
| GROWTH | 1.5 | 0.2 | 60 | 0.5 | 0.7 | No | 0.6 |
| MATURATION | 1.2 | 0.3 | 85 | 1.2 | 1.0 | No | 0.9 |
| FULLNESS | 1.0 | 0.5 | 100 | 1.0 | 1.2 | Si | 1.0 |
| DECLINE | 0.5 | 0.8 | 100 | 0.7 | 0.9 | No | 0.7 |
| EXTINCTION | 0.1 | 1.5 | 80 | 0.3 | 0.6 | No | 0.3 |

---

## ANIMAL_DEFS / CROP_DEFS / TOOL_RECIPES

**Animales**: Conejo(PREY +25 spd:0.06 hp:20 hide:1), Ciervo(PREY +55 spd:0.04 hp:40 hide:2), Jabali(PREY +80 spd:0.03 dmg:5 hp:60 hide:2), Lobo(PRED spd:0.07 dmg:12 hp:50), Oso(PRED spd:0.035 dmg:25 hp:100 hide:3 hiberna)

**Cultivos**: Grano(+50, 60k ticks), Tuberculo(+40, 40k), Fruta cultivada(+60, 80k)

**Herramientas**:
| Herramienta | Recursos | F_avg | Durabilidad | Efecto |
|---|---|---|---|---|
| Hacha piedra | 2 piedra + 1 madera | 15 | 150 | Construccion x1.3 |
| Lanza | 2 madera + 1 piedra | 18 | 120 | Rango caza x1.5 |
| Cesta recoleccion | 3 fibra | 12 | 80 | Valor comida x1.4 |
| Cuchillo piedra | 2 piedra | 20 | 100 | 2 pieles al cazar |

**Vestimenta basica**: 2 piel + 1 fibra + cuchillo, F_avg>=18, durabilidad 200, +3C temp.

---

## SimConfig (dataclass) - Todos los Campos

### Mundo
| Campo | Valor | Descripcion |
|---|---|---|
| `world_width` | 200 | Ancho del mapa en tiles |
| `world_height` | 200 | Alto del mapa en tiles |
| `world_seed` | 42 | Seed de generacion (cambia al reiniciar) |

### Tiempo
| Campo | Valor | Descripcion |
|---|---|---|
| `ticks_per_lifecycle` | 2,592,000 | Duracion de una vida completa |
| `ticks_per_season` | 648,000 | Duracion de una estacion |
| `base_tps` | 10.0 | Ticks por segundo real a x1 |

### Tribus
| Campo | Valor | Descripcion |
|---|---|---|
| `num_tribes` | 3 | Numero de tribus |
| `individuals_per_tribe` | 5 | Individuos iniciales por tribu |
| `tribe_colors` | [(220,50,50), (50,120,220), (50,200,80)] | RGB tribal |

### Necesidades - Tasas de Decaimiento
| Campo | Valor | Descripcion |
|---|---|---|
| `hunger_decay_rate` | 0.002 | Hambre por tick |
| `sleep_decay_rate` | 0.0016 | Sueno por tick |
| `social_decay_rate` | 0.001 | Social por tick |
| `repro_growth_rate` | 0.0003 | Impulso reproductivo por tick |
| `thirst_decay_rate` | 0.0025 | Sed por tick |
| `repro_threshold` | 70.0 | Umbral para buscar pareja |
| `need_initial_value` | 80.0 | Valor inicial de necesidades |
| `need_critical_threshold` | 20.0 | Umbral critico |

### Genetica
| Campo | Valor | Descripcion |
|---|---|---|
| `mutation_stddev` | 2.5 | Desviacion de mutacion |
| `inheritance_weight_min/max` | 0.3 / 0.7 | Peso entre padres |
| `pe_initial_min/max` | 20.0 / 80.0 | Rango PE iniciales |

### Acciones
| Campo | Valor | Descripcion |
|---|---|---|
| `action_discovery_check_interval` | 10 | Ticks entre checks |
| `social_discovery_threshold` | 0.7 | Probabilidad de aprender |
| `social_discovery_range` | 3.0 | Radio de transmision |

### Compatibilidad de Pareja
| Campo | Valor |
|---|---|
| `compat_pe_weight` | 0.30 |
| `compat_f_weight` | 0.25 |
| `compat_need_weight` | 0.20 |
| `compat_action_weight` | 0.25 |

### Catastrofes
| Campo | Valor |
|---|---|
| `catastrophe_base_prob` | 0.0001 |
| `catastrophe_min_interval` | 10,000 |

### Movimiento
| Campo | Valor | Descripcion |
|---|---|---|
| `base_move_speed` | 0.08 | Velocidad base en tiles/tick |
| `tribe_pull_strength` | 0.5 | Fuerza del pull tribal |
| `max_wander_radius` | 20.0 | Radio maximo de vagabundeo |

### Perspectiva
| Campo | Valor |
|---|---|
| `perspective_ratio` | 0.5 |

### Inmortales
| Campo | Valor |
|---|---|
| `immortal_need_floor` | 10.0 |
| `revelation_min_witnesses` | 2 |

### Facultades
| Campo | Valor |
|---|---|
| `base_faculty_decay` | 0.00003 |
| `faculty_pe_influence` | 0.1 |
| `faculty_passive_recovery_rate` | 0.00004 |

### Temperatura Corporal
| Campo | Valor |
|---|---|
| `body_temp_normal` | 37.0 |
| `body_temp_min_safe` | 34.0 |
| `body_temp_max_safe` | 40.0 |
| `body_temp_adapt_rate` | 0.0004 |
| `shelter_temp_buffer` | 5.0 |

### Salud
| Campo | Valor |
|---|---|
| `health_initial` | 100.0 |
| `health_natural_regen` | 0.001 |
| `health_shelter_regen` | 0.003 |
| `health_starvation_drain` | 0.005 |
| `health_temp_damage` | 0.008 |

### Enfermedades
| Campo | Valor |
|---|---|
| `disease_base_chance` | 0.00001 |
| `disease_contagion_radius` | 3.0 |
| `disease_transmission_chance` | 0.0005 |
| `disease_max_concurrent` | 2 |
| `disease_immunity_duration` | 500,000 |

### Dia/Noche
| Campo | Valor |
|---|---|
| `ticks_per_day` | 86,400 |

### Clima
| Campo | Valor |
|---|---|
| `weather_change_min_ticks` | 500 |
| `weather_change_max_ticks` | 2,000 |
| `rain_speed_penalty` | 0.85 |
| `snow_speed_penalty` | 0.5 |
| `wind_max_speed` | 1.0 |

### Emociones, Memoria, Liderazgo, Diplomacia, Duelo, Ensenanza
| Campo | Valor | Categoria |
|---|---|---|
| `emotion_decay_rate` | 0.008 | Emociones |
| `emotion_event_strength` | 5.0 | Emociones |
| `max_food_memories` | 10 | Memoria |
| `max_danger_memories` | 10 | Memoria |
| `max_safe_spots` | 8 | Memoria |
| `memory_expiry_ticks` | 50,000 | Memoria |
| `leader_update_interval` | 500 | Liderazgo |
| `leader_death_disorg_ticks` | 1,000 | Liderazgo |
| `role_update_interval` | 2,000 | Roles |
| `diplomacy_update_interval` | 300 | Diplomacia |
| `alliance_threshold` | 50.0 | Diplomacia |
| `war_threshold` | -50.0 | Diplomacia |
| `diplomacy_trade_gain` | 0.5 | Diplomacia |
| `diplomacy_conflict_loss` | 2.0 | Diplomacia |
| `mourning_base_ticks` | 500 | Duelo |
| `mourning_scale_ticks` | 5,000 | Duelo |
| `mourning_productivity_penalty` | 0.5 | Duelo |
| `elder_teaching_multiplier` | 2.0 | Ensenanza |
| `gathering_learning_radius` | 5.0 | Ensenanza |
| `gathering_learning_multiplier` | 1.5 | Ensenanza |

### Agricultura
| Campo | Valor | Campo | Valor |
|---|---|---|---|
| `farm_discovery_faculty_threshold` | 45.0 | `farm_build_ticks` | 80,000 |
| `farm_resource_cost` | 15.0 | `crop_water_decay` | 0.001 |
| `crop_water_rain_light` | 10.0 | `crop_water_rain_heavy` | 25.0 |
| `crop_water_manual` | 40.0 | `crop_min_water_for_growth` | 20.0 |
| `crop_soil_harvest_penalty` | 15.0 | `crop_soil_fallow_recovery` | 0.0005 |
| `crop_soil_min_for_planting` | 20.0 | `crop_pest_chance_per_5000` | 0.15 |
| `crop_pest_growth_rate` | 0.0003 | `crop_pest_treatment_rate` | 0.05 |
| `crop_rotation_bonus` | 5.0 | `storage_harvest_bonus` | 0.2 |
| `farm_food_spawn_reduction` | 0.15 | | |

### Animales, Almacenamiento, Recursos
| Campo | Valor | Categoria |
|---|---|---|
| `animal_spawn_interval` | 300 | Animales |
| `animal_max_count` | 8 | Animales |
| `animal_initial_count` | 4 | Animales |
| `animal_catch_range` | 0.8 | Animales |
| `storage_max_capacity` | 300.0 | Storage |
| `storage_deposit_hunger_threshold` | 80.0 | Storage |
| `storage_withdraw_range` | 1.5 | Storage |
| `storage_deposit_range` | 1.5 | Storage |
| `resource_spawn_interval` | 250 | Recursos |
| `resource_max_per_type` | 40 | Recursos |
| `resource_initial_per_type` | 15 | Recursos |
| `resource_collect_range` | 1.2 | Recursos |
| `resource_amount_per_node` | 3 | Recursos |

### Crafting, Vestimenta, Fuego
| Campo | Valor | Categoria |
|---|---|---|
| `tool_durability_decay` | 0.001 | Herramientas |
| `tool_axe_build_mult` | 1.3 | Herramientas |
| `tool_spear_hunt_range_mult` | 1.5 | Herramientas |
| `tool_basket_food_mult` | 1.4 | Herramientas |
| `tool_knife_hide_mult` | 2 | Herramientas |
| `clothing_durability_decay` | 0.0001 | Vestimenta |
| `clothing_temp_resistance` | 3.0 | Vestimenta |
| `fire_discovery_faculty_threshold` | 30.0 | Fuego |
| `fire_fuel_consumption` | 0.0005 | Fuego |
| `fire_warmth_radius` | 6.0 | Fuego |
| `fire_warmth_bonus` | 4.0 | Fuego |
| `fire_cook_food_mult` | 1.3 | Fuego |
| `fire_fear_reduction` | 8.0 | Fuego |

### Depredadores, Domesticacion, Comida Estacional
| Campo | Valor | Categoria |
|---|---|---|
| `predator_spawn_interval` | 800 | Depredadores |
| `predator_max_count` | 6 | Depredadores |
| `predator_initial_count` | 2 | Depredadores |
| `predator_flee_group_size` | 4 | Depredadores |
| `prey_flee_radius` | 8.0 | Depredadores |
| `domestication_faculty_threshold` | 50.0 | Domesticacion |
| `corral_breed_interval` | 50,000 | Domesticacion |
| `corral_max_animals` | 6 | Domesticacion |
| `seasonal_food_cesta` | {0:1.3, 1:1.0, 2:0.6, 3:0.2} | Estacional |
| `seasonal_food_seta` | {0:0.8, 1:0.5, 2:1.5, 3:0.3} | Estacional |

Claves estacionales: 0=Primavera, 1=Verano, 2=Otono, 3=Invierno.

### Cultura, Comercio, Rendering, Persistencia, Miscelanea
| Campo | Valor | Categoria |
|---|---|---|
| `language_spread_chance` | 0.15 | Cultura |
| `ritual_cooldown_ticks` | 5,000 | Cultura |
| `belief_decay_rate` | 0.0001 | Cultura |
| `belief_analysis_interval` | 500 | Cultura |
| `trade_check_interval` | 1,000 | Comercio |
| `trade_alliance_threshold` | 30.0 | Comercio |
| `trade_food_amount` | 30.0 | Comercio |
| `trade_diplomacy_gain` | 2.0 | Comercio |
| `trade_max_distance` | 30.0 | Comercio |
| `tile_size` | 32 | Rendering |
| `screen_width` | 1,280 | Rendering |
| `screen_height` | 720 | Rendering |
| `target_fps` | 60 | Rendering |
| `min_zoom` / `max_zoom` | 0.1 / 5.0 | Rendering |
| `zoom_speed` | 0.1 | Rendering |
| `autosave_interval_seconds` | 300 | Persistencia |
| `food_spawn_fertility_threshold` | 30.0 | Spawn comida |
| `winter_food_spawn_mult` | 0.5 | Spawn comida |
| `food_decay_winter_rate` | 0.0001 | Spawn comida |
| `thirst_drink_amount` | 80.0 | Sed |
| `thirst_rain_bonus` | 5.0 | Sed |
| `water_drink_range` | 1.5 | Sed |
