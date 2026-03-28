# Sistema de Animales

Fuente unica de verdad para fauna cazable, depredadores, ecologia y
domesticacion. Implementacion distribuida en `World` (`src/core/world.py`),
`EcologySystem` (`src/systems/ecology.py`) y `DomesticationSystem`
(`src/systems/domestication.py`).

---

## 1. Categorias de Animales

Definidas en `AnimalCategory` (`src/core/config.py`):

| Categoria  | Valor | Descripcion                              |
|------------|-------|------------------------------------------|
| PREY       | 0     | Presas cazables por individuos           |
| PREDATOR   | 1     | Depredadores que atacan individuos/presas |
| DOMESTIC   | 2     | Animales domesticados, permanecen en campamento |

---

## 2. Presas Cazables

3 tipos definidos en `AnimalType` y `ANIMAL_DEFS`:

| Animal  | AnimalType | Hambre | Velocidad | Radio vagabundeo | Pieles | Salud |
|---------|------------|--------|-----------|------------------|--------|-------|
| Conejo  | 0          | +25    | 0.06      | 4 tiles          | 1      | 20    |
| Ciervo  | 1          | +55    | 0.04      | 6 tiles          | 2      | 40    |
| Jabali  | 2          | +80    | 0.03      | 5 tiles          | 2      | 60    |

### 2.1 Biomas de Spawn

| Animal  | Biomas                              | Color fallback     |
|---------|-------------------------------------|--------------------|
| Conejo  | Bosque, Pradera, Selva             | (180, 150, 100)    |
| Ciervo  | Bosque, Pradera, Pantano           | (140, 100, 60)     |
| Jabali  | Bosque, Selva, Pantano             | (80, 60, 40)       |

### 2.2 Spawn

| Parametro              | Valor | Descripcion                   |
|------------------------|-------|-------------------------------|
| `animal_spawn_interval`| 300   | Ticks entre intentos de spawn |
| `animal_max_count`     | 8     | Maximo de presas en el mapa   |
| `animal_initial_count` | 4     | Presas al inicio              |

### 2.3 Actividad Estacional

Caps dinamicos sobre la poblacion maxima de presas:

| Estacion   | Multiplicador | Max efectivo (base 8) |
|------------|---------------|-----------------------|
| Primavera  | x1.3          | 10                    |
| Verano     | x1.0          | 8                     |
| Otono      | x0.8          | 6                     |
| Invierno   | x0.5          | 4                     |

---

## 3. Movimiento de Presas

Actualizado cada **2 ticks** en `World.update_animals()`:

```python
# Vagabundeo aleatorio con pull al punto de origen
if rng.random() < 0.05:
    angle = rng.uniform(0, 2*pi)
    heading = (cos(angle), sin(angle))

# Pull hacia origen si esta lejos
dx = origin_x - x
dy = origin_y - y
dist = sqrt(dx^2 + dy^2)
if dist > wander_radius:
    heading += (dx/dist * 0.1, dy/dist * 0.1)

# Suavizado de heading (lerp 0.1)
heading = normalize(heading)
x += heading_x * speed
y += heading_y * speed
```

### 3.1 Huida de Amenazas

Las presas huyen de:
- **Individuos**: radio `prey_flee_radius`.
- **Depredadores**: radio `prey_flee_radius * 1.5`, con peso x2.

```python
# Acumular direccion de huida de todas las amenazas
flee_direction = sum(normalize(animal - threat) for threat in threats)
speed = base_speed * 1.5  # Velocidad de huida
```

---

## 4. Dataclass Animal (`src/core/world.py`)

```python
@dataclass
class Animal:
    animal_id: int
    animal_type: int           # AnimalType enum
    x: float
    y: float
    origin_x: float            # Punto de origen (para vagabundeo)
    origin_y: float
    heading_x: float = 0.0
    heading_y: float = 0.0
    hunger_value: float = 25.0  # Valor nutricional al cazar
    health: float = 50.0
    is_hibernating: bool = False
    tribe_id: int = -1         # -1 = salvaje, >=0 = domestico
```

---

## 5. Caza

### 5.1 Proceso

1. La IA decide cazar (prioridad: almacen -> comida silvestre -> cazar animal).
2. El individuo se mueve hacia el animal mas cercano.
3. Al llegar a distancia < `animal_catch_range` (**0.8 tiles**): captura.

### 5.2 Resultado de la Captura

- El animal desaparece del mapa.
- El individuo recibe `hunger_value` del animal.
- Con **cuchillo de piedra**: `hide_yield * knife_mult` pieles al inventario
  (HIDE no spawna en mapa, solo se obtiene cazando).

### 5.3 Comida Compartida (Cuidado Parental)

Si el cazador tiene un bebe dependiente a **<= 3 tiles**:

```python
shared_value = hunger_value * 0.6
hunter.hunger += shared_value     # 60% para el cazador
baby.hunger += shared_value       # 60% para el bebe
```

---

## 6. Depredadores

2 tipos de depredadores gestionados por `EcologySystem`:

| Depredador | AnimalType | Dano | Velocidad | Biomas                    | Presa natural |
|------------|------------|------|-----------|---------------------------|---------------|
| Lobo       | 3          | 12   | 0.07      | Bosque, Tundra, Montana  | Conejo        |
| Oso        | 4          | 25   | 0.035     | Bosque, Montana          | Ciervo        |

### 6.1 Spawn de Depredadores

| Parametro                 | Valor | Descripcion                    |
|---------------------------|-------|--------------------------------|
| `predator_spawn_interval` | 800   | Ticks entre spawns             |
| `predator_max_count`      | 6     | Maximo en el mapa              |
| `predator_initial_count`  | 2     | Depredadores al inicio         |

