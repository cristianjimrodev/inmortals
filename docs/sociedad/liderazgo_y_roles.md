# Liderazgo y Roles Emergentes

Fuente unica de verdad para el sistema de liderazgo tribal, asignacion de roles
y su efecto en la IA. Implementacion en `LeadershipSystem` (`src/systems/leadership.py`).

---

## 1. Liderazgo Emergente

### 1.1 Calculo del Lider

Se recalcula cada `leader_update_interval` ticks (por defecto **500 ticks**).

Formula de puntuacion:

```
score = age_factor * avg_faculty * avg_relationship * courage_factor
```

| Componente         | Calculo                                        | Rango     |
|--------------------|------------------------------------------------|-----------|
| `age_factor`       | Peso segun etapa vital (tabla abajo)           | 0.3 - 1.0|
| `avg_faculty`      | `mean(faculties) / 100.0`                      | 0.0 - 1.0|
| `avg_relationship` | `mean(relationships.values()) / 100.0`         | -1.0 - 1.0|
| `courage_factor`   | `personality_courage / 100.0`                  | 0.0 - 1.0|

Si el individuo no tiene relaciones registradas, `avg_relationship = 0.5`.

### 1.2 Factor de Edad por Etapa Vital

| Etapa        | Factor |
|--------------|--------|
| GROWTH       | 0.5    |
| MATURATION   | 0.7    |
| FULLNESS     | 1.0    |
| DECLINE      | 0.8    |
| EXTINCTION   | 0.3    |

Los individuos en **Plenitud** son los mas aptos para liderar.

### 1.3 Muerte del Lider

Cuando el lider actual muere:

```python
tribe.disorganized_until = current_tick + leader_death_disorg_ticks  # 1000 ticks
tribe.leader_id = None
tribe.leader_score = 0.0
```

Durante la **desorganizacion** (1,000 ticks), las decisiones tribales son menos
eficientes. Un nuevo lider se elige en la siguiente evaluacion.

### 1.4 Campos en Tribe

```python
tribe.leader_id: Optional[str]      # ID del lider actual
tribe.leader_score: float            # Puntuacion del lider
tribe.disorganized_until: int        # Tick hasta el que dura la desorganizacion
```

---

## 2. Roles Emergentes

Se asignan cada `role_update_interval` ticks (por defecto **2,000 ticks**).

### 2.1 Constantes de Rol

Definidas en `src/core/config.py`:

```python
ROLE_GATHERER  = "gatherer"    # Recolector
ROLE_BUILDER   = "builder"     # Constructor
ROLE_GUARDIAN  = "guardian"     # Guardian
ROLE_CARETAKER = "caretaker"   # Cuidador
ROLE_FARMER    = "farmer"      # Granjero
ROLE_CRAFTER   = "crafter"     # Artesano
```

### 2.2 Proceso de Asignacion (Orden de Prioridad)

La asignacion es secuencial. Un individuo asignado a un rol no se considera para
los siguientes:

#### Paso 1: Cuidadores (prioridad maxima)

Cualquier individuo con un dependiente activo (`dependent_id is not None`):

```python
if m.dependent_id is not None:
    m.current_role = ROLE_CARETAKER
```

#### Paso 2: Guardian

El individuo con mayor `aggression + courage`:

```python
guardian = max(remaining, key=lambda m: m.personality_aggression + m.personality_courage)
guardian.current_role = ROLE_GUARDIAN
```

#### Paso 3: Granjero(s) (si agricultura descubierta)

Solo individuos en **Maduracion** o **Plenitud**. Criterio: `industriousness + endurance`.
Se asignan **1-2** granjeros.

```python
if tribe.agriculture_discovered:
    farmers = sorted(candidates, key=lambda m: m.personality_industriousness
                     + m.physical_traits.get("endurance", 50.0), reverse=True)
    num_farmers = min(2, len(farmers))
```

#### Paso 4: Artesano

Solo individuos en **Maduracion** o **Plenitud**. Criterio: `industriousness + curiosity`.

