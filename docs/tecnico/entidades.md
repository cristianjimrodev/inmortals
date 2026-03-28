# Entidades - INMORTALS

## Individual (`src/entities/individual.py`)

Clase base para todos los seres de la simulacion. Usa `__slots__` para eficiencia de memoria.
Todo nuevo campo debe anadirse a `__slots__` o se produce `AttributeError`.

### Campos de Identidad

| Campo | Tipo | Descripcion |
|---|---|---|
| `id` | `str` | Formato `T{tribe}-G{gen}-{num:03d}` |
| `sex` | `Sex` | MALE, FEMALE o ASEXUAL |
| `tribe_id` | `int` | ID de la tribu (0, 1, 2) |
| `birth_tick` | `int` | Tick de nacimiento (negativo para individuos iniciales) |
| `parent_ids` | `tuple[str,str]` o `None` | IDs de progenitores |
| `x`, `y` | `float` | Posicion en coordenadas de mundo |
| `heading_x`, `heading_y` | `float` | Direccion de movimiento (no se persiste, lerp 0.12 wander / 0.25 targeted) |

### Campos Geneticos

| Campo | Tipo | Rango | Descripcion |
|---|---|---|---|
| `primordial_elements` | `ndarray[10]` | 0.0-100.0 | 10 PE fijos de nacimiento |
| `faculty_ceilings` | `ndarray[20]` | 40-95 | Techo individual por facultad |

Formula de techo: `clamp(30 + (PE[a]*0.6 + PE[b]*0.4) * 0.7, 40, 95)`.
Inmortales: techo fijo 95 para todas.

### Facultades

| Campo | Tipo | Rango | Descripcion |
|---|---|---|---|
| `faculties` | `ndarray[20]` | 0.0-100.0 | 20 facultades dinamicas |

Nombres: Percepcion, Destreza, Vigor, Intuicion, Resolucion, Armonia, Tenacidad, Empatia, Astucia, Fortaleza, Adaptacion, Creatividad, Voluntad, Comunion, Sigilo, Expresion, Templanza, Vitalidad, Sagacidad, Instinto.

Inicializacion: `20 + mean(PE)*0.3 + normal(0, 5)`, clamped a [0, 60].

### Necesidades (16 total)

| Campo | Tipo | Estructura |
|---|---|---|
| `needs` | `ndarray[16]` | [0-4] basicas + [5-10] primordiales + [11-15] facultativas |

Indices basicos: `NEED_HUNGER=0, NEED_SLEEP=1, NEED_REPRO=2, NEED_SOCIAL=3, NEED_THIRST=4`.

### Acciones

| Campo | Tipo | Descripcion |
|---|---|---|
| `discovered_actions` | `set[int]` | Acciones descubiertas (0-49) |
| `current_action_id` | `int` o `None` | Accion en ejecucion. Especiales: -1=dormir, -2=construir, -3=agricultura, -4=fabricacion |
| `action_target_id` | `str` o `None` | ID del individuo objetivo |
| `action_progress` | `int` | Ticks restantes |
| `action_target_pos` | `tuple[float,float]` o `None` | Posicion objetivo (edificio, parcela) |

### Estado Vital

| Campo | Tipo | Descripcion |
|---|---|---|
| `is_alive` | `bool` | True si vive |
| `death_tick` | `int` o `None` | Tick de muerte |
| `death_cause` | `str` o `None` | starvation, exhaustion, dehydration, health_failure, old_age |
| `life_stage` | `LifeStage` | GROWTH(0), MATURATION(1), FULLNESS(2), DECLINE(3), EXTINCTION(4) |

### Biologia

| Campo | Tipo | Rango | Descripcion |
|---|---|---|---|
| `body_temperature` | `float` | ~30-42 | Temperatura corporal, homeostasis 37C |
| `health` | `float` | 0-100 | Salud. Muerte si llega a 0 |
| `diseases` | `list[dict]` | max 2 | Enfermedades activas |
| `immunity` | `dict[str,int]` | - | Inmunidad post-recuperacion {tipo: tick_expiracion} |
| `physical_traits` | `dict[str,float]` | 0-100 | strength, endurance, agility, resilience |

