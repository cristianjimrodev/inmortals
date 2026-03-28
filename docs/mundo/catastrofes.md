# Catastrofes

Fuente de verdad para los 7 tipos de desastre natural, su generacion,
efectos sobre el mundo, dano a edificios y mecanicas de recuperacion.

---

## 1. Los 7 Tipos de Catastrofe

```python
class CatastropheType(Enum):   # src/core/config.py
    DROUGHT   = "drought"      # Sequia
    FLOOD     = "flood"        # Inundacion
    EARTHQUAKE = "earthquake"  # Terremoto
    ERUPTION  = "eruption"     # Erupcion volcanica
    STORM     = "storm"        # Tormenta
    PLAGUE    = "plague"        # Plaga/Peste
    WILDFIRE  = "wildfire"     # Incendio forestal
```

---

## 2. Tabla de Efectos

Definidos en `CATASTROPHE_EFFECTS` (`src/core/environment.py`):

| Catastrofe | Fertilidad | Recursos | Peligro | Duracion (ticks) | Radio | Biomas preferidos |
|---|---|---|---|---|---|---|
| **Sequia** | -30 | -40 | +10 | 2,000 - 10,000 | 10 - 30 | Pradera, Desierto, Bosque |
| **Inundacion** | +10 | -20 | +40 | 500 - 3,000 | 5 - 20 | Rio, Pantano, Costa |
| **Terremoto** | -10 | -15 | +50 | 100 - 500 | 8 - 25 | Montana, Volcanico |
| **Erupcion** | -50 | -60 | +80 | 1,000 - 5,000 | 5 - 15 | Volcanico |
| **Tormenta** | +5 | -10 | +30 | 200 - 1,000 | 10 - 35 | Costa, Pradera |
| **Plaga** | -20 | -30 | +20 | 3,000 - 15,000 | 8 - 20 | Pantano, Selva |
| **Incendio** | -40 | -50 | +60 | 500 - 3,000 | 5 - 25 | Bosque, Pradera, Selva |

---

## 3. Generacion de Catastrofes

### 3.1 Probabilidad Base

```python
catastrophe_base_prob   = 0.0001   # Probabilidad por tick
catastrophe_min_interval = 10000   # Ticks minimos entre catastrofes
```

Cada tick, si ha pasado suficiente tiempo desde la ultima catastrofe,
se evalua si ocurre una nueva con probabilidad `0.0001` (~1 catastrofe
cada 10,000 ticks en promedio, respetando el intervalo minimo).

### 3.2 Seleccion por Estacion

Los pesos de probabilidad varian segun la estacion actual:

```python
SEASON_CATASTROPHE_WEIGHTS = {
    SPRING: {
        FLOOD: 3.0, STORM: 2.0, EARTHQUAKE: 1.0, PLAGUE: 1.5,
    },
    SUMMER: {
        DROUGHT: 3.0, WILDFIRE: 3.0, ERUPTION: 1.0, STORM: 1.0,
    },
    AUTUMN: {
        STORM: 2.5, FLOOD: 2.0, EARTHQUAKE: 1.5, PLAGUE: 1.0,
    },
    WINTER: {
        STORM: 3.0, EARTHQUAKE: 1.5, DROUGHT: 0.5, FLOOD: 1.0,
    },
}
```

Los pesos se normalizan a probabilidades. Observaciones:
- **Verano** = sequias e incendios forestales.
- **Primavera** = inundaciones y plagas.
- **Invierno** = tormentas; sequias e incendios no aparecen.
- Las erupciones solo ocurren en verano.

### 3.3 Epicentro

Se elige una posicion aleatoria en el mapa. Se intenta mover hacia un
bioma preferido (hasta 10 intentos):

```python
for _ in range(10):
    tile = world.get_tile(center_x, center_y)
    if tile and tile.biome in preferred_biomes:
        break
    center_x = randint(0, world.width)
    center_y = randint(0, world.height)
```

### 3.4 Intensidad

```python
intensity = uniform(0.3, 1.0)
```

La intensidad modula la fuerza de todos los efectos.

---

## 4. Aplicacion de Efectos

### 4.1 Formula General

Para cada tile dentro del radio:

```python
dist = sqrt(dx^2 + dy^2)
if dist > radius:
    continue

falloff  = 1.0 - (dist / radius)    # Decaimiento lineal con distancia
strength = intensity * falloff

tile.fertility_modifier += fertility_change * strength
tile.danger_modifier    += danger_change * strength
tile.resource_modifier  += resource_change * strength
```

Los efectos se acumulan sobre los modificadores del tile (no reemplazan).

### 4.2 Efectos Mejorados por Tipo

Ademas del cambio base en fertilidad/peligro/recursos, cada tipo tiene
efectos especiales:

#### Inundacion (FLOOD)
- Crea **agua temporal** en los tiles afectados:
  ```python
  tile.temp_water_ticks = max(existing, int(1000 * strength))
  ```
- Dana **edificios** en el radio: **30 HP** de dano.

#### Incendio Forestal (WILDFIRE)
- Deja **tierra quemada** en tiles de Bosque, Pradera y Selva:
  ```python
  tile.is_scorched = True
  tile.scorched_recovery = 0.0
  ```
- La tierra quemada se recupera lentamente (ver seccion 6).

