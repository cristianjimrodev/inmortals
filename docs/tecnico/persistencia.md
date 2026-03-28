# Sistema de Persistencia - INMORTALS

## Descripcion General

Guardado automatico periodico, carga de partidas, y simulacion offline (catchup de ticks transcurridos mientras la aplicacion estuvo cerrada).

**Archivos**:
- `src/core/persistence.py` -- Clase `Persistence`, funciones `serialize_simulation_state()`, `deserialize_simulation_state()`
- Directorio de guardado: `src/data/saves/`
- Formato: JSON con indentacion (`autosave.json`)

---

## Clase Persistence

```python
class Persistence:
    def should_autosave(self) -> bool
        # True si elapsed >= autosave_interval_seconds (300s = 5 min)

    def save(self, state: dict, filename="autosave.json")
        # Anade save_timestamp y save_version("1.0")
        # Convierte numpy/sets/enums a JSON via _make_serializable()

    def load(self, filename="autosave.json") -> dict | None
        # Retorna dict o None si no existe

    def save_exists(self, filename="autosave.json") -> bool

    def get_offline_ticks(self, save_data: dict) -> int
        # int(elapsed_seconds * base_tps)

    def list_saves(self) -> list[str]
```

### Momento de Guardado
- **Autoguardado**: cada 300 segundos reales (verificado en cada tick)
- **Al cerrar**: `sim.save()` en bloque `finally` de main.py

---

## Estructura del JSON

### Nivel Superior

```json
{
  "save_timestamp": 1708456789.123,
  "save_version": "1.0",
  "config_seed": 42,
  "time": { "tick_count": 150000, "speed_multiplier": 10.0, "paused": false },
  "individuals": [ ... ],
  "dead_individuals": [ ... ],
  "tribes": { "0": {...}, "1": {...}, "2": {...} },
  "needs_matrices": { "W": [[...]], "V": [[...]] },
  "environment": { "last_catastrophe_tick": 0, "catastrophe_history": [] },
  "weather": { ... },
  "buildings": [ ... ],
  "animals": [ ... ],
  "agriculture": { "crop_plots": [...] },
  "event_log": [ ... ]
}
```

### Individuo (~30+ campos)

```json
{
  "id": "T0-G0-000",
  "is_immortal": false,
  "sex": "M",
  "tribe_id": 0,
  "birth_tick": -1166400,
  "x": 95.3, "y": 72.8,
  "primordial_elements": [45.2, 62.1, 38.5, ...],
  "faculties": [28.5, 35.1, 42.0, ...],
  "faculty_ceilings": [72.0, 68.5, 81.3, ...],
  "needs": [65.0, 78.0, 0.0, 55.0, 72.0, ...],
  "discovered_actions": [0, 3, 7, 12],
  "current_action_id": null,
  "action_progress": 0,
  "is_alive": true,
  "death_tick": null,
  "death_cause": null,
  "life_stage": 2,
  "action_history": [3, 7, 0, 12],
  "relationships": {"T1-G0-005": 15.5},
  "parent_ids": null,
  "caretaker_id": null,
  "dependent_id": null,
  "body_temperature": 37.0,
  "health": 95.2,
  "diseases": [],
  "immunity": {},
  "physical_traits": {"strength": 52.3, "endurance": 48.1, "agility": 55.0, "resilience": 60.2},
  "personality_curiosity": 55.2,
  "personality_aggression": 38.7,
  "personality_sociability": 62.1,
  "personality_courage": 45.8,
  "personality_industriousness": 71.3,
  "emotion_happiness": 52.0,
  "emotion_fear": 48.5,
  "emotion_anger": 50.0,
  "emotion_sadness": 50.0,
  "emotion_curiosity": 55.0,
  "emotion_contentment": 51.0,
  "food_memory": [{"x": 90, "y": 70, "tick": 148000, "value": 70}],
  "danger_memory": [],
  "safe_spots": [{"x": 95, "y": 73}],
  "trusted_individuals": ["T0-G0-001"],
  "mourning_target_id": null,
  "mourning_end_tick": null,
  "mourning_intensity": 0.0,
  "current_role": "builder"
}
```

Campos adicionales de inmortales: `"is_revealed": false, "reveal_tick": null`.

### Tribu

```json
{
  "id": 0, "name": "Tribu 1", "color": [220, 50, 50],
  "member_ids": ["T0-G0-000", "T0-G0-001"],
  "territory_center_x": 95.0, "territory_center_y": 73.0,
  "avg_primordial": [50.1, 55.3, ...],
  "action_frequency": {"0": 0.15, "3": 0.08},
  "ritual_actions": [3],
  "known_actions": [0, 3, 7, 12],
  "cultural_drift": 0.025,
  "generation_count": 0, "total_births": 2, "total_deaths": 1,
  "leader_id": "T0-G0-001", "leader_score": 85.2,
  "disorganized_until": 0,
  "tribe_relationships": {"1": 15.0, "2": -5.0},
  "tribe_mourning_until": 0,
  "agriculture_discovered": false
}
```

