# Sistemas de Juego - INMORTALS

Referencia de API para todos los sistemas en `src/systems/`.

---

## NeedsSystem (`needs.py`)

5 necesidades reales con tasas per-individuo (derivadas de genetica).

```python
decay(individual, dt, tribe_cx, tribe_cy, individual_index)
    # Tasas per-individuo: param_hunger_decay, param_thirst_decay, etc.
    # Penalizacion distancia campamento (1x-2x). Bebe GROWTH +cuidador: 70% menos decay
reduce_social_decay(individual, nearby_count, dt)
check_death(individual) -> str | None   # starvation/exhaustion/dehydration/health_failure
update_body_temperature(individual, tile_temp, in_shelter)
    # homeostasis 0.004 hacia 37C, env 0.0004*(1-resilience*0.4). Refugio buffer
check_temperature_damage(individual)    # <34C o >40C: dano a salud
update_health(individual, in_shelter)   # Regen 0.001-0.003/tick. Drain hambre/sed<15: -0.005
get_need_urgencies(individual) -> ndarray
satisfy(individual, need_idx, amount)
```

---

## ActionSystem (`actions.py`)

6 habilidades concretas. Crecimiento por practica, ensenanza social.

### API

```python
on_activity(individual, skill_idx, intensity=1.0)  # Mejora habilidad por uso
on_gather(individual)         # Atajo: SKILL_GATHERING, intensity=1.0
on_hunt(individual)           # Atajo: SKILL_HUNTING, intensity=1.0
on_build(individual)          # Atajo: SKILL_BUILDING, intensity=0.5
on_craft(individual)          # Atajo: SKILL_CRAFTING, intensity=1.0
on_socialize(individual)      # Atajo: SKILL_SOCIAL, intensity=0.3
on_farm(individual)           # Atajo: SKILL_FARMING, intensity=1.0
decay_skills(individual, dt)  # Decaimiento por edad (cada 10 ticks)
check_social_discovery(learner, teacher) -> list[int]  # Ensenanza social
```

---

## AISystem (`ai.py`) + UtilityEngine (`utility.py`)

Toma de decisiones usando **Utility AI**: cada accion candidata recibe un score
y se elige la de mayor puntaje.

### Conexiones post-creacion
```python
ai._agriculture = agriculture_system  # Set en simulation.py
ai._crafting = crafting_system         # Set en simulation.py
```

### API Principal

```python
decide(individual, world, nearby, tick, tribe, individual_index) -> dict | None
apply_decision(individual, decision, world, tribe_center, tick, individual_index)
complete_farm_task(individual, world, tick)
enable_debug(enabled=True)            # Activar tracking de contexto
get_decision_context(individual_id)    # DecisionContext con scores
```

### 15 Scorers (en utility.py)

Cada uno genera ActionCandidates con puntaje. No hay orden fijo —
la personalidad y emociones determinan que score es mayor:

| Scorer | Score max | Categoria |
|--------|----------|-----------|
| score_eat | ~100 | survival |
| score_drink | ~100 | survival |
| score_sleep | ~100 | survival |
| score_flee | ~85 | flee |
| score_childcare | ~91 | childcare |
| score_social | ~26 | social |
| score_build | ~49 | building |
| score_farm | ~45 | farming |
| score_craft | ~50 | crafting |
| score_protect | ~67 | protect |
| score_reproduce | ~50 | reproduce |
| score_skill_activity | ~15 | skill |
| score_night_behavior | ~35 | night |
| score_mourning | ~15 | mourning |
| score_danger_avoidance | ~40 | danger |
| score_return_to_camp | ~65 | camp |
| score_explore | ~116 | explore |
| score_idle | ~9 | idle |

Post-procesamiento: penalizacion por zonas de peligro, ruido gaussiano ±3.0

---

## BuildingSystem (`building.py`)

8 tipos de edificios. Zona de exclusion 3x3. Busqueda: 25 intentos en radio +/-8 tiles.

### BUILDING_DEFS

| Tipo | BuildingType | Ticks | Salud | Altura | Coste | F_avg |
|---|---|---|---|---|---|---|
| Refugio | SHELTER(0) | 50,000 | 100 | 0.6 | 10 | 15 |
| Cabana | HUT(1) | 100,000 | 150 | 0.8 | 20 | 25 |
| Punto reunion | GATHERING(2) | 80,000 | 80 | 0.5 | 15 | 20 |
| Almacen | STORAGE(3) | 60,000 | 120 | 0.5 | 15 | 20 |
| Atalaya | WATCHTOWER(4) | 120,000 | 100 | 1.2 | 25 | 30 |
| Muro | WALL(5) | 40,000 | 200 | 0.4 | 8 | 15 |
| Pozo | WELL(6) | 70,000 | 80 | 0.3 | 12 | 25 |
| Huerto | FARM(7) | 80,000 | 80 | 0.3 | 15 | 30 |

