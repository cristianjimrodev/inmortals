# Sistema Emocional

## Descripcion General

Cada individuo tiene 6 emociones dinamicas que modulan completamente el comportamiento
de la IA. Las emociones responden a eventos (encontrar comida, perder combate, muerte
de companero) y decaen naturalmente hacia un estado neutral. Pueden combinarse para
generar estados emergentes como panico, furia ciega o depresion.

---

## Las 6 Emociones

| Emocion | Atributo | Inicio | Rango |
|---|---|---|---|
| Felicidad | `emotion_happiness` | 50.0 | 0 - 100 |
| Miedo | `emotion_fear` | 50.0 | 0 - 100 |
| Enojo | `emotion_anger` | 50.0 | 0 - 100 |
| Tristeza | `emotion_sadness` | 50.0 | 0 - 100 |
| Curiosidad | `emotion_curiosity` | 50.0 | 0 - 100 |
| Contento | `emotion_contentment` | 50.0 | 0 - 100 |

Todas empiezan en 50 (neutral) y decaen hacia 50 constantemente.

---

## Decay Dinamico

El decay se acelera en valores extremos para evitar que las emociones queden
pegadas en 0 o 100:

```python
base_decay = 0.008/tick
actual_decay = base_decay * (1.0 + abs(valor - 50) / 25.0)
```

| Valor | Distancia a 50 | Multiplicador | Decay efectivo |
|---|---|---|---|
| 50 (neutral) | 0 | x1.0 | 0.008/tick |
| 75 o 25 | 25 | x2.0 | 0.016/tick |
| 100 o 0 | 50 | x3.0 | 0.024/tick |

**Tiempo de 100 a 50:** ~3,300 ticks (~55 segundos de juego a ticks_per_day=86400)

**Implementacion:** `EmotionSystem.update()` en `src/systems/emotions.py`

---

## Eventos Emocionales

### Tabla de Eventos

| Evento | Metodo | Efectos |
|---|---|---|
| Encontrar comida | `on_food_found()` | felicidad +3, contento +2 |
| Perder conflicto | `on_conflict_loss()` | enojo +3, felicidad -2 |
| Ganar conflicto | `on_conflict_win()` | felicidad +1.5, enojo -1 |
| Muerte cercana | `on_death_of_close()` | tristeza +relacion*0.15 (max 15), felicidad -(tristeza*0.5) |
| Interaccion social | `on_social_interaction()` | felicidad +0.5, contento +0.4 |
| Enemigo cerca | `on_near_enemy()` | miedo +(4 - coraje*0.03), min 0.5 |
| Hambre critica | `on_hunger_critical()` | enojo +0.015, miedo +0.015, felicidad -0.01 **por tick** |
| Estar idle | `on_idle()` | curiosidad +1 |
| Refugio seguro | `on_safe_shelter()` | contento +2.5, miedo -1.5 |
| Accion exitosa | `on_action_success()` | felicidad +1.5, curiosidad -0.8 |

### Calibracion de Eventos por Tick

El evento `on_hunger_critical` se llama cada tick cuando hambre o sed < 30.
Los valores estan calibrados para equilibrarse con el decay (no saturar a 0/100):

```python
# POR TICK (no por evento) — equilibrio con decay_rate=0.008
anger     += 0.015  # Equilibrio: ~72 (alto pero < 80, sin rage_attack)
fear      += 0.015  # Equilibrio: ~72 (alto pero < 80, sin flee_to_shelter)
happiness -= 0.01   # Equilibrio: ~44 (moderadamente infeliz)
```

---

## Efectos sobre la IA (Utility AI)

Las emociones modulan los scores de la IA a traves de `EmotionalProfile`,
calculado una vez por tick en `utility.py`. A diferencia del sistema anterior
de overrides binarios, las emociones actuan como **multiplicadores continuos**
sobre los puntajes de cada accion candidata.

### Modulacion Continua por Emocion

| Emocion | Efecto en scores | Afecta a |
|---------|-------------------|----------|
| Miedo alto (>0.3 norm) | score_eat x0.6, score_explore reducido | Supervivencia, exploracion |
| Miedo alto | score_protect x0.4 (excepto coraje desesperado) | Proteccion |
| Tristeza alta (>0.4 norm) | score_social +0.3 urgencia | Social |
| Contentment alto (>0.3 norm) | score_social x0.7, score_build x0.7 | Social, construccion |
| Felicidad baja (<-0.2 norm) | score_social +0.1 urgencia | Social |
| Felicidad alta (>0.2 norm) | score_build x1.15 | Construccion |
| Curiosidad alta (>0.2 norm) | score_explore x(1 + curiosidad*0.8) | Exploracion |

