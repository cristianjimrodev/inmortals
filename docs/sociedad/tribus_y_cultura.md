# Tribus y Cultura

Fuente unica de verdad para el sistema tribal y cultural de INMORTALS.
Combina diseno, implementacion tecnica y formulas matematicas.

---

## 1. Configuracion Inicial de Tribus

La simulacion arranca con **3 tribus** de **5 individuos** cada una.

| Tribu | Color RGB         | Composicion                     |
|-------|-------------------|---------------------------------|
| 1     | (220, 50, 50)     | 2 Machos + 2 Hembras + 1 Inmortal |
| 2     | (50, 120, 220)    | 2 Machos + 2 Hembras + 1 Inmortal |
| 3     | (50, 200, 80)     | 2 Machos + 2 Hembras + 1 Inmortal |

- Todos comienzan en etapa **Plenitud (45%)** del ciclo vital.
- Cada tribu spawnea alrededor de un **punto de reunion pre-construido**.
- Lo primero que construyen: **1 refugio por individuo** (prioridad maxima).

---

## 2. Clase Tribe (`src/entities/tribe.py`)

La clase usa `__slots__` para eficiencia de memoria. Campos principales:

```python
class Tribe:
    __slots__ = (
        "id", "name", "color", "member_ids",
        "territory_center_x", "territory_center_y",
        "avg_primordial", "prev_avg_primordial",
        "action_frequency", "ritual_actions", "known_actions",
        "cultural_drift", "generation_count",
        "total_births", "total_deaths",
        # Liderazgo y diplomacia
        "leader_id", "leader_score", "disorganized_until",
        "tribe_relationships", "tribe_mourning_until",
        # Agricultura
        "agriculture_discovered",
        # Fuego
        "fire_discovered", "campfire_fuel", "campfire_x", "campfire_y",
        # Domesticacion
        "domestication_discovered",
        # Cultura avanzada
        "language_tokens", "language_next_token_id",
        "rituals", "ritual_cooldowns",
        "beliefs", "belief_events",
        "education_level",
        # Comercio
        "trade_history",
    )
```

**Importante**: Dado que `Tribe` usa `__slots__`, **todo campo nuevo debe anadirse
explicitamente** a la tupla. Omitir un campo causa `AttributeError` en tiempo de
ejecucion.

### Campos clave

| Campo                   | Tipo                    | Descripcion                              |
|-------------------------|-------------------------|------------------------------------------|
| `id`                    | `int`                   | Identificador unico (0, 1, 2)           |
| `name`                  | `str`                   | Nombre visible (`"Tribu 1"`, etc.)       |
| `color`                 | `tuple[int,int,int]`    | Color RGB para renderizado               |
| `member_ids`            | `list[str]`             | IDs de individuos miembros               |
| `territory_center_x/y`  | `float`                 | Centro territorial (media de posiciones) |
| `avg_primordial`        | `ndarray[10]`           | Media de PE de los miembros vivos        |
| `action_frequency`      | `dict[int, float]`      | Frecuencia relativa de cada accion       |
| `ritual_actions`        | `set[int]`              | Acciones ritualizadas                    |
| `known_actions`         | `set[int]`              | Union de acciones descubiertas           |
| `cultural_drift`        | `float`                 | Distancia euclidiana entre PE actual y anterior |
| `generation_count`      | `int`                   | Generacion maxima actual                 |
| `agriculture_discovered`| `bool`                  | Si descubrio agricultura                 |
| `fire_discovered`       | `bool`                  | Si descubrio el fuego                    |
| `domestication_discovered`| `bool`                | Si descubrio domesticacion               |

---

## 3. Sistema Cultural Basico (`src/systems/culture.py`)

`CultureSystem` actualiza metricas culturales cada **100 ticks**.

### 3.1 Genotipo Cultural (Media de PE)

```python
pe_matrix = np.array([m.primordial_elements for m in members])
tribe.avg_primordial = np.mean(pe_matrix, axis=0)
```