#### Terremoto (EARTHQUAKE)
- Dana **edificios** en el radio: **40 HP** de dano.
  ```python
  building.build_progress = max(0.0,
      build_progress - damage * falloff * intensity)
  ```

#### Sequia (DROUGHT)
- **Drena agua** de los tiles afectados:
  ```python
  tile.temp_water_ticks = 0
  ```
- Reduce fertilidad (-30) y recursos (-40) del terreno.

#### Plaga (PLAGUE)
- Modifica terreno (fertilidad -20, recursos -30, peligro +20).
- Siembra la enfermedad "peste" en individuos cercanos al epicentro
  a traves de `DiseaseSystem.seed_plague(individual, tick)`.

#### Erupcion (ERUPTION)
- El desastre mas devastador: fertilidad -50, recursos -60, peligro +80.
- Solo en biomas volcanicos.

#### Tormenta (STORM)
- Efecto mixto: fertilidad +5 (la lluvia fertiliza), recursos -10,
  peligro +30.
- Radio amplio (10-35 tiles).

---

## 5. Dano a Edificios

Los terremotos e inundaciones danan edificios dentro del radio:

```python
if cat_type in (EARTHQUAKE, FLOOD):
    damage = 40.0 if EARTHQUAKE else 30.0
    for building in building_system.buildings:
        dist = distance(building, epicenter)
        if dist <= radius:
            falloff = 1.0 - (dist / radius)
            building.build_progress -= damage * falloff * intensity
            building.build_progress = max(0.0, build_progress)
```

`Environment.update()` recibe `building_system` como parametro para
poder aplicar este dano. Si `building_system` es None, no se aplica.

Un edificio con `build_progress = 0` queda completamente destruido y
debe ser reconstruido desde cero.

---

## 6. Reversion y Recuperacion

### 6.1 Reversion al Terminar

Cuando una catastrofe agota su duracion, se revierten sus efectos con
un factor del **70%** (el 30% restante es huella permanente):

```python
def _revert_catastrophe_effects(cat, world):
    revert_factor = 0.7
    for cada tile afectado:
        tile.fertility_modifier -= fertility_change * strength * revert_factor
        tile.danger_modifier    -= danger_change * strength * revert_factor
        tile.resource_modifier  -= resource_change * strength * revert_factor
```

### 6.2 Tierra Quemada

Los tiles con `is_scorched=True` se recuperan gradualmente:

```python
# Cada tick en _update_tile_effects():
tile.scorched_recovery += 0.0002
if tile.scorched_recovery >= 1.0:
    tile.is_scorched = False
    tile.scorched_recovery = 0.0
```

Tiempo de recuperacion completa: ~5,000 ticks (unos 0.6 dias simulados).

### 6.3 Agua Temporal

Los tiles inundados pierden su agua temporal a razon de 1 tick por tick:

```python
if tile.temp_water_ticks > 0:
    tile.temp_water_ticks -= 1
```

Duracion maxima: ~1,000 ticks (segun strength).

---

## 7. Dataclass de Catastrofe

```python
@dataclass
class Catastrophe:                    # src/core/environment.py
    cat_type: CatastropheType
    center_x: int                     # Epicentro X
    center_y: int                     # Epicentro Y
    radius: int                       # Radio de efecto (tiles)
    intensity: float                  # 0.3 - 1.0
    duration: int                     # Ticks restantes
    start_tick: int                   # Tick de inicio
    total_duration: int               # Duracion total original

    @property
    def progress(self) -> float:
        """0.0 = inicio, 1.0 = fin."""
        elapsed = total_duration - duration
        return elapsed / max(total_duration, 1)
```

---

## 8. Historial

Cada catastrofe se registra en `Environment.catastrophe_history`:

```python
{
    "type": cat.cat_type.value,       # String (ej: "flood")
    "tick": tick,                     # Tick de inicio
    "center": (center_x, center_y),  # Epicentro
    "radius": radius,
    "intensity": intensity,           # 0.3-1.0
}
```

---

## 9. Flujo de Ejecucion

```
Environment.update(tick, world, season, building_system)
  |
  |-- regenerate_resources(season_mod)
  |-- _update_catastrophes(world)
  |     |-- Para cada activa: duration -= 1
  |     |-- Si agotada: _revert_catastrophe_effects(70%)
  |-- _check_new_catastrophe(tick, world, season, building_system)
  |     |-- Respetar min_interval
  |     |-- random < catastrophe_base_prob?
  |     |-- _generate_catastrophe(tick, world, season)
  |     |-- _apply_catastrophe_effects(cat, world, building_system)
  |-- _update_tile_effects(world)
        |-- Recuperar tiles quemados (+0.0002/tick)
        |-- Decrementar agua temporal (-1/tick)
```

---

## 10. Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/core/environment.py` | Environment, Catastrophe, CATASTROPHE_EFFECTS, SEASON_CATASTROPHE_WEIGHTS |
| `src/core/config.py` | CatastropheType enum, catastrophe_base_prob, catastrophe_min_interval |
| `src/core/world.py` | Tile (is_scorched, temp_water_ticks, fertility_modifier, etc.) |
| `src/systems/building.py` | Building.build_progress (afectado por dano) |
| `src/systems/disease.py` | DiseaseSystem.seed_plague() (para catastrofe PLAGUE) |
