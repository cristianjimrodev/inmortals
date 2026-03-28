# Personalidad y Rasgos Fisicos

## Descripcion General

Cada individuo posee 5 rasgos de personalidad y 4 rasgos fisicos, todos derivados
de los Elementos Primordiales (PE) al nacer y **fijos de por vida**. Estos rasgos
modulan profundamente el comportamiento de la IA y las capacidades fisicas.

---

## Personalidad (5 Rasgos)

### Formulas de Derivacion

Todos los rasgos se calculan como combinacion lineal de PE y se clampean a [0, 100]:

```python
curiosity       = clamp(PE[0] * 0.6 + PE[2] * 0.4, 0, 100)
aggression      = clamp(PE[3] * 0.55 + PE[7] * 0.45, 0, 100)
sociability     = clamp(PE[4] * 0.5 + PE[8] * 0.5, 0, 100)
courage         = clamp(PE[1] * 0.5 + PE[5] * 0.5, 0, 100)
industriousness = clamp(PE[6] * 0.55 + PE[9] * 0.45, 0, 100)
```

### Tabla de Derivacion

| Rasgo | PE Principal | Peso | PE Secundario | Peso |
|---|---|---|---|---|
| Curiosidad | PE[0] | 0.6 | PE[2] | 0.4 |
| Agresividad | PE[3] | 0.55 | PE[7] | 0.45 |
| Sociabilidad | PE[4] | 0.5 | PE[8] | 0.5 |
| Coraje | PE[1] | 0.5 | PE[5] | 0.5 |
| Industriosidad | PE[6] | 0.55 | PE[9] | 0.45 |

### Almacenamiento

```python
individual.personality_curiosity: float
individual.personality_aggression: float
individual.personality_sociability: float
individual.personality_courage: float
individual.personality_industriousness: float
```

---

## Modulacion de la IA por Personalidad (Utility AI)

La personalidad modula la IA a traves de `PersonalityProfile` (en `utility.py`),
que convierte los 5 rasgos en **pesos por categoria de accion**. Estos pesos
multiplican el score base de cada categoria, haciendo que la personalidad
determine dinamicamente las **prioridades** del individuo (no solo umbrales).

### Pesos por Categoria (PersonalityProfile)

| Peso | Rasgo(s) | Formula | Rango |
|------|----------|---------|-------|
| w_survival | Coraje (inverso) | `1.0 + (1 - courage) * 0.3` | 1.0 - 1.3 |
| w_social | Sociabilidad | `0.7 + sociability * 0.6` | 0.7 - 1.3 |
| w_build | Industriosidad | `0.6 + industriousness * 0.8` | 0.6 - 1.4 |
| w_farm | Industriosidad | `0.6 + industriousness * 0.6` | 0.6 - 1.2 |
| w_craft | Industriosidad + Curiosidad | `0.6 + ind * 0.5 + cur * 0.3` | 0.6 - 1.4 |
| w_explore | Curiosidad | `0.5 + curiosity * 1.0` | 0.5 - 1.5 |
| w_protect | Coraje + Agresividad | `0.5 + courage * 0.7 + agg * 0.3` | 0.5 - 1.5 |
| w_reproduce | Sociabilidad | `0.8 + sociability * 0.4` | 0.8 - 1.2 |

### Interpretacion

- **Alta curiosidad**: w_explore=1.5, score_explore sube de ~18 a ~27,
  compitiendo con social e idle. Con euforia: hasta ~116
- **Alto coraje**: w_survival baja (1.0), w_protect sube (1.2),
  menos urgencia para comer/dormir, mas proteccion tribal
- **Alta industriosidad**: w_build=1.4, w_farm=1.2, w_craft=1.1,
  construir y fabricar compiten con social y explorar
- **Alta agresividad**: w_protect sube, reacciona mas ante enemigos
- **Alta sociabilidad**: w_social=1.3, socializar compite con explorar;
  w_reproduce=1.2, se reproduce antes

---

## Rasgos Fisicos (4 Rasgos)

### Formulas de Derivacion

```python
strength  = clamp(PE[0] * 0.4 + PE[3] * 0.35 + PE[7] * 0.25, 0, 100)
endurance = clamp(PE[1] * 0.4 + PE[4] * 0.35 + PE[8] * 0.25, 0, 100)
agility   = clamp(PE[2] * 0.5 + PE[5] * 0.5, 0, 100)
resilience = clamp(PE[6] * 0.6 + PE[9] * 0.4, 0, 100)
```

### Tabla de Derivacion

