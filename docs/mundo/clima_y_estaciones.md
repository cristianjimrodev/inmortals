# Clima y Estaciones

Fuente de verdad para el ciclo estacional, el ciclo dia/noche, el sistema
climatico (precipitacion, viento, temperatura) y el sistema de agua en tiles.

---

## 1. Estaciones

### 1.1 Ciclo Estacional

Cuatro estaciones rotan ciclicamente. Cada una dura **648,000 ticks**
(~7.5 dias reales a velocidad x1).

```python
class Season(IntEnum):   # src/core/config.py
    SPRING = 0   # Primavera
    SUMMER = 1   # Verano
    AUTUMN = 2   # Otono
    WINTER = 3   # Invierno

# Calculo en TimeSystem:
season_idx = (tick_count // ticks_per_season) % 4
season_progress = (tick_count % ticks_per_season) / ticks_per_season
```

### 1.2 Efectos Estacionales

#### Fertilidad del Terreno

```python
SEASON_FERTILITY_MOD = {SPRING: 1.3, SUMMER: 1.1, AUTUMN: 0.8, WINTER: 0.5}
```

Se aplica a la regeneracion de recursos de cada tile cada tick:

```python
regen = tile.effective_fertility * 0.0001 * SEASON_FERTILITY_MOD[season]
```

#### Presion Selectiva (herencia genetica)

```python
SEASON_ENV_INTENSITY = {SPRING: 0.8, SUMMER: 1.0, AUTUMN: 0.8, WINTER: 1.5}
# Invierno ejerce la mayor presion selectiva sobre PE heredados.
```

#### Temperatura

```python
SEASON_TEMPERATURE_MOD = {SPRING: 0, SUMMER: +8, AUTUMN: -3, WINTER: -10}
# Se suma a la temperatura base del bioma.
```

#### Comida Silvestre Estacional

Multiplicadores de spawn por estacion y tipo de alimento
(reemplazan el antiguo `winter_food_spawn_mult`):

| Estacion | Cestas de fruta | Setas |
|---|---|---|
| Primavera | x1.3 | x0.8 |
| Verano | x1.0 | x0.5 |
| Otono | x0.6 | x1.5 |
| Invierno | x0.2 | x0.3 |

```python
# En SimConfig:
seasonal_food_cesta = {0: 1.3, 1: 1.0, 2: 0.6, 3: 0.2}
seasonal_food_seta  = {0: 0.8, 1: 0.5, 2: 1.5, 3: 0.3}
```

Las setas son abundantes en otono y escasas en verano. Las cestas de fruta
dominan en primavera y casi desaparecen en invierno.

#### Tinte Visual Estacional

Cada estacion aplica un overlay RGBA sobre los tiles de terreno:

```python
_SEASON_TINT = {
    SPRING: (230, 255, 230, 20),   # Verde suave
    SUMMER: (255, 250, 220, 15),   # Amarillo calido
    AUTUMN: (255, 230, 200, 25),   # Naranja tenue
    WINTER: (220, 230, 255, 20),   # Azul frio
}
```

#### Distribucion de Catastrofes

Cada estacion pondera de forma diferente los tipos de catastrofe
(ver `docs/mundo/catastrofes.md`).

---

## 2. Ciclo Dia/Noche

Implementado en `TimeSystem` (`src/core/time_system.py`).

### 2.1 Constantes

```
ticks_per_day = 86,400
```

### 2.2 Propiedades Temporales

```python
time_of_day = (tick_count % ticks_per_day) / ticks_per_day
# 0.0 = medianoche, 0.25 = amanecer, 0.5 = mediodia, 0.75 = anochecer

is_night = time_of_day < 0.20 or time_of_day > 0.80
# Noche = ~40% del tiempo

is_dawn_dusk = (0.20 <= tod <= 0.30) or (0.70 <= tod <= 0.80)
# Periodos de transicion (amanecer/anochecer)
```

### 2.3 Factor de Luz (Sinusoidal)

```python
daylight_factor = max(0.0, sin(time_of_day * pi))
# 0.0 = noche profunda, 1.0 = mediodia pleno
```

El factor sigue una curva sinusoidal suave con un unico pico al mediodia.

### 2.4 Temperatura por Hora

```python
day_temperature_mod = (daylight_factor - 0.5) * 10.0
# Rango: -5 C (medianoche) a +5 C (mediodia)
```

### 2.5 Overlay Nocturno

El renderer aplica un overlay azul oscuro proporcional a `(1 - daylight_factor)`:
- Noche profunda: overlay maximo (mundo visible pero oscuro)
- Mediodia: sin overlay
- Amanecer/anochecer: transicion suave

---

## 3. Sistema Climatico

Implementado en `WeatherSystem` (`src/core/weather.py`).

### 3.1 Estado Climatico

