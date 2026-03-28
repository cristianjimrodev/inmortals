# Sistema de Almacenamiento

Fuente unica de verdad para el almacenamiento tribal de comida,
depositos, retiros y su integracion con la IA.
Implementacion en `BuildingSystem` (`src/systems/building.py`).

---

## 1. Vision General

El sistema de almacenamiento **reutiliza** el edificio `BuildingType.STORAGE`
existente, anadiendo el campo `food_stored: float = 0.0` al dataclass `Building`.

Permite a los individuos depositar excedentes de comida y retirar cuando
tienen hambre, actuando como reserva tribal de alimentos.

---

## 2. Edificio STORAGE

| Propiedad          | Valor                |
|--------------------|----------------------|
| BuildingType       | STORAGE (3)          |
| Ticks construccion | 60,000               |
| Salud maxima       | 120                  |
| Altura visual      | 0.5                  |
| Coste recursos     | 15                   |
| Requisito F_avg    | 20.0                 |
| Color base         | (120, 110, 80)       |
| Color techo        | (90, 80, 55)         |

### 2.1 Campo Adicional

```python
@dataclass
class Building:
    # ... campos existentes ...
    food_stored: float = 0.0  # Solo para STORAGE
```

---

## 3. Capacidad

| Parametro              | Valor  | Descripcion                    |
|------------------------|--------|--------------------------------|
| `storage_max_capacity` | 300.0  | Unidades maximas por almacen   |

---

## 4. Depositar Comida

### 4.1 Condiciones

Un individuo deposita comida cuando:

1. Acaba de recoger comida (cesta, seta, cosecha o animal cazado).
2. Su hambre queda **> 80** despues de comer (`storage_deposit_hunger_threshold`).
3. Hay un almacen de su tribu con espacio **a <= 7.5 tiles**.

### 4.2 Mecanismo

```python
# Buscar almacen con espacio
storage = building_system.find_nearest_storage_with_space(tribe_id, x, y, max_capacity)
if storage and distance(individual, storage) < 1.5:  # storage_deposit_range
    excess = hunger_gained - (100 - current_hunger)  # Comida sobrante
    deposited = building_system.deposit_food(storage, excess, max_capacity)
```

### 4.3 API de Deposito

```python
def deposit_food(building: Building, amount: float, max_capacity: float) -> float:
    """Deposita comida. Retorna la cantidad realmente depositada."""
    if building.building_type != BuildingType.STORAGE:
        return 0.0
    space = max_capacity - building.food_stored
    deposited = min(amount, space)
    building.food_stored += deposited
    return deposited
```

---

## 5. Retirar Comida

### 5.1 Prioridad en la IA

Cuando un individuo tiene hambre, la cadena de busqueda es:

```
1. Almacen tribal (storage) → si tiene comida, ir ahi primero
2. Comida silvestre en el mapa (cestas, setas, cosechas)
3. Cazar animal
```

### 5.2 Mecanismo

```python
# 1. Buscar almacen con comida
storage = building_system.find_nearest_storage(tribe_id, x, y)
if storage:
    if distance(individual, storage) < 1.5:  # storage_withdraw_range
        withdrawn = building_system.withdraw_food(storage, 50.0)
        individual.hunger += withdrawn
    else:
        move_toward(storage.x, storage.y)  # Caminar hacia el almacen
else:
    # 2. Buscar comida en el mapa
    # 3. Cazar animal
```

### 5.3 API de Retiro

```python
def withdraw_food(building: Building, amount: float) -> float:
    """Retira comida. Retorna la cantidad realmente retirada."""
    if building.building_type != BuildingType.STORAGE:
        return 0.0
    withdrawn = min(amount, building.food_stored)
    building.food_stored -= withdrawn
    return withdrawn
```

---

## 6. Busqueda de Almacenes

### 6.1 Con Comida Disponible

```python
def find_nearest_storage(tribe_id: int, x: float, y: float) -> Optional[Building]:
    """Almacen completado mas cercano de la tribu CON comida (food_stored > 0)."""
```

### 6.2 Con Espacio Disponible

