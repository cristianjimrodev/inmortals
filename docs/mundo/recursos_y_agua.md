# Recursos y Agua

Fuente de verdad para los recursos recolectables, el sistema de alimentos
(cestas, setas, cosechas, caza), las fuentes de agua y la hidratacion.

---

## 1. Recursos Recolectables

### 1.1 Los 5 Tipos

```python
class ResourceType(IntEnum):   # src/core/config.py
    WOOD  = 0   # Madera
    STONE = 1   # Piedra
    FIBER = 2   # Fibra
    CLAY  = 3   # Arcilla
    HIDE  = 4   # Piel (NO spawna en mapa)
```

**HIDE es especial**: solo se obtiene al cazar animales. No aparece como
nodo en el mapa. La cantidad depende del animal y de si el cazador tiene
cuchillo de piedra (`hide_yield * knife_mult`).

### 1.2 Spawn por Bioma

Cada tipo de recurso (excepto HIDE) spawna en biomas especificos:

```python
RESOURCE_SPAWN_BIOMES = {
    WOOD:  {FOREST, JUNGLE},
    STONE: {MOUNTAIN, PRAIRIE},
    FIBER: {PRAIRIE, SWAMP},
    CLAY:  {RIVER, COAST},
}
```

### 1.3 Configuracion de Spawn

```python
resource_spawn_interval   = 250     # Ticks entre intentos de spawn
resource_max_per_type     = 40      # Maximo de nodos por tipo en el mapa
resource_initial_per_type = 15      # Nodos iniciales por tipo al generar mundo
resource_collect_range    = 1.2     # Distancia maxima para recolectar
```

### 1.4 ResourceNode (Dataclass)

```python
@dataclass
class ResourceNode:                 # src/core/world.py
    node_id: int
    resource_type: ResourceType
    x: float
    y: float
    amount: int = 3                 # Unidades restantes por nodo
```

### 1.5 API de Recursos en World

| Metodo | Descripcion |
|---|---|
| `spawn_resource(resource_type=None)` | Spawna nodo en bioma apropiado. Si type=None, elige aleatorio (excluye HIDE). 30 intentos. |
| `find_nearest_resource_node(fx, fy, type=None, max_r=30)` | Nodo mas cercano (opcionalmente de un tipo). Ignora nodos vacios. |
| `consume_resource_node(node_id, amount=1)` | Consume unidades. Elimina nodo si vacio. Retorna cantidad consumida. |
| `count_resources_by_type(resource_type)` | Cuenta nodos con amount > 0 de un tipo. |

### 1.6 Renderizado de Recursos

Sprites en `src/assets/objetos/`. Fallback a formas geometricas coloreadas:

| Recurso | Forma | Color RGB |
|---|---|---|
| Madera | Cuadrado | (139, 90, 43) |
| Piedra | Rombo | (160, 160, 160) |
| Fibra | Triangulo | (180, 200, 100) |
| Arcilla | Circulo | (190, 130, 80) |

---

## 2. Sistema de Alimentos

Existen **4 formas de reducir el hambre** de un individuo. Las acciones
abstractas (A[0]-A[49]) **NUNCA** modifican la necesidad de hambre.

### 2.1 Cestas de Fruta

```
Hunger value:  +70
Spawn:         cada 150 ticks
Maximo:        60 en el mapa
Iniciales:     20 + 5 por tribu
Sprite:        src/assets/objetos/cesta_frutas.png
```

Se generan en cualquier tile caminable del mapa.

### 2.2 Setas

```
Hunger value:  +30
Spawn:         cada 200 ticks
Maximo:        30 en el mapa
Iniciales:     10
Sprite:        src/assets/objetos/seta.png
Biomas preferidos: Bosque, Selva, Pantano (70% probabilidad)
                   Otros biomas: 30% probabilidad
```

### 2.3 Cosechas (Agricultura)

Generadas al cosechar parcelas agricolas. Requiere que la tribu haya
descubierto agricultura (F_avg >= 25):

| Cultivo | Hunger value | Ticks de crecimiento |
|---|---|---|
| Grano | +50 | 60,000 |
| Tuberculo | +40 | 40,000 |
| Fruta cultivada | +60 | 80,000 |

El valor real se modifica por:
```python
hunger_value * soil_mod * pest_mod * (1 + storage_bonus)
# storage_bonus = 0.2 si la tribu tiene almacen construido
```