```python
@dataclass
class WeatherState:
    temperature_global_mod: float   # +/-3.0 C
    precipitation: Precipitation    # NONE(0), LIGHT_RAIN(1), HEAVY_RAIN(2), SNOW(3)
    wind_speed: float               # 0.0 a 15.0
    wind_direction_x: float         # Componente X del vector de viento
    wind_direction_y: float         # Componente Y del vector de viento
    ticks_until_change: int         # 500-2000 ticks hasta proximo cambio
```

### 3.2 Cambio de Clima

El clima cambia cuando `ticks_until_change` llega a 0. Se genera un nuevo
estado completo:

```python
# Duracion hasta proximo cambio:
ticks_until_change = randint(weather_change_min=500, weather_change_max=2000)

# Temperatura fluctuante:
temperature_global_mod = uniform(-3.0, +3.0)

# Viento:
wind_speed = uniform(0.0, wind_max_speed=15.0)
# Direccion aleatoria (angulo 0 a 2*pi)
```

### 3.3 Precipitacion

Cuatro tipos con probabilidades dependientes de la estacion:

```python
class Precipitation(IntEnum):
    NONE       = 0
    LIGHT_RAIN = 1
    HEAVY_RAIN = 2
    SNOW       = 3
```

| Estacion | Despejado | Lluvia leve | Lluvia fuerte | Nieve |
|---|---|---|---|---|
| Primavera | 40% | 35% | 20% | 5% |
| Verano | 60% | 25% | 15% | 0% |
| Otono | 30% | 30% | 30% | 10% |
| Invierno | 30% | 15% | 15% | 40% |

### 3.4 Penalizaciones de Velocidad

La precipitacion reduce la velocidad de movimiento de los individuos:

| Precipitacion | Multiplicador |
|---|---|
| Despejado | x1.0 |
| Lluvia leve | x0.95 |
| Lluvia fuerte | x0.85 |
| Nieve | x0.7 |

```python
# En WeatherSystem.get_speed_modifier():
SNOW       -> snow_speed_penalty   (0.7)
HEAVY_RAIN -> rain_speed_penalty   (0.85)
LIGHT_RAIN -> 0.95
NONE       -> 1.0
```

### 3.5 Persistencia

```python
# Guardado:  weather_system.get_state_dict()
# Carga:     weather_system.load_state_dict(data)
# NOTA: usar get_state_dict/load_state_dict, NO get_state/load_state
```

---

## 4. Temperatura Efectiva

La temperatura de un tile combina multiples fuentes:

```python
effective_temp = (
    base_temperature        # Del bioma (ej: Tundra = -5)
    + season_mod            # SEASON_TEMPERATURE_MOD (ej: Invierno = -10)
    + day_temp_mod          # -5 a +5 segun hora del dia
    + weather_global_mod    # +/-3 fluctuacion climatica
    + temperature_modifier  # Acumulado de catastrofes u otros efectos
)
```

Ejemplos: Selva verano mediodia +2 clima = 45C. Tundra invierno medianoche
-3 clima = -23C. `World.update_tile_temperatures()` se llama cada ~50 ticks.

---

## 5. Sistema de Agua en Tiles

### 5.1 Fuentes de Agua

```python
WATER_BIOMES = {RIVER, COAST, SWAMP}
# Niveles iniciales:
#   RIVER = 100.0
#   COAST =  80.0
#   SWAMP =  60.0
```

Los individuos beben de tiles con `has_water=True` y `water_level > 10`
o de pozos construidos (BuildingType.WELL).

### 5.2 Dinamica del Agua

```python
# Lluvia (cada 100 ticks aprox):
lluvia_leve  -> +0.1 water_level
lluvia_fuerte -> +0.2 water_level

# Evaporacion (cada 100 ticks aprox):
normal -> -0.01 water_level
desierto -> -0.02 water_level (x2)
```

Las catastrofes FLOOD crean tiles con `temp_water_ticks > 0` (actuan como
agua temporal, decrementan 1/tick). Las catastrofes DROUGHT drenan toda el
agua temporal. Ver `docs/mundo/catastrofes.md`.

---

## 6. Velocidad de Simulacion

```python
# TimeSystem.advance(dt_real):
accumulator += dt_real * base_tps * speed_multiplier
ticks = int(accumulator)
# base_tps=10.0, speed_multiplier: 0.0-200.0. A x1: 10 ticks/s, max x200: 2000 ticks/s
```

---

## 7. Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/core/time_system.py` | TimeSystem: ticks, estaciones, dia/noche |
| `src/core/weather.py` | WeatherSystem, WeatherState |
| `src/core/environment.py` | Environment: estaciones en catastrofes, regeneracion |
| `src/core/config.py` | Constantes: SEASON_*, Precipitation, SimConfig |
| `src/core/world.py` | Agua en tiles, update_tile_temperatures |
| `src/rendering/renderer.py` | Overlay nocturno (daylight_factor) |
| `src/rendering/tiles.py` | Tinte estacional (_SEASON_TINT) |
| `src/rendering/ui.py` | Panel de clima en UI |
