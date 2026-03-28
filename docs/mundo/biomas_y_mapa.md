# Biomas y Mapa

Fuente de verdad para la generacion procedural del mundo, los 10 biomas,
la estructura de tiles y la perspectiva visual.

---

## 1. Dimensiones y Perspectiva

```
Tamano del mundo: 200 x 200 tiles
Tamano base de tile: 32 px en pantalla
Vista: cenital (top-down) con compresion Y = 0.65
Zoom continuo: 0.1 (aerea global) a 5.0 (detalle individual)
Resolucion de ventana: 1280 x 720, 60 fps
```

La compresion en el eje Y genera sensacion de profundidad sin recurrir a
proyeccion isometrica ni diagonal. Todos los tiles son rectangulos
horizontales; los edificios "sobresalen" hacia arriba mediante un efecto
3D (paralelogramo techo + pared lateral como fallback geometrico).

---

## 2. Generacion Procedural

### 2.1 Algoritmo General

El mapa se genera en `World.generate()` (`src/core/world.py`) usando un
esquema propio sin librerias externas de ruido:

1. **Zonas Voronoi distorsionadas** (`_generate_biome_zones`):
   - Se colocan ~30 semillas en posiciones aleatorias.
   - Cada semilla recibe un bioma del pool con pesos (ver 2.2).
   - Para cada tile se calcula la distancia a cada semilla, distorsionada
     por un mapa de ruido de valor (factor -12 a +12 por semilla).
   - Se asigna el bioma de la semilla mas cercana.
   - Restriccion: semillas VOLCANIC se mueven cerca de semillas MOUNTAIN.

2. **Suavizado de fronteras** (`_smooth_biomes`, 3 pasadas):
   - Voto mayoritario de los 8 vecinos.
   - Si un tile tiene < 3 vecinos iguales, adopta el bioma mas comun.

3. **Generacion de costa** (`_generate_coastline`):
   - 2 capas: todo tile terrestre adyacente a RIVER se convierte en COAST.
   - COAST no aparece en el pool de semillas, solo se genera aqui.

4. **Parametros internos** (fertilidad, peligro, recursos, temperatura):
   - Se genera un mapa de variacion con `_generate_noise_map(scale=0.04, octaves=2)`.
   - Cada tile combina la base del bioma con la variacion local y ruido gaussiano.

### 2.2 Pool de Biomas (pesos de semilla)

```python
_BIOME_POOL = (
    [FOREST]   * 7 +   # 23.3%
    [PRAIRIE]  * 7 +   # 23.3%
    [MOUNTAIN] * 4 +   # 13.3%
    [DESERT]   * 3 +   # 10.0%
    [JUNGLE]   * 2 +   #  6.7%
    [TUNDRA]   * 2 +   #  6.7%
    [SWAMP]    * 2 +   #  6.7%
    [VOLCANIC] * 1 +   #  3.3%
    [RIVER]    * 2      #  6.7%
)
# COAST no esta: se genera como franja automatica alrededor de RIVER.
```

### 2.3 Ruido de Valor Propio

`_generate_noise_map(rng, scale, octaves)` — sin Perlin ni libreria externa.

```python
for octave in range(octaves):
    freq  = scale * (2 ** octave)
    amp   = 1.0 / (2 ** octave)
    noise_grid = rng.random((noise_h, noise_w))
    # Interpolacion bilineal con smoothstep: 3t^2 - 2t^3
    result += interpolated_layer * amp

# Normalizar a [0, 1]
```

Cada capa usa una rejilla aleatoria con interpolacion cubica suave
(`_smoothstep`). Multiples octavas dan detalle fractal.

---

## 3. Los 10 Biomas

### 3.1 Enumeracion

```python
class Biome(IntEnum):   # src/core/config.py
    FOREST   = 0   # Bosque templado
    JUNGLE   = 1   # Selva tropical
    DESERT   = 2   # Desierto
    TUNDRA   = 3   # Tundra
    PRAIRIE  = 4   # Pradera
    MOUNTAIN = 5   # Montana
    COAST    = 6   # Costa/Playa
    SWAMP    = 7   # Pantano
    RIVER    = 8   # Rio/Lago
    VOLCANIC = 9   # Volcanico
```

### 3.2 Propiedades por Bioma