Ver `docs/sociedad/` para detalles del sistema de agricultura.

### 2.4 Caza de Animales

Tres tipos de animales cazables:

| Animal | Hunger value | Velocidad | Radio vagabundeo | Biomas |
|---|---|---|---|---|
| Conejo | +25 | 0.06 | 4 tiles | Bosque, Pradera, Selva |
| Ciervo | +55 | 0.04 | 6 tiles | Bosque, Pradera, Pantano |
| Jabali | +80 | 0.03 | 5 tiles | Bosque, Selva, Pantano |

```
Spawn:     cada 300 ticks (animal_spawn_interval)
Maximo:    8 en mapa (animal_max_count)
Iniciales: 4 (animal_initial_count)
Rango de captura: 0.8 tiles (animal_catch_range)
Sprites:   src/assets/objetos/conejo.png, ciervo.png, jabali.png
```

Si el cazador tiene un bebe dependiente a <= 3 tiles, ambos reciben
el 60% del valor nutritivo.

### 2.5 Prioridad de Busqueda de Comida (IA)

La IA sigue este orden cuando un individuo tiene hambre:

1. **Almacen tribal** -- retirar comida almacenada (si hay y esta cerca)
2. **Comida en el mapa** -- cestas, setas o cosechas cercanas
3. **Cazar animal** -- buscar presa y perseguirla

### 2.6 Comida Compartida con Cuidador

Si el cuidador recoge comida y su bebe esta a <= 3 tiles, ambos reciben
el 60% del valor (cesta: +42 c/u, seta: +18 c/u).

---

## 3. FoodItem (Dataclass)

```python
@dataclass
class FoodItem:                     # src/core/world.py
    item_id: int
    x: float
    y: float
    food_type: str = "cesta_frutas"  # "cesta_frutas" o "seta"
    hunger_value: float = 70.0       # +70 fruta, +30 seta
```

API en World: `spawn_food_item()`, `spawn_mushroom()`, `spawn_food_near()`,
`spawn_food_at()`, `find_nearest_food()`, `consume_food()`,
`count_food_by_type()`.

---

## 4. Reduccion de Comida Silvestre con Agricultura

Conforme mas tribus descubren agricultura, la comida silvestre se reduce
para mantener el balance economico:

```python
food_spawn_mult = max(0.3, 1.0 - num_tribus_agricolas * 0.15)
# 0 tribus agricolas: x1.0 (spawn normal)
# 1 tribu:            x0.85
# 2 tribus:           x0.70
# 3 tribus:           x0.55
# Minimo:             x0.30 (nunca desaparece completamente)
```

### 4.1 Multiplicadores Estacionales

Ademas de la reduccion por agricultura, cada tipo de alimento silvestre
tiene su propio multiplicador estacional:

| Tipo | Primavera | Verano | Otono | Invierno |
|---|---|---|---|---|
| Cestas | x1.3 | x1.0 | x0.6 | x0.2 |
| Setas | x0.8 | x0.5 | x1.5 | x0.3 |

Estos multiplicadores se combinan multiplicativamente con la reduccion
por agricultura.

---

## 5. Fuentes de Agua y Sed

### 5.1 Necesidad de Sed

```python
NEED_THIRST = 4                    # Indice en array de necesidades
thirst_decay = 0.0025              # Decay por tick (mas rapido que hambre)
# Muerte por deshidratacion si sed = 0
```

### 5.2 Fuentes de Agua

| Fuente | Valor de sed | Condicion |
|---|---|---|
| Tile de Rio | +80 | `has_water=True` y `water_level > 10` |
| Tile de Costa | +80 | idem |
| Tile de Pantano | +80 | idem |
| Pozo construido | +80 | Edificio WELL completado |
| Agua temporal (inundacion) | +80 | `temp_water_ticks > 0` |

### 5.3 Busqueda de Agua (IA)

El individuo busca agua cuando `sed < 60`. La IA usa
`World.find_nearest_water(fx, fy, max_radius=30)` que busca el tile con
agua mas cercano usando busqueda por anillos concentricos.

La actividad fisica aumenta el consumo de sed x1.2.

### 5.4 Dinamica del Agua en Tiles

```python
WATER_BIOMES = {RIVER, COAST, SWAMP}
# Todos inician con water_level=100.0, has_water=True

# Lluvia aumenta agua (cada ~100 ticks):
LIGHT_RAIN  -> +0.1,  HEAVY_RAIN -> +0.2
# Evaporacion (cada ~100 ticks):
Normal -> -0.01,  Desierto -> -0.02 (x2)
# Sequia drena toda el agua temporal instantaneamente
```

