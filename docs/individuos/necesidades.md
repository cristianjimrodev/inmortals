# Sistema de Necesidades

## Descripcion General

Cada individuo tiene 16 necesidades organizadas en 3 categorias: 5 basicas,
6 primordiales y 5 facultativas. Las necesidades basicas determinan la supervivencia
directa (muerte si llegan a 0), las primordiales emergen de los PE, y las facultativas
se derivan de las facultades actuales.

---

## Estructura

| Categoria | Indices | Cantidad | Origen |
|---|---|---|---|
| Basicas | 0-4 | 5 | Fijas, universales |
| Primordiales | 5-10 | 6 | Derivadas de PE (unicas por individuo) |
| Facultativas | 11-15 | 5 | Derivadas de Facultades (dinamicas) |
| **Total** | 0-15 | **16** | |

**Constantes:** `NUM_BASIC_NEEDS=5`, `NUM_PRIMORDIAL_NEEDS=6`, `NUM_FACULTY_NEEDS=5`, `NUM_TOTAL_NEEDS=16`

**Valor inicial:** 80.0 (excepto reproduccion = 0.0)

---

## Necesidades Basicas (Indices 0-4)

### NEED_HUNGER (0) - Hambre

| Propiedad | Valor |
|---|---|
| Decay | 0.002/tick |
| Multiplicador si ocupado | x1.3 |
| Fuentes de satisfaccion | Cestas (+70), setas (+30), cosechas (variable), caza (+25/+55/+80) |
| Muerte | `hunger = 0` → "starvation" |
| No decae si | Esta durmiendo |

**Regla critica:** Las acciones NUNCA modifican la hambre. Solo recoger items de comida.

**Prioridad de busqueda:** almacen tribal → comida en mapa → cazar animal

### NEED_SLEEP (1) - Sueno

| Propiedad | Valor |
|---|---|
| Decay | 0.0016/tick |
| Multiplicador si ocupado | x1.2 |
| Recuperacion en refugio/cabana | +0.0032/tick |
| Recuperacion en punto de reunion | +0.002/tick |
| Recuperacion sin edificio | +0.0005/tick |
| Muerte | `sleep = 0` → "exhaustion" |
| Umbral para dormir | < 55 (busca lugar) |
| Despierta cuando | >= 95 |

**Mientras duerme:** hambre, sed y sueno NO decaen. Solo sueno se recupera.

### NEED_REPRO (2) - Impulso Reproductivo

| Propiedad | Valor |
|---|---|
| Crecimiento | +0.0003/tick (solo en FULLNESS, no asexuales) |
| Decay fuera de Fullness | -0.0001/tick |
| Umbral para reproducirse | 70.0 |
| Muerte | No causa muerte |

### NEED_SOCIAL (3) - Vinculo Social

| Propiedad | Valor |
|---|---|
| Decay | 0.001/tick |
| Bonus por individuos cercanos | min(count * 0.0002, 0.001)/tick |
| Muerte | `social = 0` → "isolation" |

### NEED_THIRST (4) - Sed

| Propiedad | Valor |
|---|---|
| Decay | 0.0025/tick (mas rapido que hambre) |
| Multiplicador si ocupado | x1.2 |
| Fuentes | Tiles de agua (rio/costa/pantano) +80, pozos +80 |
| Muerte | `thirst = 0` → "dehydration" |
| No decae si | Esta durmiendo |

---

## Modificadores de Decay

### Por Etapa Vital

| Etapa | need_decay_multiplier |
|---|---|
| GROWTH | 0.7 |
| MATURATION | 1.0 |
| FULLNESS | 1.2 |
| DECLINE | 0.9 |
| EXTINCTION | 0.6 |

### Por Distancia al Campamento

La penalizacion crece con la distancia al centro tribal:

| Distancia (tiles) | Multiplicador |
|---|---|
| 0 - 10 | x1.0 (sin penalizacion) |
| 10 - 20 | x1.0 a x2.0 (creciente lineal) |
| > 20 | x2.0 a x8.0+ (severa) |

```python
if dist <= max_radius * 0.5:
    return 1.0
elif ratio <= 1.0:
    return 1.0 + (ratio - 0.5) * 2.0
else:
    return 2.0 + (ratio - 1.0) * 6.0
```

### Cuidado Parental

Bebes en GROWTH con cuidador cerca (< 3 tiles) tienen 50% menos decay de hambre:
```python
baby_care_mult = 0.5  # Solo hambre, solo si cuidador vivo y a < 3 tiles
```

---

## Necesidades Primordiales (Indices 5-10)

Las 6 necesidades primordiales son unicas por individuo, derivadas de los PE
a traves de una matriz de pesos `W` (6x10):

