# Ciclo de Vida

## Descripcion General

Cada individuo mortal atraviesa 5 etapas vitales desde su nacimiento hasta
su muerte natural. El ciclo completo dura 2,592,000 ticks, equivalente a
aproximadamente 30 dias reales de simulacion. Cada etapa modifica las capacidades,
restricciones y velocidad de desarrollo del individuo.

---

## Duracion Total

| Parametro | Valor |
|---|---|
| `ticks_per_lifecycle` | 2,592,000 |
| Dias reales (~) | 30 dias |
| Ticks por dia simulado | 86,400 (`ticks_per_day`) |
| Dias simulados por vida | 30 |
| Estaciones por vida | 4 (una por semana real aprox.) |

---

## Las 5 Etapas

| Etapa | Progreso | Ticks Inicio | Ticks Fin | Duracion (ticks) |
|---|---|---|---|---|
| GROWTH (Crecimiento) | 0% - 20% | 0 | 518,400 | 518,400 |
| MATURATION (Maduracion) | 20% - 40% | 518,400 | 1,036,800 | 518,400 |
| FULLNESS (Plenitud) | 40% - 65% | 1,036,800 | 1,684,800 | 648,000 |
| DECLINE (Declive) | 65% - 85% | 1,684,800 | 2,203,200 | 518,400 |
| EXTINCTION (Extincion) | 85% - 100% | 2,203,200 | 2,592,000 | 388,800 |

### Calculo de Progreso

```python
life_progress = (current_tick - birth_tick) / ticks_per_lifecycle
# Resultado: 0.0 (nacimiento) a 1.0 (muerte natural)
```

### Determinacion de Etapa

```python
LIFE_STAGE_THRESHOLDS = {
    GROWTH:     (0.0,  0.2),
    MATURATION: (0.2,  0.4),
    FULLNESS:   (0.4,  0.65),
    DECLINE:    (0.65, 0.85),
    EXTINCTION: (0.85, 1.0),
}
```

---

## Tabla STAGE_MODIFIERS

Cada etapa tiene modificadores que afectan multiples sistemas:

| Modificador | GROWTH | MATURATION | FULLNESS | DECLINE | EXTINCTION |
|---|---|---|---|---|---|
| faculty_growth_rate | 1.5 | 1.2 | 1.0 | 0.5 | 0.1 |
| faculty_decay_rate | 0.2 | 0.3 | 0.5 | 0.8 | 1.5 |
| max_faculty_cap | 60 | 85 | 100 | 100 | 80 |
| action_discovery_bonus | 0.5 | 1.2 | 1.0 | 0.7 | 0.3 |
| need_decay_multiplier | 0.7 | 1.0 | 1.2 | 0.9 | 0.6 |
| can_reproduce | No | No | **Si** | No | No |
| movement_speed | 0.6 | 0.9 | 1.0 | 0.7 | 0.3 |

### Interpretacion por Etapa

**GROWTH (Crecimiento):** Aprendizaje rapido (growth x1.5), pero habilidades limitadas
(cap 60). Se mueve lento (x0.6), necesidades reducidas (x0.7). No puede reproducirse,
construir ni proteger. Depende de un cuidador.

**MATURATION (Maduracion):** Mejor periodo para descubrir acciones (bonus x1.2).
Cap de facultades aumenta a 85. Ya puede construir y participar en la tribu.
Velocidad casi normal (x0.9).

**FULLNESS (Plenitud):** Capacidad maxima en todo. Unica etapa donde puede reproducirse.
Necesidades decaen mas rapido (x1.2), reflejando mayor actividad fisica.

**DECLINE (Declive):** Facultades comienzan a deteriorarse mas rapido (decay x0.8).
Velocidad reducida (x0.7). Pierde capacidad reproductiva. Aun puede contribuir
a la tribu como constructor, guardian o educador.

**EXTINCTION (Extincion):** Deterioro acelerado (decay x1.5, growth x0.1). Cap baja
a 80. Movimiento muy lento (x0.3). Necesidades reducidas (x0.6). La muerte natural
es inminente.

---

## Decay de Facultades por Edad

El decaimiento natural de facultades depende de la etapa vital:

```python
decay = base_faculty_decay * stage_decay_rate
faculties[i] -= decay
```

| Etapa | base_faculty_decay | stage_decay_rate | Decay efectivo/tick |
|---|---|---|---|
| GROWTH | 0.00003 | 0.2 | 0.000006 |
| MATURATION | 0.00003 | 0.3 | 0.000009 |
| FULLNESS | 0.00003 | 0.5 | 0.000015 |
| DECLINE | 0.00003 | 0.8 | 0.000024 |
| EXTINCTION | 0.00003 | 1.5 | 0.000045 |

Ademas, el techo efectivo se recalcula por etapa:
```python
effective_cap = min(faculty_ceilings[i], STAGE_MODIFIERS[stage]["max_faculty_cap"])
```

---

## Individuos Iniciales

Los individuos de la primera generacion se crean en Plenitud (45% de progreso):

```python
birth_tick = current_tick - int(ticks_per_lifecycle * 0.45)
```

Esto les permite reproducirse inmediatamente y establecer la primera generacion
de descendientes. La composicion inicial por tribu es:

| Tipo | Cantidad | Sexo |
|---|---|---|
| Mortales masculinos | 2 | MALE |
| Mortales femeninos | 2 | FEMALE |
| Inmortal | 1 | ASEXUAL |

