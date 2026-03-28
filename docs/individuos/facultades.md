# Facultades

## Descripcion General

Las 20 facultades representan las habilidades dinamicas de cada individuo. A diferencia
de los PE (fijos de nacimiento), las facultades evolucionan a lo largo de la vida
en respuesta a acciones, necesidades, entorno, interacciones sociales y edad.

La combinacion unica de facultades de un individuo actua como su **memoria implicita**:
un perfil de habilidades que refleja toda su experiencia vital acumulada.

---

## Las 20 Facultades

| Indice | Nombre | Indice | Nombre |
|---|---|---|---|
| F[0] | Percepcion | F[10] | Adaptacion |
| F[1] | Destreza | F[11] | Creatividad |
| F[2] | Vigor | F[12] | Voluntad |
| F[3] | Intuicion | F[13] | Comunion |
| F[4] | Resolucion | F[14] | Sigilo |
| F[5] | Armonia | F[15] | Expresion |
| F[6] | Tenacidad | F[16] | Templanza |
| F[7] | Empatia | F[17] | Vitalidad |
| F[8] | Astucia | F[18] | Sagacidad |
| F[9] | Fortaleza | F[19] | Instinto |

**Constantes:** `NUM_FACULTIES = 20`, `FACULTY_NAMES` en `src/core/config.py`

---

## Propiedades

| Propiedad | Valor |
|---|---|
| Cantidad | 20 |
| Tipo | `float64` (numpy ndarray) |
| Rango | 0.0 - 100.0 |
| Mutabilidad | **Dinamicas** (cambian cada tick) |
| Almacenamiento | `individual.faculties` |

---

## Inicializacion

Al nacer, las facultades se calculan a partir de los PE con variacion aleatoria:

```python
for i in range(20):
    pe_influence = mean(PE) * 0.3
    base = 20.0 + pe_influence
    noise = normal(0, 5)
    faculties[i] = clamp(base + noise, 0.0, 60.0)
```

El cap inicial de 60.0 corresponde al techo de la etapa GROWTH.

**Ejemplo:** Si `mean(PE) = 50`, entonces `base = 20 + 15 = 35`. Con ruido gaussiano
de desviacion 5, los valores iniciales estaran tipicamente entre 25 y 45.

**Implementacion:** `Individual._init_faculties()` en `src/entities/individual.py`

---

## Techo Individual (Faculty Ceilings)

Cada facultad tiene un techo maximo derivado de los PE al nacer. Este techo limita
el crecimiento maximo que puede alcanzar esa facultad a lo largo de la vida.

### Formula

```python
for i in range(20):
    pe_a = i % 10           # Primer PE determinista
    pe_b = (i * 3 + 7) % 10 # Segundo PE determinista
    weighted = PE[pe_a] * 0.6 + PE[pe_b] * 0.4
    ceiling[i] = clamp(30.0 + weighted * 0.7, 40.0, 95.0)
```

| Propiedad | Valor |
|---|---|
| Rango de techos | 40.0 - 95.0 |
| Inmortales | Techo fijo de 95.0 |
| Almacenamiento | `individual.faculty_ceilings` (ndarray[20]) |

### Mapeo PE a Facultades (ejemplos)

| Facultad (i) | pe_a (i%10) | pe_b ((i*3+7)%10) |
|---|---|---|
| F[0] Percepcion | PE[0] | PE[7] |
| F[1] Destreza | PE[1] | PE[0] |
| F[5] Armonia | PE[5] | PE[2] |
| F[10] Adaptacion | PE[0] | PE[7] |
| F[15] Expresion | PE[5] | PE[2] |

**Implementacion:** `Individual._compute_faculty_ceilings()` en `src/entities/individual.py`

---

## Techo Efectivo

El techo real aplicado en cada momento es el minimo entre el techo individual
(derivado de PE) y el cap de la etapa vital actual:

```python
effective_cap = min(faculty_ceilings[i], STAGE_MODIFIERS[stage]["max_faculty_cap"])
```

### Caps por Etapa Vital

| Etapa | max_faculty_cap |
|---|---|
| GROWTH (Crecimiento) | 60.0 |
| MATURATION (Maduracion) | 85.0 |
| FULLNESS (Plenitud) | 100.0 |
| DECLINE (Declive) | 100.0 |
| EXTINCTION (Extincion) | 80.0 |

El techo efectivo se aplica en: recuperacion pasiva, efectos de acciones y decay por edad.

---

## Factores de Cambio

### 1. Recuperacion Base (hacia baseline PE)

Cuando una facultad esta por debajo del baseline derivado de PE, recupera lentamente:

```python
pe_baseline = mean(PE) * 0.3
if faculties[i] < pe_baseline:
    faculties[i] += 0.00008 * dt
```

### 2. Recuperacion Proporcional