### Edificio

```json
{
  "building_type": 0, "x": 95, "y": 73, "tribe_id": 0,
  "build_progress": 100.01, "health": 100.0,
  "builder_ids": ["T0-G0-001"],
  "food_stored": 0.0
}
```

### Animal

```json
{
  "animal_id": 1, "animal_type": 0,
  "x": 45.3, "y": 82.1,
  "origin_x": 44.0, "origin_y": 80.0,
  "heading_x": 0.3, "heading_y": -0.1
}
```

### Clima (WeatherSystem)

```json
{
  "precipitation": 0,
  "temperature_global_mod": 1.5,
  "wind_speed": 0.3, "wind_direction": 2.1,
  "next_change_tick": 152000
}
```

**IMPORTANTE**: Los metodos son `get_state_dict()` / `load_state_dict()`, NO `get_state`/`load_state`.

### Agricultura

```json
{
  "crop_plots": [{
    "x": 90, "y": 68, "farm_x": 89, "farm_y": 67,
    "tribe_id": 0, "crop_type": 0, "growth_stage": 2,
    "growth_progress": 45.0, "soil_quality": 75.0,
    "water_level": 60.0, "pest_level": 5.0, "last_crop_type": -1
  }]
}
```

### Individuos Muertos (genealogia)

Solo datos minimos: `id, death_tick, death_cause, parent_ids, tribe_id`.

---

## Serializacion (`serialize_simulation_state`)

Recorre todos los subsistemas y genera un dict JSON-serializable completo:

1. Individuos: todos los campos (~30+), ndarray como listas
2. Muertos: solo datos de genealogia
3. Tribus: estado completo con metricas culturales, liderazgo, diplomacia
4. Matrices W(6x10) y V(5x20) del NeedsSystem
5. Entorno: historial de catastrofes
6. Clima: `WeatherSystem.get_state_dict()`
7. Edificios: tipo, posicion, tribu, progreso, salud, `food_stored`
8. Animales: todos los campos de Animal
9. Agricultura: `AgricultureSystem.get_state_dict()`
10. Event log: ultimas 500 entradas

### Conversion de Tipos (`_make_serializable`)

| Tipo Python | Tipo JSON |
|---|---|
| `np.ndarray` | list |
| `np.integer` | int |
| `np.floating` | float |
| `set` | list |
| `Sex`, `LifeStage` | `.value` (str/int) |
| objetos con `__dict__` | dict recursivo |

---

## Deserializacion (`deserialize_simulation_state`)

1. `TimeSystem.load_state()`
2. `NeedsSystem.load_weight_matrices()`
3. Recrear individuos (Individual o Immortal segun `is_immortal`)
4. Reconstruir `individual_index` (dict[str, Individual])
5. Recrear tribus con todos los campos
6. Restaurar entorno y catastrofes
7. Restaurar clima: `WeatherSystem.load_state_dict()`
8. Recrear edificios y `_building_map` (dict[(x,y), Building])
9. Recrear animales
10. Restaurar agricultura: `AgricultureSystem.load_state_dict()`
11. Recrear muertos (minimos, para genealogia)

---

## Retrocompatibilidad

Todos los campos nuevos usan `.get()` con valores por defecto:

```python
ind.body_temperature = ind_data.get("body_temperature", config.body_temp_normal)
ind.health = ind_data.get("health", config.health_initial)
ind.emotion_happiness = ind_data.get("emotion_happiness", 50.0)
# ...etc
```

Expansiones manejadas:
- Array de needs de 15 a 16 (adicion de THIRST)
- `faculty_ceilings` ausente: recalcula desde PE
- Edificios ausentes: crea puntos de reunion iniciales
- Clima ausente: inicializa nuevo WeatherSystem
- Agricultura ausente: no carga parcelas

---

## Simulacion Offline (Catchup)

Al cargar, se calculan los ticks transcurridos:

```python
offline_ticks = int(elapsed_seconds * base_tps)  # base_tps = 10.0
```

### Limites
- Maximo **3 dias simulados** (86,400 x 3 = 259,200 ticks)

### Tick Simplificado (`_offline_tick`)

Solo ejecuta:
1. `NeedsSystem.decay()` (sin penalizacion por distancia)
2. `LifecycleSystem.update()`
3. `check_death()` (mortales)
4. `enforce_immortal_rules()` (inmortales)

**NO ejecuta**: IA, movimiento, construccion, agricultura, ecologia, cultura, comercio, emociones, clima, entorno, renderizado.

---

## Regeneracion del Mundo

El mapa es **determinista** dado el seed. No se guarda, se regenera:

```python
sim.world.generate(sim.genetics.biome_modifiers)
```

Esto ahorra espacio: 200x200 tiles no necesitan serializarse.