---

## Causas de Muerte

### Por Necesidades (verificadas cada tick)

| Causa | Condicion | Etiqueta |
|---|---|---|
| Inanicion | `hunger = 0` | "starvation" |
| Deshidratacion | `thirst = 0` | "dehydration" |
| Agotamiento | `sleep = 0` | "exhaustion" |
| Aislamiento | `social = 0` | "isolation" |
| Fallo de salud | `health = 0` | "health_failure" |

### Por Edad

| Causa | Condicion | Etiqueta |
|---|---|---|
| Vejez | `life_progress >= 1.0` | "natural_death" |

### Por Eventos

| Causa | Origen | Etiqueta |
|---|---|---|
| Catastrofe | Erupciones, terremotos, etc. | "catastrophe" |
| Conflicto | Salud llega a 0 por combate | "health_failure" |

---

## Cuidado Parental (GROWTH)

Los bebes en etapa GROWTH dependen de un cuidador hasta alcanzar MATURATION:

### Asignacion de Cuidador

Al nacer, se asigna uno de los padres como cuidador (el que no tenga dependiente):

```python
child.caretaker_id = parent.id
parent.dependent_id = child.id
```

### Comportamiento del Bebe

- Sigue al cuidador (move_towards si distancia > 1.5 tiles)
- No construye, no protege, no se reproduce, no socializa
- Radio de vagabundeo minimo (cerca del cuidador)
- IA simplificada: seguir al cuidador y nada mas

### Comportamiento del Cuidador

Prioridades (despues de supervivencia propia):

1. Si bebe tiene hambre < 60: buscar comida para el bebe
2. Si bebe esta lejos (> 5 tiles): ir hacia el bebe
3. Si bebe tiene sueno < 55: ir a refugio (bebe sigue)

### Comida Compartida

Si el cuidador recoge comida y el bebe esta a <= 3 tiles, ambos reciben
60% del valor de la comida:

| Item | Valor Normal | Valor Compartido (c/u) |
|---|---|---|
| Cesta | +70 | +42 |
| Seta | +30 | +18 |
| Conejo | +25 | +15 |

### Independizacion

Al pasar a MATURATION (~518,400 ticks), se limpian los vinculos:

```python
child.caretaker_id = None
caretaker.dependent_id = None
```

### Muerte del Cuidador

Si el cuidador muere, se reasigna a otro adulto de la tribu (Maduracion o Plenitud,
sin dependiente actual). Si no hay candidato, el bebe queda solo.

---

## Inmortales

Los inmortales tienen reglas especiales que anulan el ciclo de vida normal:

| Propiedad | Mortal | Inmortal |
|---|---|---|
| Envejecimiento | Progresa normalmente | Siempre en FULLNESS |
| Muerte natural | Al 100% | No |
| Reproduccion | Solo en FULLNESS | Nunca (asexual) |
| Faculty ceilings | 40-95 (PE) | 95 fijo |
| Faculty decay | Segun etapa | Minimo |
| Salud | 0 = muerte | Siempre 100 |
| Enfermedades | Normales | Limpiadas automaticamente |
| Sed | Normal | Nunca baja del suelo minimo |
| Revelacion | N/A | Cuando la tribu nota que no envejece |

**Implementacion:** `Immortal.enforce_immortal_rules()` en `src/entities/immortal.py`

---

## Duelo

Cuando un companero de tribu muere, los demas entran en periodo de duelo:

| Propiedad | Valor |
|---|---|
| Duracion base | 500 ticks |
| Duracion maxima | 5,000 ticks |
| Escalado | Proporcional a relacion con el fallecido |
| Productividad | Reducida al 50% durante el duelo |
| Emocion | Spike de tristeza proporcional a relacion |

```python
mourning_ticks = mourning_base + int(relationship/100 * mourning_scale)
# relationship=100 → 500 + 5000 = 5500 ticks de duelo
```

---

## Flujo de Procesamiento

```
1. LifecycleSystem.update(individual, tick)
   ├─ Si inmortal: enforce_immortal_rules() → return
   ├─ update_life_stage(tick) → determina etapa actual
   ├─ _age_faculty_update() → decay + enforce cap
   └─ Si progress >= 1.0 → die("natural_death")
```

---

## Configuracion Relacionada (SimConfig)

| Campo | Valor | Descripcion |
|---|---|---|
| `ticks_per_lifecycle` | 2,592,000 | Ticks totales de una vida |
| `ticks_per_season` | 648,000 | Ticks por estacion |
| `ticks_per_day` | 86,400 | Ticks por dia simulado |
| `base_faculty_decay` | 0.00003 | Decay base de facultades/tick |
| `mourning_base_ticks` | 500 | Duelo minimo |
| `mourning_scale_ticks` | 5,000 | Escalado de duelo |
| `mourning_productivity_penalty` | 0.5 | Reduccion productividad |

---

## Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/systems/lifecycle.py` | `LifecycleSystem`: envejecimiento, decay, muerte natural |
| `src/entities/individual.py` | `get_life_progress()`, `update_life_stage()`, `die()`, `caretaker_id`, `dependent_id` |
| `src/entities/immortal.py` | `Immortal`: reglas especiales, `enforce_immortal_rules()` |
| `src/core/config.py` | `LifeStage`, `LIFE_STAGE_THRESHOLDS`, `STAGE_MODIFIERS` |
| `src/systems/social.py` | Logica de duelo, asignacion de cuidador |