Cuando las necesidades de supervivencia estan cubiertas (promedio > 50), las facultades
recuperan proporcionalmente:

```python
avg_survival = (hunger + sleep + social) / 3.0
if avg_survival > 50 and faculties[i] < effective_cap:
    recovery = (avg_survival - 50) / 50.0 * faculty_passive_recovery_rate * dt
    faculties[i] = min(faculties[i] + recovery, effective_cap)
```

| Parametro | Valor |
|---|---|
| `faculty_passive_recovery_rate` | 0.00004/tick |
| Supervivencia minima | 50.0 (promedio hambre+sueno+social) |

### 3. Decay por Edad

Las facultades decaen naturalmente segun la etapa vital:

```python
decay = base_faculty_decay * stage_decay_rate
faculties[i] -= decay
```

| Parametro | Valor |
|---|---|
| `base_faculty_decay` | 0.00003/tick |

| Etapa | faculty_decay_rate | Decay efectivo |
|---|---|---|
| GROWTH | 0.2 | 0.000006/tick |
| MATURATION | 0.3 | 0.000009/tick |
| FULLNESS | 0.5 | 0.000015/tick |
| DECLINE | 0.8 | 0.000024/tick |
| EXTINCTION | 1.5 | 0.000045/tick |

### 4. Acciones

Las 50 acciones abstractas modifican facultades al ejecutarse. Los efectos son
uniformes en el rango `(-3, +5)`, respetando siempre el techo efectivo.

### 5. Urgencia de Necesidades Primordiales

Si la urgencia de una necesidad primordial supera 65, las facultades sufren una
degradacion minima:

```python
if urgency > 65:
    faculties[fi] -= urgency_faculty_impact[j][fi] * (urgency - 65) * dt
    # urgency_faculty_impact: rango [0.0, 0.000005]
```

---

## Tabla STAGE_MODIFIERS Completa

| Etapa | growth_rate | decay_rate | max_cap | discovery_bonus | need_mult | reproduce | speed |
|---|---|---|---|---|---|---|---|
| GROWTH | 1.5 | 0.2 | 60 | 0.5 | 0.7 | No | 0.6 |
| MATURATION | 1.2 | 0.3 | 85 | 1.2 | 1.0 | No | 0.9 |
| FULLNESS | 1.0 | 0.5 | 100 | 1.0 | 1.2 | Si | 1.0 |
| DECLINE | 0.5 | 0.8 | 100 | 0.7 | 0.9 | No | 0.7 |
| EXTINCTION | 0.1 | 1.5 | 80 | 0.3 | 0.6 | No | 0.3 |

---

## Necesidades Primordiales y Deriva

Las 6 necesidades primordiales (Equilibrio, Arraigo, Plenitud, Resonancia, Impulso,
Esencia) derivan hacia un objetivo calculado como `W @ PE`, no solo decaen:

```python
target = W @ PE  # Matriz 6x10, promedio ponderado positivo
diff = target[j] - needs[idx]
needs[idx] += diff * 0.0003 * dt   # Deriva hacia objetivo
needs[idx] -= 0.00002 * dt         # Decaimiento base minimo
```

La matriz `W` se genera con pesos positivos para que los targets sean promedios
ponderados de PE (rango tipico ~30-70).

---

## Relacion con Otros Sistemas

| Sistema | Uso de Facultades |
|---|---|
| Acciones | Umbrales de descubrimiento, efectos al ejecutar |
| Agricultura | Descubrimiento tribal (media F >= 25 / 45) |
| Fuego | Descubrimiento tribal (media F >= 30) |
| Domesticacion | Descubrimiento tribal (media F >= 50) |
| Construccion | Requisitos minimos (F_avg >= 7.5-25) |
| Crafting | Requisitos minimos (F_avg >= 12-20) |
| Liderazgo | Score del lider (avg_faculty como componente) |
| Roles | Asignacion basada en perfil de facultades |
| Educacion | Nivel educativo tribal = promedio de F de miembros |

---

## Configuracion Relacionada (SimConfig)

| Campo | Valor | Descripcion |
|---|---|---|
| `base_faculty_decay` | 0.00003 | Decay base por tick |
| `faculty_passive_recovery_rate` | 0.00004 | Recuperacion proporcional |
| `faculty_pe_influence` | 0.1 | Influencia PE en inicializacion |

---

## Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/entities/individual.py` | `faculties`, `faculty_ceilings`, `_init_faculties()`, `_compute_faculty_ceilings()` |
| `src/systems/needs.py` | Recuperacion pasiva, decay, techo efectivo |
| `src/systems/lifecycle.py` | Decay por edad, `_age_faculty_update()` |
| `src/systems/actions.py` | Efectos de acciones sobre facultades |
| `src/core/config.py` | `STAGE_MODIFIERS`, `FACULTY_NAMES`, constantes |