| Rasgo | PE Involucrados | Pesos |
|---|---|---|
| Fuerza | PE[0], PE[3], PE[7] | 0.4, 0.35, 0.25 |
| Resistencia | PE[1], PE[4], PE[8] | 0.4, 0.35, 0.25 |
| Agilidad | PE[2], PE[5] | 0.5, 0.5 |
| Resiliencia | PE[6], PE[9] | 0.6, 0.4 |

### Almacenamiento

```python
individual.physical_traits = {
    "strength": float,
    "endurance": float,
    "agility": float,
    "resilience": float,
}
```

---

## Efectos de los Rasgos Fisicos

### Fuerza (Strength)

- **Combate**: componente principal del score de combate
  ```python
  combat_score = strength * 0.6 + avg_faculty * 0.4
  ```
- **Construccion**: velocidad de progreso en edificios
- **Dano en conflicto**: al ganar, el perdedor recibe dano proporcional
  ```python
  damage = 5 + winner_strength * 0.15
  # Rango: 5 (strength=0) a 20 (strength=100)
  ```

### Resistencia (Endurance)

- **Fatiga**: reduce el impacto de la actividad fisica sobre necesidades
- **Roles**: factor en asignacion de rol farmer (requiere aguante)
- **Agricultura**: preferencia para tareas de campo prolongadas

### Agilidad (Agility)

- **Movimiento**: modifica la velocidad efectiva
- **Evasion**: capacidad de escapar de depredadores
- **Caza**: ventaja al perseguir presas

### Resiliencia (Resilience)

- **Temperatura**: reduce el efecto ambiental sobre la temperatura corporal
  ```python
  env_factor = 1.0 - resilience/100 * 0.4
  # Rango: 1.0 (resilience=0) a 0.6 (resilience=100)
  ```
- **Enfermedades**: reduce probabilidad de contagio
  ```python
  trans_chance *= (1.0 - resilience / 200.0)
  # Rango: x1.0 (resilience=0) a x0.5 (resilience=100)
  ```
- **Supervivencia general**: resistencia a condiciones adversas

---

## Sistema de Combate

Cuando dos individuos entran en conflicto, se calcula un score para cada uno:

```python
score = strength * 0.6 + avg_faculty * 0.4
```

El individuo con mayor score gana. El perdedor recibe:

```python
damage = 5 + winner.strength * 0.15
# Aplicado a health (0-100)
```

### Consecuencias Emocionales

| Resultado | Efecto Emocional |
|---|---|
| Victoria | +3 felicidad, -2 enojo |
| Derrota | +8 enojo, -5 felicidad |
| Muerte cercana | +40 tristeza (max, proporcional a relacion) |

---

## Correlaciones entre PE

Dado que varios rasgos derivan de los mismos PE, existen correlaciones naturales:

| PE | Personalidad | Fisico |
|---|---|---|
| PE[0] | Curiosidad (0.6) | Fuerza (0.4) |
| PE[1] | Coraje (0.5) | Resistencia (0.4) |
| PE[2] | Curiosidad (0.4) | Agilidad (0.5) |
| PE[3] | Agresividad (0.55) | Fuerza (0.35) |
| PE[4] | Sociabilidad (0.5) | Resistencia (0.35) |
| PE[5] | Coraje (0.5) | Agilidad (0.5) |
| PE[6] | Industriosidad (0.55) | Resiliencia (0.6) |
| PE[7] | Agresividad (0.45) | Fuerza (0.25) |
| PE[8] | Sociabilidad (0.5) | Resistencia (0.25) |
| PE[9] | Industriosidad (0.45) | Resiliencia (0.4) |

**Ejemplo:** Un individuo con PE[0] alto sera curioso Y fuerte. Un individuo con
PE[6]+PE[9] altos sera industrioso Y resiliente.

---

## Configuracion Relacionada

No hay campos de configuracion especificos para personalidad/fisico en `SimConfig`.
Las formulas estan codificadas directamente en `Individual.__init__()` y
`Individual._calculate_physical_traits()`.

---

## Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/entities/individual.py` | Calculo de personalidad y rasgos fisicos en `__init__()` y `_calculate_physical_traits()` |
| `src/systems/utility.py` | PersonalityProfile: pesos por categoria de accion |
| `src/systems/ai.py` | AISystem: delegacion a UtilityEngine |
| `src/systems/social.py` | Uso de fuerza en combate |
| `src/systems/needs.py` | Uso de resiliencia en temperatura |
| `src/systems/disease.py` | Uso de resiliencia en contagio |
| `src/systems/leadership.py` | Uso de coraje en score de lider |