### API

```python
start_building(type, x, y, tribe_id) -> Building
work_on_building(building)
can_build_at(x, y) -> bool
get_building_at(x, y) -> Building | None  # O(1) via _building_map
find_incomplete_building(tribe_id, x, y) -> Building | None
find_nearest_shelter(tribe_id, x, y) -> Building | None
find_nearest_gathering(tribe_id, x, y) -> Building | None
find_nearest_well(tribe_id, x, y) -> Building | None
get_village_needs(tribe_id, member_count) -> BuildingType | None
damage_building(building, amount)

# Almacenamiento de comida (STORAGE)
find_nearest_storage(tribe_id, x, y) -> Building | None        # Con food > 0
find_nearest_storage_with_space(tribe_id, x, y, max_cap)       # Con espacio
deposit_food(building, amount, max_cap) -> float                # Retorna depositado
withdraw_food(building, amount) -> float                        # Retorna retirado
```

---

## SocialSystem (`social.py`)

```python
calculate_compatibility(ind1, ind2) -> float  # PE(0.3) + F(0.25) + needs(0.2) + actions(0.25)
seek_mate(individual, nearby) -> Individual | None
reproduce(parent1, parent2, world, time_sys, tribes) -> Individual | None
interact(ind1, ind2)                    # Mejora relaciones mutuas (cross-tribe: gain 3-7, rel x0.6)
check_conflict(ind1, ind2) -> str | None  # "ind1_wins"/"ind2_wins" (strength-based)
start_mourning(individual, dead_id, tick)
update_mourning(individual, tick)
check_tribe_change(individual, tribes, all_alive)  # Cada 500 ticks
```

---

## LifecycleSystem (`lifecycle.py`) / CultureSystem (`culture.py`)

```python
# LifecycleSystem
update(individual, tick)  # Actualiza etapa vital + decay de facultades en edad

# CultureSystem
update(tribes, individual_index, tick)  # Cada 100 ticks: avg_primordial, action_frequency, drift
on_elder_death(individual, tribe, members)  # Perdida de conocimiento
```

---

## CraftingSystem (`technology.py`)

Reemplazo de TechObject/TechnologySystem. Herramientas, vestimenta, fuego.

### TOOL_RECIPES

| Herramienta | Recursos | F_avg | Durabilidad | Efecto |
|---|---|---|---|---|
| Hacha piedra | 2 piedra + 1 madera | >=15 | 150 | Construccion x1.3 |
| Lanza | 2 madera + 1 piedra | >=18 | 120 | Rango caza x1.5 |
| Cesta recoleccion | 3 fibra | >=12 | 80 | Valor comida x1.4 |
| Cuchillo piedra | 2 piedra | >=20 | 100 | 2 pieles al cazar |

### Vestimenta
Vestimenta basica: 2 piel + 1 fibra + tener cuchillo, F_avg>=18, durabilidad 200, +3C resistencia.

### API

```python
check_craft_tool(individual, tool_type) -> bool
check_craft_clothing(individual) -> bool
complete_craft_tool(individual) -> bool
complete_craft_clothing(individual) -> bool
update_clothing_wear(individual)           # clothing_durability_decay/tick
get_clothing_temp_bonus(individual) -> float
check_fire_discovery(tribe, members, tick) -> bool  # F_avg >= 30
update_campfire(tribe)                     # Consumir fire_fuel_consumption/tick
refuel_campfire(tribe, individual) -> bool  # Anadir madera del inventario
get_campfire_effects(individual, tribe) -> dict
    # {"temp_bonus": float, "fear_reduction": float, "cook_mult": float}
update_tech_levels(tribes)  # Cada 200 ticks
```

---

## EmotionSystem (`emotions.py`)

6 emociones (0-100), decay hacia 50 con aceleracion en extremos.

```python
update(individual, dt)              # Decay: base * (1 + |val-50| / 25)
on_food_found(individual)           # +8 happiness
on_conflict_loss(individual)        # +8 anger, +5 fear
on_conflict_win(individual)         # +5 happiness, +3 contentment
on_death_of_close(ind, rel)         # +40*rel sadness
on_social_interaction(ind)          # +1.5 happiness
on_enemy_nearby(ind)                # +fear
on_critical_hunger(ind)             # Per-tick: +0.5 fear, +0.3 anger, -0.2 happiness
on_shelter_entered(ind)             # +6 contentment, -4 fear
on_idle(ind)                        # -0.1 curiosity
on_action_success(ind)              # +2 happiness, +1 contentment
```

---

## MemorySystem (`memory.py`) / DiseaseSystem (`disease.py`) / LeadershipSystem (`leadership.py`)