```python
def find_nearest_storage_with_space(
    tribe_id: int, x: float, y: float, max_capacity: float
) -> Optional[Building]:
    """Almacen completado mas cercano CON espacio (food_stored < max_capacity)."""
```

Ambos metodos solo buscan edificios:
- De la misma tribu (`tribe_id`).
- Completados (`build_progress >= 100.0`).
- Del tipo correcto (`BuildingType.STORAGE`).

---

## 7. Interaccion con Otros Sistemas

### 7.1 Agricultura

La cosecha genera un `FoodItem` que el individuo recoge. Si su hambre queda > 80,
el exceso se deposita en el almacen.

Ademas, tener un almacen da un **bonus de cosecha del 20%** (`storage_harvest_bonus`):

```python
storage_bonus = 1.0 + (0.2 if has_storage else 0.0)
final_value = base_value * soil_mod * pest_mod * storage_bonus
```

### 7.2 Comercio

El sistema de comercio (`TradeSystem`) opera directamente sobre los almacenes:

```python
# Verificar que ambas tribus tienen almacen con comida
storage_a = find_nearest_storage(tribe_a.id, ...)
storage_b = find_nearest_storage(tribe_b.id, ...)
# Intercambiar comida entre almacenes
withdraw_food(storage_a, amount)
withdraw_food(storage_b, amount)
deposit_food(storage_a, amount, max_capacity)
deposit_food(storage_b, amount, max_capacity)
```

### 7.3 Catastrofes

Si un almacen recibe dano y es destruido (`health <= 0`), toda la comida
almacenada se pierde.

---

## 8. Interfaz de Usuario

Al seleccionar un edificio STORAGE en el mapa, el panel derecho muestra:

```
Comida almacenada: X / 300
[=========>          ]
```

La barra se renderiza proporcionalmente a `food_stored / storage_max_capacity`.

---

## 9. Persistencia

El campo `food_stored` se guarda y carga con cada edificio en el JSON
de persistencia:

```json
{
    "building_type": 3,
    "x": 45,
    "y": 72,
    "tribe_id": 0,
    "build_progress": 100.0,
    "health": 120.0,
    "food_stored": 187.5
}
```

---

## 10. Parametros de Configuracion (SimConfig)

| Parametro                       | Valor  | Descripcion                           |
|---------------------------------|--------|---------------------------------------|
| `storage_max_capacity`          | 300.0  | Capacidad maxima por almacen         |
| `storage_deposit_hunger_threshold`| 80.0 | Hambre minima para depositar exceso  |
| `storage_withdraw_range`        | 1.5    | Distancia maxima para retirar comida |
| `storage_deposit_range`         | 1.5    | Distancia maxima para depositar      |
| `storage_harvest_bonus`         | 0.2    | Bonus +20% cosecha si hay almacen    |

---

## 11. Ejemplo de Flujo Completo

```
Tick 1000: Tribu 1 construye un almacen (empieza progreso)
Tick 61000: Almacen completado (build_progress = 100)

Tick 62000: Individuo A recoge cesta de fruta (+70 hambre)
            Hambre de A: 30 -> 100
            Exceso: 0 (hambre estaba en 30, +70 = 100, sin sobrante real)

Tick 63000: Individuo B recoge cesta de fruta (+70 hambre)
            Hambre de B: 85 -> 100 (solo necesitaba 15)
            Hambre > 80: deposita ~55 en almacen
            Almacen: 0 -> 55

Tick 64000: Individuo C tiene hambre (hambre = 35)
            1. Busca almacen de su tribu -> encontrado (55 comida)
            2. Camina hacia el almacen
            3. Al llegar (dist < 1.5): retira 50 unidades
            Hambre C: 35 -> 85
            Almacen: 55 -> 5
```

---

## 12. Notas de Implementacion

- `food_stored` es un campo del dataclass `Building`, no una estructura separada.
- Solo edificios de tipo `STORAGE` usan el campo; para otros tipos siempre es 0.0.
- `find_nearest_storage()` busca almacenes con `food_stored > 0`.
- `find_nearest_storage_with_space()` busca almacenes con `food_stored < max_capacity`.
- Ambos metodos retornan `None` si no hay almacen disponible.
- La IA verifica el almacen **antes** de buscar comida en el mapa (prioridad maxima).