| Indice | Nombre |
|---|---|
| 5 | Equilibrio |
| 6 | Arraigo |
| 7 | Plenitud |
| 8 | Resonancia |
| 9 | Impulso |
| 10 | Esencia |

### Calculo del Objetivo (Target)

```python
target = W @ PE  # Resultado: vector de 6 valores en [0, 100]
```

La matriz `W` se genera con pesos **positivos** normalizados (uniform 0.1-1.0),
lo que produce targets que son promedios ponderados de PE (rango tipico ~30-70).

### Dinamica

```python
# Deriva hacia el objetivo
diff = target[j] - needs[idx]
needs[idx] += diff * 0.0003 * dt

# Decaimiento base minimo
needs[idx] -= 0.00002 * dt
```

### Impacto en Facultades

Si la urgencia (distancia al target) supera 65, las facultades se degradan levemente:

```python
if urgency > 65:
    faculties[fi] -= urgency_impact[j][fi] * (urgency - 65) * dt
    # urgency_impact rango: [0.0, 0.000005]
```

---

## Necesidades Facultativas (Indices 11-15)

Las 5 necesidades facultativas se derivan de las 20 facultades a traves de la
matriz `V` (5x20):

```python
target = V @ faculties  # Resultado: vector de 5 valores en [0, 100]
```

La matriz `V` usa pesos mixtos (positivos y negativos, uniform -1.0 a 1.0),
lo que permite relaciones mas complejas.

### Dinamica

```python
diff = target[k] - needs[idx]
needs[idx] += diff * 0.0002 * dt   # Deriva hacia target
needs[idx] -= 0.00006 * dt         # Decaimiento base
```

---

## Matrices de Pesos (W, V)

| Matriz | Dimensiones | Tipo de pesos | Generacion |
|---|---|---|---|
| W (primordiales) | 6 x 10 | Positivos (0.1-1.0) | Seed + 3333, fija por simulacion |
| V (facultativas) | 5 x 20 | Mixtos (-1.0 a 1.0) | Seed + 3333, fija por simulacion |
| urgency_impact | 6 x 20 | Positivos (0.0-0.000005) | Seed + 3333 |

Las matrices se persisten en JSON y se restauran al cargar partida.

---

## Recuperacion Pasiva de Facultades

El sistema de necesidades tambien gestiona la recuperacion de facultades:

```python
avg_survival = (hunger + sleep + social) / 3.0

# Recuperacion base constante (hacia baseline PE)
pe_baseline = mean(PE) * 0.3
if faculties[i] < pe_baseline:
    faculties[i] += 0.00008 * dt

# Recuperacion proporcional (cuando supervivencia > 50)
if avg_survival > 50 and faculties[i] < effective_cap:
    recovery = (avg_survival - 50) / 50.0 * 0.00004 * dt
    faculties[i] = min(faculties[i] + recovery, effective_cap)
```

---

## Urgencias

El sistema calcula un vector de urgencias (100 = maxima urgencia) para la IA:

| Tipo | Calculo de Urgencia |
|---|---|
| Basicas | `100 - valor` (absoluta) |
| Reproduccion | `valor` si > umbral, 0 si no |
| Primordiales | `max(0, target - valor) * 1.5` (relativa) |
| Facultativas | `max(0, target - valor) * 1.5` (relativa) |

**Implementacion:** `NeedsSystem.get_need_urgencies()`

---

## Causas de Muerte por Necesidades

| Necesidad | Condicion | Causa |
|---|---|---|
| Hambre | = 0 | "starvation" |
| Sed | = 0 | "dehydration" |
| Sueno | = 0 | "exhaustion" |
| Social | = 0 | "isolation" |
| Salud | = 0 | "health_failure" |

**Implementacion:** `NeedsSystem.check_death()`

---

## Configuracion Relacionada (SimConfig)

| Campo | Valor | Descripcion |
|---|---|---|
| `hunger_decay_rate` | 0.002 | Decay hambre/tick |
| `sleep_decay_rate` | 0.0016 | Decay sueno/tick |
| `social_decay_rate` | 0.001 | Decay social/tick |
| `thirst_decay_rate` | 0.0025 | Decay sed/tick |
| `repro_growth_rate` | 0.0003 | Crecimiento reproductivo/tick |
| `repro_threshold` | 70.0 | Umbral para reproducirse |
| `need_initial_value` | 80.0 | Valor inicial de necesidades |
| `need_critical_threshold` | 20.0 | Umbral critico |

---

## Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/systems/needs.py` | `NeedsSystem`: decay, recuperacion, temperatura, salud |
| `src/entities/individual.py` | `needs` (ndarray[16]), inicializacion |
| `src/core/config.py` | Indices (`NEED_HUNGER`, etc.), constantes, `PRIMORDIAL_NEED_NAMES` |
| `src/systems/ai.py` | Uso de urgencias para decisiones |