```python
crafter = max(candidates, key=lambda m: m.personality_industriousness + m.personality_curiosity)
crafter.current_role = ROLE_CRAFTER
```

#### Paso 5: Constructor

Individuo mas industrioso restante en **Maduracion** o **Plenitud**:

```python
builder = max(remaining, key=lambda m: m.personality_industriousness)
builder.current_role = ROLE_BUILDER
```

#### Paso 6: Recolectores

Los 1-2 mas industriosos restantes. Todos los que quedan sin rol tambien reciben
`ROLE_GATHERER` por defecto.

### 2.3 Ejemplo de Asignacion (Tribu de 5)

```
Individuo A: tiene bebe       → CARETAKER
Individuo B: agresivo+valiente → GUARDIAN
Individuo C: industrioso       → FARMER (si agricultura)
Individuo D: industrioso+curioso → CRAFTER
Individuo E: restante          → GATHERER
Inmortal:    el que quede      → BUILDER o GATHERER
```

---

## 3. Efecto de los Roles en la IA

Los roles influyen en las prioridades del sistema de IA (`src/systems/ai.py`):

| Rol        | Efecto en IA                                              |
|------------|-----------------------------------------------------------|
| CARETAKER  | Prioriza alimentar y proteger al dependiente             |
| GUARDIAN   | Umbral de proteccion mas bajo (protege mas facilmente)   |
| FARMER     | Mayor probabilidad de realizar tareas agricolas (2-4)    |
| CRAFTER    | Mayor probabilidad de fabricar herramientas/vestimenta   |
| BUILDER    | Mayor probabilidad de construir                          |
| GATHERER   | Comportamiento por defecto (buscar comida, socializar)   |

---

## 4. Recalculo de Roles

Cada 2,000 ticks:
1. Se limpian todos los roles actuales (`m.current_role = None`).
2. Se reasignan segun el algoritmo de prioridad.
3. Los rasgos de personalidad y el estado actual (dependientes, etc.) determinan
   la asignacion.

Esto permite que los roles **evolucionen** con el tiempo: si un cuidador pierde
a su dependiente, puede convertirse en guardian o constructor.

---

## 5. API de LeadershipSystem

```python
class LeadershipSystem:
    def update_leaders(tribes, individuals_by_tribe, current_tick) -> None
    def update_roles(tribes, individuals_by_tribe, current_tick) -> None
    def update_diplomacy(tribes, individuals_by_tribe, current_tick) -> None
    def get_stance(tribe, other_tribe_id) -> str  # "alliance"|"war"|"neutral"
    def on_trade(tribe1, tribe2) -> None
    def on_conflict(tribe1, tribe2) -> None
```

---

## 6. Parametros de Configuracion (SimConfig)

| Parametro                    | Valor  | Descripcion                           |
|------------------------------|--------|---------------------------------------|
| `leader_update_interval`     | 500    | Ticks entre recalculos de lider      |
| `role_update_interval`       | 2000   | Ticks entre reasignacion de roles    |
| `leader_death_disorg_ticks`  | 1000   | Duracion de desorganizacion          |
| `diplomacy_update_interval`  | 500    | Ticks entre actualizacion diplomatica|
| `diplomacy_trade_gain`       | 2.0    | Mejora relacion por comercio         |
| `diplomacy_conflict_loss`    | (var)  | Perdida relacion por conflicto       |
| `alliance_threshold`         | 50.0   | Relacion para alianza                |
| `war_threshold`              | -50.0  | Relacion para guerra                 |

---

## 7. Notas de Implementacion

- `LeadershipSystem` esta en `src/systems/leadership.py`.
- No usa RNG propio (calculo determinista basado en stats).
- `update_leaders()`, `update_roles()` y `update_diplomacy()` se llaman desde
  `simulation.py` en el loop principal.
- Los roles son strings, almacenados en `individual.current_role`.
- La diplomacia se detalla en el documento `diplomacia.md`.