---

## 6. Distribucion de Recursos por Tile

Cada tile del mapa tiene un campo `resources` (0-100) que representa la
riqueza natural del terreno (usada para construccion y recoleccion).

### 6.1 Generacion Inicial: Depositos Agrupados

Los recursos **no** se distribuyen uniformemente. Se usa un mapa de ruido
Perlin separado (`scale=0.08, octaves=3`) para crear depositos concentrados.
Solo ~20-28% de los tiles tienen recursos significativos:

```python
resource_noise = generate_noise_map(seed + 42, scale=0.08, octaves=3)

if rn > 0.72:           # ~15% de tiles -> Deposito rico (50-100)
    resources = 50 + (rn - 0.72) / 0.28 * 50 + random(-5, 10)
elif rn > 0.58:          # ~12% de tiles -> Deposito moderado (20-50)
    resources = 20 + (rn - 0.58) / 0.14 * 30 + random(-5, 5)
else:                    # ~73% de tiles -> Sin recursos (0-5)
    resources = max(0, random(-3, 5))
```

**Distribucion resultante (mapa 200x200):**

| Categoria | Rango | % de tiles | Proposito |
|---|---|---|---|
| Sin recursos | 0-5 | ~71% | Terreno comun, sin indicador visual |
| Deposito moderado | 20-50 | ~21% | Recursos visibles, aptos para recoleccion |
| Deposito rico | 50-100 | ~6% | Zonas estrategicas para asentamiento |
| Indicador visible | >= 20 | ~27% | Umbral de renderizado (`_draw_resource`) |

Esto fuerza a los individuos a **buscar activamente** depositos y crea
decisiones estrategicas sobre donde asentarse y construir.

### 6.2 Regeneracion

Solo los tiles que ya son depositos (`resources > 5`) regeneran recursos.
Los tiles vacios permanecen vacios:

```python
if tile.resources > 5.0:
    cap = tile.effective_fertility * 0.7   # Tope por fertilidad
    if tile.resources < cap:
        regen = tile.effective_fertility * 0.0001 * season_fertility_mod
        tile.resources = min(cap, tile.resources + regen)
```

- Biomas fertiles regeneran mas rapido (~0.006/tick en selva primavera)
- El tope de regeneracion es `fertilidad * 0.7` (no 100 plano)
- Tiles sin deposito (resources <= 5) **nunca** regeneran

---

## 7. Almacenamiento de Comida

El edificio STORAGE almacena hasta **300** unidades. Configuracion:

```
storage_deposit_hunger_threshold = 80.0   # Depositar si hambre > 80
storage_withdraw_range / deposit_range = 1.5 tiles
```

**Flujo**: depositar exceso si hambre > 80 y almacen con espacio a <= 7.5
tiles. Retirar: primero revisar almacen tribal (hasta 50 unidades si < 1.5
tiles; si no, caminar hacia el).

API: `find_nearest_storage()`, `find_nearest_storage_with_space()`,
`deposit_food()`, `withdraw_food()` en BuildingSystem.

---

## 8. Animales y Pieles

`Animal` dataclass en `src/core/world.py`: campos `animal_id`, `animal_type`,
`x`, `y`, `origin_x/y`, `heading_x/y`, `health`, `is_hibernating`,
`tribe_id` (-1=salvaje, >=0=domestico).

| Animal | hide_yield | Con cuchillo (x2) |
|---|---|---|
| Conejo | 1 | 2 |
| Ciervo | 2 | 4 |
| Jabali | 2 | 4 |

---

## 9. Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/core/world.py` | FoodItem, ResourceNode, Animal; spawn/find/consume |
| `src/core/config.py` | ResourceType, AnimalType, RESOURCE_SPAWN_BIOMES, ANIMAL_DEFS, SimConfig |
| `src/systems/agriculture.py` | CropPlot, AgricultureSystem, cosechas |
| `src/systems/building.py` | STORAGE: deposit/withdraw food |
| `src/systems/ai.py` | Prioridad de busqueda de comida/agua |
| `src/systems/technology.py` | CraftingSystem (cuchillo para pieles) |
| `src/rendering/tiles.py` | Renderizado de recursos, alimentos y animales |