```python
# MemorySystem
remember_food(individual, x, y, tick, value)
remember_danger(individual, x, y, tick, threat)
remember_safe_spot(individual, x, y)
expire_old_memories(individual, tick)     # Cada 500 ticks, expira >50k
update_trusted(individual)                # Top 5 por relacion
find_nearest_food_memory(individual) -> tuple | None

# DiseaseSystem: 4 tipos (fiebre, peste, escalofrios, debilidad). Max 2. Inmunidad 500k.
update(individual, nearby, tick, dt)     # Cada 10 ticks
try_spontaneous_infection(ind, tick)
try_infect(individual, nearby, tick)     # Contagio por proximidad (radio 2-5)
seed_plague(individual)                  # Catastrofe PLAGUE

# LeadershipSystem
update_leaders(tribes, individuals_by_tribe, tick)   # Cada 500 ticks
    # score = age_factor * avg_faculty * avg_relationship * courage
update_roles(tribes, individuals_by_tribe, tick)     # Cada 2000 ticks
    # 6 roles: gatherer, builder, guardian, caretaker, farmer, crafter
update_diplomacy(tribes, individuals_by_tribe, tick) # Cada 500 ticks
get_stance(tribe, other_id) -> str  # "alliance"/"war"/"neutral"
```

---

## AgricultureSystem (`agriculture.py`)

### CropPlot (dataclass)
```
x, y, farm_x, farm_y, tribe_id, crop_type, growth_stage,
growth_progress (0-100), soil_quality (0-100), water_level (0-100),
pest_level (0-100), last_crop_type
```

### Crecimiento
`base_growth x season_mod x soil_mod x water_mod x pest_mod` (cada 10 ticks)

### API
```python
update(tick, season, precipitation, world)   # Cada 10 ticks
on_farm_completed(building, world)           # Crea 9 CropPlots (3x3)
check_agriculture_discovery(tribe, members, tick) -> bool  # F_avg >= threshold
get_state_dict() / load_state_dict(data)
```

---

## EcologySystem (`ecology.py`) / DomesticationSystem (`domestication.py`)

```python
# EcologySystem (cada 2 ticks)
update_predators(world, alive, season, tick)   # Lobos->conejos, osos->ciervos. Huyen de grupos>=4
update_prey_behavior(world, alive)             # Presas huyen de individuos (8 tiles) y depredadores

# DomesticationSystem
check_domestication_discovery(tribe, members, tick) -> bool  # F_avg >= 50
update_domestic_animals(world, tribes, tick)    # Cada 10 ticks, pull < 8 tiles
try_breed(world, tribe, tick) -> bool          # Cada 50000 ticks, >=2 mismo tipo
```

---

## CultureAdvancedSystem (`culture_advanced.py`) / TradeSystem (`trade.py`)

```python
# CultureAdvancedSystem
update_language(tribes, individuals_by_tribe, tick)  # Proto-lenguaje tokens
spread_token(speaker, listener, tribe)               # p=0.15 en interaccion social
check_rituals(tribes, individuals_by_tribe, tick)    # Estacional cada ~20000
trigger_funeral_ritual(tribe, members, tick)
trigger_birth_ritual(tribe, members, tick)
determine_funeral_style(tribe) -> str                # "solemne"/"celebracion"/"mixto"
apply_funeral_effects(tribe, members, style)
update_beliefs(tribes, individuals_by_tribe, tick)   # Correlaciones (cada 500)
record_belief_event(tribe, event_type, data, tick)
update_education(tribes, individuals_by_tribe, tick) # Cada 2000 ticks

# TradeSystem
update(tribes, individuals_by_tribe, building_system, tick) -> list[str]
    # Cada 1000 ticks. Alianza > 30. 30 unidades comida. +2 diplo, +5 rel.
```

---

## WeatherSystem / TimeSystem / Environment (core/)

```python
# WeatherSystem (weather.py)
update(tick, season)                                  # Cada tick
get_effective_temperature(base, season, day_mod) -> float
get_speed_modifier() -> float                         # Lluvia x0.85, nieve x0.5
get_state_dict() / load_state_dict(data)              # NO get_state/load_state
# WeatherState: precipitation, temperature_global_mod (+/-3C), wind_speed, wind_direction

# TimeSystem (time_system.py)
advance(dt) -> int                                    # Acumulador float
advance_ticks(count)                                  # Offline
set_speed(multiplier)                                 # x0.1 a x200
# Props: tick_count, season, time_of_day, is_night, daylight_factor, day_temperature_mod

# Environment (environment.py) -- cada 50 ticks
update(tick, world, season, building_system)
# Inundacion: agua temporal + 30HP. Incendio: quemada. Terremoto: 40HP. Sequia: drena agua.
```