### Modulacion de Velocidad

```python
speed_final = base_speed * stage_speed * emotion_speed_mult
# emotion_speed_mult en [0.5, 1.5]
```

| Emocion/Estado | Multiplicador |
|---|---|
| Miedo > 65 | x1.15 |
| Enojo > 65 | x1.1 |
| Felicidad > 65 | x1.05 |
| Tristeza > 65 | x0.85 |
| Felicidad < 35 | x0.9 |
| Panico | x1.25 |
| Depresion | x0.7 |
| Furia ciega | x1.2 |

### Radio de Vagabundeo

| Condicion | wander_radius_mult |
|-----------|-------------------|
| Panico | x0.3 |
| Euforia | x2.5 |
| Curiosidad > 80 | x1.33 |
| Curiosidad < 35 | x0.7 |
| Miedo > 65 (no panico) | x0.6 |

---

## Combinaciones Emergentes (6)

Cuando varias emociones alcanzan ciertos umbrales simultaneamente, se activan
estados emergentes que **sobreescriben** los efectos individuales:

### 1. Panico

```
Condicion: fear > 70 AND happiness < 35
Efectos: speed x1.25, flee_to_shelter, wander x0.3
```

### 2. Furia Ciega

```
Condicion: anger > 70 AND fear < 40
Efectos: rage_attack, protect +15, speed x1.2
```

### 3. Depresion

```
Condicion: sadness > 70 AND happiness < 35 AND contentment < 40
Efectos: speed x0.7, build x0.2, utility x0.4, idle +0.35
```

### 4. Euforia Exploradora

```
Condicion: curiosity > 70 AND happiness > 65
Efectos: explore_far, wander x2.5, utility x1.5
```

### 5. Coraje Desesperado

```
Condicion: fear > 60 AND anger > 60
Efectos: si courage > 50 → pelea, si <= 50 → huida, speed x1.2
```

### 6. Apatia

```
Condicion: TODAS las emociones entre 40-60
Efectos: idle +0.1, utility x0.85
```

---

## Estados Emergentes en Utility AI

En el sistema Utility AI, los estados combinados no son "overrides" binarios sino
que generan scores altos en categorias especificas, compitiendo con los demas scores:

| Estado | Score generado | Compite con |
|--------|---------------|-------------|
| Panico (score_flee ~85) | Ir a refugio | score_eat (~100 si hambre critica) |
| Furia (score_protect x1.8) | Atacar enemigo | score_eat, score_drink |
| Depresion (idle x2.0) | Quedarse quieto | Todo (reduce todo x0.2-0.3) |
| Euforia (score_explore x3.0) | Explorar lejos | score_social, score_build |

**Regla critica conservada:** score_eat con hambre < 20 genera ~70-100 puntos,
superando score_flee (~85 pero con descuento por distancia). Asi se evita
que mueran de hambre en refugios.

---

## Modulacion de Velocidad

La velocidad de movimiento se modula multiplicativamente por las emociones:

```python
speed_final = base_speed * stage_speed * emotion_speed_mult
# emotion_speed_mult clamped a [0.5, 1.5]
```

| Emocion/Estado | Multiplicador |
|---|---|
| Miedo > 65 | x1.15 |
| Enojo > 65 | x1.1 |
| Felicidad > 65 | x1.05 |
| Tristeza > 65 | x0.85 |
| Felicidad < 35 | x0.9 |
| Panico | x1.25 |
| Depresion | x0.7 |
| Furia ciega | x1.2 |
| Coraje desesperado | x1.2 |

---

## Flujo de Procesamiento

```
1. EmotionSystem.update()     → Decay hacia neutral (cada tick)
2. Eventos situacionales      → on_food_found(), on_hunger_critical(), etc.
3. EmotionalProfile()         → Normaliza emociones, detecta estados combinados (1 vez/tick)
4. UtilityEngine.decide()     → Cada scorer usa EmotionalProfile como multiplicador continuo
```

---

## Configuracion Relacionada (SimConfig)

| Campo | Valor | Descripcion |
|---|---|---|
| `emotion_decay_rate` | 0.008 | Decay base por tick |
| `emotion_event_strength` | 5.0 | Fuerza base de eventos (referencia) |

---

## Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/systems/emotions.py` | `EmotionSystem`: decay, metodos de evento |
| `src/systems/utility.py` | `EmotionalProfile`: calculo de estado emocional, modulacion de scores |
| `src/entities/individual.py` | 6 atributos `emotion_*` |
| `src/core/config.py` | `emotion_decay_rate`, `emotion_event_strength` |