| Bioma | Fertilidad | Peligro | Velocidad | Temp. base (C) | Recursos tipicos |
|---|---|---|---|---|---|
| Bosque | 70 | 20 | x0.8 | 18 | Madera, fauna media |
| Selva | 85 | 50 | x0.6 | 30 | Frutos, fauna diversa |
| Desierto | 10 | 40 | x0.7 | 38 | Minerales, fauna escasa |
| Tundra | 15 | 45 | x0.6 | -5 | Fauna resistente |
| Pradera | 60 | 10 | x1.2 | 20 | Pastos, fauna de manada |
| Montana | 20 | 55 | x0.4 | 5 | Piedra, minerales |
| Costa | 40 | 15 | x1.0 | 22 | Arcilla, arena |
| Pantano | 50 | 35 | x0.5 | 25 | Fibra, plantas |
| Rio/Lago | 75 | 10 | x0.3 | 18 | Arcilla, agua |
| Volcanico | 5 | 80 | x0.3 | 35 | Obsidiana |

### 3.3 Diccionarios en Codigo

```python
BIOME_SPEED_MODIFIER = {
    FOREST: 0.8,   JUNGLE: 0.6,   DESERT: 0.7,   TUNDRA: 0.6,
    PRAIRIE: 1.2,  MOUNTAIN: 0.4, COAST: 1.0,     SWAMP: 0.5,
    RIVER: 0.3,    VOLCANIC: 0.3,
}

BIOME_BASE_FERTILITY = {
    FOREST: 70,  JUNGLE: 85,  DESERT: 10,  TUNDRA: 15,
    PRAIRIE: 60, MOUNTAIN: 20, COAST: 40,  SWAMP: 50,
    RIVER: 75,   VOLCANIC: 5,
}

BIOME_BASE_DANGER = {
    FOREST: 20,  JUNGLE: 50,  DESERT: 40,  TUNDRA: 45,
    PRAIRIE: 10, MOUNTAIN: 55, COAST: 15,  SWAMP: 35,
    RIVER: 10,   VOLCANIC: 80,
}

BIOME_BASE_TEMPERATURE = {
    FOREST: 18, JUNGLE: 30, DESERT: 38, TUNDRA: -5, PRAIRIE: 20,
    MOUNTAIN: 5, COAST: 22, SWAMP: 25, RIVER: 18, VOLCANIC: 35,
}
```

---

## 4. Estructura del Tile

Cada tile es una instancia de la dataclass `Tile` en `src/core/world.py`:

```python
@dataclass
class Tile:
    biome: Biome
    fertility: float          # Base (0-100) + variacion aleatoria +/-10
    danger: float             # Base (0-100) + variacion aleatoria +/-5
    resources: float          # fertility * 0.8 + variacion aleatoria
    env_modifier: ndarray     # Vector de 10 floats (influencia en PE)
    occupant_ids: list[str]   # IDs de individuos presentes
    objects: list             # Objetos decorativos en el tile

    # Agua y temperatura
    has_water: bool           # True para RIVER, COAST, SWAMP
    water_level: float        # 0-100 (RIVER=100, COAST=80, SWAMP=60)
    base_temperature: float   # Temperatura base del bioma (C)
    temperature_modifier: float  # Acumulado (estacion + hora + clima)

    # Modificadores de catastrofes/estaciones
    fertility_modifier: float
    danger_modifier: float
    resource_modifier: float

    # Desastres mejorados
    is_scorched: bool         # Tierra quemada (incendio forestal)
    scorched_recovery: float  # 0-100, al llegar a 100 se limpia
    temp_water_ticks: int     # Ticks de agua temporal (inundacion)
```

### 4.1 Valores Efectivos

```python
effective_fertility  = clamp(fertility  + fertility_modifier,  0, 100)
effective_danger     = clamp(danger     + danger_modifier,     0, 100)
effective_resources  = clamp(resources  + resource_modifier,   0, 100)
effective_temperature = base_temperature + temperature_modifier
```

### 4.2 Inicializacion de un Tile

```python
fertility = base_fert + (variacion - 0.5) * 20.0 + uniform(-5, 5)
danger    = base_danger + ((1.0 - variacion) - 0.5) * 10.0 + uniform(-3, 3)
resources = fertility * 0.8 + uniform(-5, 10)
has_water = biome in {RIVER, COAST, SWAMP}
water_level = 100.0 if has_water else 0.0
base_temperature = BIOME_BASE_TEMPERATURE[biome]
```

---

## 5. Recursos Visibles en el Mapa

Cada tile muestra su nivel de recursos como puntos coloreados:

| Nivel de recursos | Indicador visual |
|---|---|
| < 20 | Sin indicador |
| 20 - 40 | Punto amarillo tenue |
| 40 - 60 | Punto amarillo |
| 60 - 80 | Punto verde brillante |
| 80 - 100 | Punto verde intenso |

Con zoom alto (tile > 20px), los tiles con recursos > 50 muestran
multiples puntos. El color transiciona de amarillo a verde.

### 5.1 Regeneracion de Recursos del Tile

```python
# Cada tick, en World.regenerate_resources():
regen = tile.effective_fertility * 0.0001 * season_fertility_mod
tile.resources = min(100.0, tile.resources + regen)
```