Formulas de rasgos fisicos (fijos de PE):
```
strength   = PE[0]*0.4 + PE[3]*0.35 + PE[7]*0.25
endurance  = PE[1]*0.4 + PE[4]*0.35 + PE[8]*0.25
agility    = PE[2]*0.5 + PE[5]*0.5
resilience = PE[6]*0.6 + PE[9]*0.4
```

### Personalidad (5 rasgos fijos de PE)

| Campo | Formula | Efecto en IA |
|---|---|---|
| `personality_curiosity` | PE[0]*0.6 + PE[2]*0.4 | Umbral hambre 55-65, wander |
| `personality_aggression` | PE[3]*0.55 + PE[7]*0.45 | Umbral proteccion |
| `personality_sociability` | PE[4]*0.5 + PE[8]*0.5 | Umbral social 35-65, repro 60-80 |
| `personality_courage` | PE[1]*0.5 + PE[5]*0.5 | Umbral sueno 50-60 |
| `personality_industriousness` | PE[6]*0.55 + PE[9]*0.45 | Prob. construccion 0.1-0.5 |

### Emociones (6 dinamicas)

| Campo | Neutral | Decay base | Decay extremos |
|---|---|---|---|
| `emotion_happiness` | 50 | 0.0005/tick | x3 en 0 o 100 |
| `emotion_fear` | 50 | 0.0005/tick | x3 |
| `emotion_anger` | 50 | 0.0005/tick | x3 |
| `emotion_sadness` | 50 | 0.0005/tick | x3 |
| `emotion_curiosity` | 50 | 0.0005/tick | x3 |
| `emotion_contentment` | 50 | 0.0005/tick | x3 |

### Memoria

| Campo | Tipo | Capacidad | Expiracion |
|---|---|---|---|
| `food_memory` | `list` | max 10 | 50,000 ticks |
| `danger_memory` | `list` | max 10 | 50,000 ticks |
| `safe_spots` | `list` | max 8 | No expiran |
| `trusted_individuals` | `list` | top 5 | Actualizado por relacion |

### Social y Duelo

| Campo | Tipo | Descripcion |
|---|---|---|
| `action_history` | `deque[int]` | Ultimas 200 acciones (maxlen=200) |
| `relationships` | `dict[str,float]` | Relacion con otros individuos |
| `mourning_target_id` | `str` o `None` | Compannero fallecido |
| `mourning_end_tick` | `int` o `None` | Tick final del duelo |
| `mourning_intensity` | `float` | 0.0-1.0 |
| `current_role` | `str` o `None` | gatherer, builder, guardian, caretaker, farmer, crafter |

### Cuidado Parental

| Campo | Tipo | Descripcion |
|---|---|---|
| `caretaker_id` | `str` o `None` | ID del cuidador (solo bebes GROWTH) |
| `dependent_id` | `str` o `None` | ID del bebe a cargo (solo cuidadores) |

Se limpian al transicionar GROWTH -> MATURATION o muerte de alguno de los dos.

### Inventario (Crafting)

| Campo | Tipo | Descripcion |
|---|---|---|
| `inventory_tools` | `list[dict]` | Max 2: `[{"type": int, "durability": float}]` |
| `inventory_resources` | `dict[int,int]` | `{ResourceType_value: cantidad}` |
| `equipped_clothing` | `int` o `None` | ClothingType equipado |
| `clothing_durability` | `float` | Durabilidad restante |
| `_craft_target` | `dict` o `None` | `{"type": "tool"/"clothing", "id": int}` |

### Cultura

| Campo | Tipo | Descripcion |
|---|---|---|
| `known_tokens` | `set[int]` | IDs de tokens de proto-lenguaje conocidos |
| `teaching_score` | `float` | Puntuacion de ensenanza |

### Metodos

```python
is_busy() -> bool                    # current_action_id != None y action_progress > 0
distance_to(other: Individual)       # Distancia euclidiana
distance_to_pos(px, py)              # Distancia a posicion
get_life_progress(current_tick)      # 0.0 (nacimiento) a 1.0 (muerte natural)
update_life_stage(current_tick)      # Actualiza life_stage segun progreso
die(tick, cause)                     # Marca como muerto
get_stats_dict() -> dict             # Todas las estadisticas para UI
```