### 6.2 Comportamiento

Actualizado cada **2 ticks** por `EcologySystem.update_predators()`:

**Cadena de decision**:
1. Si hibernando (oso en invierno): no hacer nada.
2. Si salud <= 0: eliminar del mapa.
3. Si grupo de individuos >= `predator_flee_group_size` (4): **huir** del grupo.
4. Si presa animal visible (cadena alimentaria): **perseguir** y cazar.
5. Si individuo solitario visible: **perseguir** y atacar.
6. Sin objetivo: **vagabundeo** aleatorio.

### 6.3 Cadena Alimentaria

```
Lobo -> caza -> Conejo
Oso  -> caza -> Ciervo
```

Al cazar una presa animal, el depredador recupera 20 HP (max salud del tipo).

### 6.4 Ataque a Individuos

Cuando un depredador ataca a un individuo solitario:

| Efecto                  | Valor                             |
|-------------------------|-----------------------------------|
| Dano a salud            | `attack_damage` (12 lobo, 25 oso)|
| Miedo                   | `emotion_fear +15`                |
| Ira                     | `emotion_anger +8`                |

### 6.5 Contraataque

Individuos valientes/guardianes pueden contraatacar:

```python
if personality_courage > 50 and rng.random() < 0.4:
    damage_to_predator = 5 + strength * 0.1
    predator.health -= damage_to_predator
```

### 6.6 Huida de Grupos

Los depredadores huyen del **centro del grupo** cuando hay >= 4 individuos
a distancia de deteccion:

```python
avg_x = mean([i.x for i in nearby_individuals])
avg_y = mean([i.y for i in nearby_individuals])
flee_direction = (predator.x - avg_x, predator.y - avg_y)
speed *= 1.5  # Velocidad de huida
```

### 6.7 Hibernacion (Oso)

En invierno: `is_hibernating = True`. El oso no se mueve ni caza.
Renderizado semi-transparente.

---

## 7. Domesticacion (`src/systems/domestication.py`)

### 7.1 Descubrimiento

Requisitos:
- `tribe.agriculture_discovered = True`
- `avg_faculty >= domestication_faculty_threshold` (**50.0**)

```python
if avg_faculty >= 50.0 and tribe.agriculture_discovered:
    tribe.domestication_discovered = True
```

### 7.2 Animales Domesticables

| Animal domestico       | AnimalType         | Origen  |
|------------------------|--------------------|---------|
| Conejo domestico       | CONEJO_DOMESTICO=10| Conejo  |
| Ciervo domestico       | CIERVO_DOMESTICO=11| Ciervo  |
| Lobo domestico         | LOBO_DOMESTICO=12  | Lobo    |

### 7.3 Comportamiento Domestico

Los animales con `category = DOMESTIC` permanecen cerca del campamento tribal:

```python
if distance(animal, territory_center) > 8.0:
    # Pull hacia campamento
    move_toward(territory_center, speed)
```

### 7.4 Cria

Se intenta cada `corral_breed_interval` ticks (**50,000**):

| Condicion                     | Valor                  |
|-------------------------------|------------------------|
| Domesticacion descubierta     | `True`                 |
| Mismo tipo >= 2               | Al menos 2 animales    |
| Total domesticos < max        | `corral_max_animals` (6) |
| Probabilidad                  | 30% si cumple todo     |

El nuevo animal spawna cerca del centro territorial (+-3 tiles).

---

## 8. Metodos en World

```python
class World:
    def spawn_animal() -> None           # Intento de spawn segun bioma
    def update_animals() -> None         # Movimiento cada 2 ticks
    def find_nearest_animal(x, y, types) -> Optional[Animal]
    def remove_animal(animal_id) -> None
```

---

## 9. Renderizado

| Tipo          | Sprite                         | Fallback                    |
|---------------|--------------------------------|-----------------------------|
| Presas        | `conejo.png`, `ciervo.png`, `jabali.png` | Triangulo coloreado (heading) |
| Depredadores  | -                              | Triangulo grande + borde rojo |
| Domesticos    | -                              | Similar a presa + indicador  |
| Hibernando    | -                              | Semi-transparente            |

Los sprites se cargan desde `src/assets/objetos/`.

---

## 10. Persistencia

Los animales se serializan/deserializan completos en JSON:

```python
{
    "animal_id": int,
    "animal_type": int,
    "x": float, "y": float,
    "origin_x": float, "origin_y": float,
    "heading_x": float, "heading_y": float,
    "hunger_value": float,
    "health": float,
    "is_hibernating": bool,
    "tribe_id": int
}
```

---

## 11. Parametros de Configuracion (SimConfig)

| Parametro                       | Valor  | Descripcion                     |
|---------------------------------|--------|---------------------------------|
| `animal_spawn_interval`         | 300    | Ticks entre spawn de presas     |
| `animal_max_count`              | 8      | Max presas en mapa              |
| `animal_initial_count`          | 4      | Presas iniciales                |
| `animal_catch_range`            | 0.8    | Distancia de captura            |
| `prey_flee_radius`              | (var)  | Radio de huida de presas        |
| `predator_spawn_interval`       | 800    | Ticks entre spawn depredadores  |
| `predator_max_count`            | 6      | Max depredadores en mapa        |
| `predator_initial_count`        | 2      | Depredadores iniciales          |
| `predator_flee_group_size`      | 4      | Individuos para ahuyentar       |
| `domestication_faculty_threshold`| 50.0  | F_avg para descubrir domesticacion |
| `corral_breed_interval`         | 50000  | Ticks entre intentos de cria    |
| `corral_max_animals`            | 6      | Max domesticos por tribu        |
