# Sistema de Habilidades y Acciones

> Fuente de verdad para el sistema de habilidades de INMORTALS.
> Implementacion: `src/systems/actions.py` (`ActionSystem`)

---

## Descripcion General

El sistema original de 50 acciones abstractas fue reemplazado por un sistema
de **6 habilidades concretas** que crecen con la practica y se transmiten
socialmente. Las habilidades determinan la eficiencia del individuo en
actividades especificas.

---

## Las 6 Habilidades

| Indice | Habilidad | Genetica que determina techo |
|--------|-----------|------------------------------|
| 0 | Recoleccion | Percepcion 0.5 + Agilidad 0.3 + Resistencia 0.2 |
| 1 | Caza | Fuerza 0.4 + Agilidad 0.3 + Valor 0.3 |
| 2 | Construccion | Fuerza 0.4 + Creatividad 0.3 + Resistencia 0.3 |
| 3 | Artesania | Creatividad 0.4 + Inteligencia 0.4 + Percepcion 0.2 |
| 4 | Social | Sociabilidad 0.5 + Inteligencia 0.3 + Creatividad 0.2 |
| 5 | Agricultura | Inteligencia 0.4 + Resistencia 0.3 + Percepcion 0.3 |

### Almacenamiento

```python
individual.skills: ndarray[6]          # Valores actuales (0-100)
individual.skill_ceilings: ndarray[6]  # Techos individuales (derivados de genetica)
```

---

## Crecimiento por Practica

Las habilidades mejoran al realizar la actividad correspondiente:

```python
def on_activity(individual, skill_idx, intensity=1.0):
    amount = skill_growth_on_use * intensity
    individual.improve_skill(skill_idx, amount)
```

| Actividad | Habilidad | Intensidad |
|-----------|-----------|------------|
| Recolectar comida/recursos | Recoleccion | 1.0 |
| Cazar animal | Caza | 1.0 |
| Construir edificio | Construccion | 0.5 |
| Fabricar herramienta/ropa | Artesania | 1.0 |
| Interaccion social | Social | 0.3 |
| Tarea agricola | Agricultura | 1.0 |

**Config:** `skill_growth_on_use = 0.08`

---

## Techos de Habilidad

Cada habilidad tiene un techo individual derivado de la genetica:

```python
# Techo = suma ponderada de rasgos geneticos relevantes
ceiling = sum(genetics[trait] * weight for trait, weight in SKILL_GENETIC_WEIGHTS[skill])
```

Techo efectivo = `min(skill_ceiling, stage_max_cap)`

| Etapa vital | max_skill_cap |
|-------------|---------------|
| Crecimiento | 40 |
| Maduracion | 70 |
| Plenitud | 100 |
| Declive | 90 |
| Extincion | 70 |

---

## Decay y Recuperacion

### Decay por edad

Aplicado cada 10 ticks:

```python
decay = base_skill_decay * stage_decay_rate * dt
skills -= decay
```

| Etapa | skill_decay_rate |
|-------|-----------------|
| Crecimiento | 0.1 |
| Maduracion | 0.2 |
| Plenitud | 0.4 |
| Declive | 0.7 |
| Extincion | 1.0 |

**Config:** `base_skill_decay = 0.00002`

### Recuperacion pasiva

Si necesidades de supervivencia promedio > 50 y habilidad < techo:

```python
recovery = (avg_survival - 50) / 50 * skill_passive_recovery * dt
```

**Config:** `skill_passive_recovery = 0.00003`

---

## Ensenanza Social

Un individuo puede aprender de otro cercano (cada 100 ticks, 3 vecinos):

```python
for skill in range(6):
    gap = teacher.skills[skill] - learner.skills[skill]
    if gap < 5.0:
        continue
    prob = (gap / 100) * 0.05 * elder_mult * gathering_mult
    if random() < prob:
        learner.improve_skill(skill, gap * 0.02 * elder_mult)
```

| Condicion | Multiplicador |
|-----------|---------------|
| Maestro en Declive (anciano) | x2.0 |
| Cerca de punto de reunion | x1.5 |
| Base | x1.0 |

---

## Uso en la IA (Utility AI)

Las habilidades afectan la IA de dos formas:

1. **score_skill_activity:** El individuo tiende a hacer actividades
   correspondientes a su mejor habilidad (recolectar si es buen recolector,
   cazar si es buen cazador)

2. **score_eat (caza):** Bonus proporcional a SKILL_HUNTING al puntuar
   la opcion de cazar vs recolectar

3. **score_farm/score_craft:** Bonus por habilidad correspondiente
   (SKILL_FARMING, SKILL_CRAFTING)

---

## Busy Actions Especiales

| action_id | Tipo | Duracion | Sistema |
|-----------|------|----------|---------|
| -1 | Dormir | Hasta sueno >= 95 | AISystem |
| -2 | Construir | 40-80 ticks | BuildingSystem |
| -3 | Agricultura | 20-40 ticks | AgricultureSystem |
| -4 | Crafting | 30-50 ticks | CraftingSystem |
| -5 | Socializar | 500-1500 ticks | SocialSystem |

Mientras `current_action_id != None` y `action_progress > 0`, el individuo
esta "busy" y la IA retorna `None` (excepto socializacion, interrumpible
por supervivencia urgente).

---

## Configuracion Relacionada (SimConfig)

| Campo | Valor | Descripcion |
|-------|-------|-------------|
| `base_skill_decay` | 0.00002 | Decaimiento base por tick |
| `skill_growth_on_use` | 0.08 | Crecimiento por actividad |
| `skill_passive_recovery` | 0.00003 | Recuperacion pasiva por tick |
| `elder_teaching_multiplier` | 2.0 | Bonus de ensenanza de ancianos |
| `gathering_learning_multiplier` | 1.5 | Bonus cerca de punto de reunion |

---

## Archivos Relevantes

| Archivo | Contenido |
|---------|-----------|
| `src/systems/actions.py` | ActionSystem: crecimiento, decay, ensenanza social |
| `src/entities/individual.py` | `skills`, `skill_ceilings`, `improve_skill()` |
| `src/core/config.py` | Indices, nombres, pesos geneticos, constantes |
| `src/systems/utility.py` | Uso de habilidades en scorers de la IA |