Resultado: vector de 10 floats que representa el "ADN cultural" de la tribu.

### 3.2 Centro Territorial

```python
tribe.territory_center_x = np.mean([m.x for m in members])
tribe.territory_center_y = np.mean([m.y for m in members])
```

### 3.3 Frecuencia de Acciones

Se calcula un `Counter` sobre el historial de acciones de todos los miembros vivos
y se normaliza:

```python
tribe.action_frequency = {accion: conteo / total for accion, conteo in counts.items()}
```

### 3.4 Acciones Ritualizadas

Una accion se convierte en **ritual** cuando:
- Mas del **50% de los adultos** (Maduracion, Plenitud o Declive)
- La han ejecutado **>=3 veces** en su historial

```python
if users_count / len(adults) > 0.5:
    tribe.ritual_actions.add(action_id)
```

Los nuevos miembros en Maduracion aprenden automaticamente las acciones rituales.

### 3.5 Drift Cultural

```python
tribe.cultural_drift = float(np.linalg.norm(
    tribe.avg_primordial - tribe.prev_avg_primordial
))
```

Mide cuanto cambio la cultura entre dos actualizaciones (distancia euclidiana
en espacio PE de 10 dimensiones).

### 3.6 Transmision Cultural

| Via              | Mecanismo                                   | Velocidad   |
|------------------|---------------------------------------------|-------------|
| Genetica         | Herencia de PE de progenitores + mutacion   | Inter-generacional |
| Social           | Ensenanza de acciones entre cercanos        | Intra-generacional |
| Ambiental        | Modificadores de bioma sobre PE del hijo    | Al nacer    |

### 3.7 Perdida de Conocimiento

Al morir un anciano (Declive/Extincion), las acciones que **solo el conocia**
se pierden del conocimiento tribal:

```python
exclusive = deceased.discovered_actions - other_actions
tribe.known_actions -= exclusive
```

---

## 4. Sistema Cultural Avanzado (`src/systems/culture_advanced.py`)

`CultureAdvancedSystem` gestiona proto-lenguaje, rituales, creencias, educacion
y tradiciones funerarias.

### 4.1 Proto-lenguaje

**12 categorias semanticas**:

| ID | Categoria  | ID | Categoria   |
|----|------------|----|-------------|
| 0  | comida     | 6  | estacion    |
| 1  | peligro    | 7  | animal      |
| 2  | refugio    | 8  | territorio  |
| 3  | agua       | 9  | saludo      |
| 4  | amigo      | 10 | emocion     |
| 5  | enemigo    | 11 | accion      |

**Estructura de un token**:

```python
token = {
    "id": int,           # ID unico por tribu
    "category": int,     # 0-11
    "strength": float,   # 0.0-1.0 (refuerzo por uso)
    "created_tick": int,  # Tick de creacion
}
```

**Reglas**:
- Maximo **30 tokens** por tribu.
- Actualizacion cada **500 ticks**: 30% de probabilidad de generar 1 token nuevo
  con categoria aleatoria.
- Los miembros vivos aprenden tokens de su tribu (10% por token por actualizacion).

**Campos en Tribe**: `language_tokens` (list[dict]), `language_next_token_id` (int).
**Campo en Individual**: `known_tokens` (set[int]).

### 4.2 Propagacion entre Individuos

Durante interacciones sociales, `spread_token()` transmite conocimiento:

```python
# Por cada token que el hablante conoce y el oyente no:
if rng.random() < 0.15:  # p=0.15
    listener.known_tokens.add(token_id)
    token["strength"] += 0.05  # Refuerzo
    break  # Maximo 1 token por interaccion
```

### 4.3 Solapamiento Linguistico

Se mide con el **indice de Jaccard** entre los conjuntos de token IDs de dos tribus:

```python
overlap = len(intersection) / max(len(union), 1)
```

Resultado: 0.0 (ninguna palabra comun) a 1.0 (vocabulario identico).

---

## 5. Rituales

### 5.1 Tipos