---

## 6. Objetos Decorativos por Bioma

Definidos en `BIOME_OBJECTS` (`src/rendering/sprite_loader.py`).
Cada entrada es `(nombre_sprite, probabilidad)`:

| Bioma | Objetos (sprite, prob) |
|---|---|
| Bosque | pino (0.09), arbol_roble (0.06), arbusto_cuadrado (0.025) |
| Selva | palmera (0.07), arbusto_flores (0.03), hierba (0.04) |
| Desierto | cactus (0.06), piedra (0.02), arbol_seco (0.015) |
| Tundra | roca (0.025), cristal (0.01) |
| Pradera | arbusto_bayas (0.03), hierba (0.04), arbusto_flores (0.025) |
| Montana | roca (0.04), piedra (0.025) |
| Costa | piedra (0.015) |
| Pantano | sauce_lloron (0.04), hierba (0.03) |
| Rio | (ninguno) |
| Volcanico | roca (0.025) |

### 6.1 Distribucion Espacial

- **Biomas de cluster** (Bosque): sistema de clusters en grilla de 8 tiles.
  ~15% de las celdas contienen un cluster (radio ~4.2 tiles).
  Dentro del cluster la densidad sube x3.
- **Biomas dispersos** (Pradera, Costa, Desierto, Montana, Tundra, Volcanico,
  Selva, Pantano): distribucion uniforme evaluada con hash deterministico
  por coordenada.
- Los objetos no se dibujan cerca de edificios (zona bloqueada 3x3).

### 6.2 Escala de Objetos

```python
OBJECT_SCALE = {
    "pino":         1.8,  "arbol_roble":   2.2,
    "palmera":      1.9,  "arbol_seco":    1.5,
    "sauce_lloron": 2.0,
    # No listados = 1.0 (caben en 1 tile)
}
```

---

## 7. Biomas con Agua y Transitabilidad

```python
WATER_BIOMES = {RIVER, COAST, SWAMP}
# Niveles iniciales: River=100, Coast=80, Swamp=60
```

Los tiles con `has_water=True` sirven como fuentes de hidratacion para los
individuos (+80 sed). Los pozos construidos tambien marcan `has_water=True`.

### 7.1 Transitabilidad de Tiles de Agua

| Bioma | Transitable | Razon |
|-------|:-----------:|-------|
| RIVER | **No** | Agua profunda — rio/lago, impide el paso |
| COAST | Si | Playa/orilla, terreno solido |
| SWAMP | Si | Terreno fangoso pero caminable |

`World.is_walkable(x, y)` retorna `False` para **todos** los tiles RIVER,
independientemente de su nivel de peligro. Los individuos no pueden caminar,
spawnear ni nacer sobre agua.

El sistema de movimiento (`_apply_smoothed_movement`, `_move_towards`) verifica
`is_walkable_pos()` antes de actualizar la posicion. Si el tile destino es agua,
el individuo rebota (heading reflejado) y permanece en su posicion actual.

---

## 8. API Principal de World

| Metodo | Descripcion |
|---|---|
| `generate(biome_modifiers)` | Genera todo el mapa (Voronoi + parametros) |
| `get_tile(x, y)` | Tile en coordenadas enteras, None si fuera de rango |
| `get_tile_at_pos(fx, fy)` | Tile en posicion flotante (trunca a int) |
| `get_biome_at(x, y)` | Bioma de un tile |
| `find_nearest_biome(fx, fy, target, max_r)` | Tile mas cercano de un bioma |
| `find_nearest_resource(fx, fy, min_res, max_r)` | Tile con recursos suficientes |
| `find_nearest_water(fx, fy, max_r)` | Tile con agua potable mas cercano |
| `consume_resources(x, y, amount)` | Reduce recursos de un tile |
| `regenerate_resources(season_mod)` | Regenera recursos de todo el mapa |
| `is_walkable(x, y)` | True si se puede caminar (excluye RIVER — no transitable) |
| `is_walkable_pos(fx, fy)` | Wrapper flotante de is_walkable (trunca a int) |
| `clamp_position(x, y)` | Asegura posicion dentro de limites |
| `update_tile_temperatures(season, day, weather)` | Actualiza temp_modifier (cada ~50 ticks) |

---

## 9. Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/core/config.py` | Biome enum, diccionarios de propiedades, BIOME_COLORS |
| `src/core/world.py` | Clase World, Tile dataclass, generacion procedural |
| `src/rendering/tiles.py` | TileRenderer, tinte estacional, objetos decorativos |
| `src/rendering/sprite_loader.py` | BIOME_OBJECTS, OBJECT_SCALE, carga de sprites |
| `src/rendering/camera.py` | Camara con zoom, pan, perspectiva Y=0.65 |