---

## Immortal (`src/entities/immortal.py`)

Hereda de `Individual`. Slots adicionales: `is_revealed`, `reveal_tick`.

### Diferencias con Individual

| Aspecto | Mortal | Inmortal |
|---|---|---|
| Sexo | MALE o FEMALE | ASEXUAL |
| Etapa vital | Progresa GROWTH->EXTINCTION | Siempre FULLNESS |
| Techo facultades | 40-95 (derivado de PE) | 95 fijo para todas |
| Facultades iniciales | Base normal | Base x1.5 |
| Reproduccion | Si (en Plenitud) | No (REPRO siempre 0) |
| Muerte | 5 causas posibles | `die()` se ignora |
| Salud | 0-100 | Siempre 100 |
| Temperatura | Fluctua con ambiente | Siempre 37C |
| Enfermedades | Max 2 simultaneas | Limpiadas cada tick |
| Necesidades basicas | Pueden llegar a 0 | Nunca bajo `immortal_need_floor` (10) |

### Revelacion

Cada 1000 ticks: busca contemporaneos (nacidos dentro del 15% del ciclo vital). Si hay al menos 2 (`revelation_min_witnesses`) y todos estan muertos o en Extincion, el inmortal se revela.

### Metodos Propios

```python
get_life_progress(tick) -> 0.5          # Siempre mitad de Plenitud
update_life_stage(tick)                  # Siempre FULLNESS
die(tick, cause)                         # No-op
enforce_immortal_rules()                 # Aplica reglas de inmortalidad cada tick
check_revelation(members, tick)          # Verifica si es descubierto
```

---

## Tribe (`src/entities/tribe.py`)

Usa `__slots__`. Representa un grupo tribal con metricas culturales emergentes.

### Campos

**Identidad**: `id` (int), `name` (str), `color` (RGB), `member_ids` (list[str]), `territory_center_x/y` (float)

**Metricas culturales**: `avg_primordial` (ndarray[10]), `prev_avg_primordial`, `action_frequency` (dict), `ritual_actions` (set), `known_actions` (set), `cultural_drift` (float)

**Demografia**: `generation_count`, `total_births`, `total_deaths`

**Liderazgo**: `leader_id`, `leader_score`, `disorganized_until`, `tribe_relationships` (dict[int,float]), `tribe_mourning_until`

**Descubrimientos**: `agriculture_discovered` (bool), `fire_discovered` (bool), `domestication_discovered` (bool)

**Hoguera**: `campfire_fuel` (float), `campfire_x/y` (float)

**Cultura avanzada**: `language_tokens` (list[dict], max 30), `language_next_token_id`, `rituals`, `ritual_cooldowns`, `beliefs`, `belief_events` (max 50), `education_level`

**Comercio**: `trade_history` (list[dict])

### Metodos

```python
add_member(individual_id)     # Anade miembro
remove_member(individual_id)  # Elimina miembro
size -> int                   # Propiedad: len(member_ids)
get_stats_dict() -> dict      # Estadisticas para UI
```

---

## GeneticSystem (`src/entities/genetics.py`)

Gestiona la herencia de PE con influencia ambiental y mutacion.

### Atributos

- `biome_modifiers: dict[int, ndarray[10]]` -- Vectores de modificacion por bioma (fijos por seed). Cada bioma favorece 3-4 PE (+2 a +8) y penaliza 3-4 PE (-8 a -2).

### Metodos

```python
generate_initial_pe() -> ndarray[10]
    # Uniforme en [pe_initial_min=20, pe_initial_max=80]

inherit(parent1, parent2, biome, season) -> ndarray[10]
    # child_PE[i] = clip(
    #     parent1.PE[i] * w + parent2.PE[i] * (1-w)   # w ~ [0.3, 0.7]
    #     + biome_mod[i] * season_intensity * 0.3
    #     + normal(0, mutation_stddev=2.5),
    #     0.0, 100.0)

get_env_modifier(biome, season) -> ndarray[10]
    # biome_modifiers[biome] * SEASON_ENV_INTENSITY[season]
```