| Tipo       | Disparador           | Cooldown    |
|------------|----------------------|-------------|
| Estacional | Probabilidad periodica (cada ~20,000 ticks) | 20,000 ticks |
| Funeral    | Al morir un miembro  | 5,000 ticks |
| Nacimiento | Al nacer un hijo     | 10,000 ticks |

### 5.2 Ejecucion

Participan los miembros vivos a **<8 tiles** del centro territorial:

```python
participants = [m for m in members if m.distance_to_pos(cx, cy) < 8.0]
```

Efectos por participante:
- `happiness += 8`
- `contentment += 5`
- `relaciones += 3` con cada otro participante

Registro en `tribe.rituals`:
```python
{"type": "seasonal"|"funeral"|"birth", "tick": int, "count": int}
```

**Campos en Tribe**: `rituals` (list[dict]), `ritual_cooldowns` (dict[str, int]).

---

## 6. Creencias y Supersticiones

### 6.1 Registro de Eventos

Se registran eventos significativos (muertes, etc.) en `tribe.belief_events`
(max 50 elementos). Analisis cada **500 ticks**.

```python
tribe.belief_events.append({
    "type": "death",
    "context": {"biome": "forest"},
    "tick": tick,
})
```

### 6.2 Correlaciones

Cuando se detectan **>=3 muertes en el mismo bioma**, emerge una creencia:

```python
tribe.beliefs.append({
    "type": "fear_biome",
    "biome": "forest",
    "strength": 0.5,
    "created_tick": tick,
})
```

Si ya existe, se refuerza: `strength += 0.2` (max 1.0).
Maximo 10 creencias por tribu.

### 6.3 Decaimiento

Cada 500 ticks: `strength -= 0.0001`. Eliminadas cuando `strength < 0.01`.

Las creencias con `strength > 0.3` afectan comportamiento (biomas temidos).

---

## 7. Tradiciones Funerarias

Estilo derivado del **perfil cultural** (media de PE de la tribu):

| Condicion         | Estilo        | Efectos                                    |
|-------------------|---------------|--------------------------------------------|
| `avg(PE) > 55`    | celebracion   | `happiness +6`, `sadness -5` (min 40)     |
| `avg(PE) < 45`    | solemne       | `sadness +10`, `contentment +3`            |
| Intermedio        | mixto         | `sadness +5`, `happiness +3`               |

Se aplican automaticamente al morir un miembro, via `apply_funeral_effects()`.

---

## 8. Educacion

Nivel educativo tribal = **promedio de las 20 facultades** de todos los miembros vivos.
Se actualiza cada **2,000 ticks**.

```python
avg_f = float(np.mean([np.mean(m.faculties) for m in alive]))
tribe.education_level = avg_f
```

Campo en Tribe: `education_level` (float).

---

## 9. Comparacion Inter-Tribal

`get_cultural_comparison()` calcula para cada par de tribus:

| Metrica              | Formula                                     |
|----------------------|---------------------------------------------|
| Distancia PE         | `np.linalg.norm(t1.avg_PE - t2.avg_PE)`    |
| Solapamiento ritual  | `|R1 ∩ R2| / |R1 ∪ R2|`                    |
| Solapamiento conocimiento | `|K1 ∩ K2| / |K1 ∪ K2|`               |

---

## 10. Notas de Implementacion

- `CultureSystem` en `src/systems/culture.py`: metricas basicas, cada 100 ticks.
- `CultureAdvancedSystem` en `src/systems/culture_advanced.py`: lenguaje, rituales,
  creencias, educacion, funerales.
- Los rituales de funeral/nacimiento se disparan desde `simulation.py` en los
  eventos de muerte/nacimiento.
- Las interacciones sociales propagan tokens de lenguaje via `spread_token()` en
  `simulation.py`.
- Las creencias registran eventos de muerte (bioma) para analisis de correlaciones.
- Generacion extraida del ID del individuo: formato `T{tribe}-G{gen}-{num}`.
