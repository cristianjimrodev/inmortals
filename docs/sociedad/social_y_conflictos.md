# Sistema Social y Conflictos

Fuente unica de verdad para interacciones sociales, reproduccion, conflictos,
proteccion tribal y duelo en INMORTALS.

---

## 1. Vision General

El sistema social gestiona todas las interacciones entre individuos:
cooperacion, conflicto, ensenanza, reproduccion y proteccion. Se implementa
en `SocialSystem` (`src/systems/social.py`).

Las interacciones ocurren entre individuos dentro de un **radio de 8 tiles**.

---

## 2. Interaccion Social

Cuando dos individuos interactuan pacificamente:

### 2.1 Ganancia de Necesidad Social

La ganancia depende de si la interaccion es **intra-tribal** o **inter-tribal**:

```python
if cross_tribe:
    social_gain = rng.uniform(3.0, 7.0)   # Inter-tribal: novedad estimulante
else:
    social_gain = rng.uniform(2.0, 5.0)   # Misma tribu
ind1.needs[NEED_SOCIAL] += social_gain  # clamped a 100
ind2.needs[NEED_SOCIAL] += social_gain
```

### 2.2 Cambio de Relacion

Se calcula la **similitud de PE** usando distancia euclidiana normalizada:

```python
pe_diff = np.linalg.norm(ind1.primordial_elements - ind2.primordial_elements)
max_diff = sqrt(NUM_PE * 100^2)  # = sqrt(10 * 10000) ≈ 316.2
similarity = 1.0 - (pe_diff / max_diff)  # 0.0 a 1.0
```

El cambio de relacion:

```python
rel_change = (similarity - 0.5) * 2.0  # rango [-1.0, +1.0]
rel_change *= rng.uniform(0.5, 1.5)    # variacion aleatoria
if cross_tribe:
    rel_change *= 0.6                   # inter-tribal: desconfianza inicial
new_rel = clamp(current_rel + rel_change, -100, +100)
```

La relacion es **bidireccional**: ambos individuos reciben el mismo valor.

### 2.3 Interacciones Inter-tribales

Cuando individuos de **tribus diferentes** se encuentran dentro del radio de 8 tiles:

- **Probabilidad mas alta** de interactuar espontaneamente (curiosidad amplifica 1.5x-2.5x)
- **Propagacion bidireccional** de tokens de lenguaje (ambas tribus intercambian)
- **Relaciones cambian mas lento** (factor x0.6) por desconfianza inicial
- **Ganancia social mayor** (3-7 vs 2-5) por el estimulo de novedad
- Se registra un evento de log `"inter-tribal"` visible en la UI

---

## 3. Reproduccion

### 3.1 Requisitos

Para que dos individuos se reproduzcan deben cumplir:

| Condicion              | Detalle                                     |
|------------------------|---------------------------------------------|
| Sexo opuesto           | Macho + Hembra (nunca Asexual)             |
| Etapa vital            | Ambos en **Plenitud** (LifeStage.FULLNESS) |
| Impulso reproductivo   | Padre >= 70, Madre >= 35 (umbral base)     |
| Individuo no ocupado   | O solo ocupado construyendo (action_id=-2) |

### 3.2 Compatibilidad

Formula compuesta con 4 factores + bonus relacional:

```
compatibilidad = 0.30 * PE_similaridad
               + 0.25 * F_complementariedad
               + 0.20 * alineacion_necesidades
               + 0.25 * acciones_comunes
               + relacion / 200
```

| Factor                  | Calculo                                      |
|-------------------------|----------------------------------------------|
| `PE_similaridad`        | Coseno de PE1 y PE2                          |
| `F_complementariedad`   | `1.0 - coseno(F1, F2)` (opuestos = mejor)   |
| `alineacion_necesidades`| Coseno de vectores de 16 necesidades         |
| `acciones_comunes`      | `|A1 ∩ A2| / max(|A1 ∪ A2|, 1)`            |
| `relacion`              | Valor actual [-100, +100], escalado a [-0.5, +0.5] |

### 3.3 Seleccion de Pareja

Seleccion **probabilistica** ponderada (no siempre la mejor pareja):

```python
weights = [score^2 for score in candidate_scores]
weights /= sum(weights)
selected = rng.choice(candidates, p=weights)
```

### 3.4 Nacimiento

Al reproducirse exitosamente:

1. **Posicion**: hijo cerca de los padres (`mid ± 1.5` tiles aleatorio)
2. **PE**: heredados via `GeneticSystem.inherit()` (mezcla + bioma + mutacion)
3. **Sexo**: 50% Macho / 50% Hembra (nunca inmortal)
4. **Tribu**: aleatoria entre las tribus de los padres (50/50)
5. **Cuidador**: se asigna uno de los padres (el que no tenga dependiente)
6. **Impulso reproductivo**: ambos padres reseteado a 0
7. **Relacion**: padres ganan +30 entre si
8. **ID**: formato `T{tribe}-G{gen}-{num:03d}`

---

## 4. Conflictos

### 4.1 Condiciones

Un conflicto puede surgir cuando la relacion entre dos individuos es **< -20**.

