# Sistema de Memoria Individual

## Descripcion General

Cada individuo mantiene un conjunto de memorias que influyen en sus decisiones.
El sistema registra ubicaciones de comida encontrada, zonas de peligro, lugares
seguros y relaciones de confianza. Las memorias tienen limites de capacidad y,
en algunos casos, expiran con el tiempo.

---

## Tipos de Memoria

### 1. Memoria de Comida (food_memory)

| Propiedad | Valor |
|---|---|
| Capacidad maxima | 10 ubicaciones |
| Expiracion | 50,000 ticks |
| Formato | `list[(x: float, y: float, tick: int)]` |
| Politica de overflow | FIFO (elimina la mas antigua) |

Se registra cada vez que un individuo encuentra comida (cestas, setas, cosechas).
La IA consulta esta memoria antes de buscar comida aleatoriamente.

### 2. Memoria de Peligro (danger_memory)

| Propiedad | Valor |
|---|---|
| Capacidad maxima | 10 zonas |
| Expiracion | 50,000 ticks |
| Formato | `list[(x: float, y: float, tick: int, danger_type: str)]` |
| Politica de overflow | FIFO |

Se registra cuando el individuo experimenta peligro: ataques de depredadores,
conflictos, catastrofes, muerte de companeros. La IA evita zonas de peligro
recordadas al tomar decisiones de movimiento.

### 3. Lugares Seguros (safe_spots)

| Propiedad | Valor |
|---|---|
| Capacidad maxima | 8 ubicaciones |
| Expiracion | **No expiran** |
| Formato | `list[(x: float, y: float)]` |
| Deduplicacion | Radio < 2.0 tiles (no registra duplicados cercanos) |

Se registra cuando el individuo satisface necesidades con exito en una ubicacion.
Permite encontrar rapidamente sitios favorables.

### 4. Individuos de Confianza (trusted_individuals)

| Propiedad | Valor |
|---|---|
| Capacidad maxima | 5 individuos |
| Expiracion | No (se actualiza dinamicamente) |
| Formato | `list[str]` (IDs de individuos) |
| Criterio | Top 5 por valor de relacion positiva |

Se actualiza periodicamente a partir del diccionario de relaciones del individuo.
Solo incluye individuos con relacion positiva.

---

## Uso en la IA (Utility AI)

### Memoria de Comida en Decisiones

En el sistema Utility AI, `score_eat()` consulta `food_memory` cuando no hay
comida visible en el mapa. Genera un candidato "wander hacia ubicacion recordada"
con score proporcional a la urgencia del hambre y la distancia:

```python
# En score_eat() (utility.py):
if not food and memory_food:
    best_mem = ubicacion_recordada_mas_cercana
    score = urgencia_hambre * 0.6 * descuento_distancia
    candidatos.append(ActionCandidate("wander", hacia_memoria, score))
```

### Evasion de Peligro (Post-procesamiento)

En `UtilityEngine.decide()`, **despues** de generar todos los candidatos,
se aplica una penalizacion a los que llevan hacia zonas de peligro recordadas:

```python
# Post-procesamiento en decide():
for candidato in candidatos:
    for zona_peligro in danger_memory:
        if destino_cerca_de(zona_peligro, radio=5.0):
            penalty = 1.0 - (dist_sq / 25.0)
            candidato.score *= max(0.2, 1.0 - penalty * 0.6)
```

Esto significa que el individuo **puede** ir a una zona peligrosa si la
necesidad es suficientemente urgente (ej: comida critica), pero preferira
alternativas mas seguras cuando las hay.

### Busqueda de Refugio

Los lugares seguros se consultan cuando el individuo busca un sitio para
descansar o refugiarse:

```python
for sx, sy in individual.safe_spots:
    # Evaluar distancia y seguridad
    ...
```

---

## Gestion de Expiracion

Cada 500 ticks, el sistema elimina memorias antiguas:

```python
def expire_old_memories(individual, current_tick):
    expiry = 50000  # memory_expiry_ticks
    individual.food_memory = [
        (x, y, t) for x, y, t in individual.food_memory
        if current_tick - t < expiry
    ]
    individual.danger_memory = [
        (x, y, t, dtype) for x, y, t, dtype in individual.danger_memory
        if current_tick - t < expiry
    ]
```

**Nota:** Los safe_spots NO expiran, y los trusted_individuals se recalculan
dinamicamente (no requieren expiracion).

---

## Metodos del Sistema

| Metodo | Descripcion | Parametros |
|---|---|---|
| `remember_food(ind, x, y, tick)` | Registra ubicacion de comida | Posicion + tick actual |
| `remember_danger(ind, x, y, tick, type)` | Registra zona de peligro | Posicion + tick + tipo |
| `remember_safe_spot(ind, x, y)` | Registra lugar seguro | Posicion (deduplicado) |
| `update_trusted(ind)` | Actualiza top 5 confianza | Desde relationships |
| `expire_old_memories(ind, tick)` | Elimina memorias caducadas | Tick actual |
| `find_remembered_food(ind)` | Busca comida recordada mas cercana | Retorna `(x,y)` o None |
| `is_danger_zone(ind, x, y, radius)` | Comprueba peligro en posicion | Retorna bool |

---

## Deduplicacion de Safe Spots

Para evitar acumular ubicaciones redundantes, al registrar un safe_spot se verifica
si ya existe uno cercano (radio < 2.0 tiles):

```python
def remember_safe_spot(individual, x, y):
    for sx, sy in individual.safe_spots:
        if (sx - x)**2 + (sy - y)**2 < 4.0:  # radio 2.0
            return  # Ya existe uno cercano
    individual.safe_spots.append((x, y))
    if len(individual.safe_spots) > max_safe_spots:
        individual.safe_spots.pop(0)  # FIFO
```

---

## Busqueda de Comida Recordada

El algoritmo busca la ubicacion de comida recordada mas cercana al individuo:

```python
def find_remembered_food(individual):
    best = None
    best_dist = inf
    for x, y, _ in individual.food_memory:
        dist = (individual.x - x)**2 + (individual.y - y)**2
        if dist < best_dist:
            best_dist = dist
            best = (x, y)
    return best  # (x, y) o None
```

**Nota:** La memoria puede apuntar a ubicaciones donde la comida ya fue recogida
por otro individuo. En ese caso, el individuo llegara y no encontrara nada,
debiendo recurrir a la busqueda en mapa.

---

## Integracion con Otros Sistemas

| Sistema | Interaccion |
|---|---|
| IA (`utility.py`) | score_eat consulta food_memory, decide() penaliza por danger_memory |
| Simulacion (`simulation.py`) | Llama a `expire_old_memories()` periodicamente |
| Emociones (`emotions.py`) | Peligro recordado puede disparar miedo |
| Creencias (`culture_advanced.py`) | Muertes en zonas crean creencias tribales |

---

## Persistencia

Las memorias se serializan/deserializan en JSON junto con el estado del individuo:

```json
{
    "food_memory": [[45.2, 30.1, 15000], [50.0, 25.3, 18000]],
    "danger_memory": [[10.5, 80.2, 12000, "predator"]],
    "safe_spots": [[45.0, 30.0], [60.0, 55.0]],
    "trusted_individuals": ["ind_0_0", "ind_0_2"]
}
```

---

## Configuracion Relacionada (SimConfig)

| Campo | Valor | Descripcion |
|---|---|---|
| `max_food_memories` | 10 | Maximo de memorias de comida |
| `max_danger_memories` | 10 | Maximo de memorias de peligro |
| `max_safe_spots` | 8 | Maximo de lugares seguros |
| `memory_expiry_ticks` | 50,000 | Ticks antes de expirar |

---

## Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/systems/memory.py` | `MemorySystem`: todos los metodos de gestion de memoria |
| `src/entities/individual.py` | Atributos: `food_memory`, `danger_memory`, `safe_spots`, `trusted_individuals` |
| `src/systems/utility.py` | score_eat (food_memory), decide() (danger_memory post-procesamiento) |
| `src/core/config.py` | Constantes de capacidad y expiracion |