Probabilidad de conflicto:

```
prob = |relacion| / 500.0
```

Con relacion = -100: probabilidad maxima ~20%.

### 4.2 Resolucion de Combate

Fuerza de combate para cada individuo:

```
fuerza = strength * 0.6 + avg_faculty * 0.4
fuerza *= rng.uniform(0.7, 1.3)  # variacion aleatoria
```

Donde `strength` es un rasgo fisico (derivado de PE al nacer) y `avg_faculty`
es la media de las 20 facultades.

### 4.3 Consecuencias para el Perdedor

| Efecto                 | Valor                              |
|------------------------|------------------------------------|
| Dano a salud           | `5 + strength_ganador * 0.15` (5-20 pts) |
| Necesidad social       | -10                                |
| Degradacion facultades | `faculties -= rng.uniform(0, 1)` por cada una |

---

## 5. Proteccion Tribal

Individuos en **Maduracion** o **Plenitud** protegen a companeros vulnerables.

### 5.1 Quienes son Vulnerables

- Individuos jovenes (Crecimiento)
- Ancianos (Declive, Extincion)
- Individuos con necesidades bajas

### 5.2 Comportamiento

- El protector se **interpone** entre la amenaza y el companero.
- Si la amenaza esta a **<2 tiles**: +2 relacion con el protegido, -3 con la amenaza.
- 30% de probabilidad de reagrupacion.

### 5.3 Modulacion por Emociones

El umbral de proteccion esta modulado por emociones:
- Ira alta (>65): `umbral_proteccion +8` (mas agresivo)
- Ira baja (<35): `umbral_proteccion -3`
- Miedo bajo (<35): `umbral_proteccion +3` (mas valiente)
- Miedo alto (>65): `umbral_proteccion -5`

---

## 6. Cambio de Tribu

Se evalua cada **500 ticks** para individuos con necesidad social baja:

| Condicion           | Umbral                                    |
|---------------------|-------------------------------------------|
| Social < 40         | Insatisfecho con su tribu                |
| Afinidad media > 20 | Con otra tribu (media de relaciones con miembros) |

```python
avg_affinity = mean([rel(individual, member) for member in other_tribe])
if avg_affinity > 20 and avg_affinity > best_so_far:
    # Cambiar de tribu
```

**Los inmortales nunca cambian de tribu** (verificacion `isinstance(individual, Immortal)`).

---

## 7. Duelo

### 7.1 Disparo

Al morir un miembro de la tribu, los **individuos cercanos con relacion positiva**
entran en duelo.

### 7.2 Duracion

```python
duration = mourning_base_ticks + int((relacion / 100.0) * mourning_scale_ticks)
```

Con valores por defecto: base=500, scale=4500, rango total: **500 a 5,000 ticks**.

### 7.3 Campos en Individual

```python
mourner.mourning_target_id = deceased_id
mourner.mourning_end_tick = current_tick + duration
mourner.mourning_intensity = min(relacion / 100.0, 1.0)
```

### 7.4 Efectos

- Productividad reducida durante el duelo.
- Emociones: aumento de tristeza, reduccion de felicidad.
- El duelo termina cuando `current_tick >= mourning_end_tick`.

---

## 8. Interacciones con Otros Sistemas

| Sistema              | Integracion                                           |
|----------------------|-------------------------------------------------------|
| Emociones            | Modulan umbrales de conflicto, proteccion, reproduccion |
| Personalidad         | `aggression` modula proteccion, `sociability` modula reproduccion/socializacion |
| Cultura avanzada     | Interacciones propagan tokens de lenguaje (p=0.15). Inter-tribal: bidireccional |
| Liderazgo            | Conflictos entre tribus afectan diplomacia            |
| Memoria              | `trusted_individuals` top 5 por relacion positiva     |

---

## 9. API de SocialSystem

```python
class SocialSystem:
    def calculate_compatibility(ind1, ind2) -> float
    def seek_mate(individual, nearby) -> Optional[Individual]
    def reproduce(parent1, parent2, world, time_system, tribes) -> Optional[Individual]
    def interact(ind1, ind2) -> None
    def check_conflict(ind1, ind2) -> Optional[str]  # "ind1_wins" | "ind2_wins" | None
    def check_tribe_change(individual, tribes, all_individuals) -> None
    def start_mourning(mourner, deceased_id, current_tick) -> None
    def update_mourning(individual, current_tick) -> None
```

---

## 10. Parametros de Configuracion Relevantes (SimConfig)

| Parametro                | Valor   | Descripcion                           |
|--------------------------|---------|---------------------------------------|
| `compat_pe_weight`       | 0.30    | Peso de similaridad PE               |
| `compat_f_weight`        | 0.25    | Peso de complementariedad F          |
| `compat_need_weight`     | 0.20    | Peso de alineacion de necesidades    |
| `compat_action_weight`   | 0.25    | Peso de acciones comunes             |
| `repro_threshold`        | 70.0    | Umbral de impulso reproductivo (padre)|
| `mourning_base_ticks`    | 500     | Duracion minima de duelo             |
| `mourning_scale_ticks`   | 4500    | Escala de duracion por relacion      |
