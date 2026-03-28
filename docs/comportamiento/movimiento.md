# Sistema de Movimiento

> Fuente de verdad para el movimiento, velocidad y vagabundeo de individuos.
> Implementacion: `src/systems/ai.py` (metodos `_move_towards`, `_apply_smoothed_movement`,
> `_apply_wander`, `_get_movement_speed`, `_decide_idle`)

---

## Velocidad de Movimiento

### Formula completa

```
speed = base * stage_mod * biome_mod * min(hunger_mod, sleep_mod) * emotion_speed
```

| Factor | Descripcion | Rango tipico |
|--------|-------------|--------------|
| `base` | `base_move_speed` en config | 0.08 tiles/tick |
| `stage_mod` | Multiplicador por etapa vital | 0.3 - 1.0 |
| `biome_mod` | Multiplicador por bioma | 0.3 - 1.2 |
| `min(hunger, sleep) / 100` | Penalizacion por necesidades bajas | 0.3 - 1.0 |
| `emotion_speed` | Multiplicador emocional | 0.5 - 1.5 |

### Velocidad minima

El factor `min(hunger_mod, sleep_mod)` tiene un piso de 0.3, lo que significa
que incluso con hambre o sueno en 0, el individuo se mueve al 30% de su velocidad.

### Modificadores por etapa vital

| Etapa | movement_speed |
|-------|---------------:|
| Crecimiento | 0.6 |
| Maduracion | 0.9 |
| Plenitud | 1.0 |
| Declive | 0.7 |
| Extincion | 0.3 |

### Modificadores por bioma

| Bioma | Velocidad | Transitable |
|-------|----------:|:-----------:|
| Pradera | x1.2 | Si |
| Costa | x1.0 | Si |
| Bosque | x0.8 | Si |
| Desierto | x0.7 | Si |
| Selva | x0.6 | Si |
| Tundra | x0.6 | Si |
| Pantano | x0.5 | Si |
| Montana | x0.4 | Si |
| Rio/Lago | — | **No** |
| Volcanico | x0.3 | Si |

### Modificador emocional de velocidad

Calculado directamente en `_get_movement_speed()`, separado del dict de mods:

```python
emotion_speed = 1.0
if fear > 65:       emotion_speed *= 1.15    # Huida
if anger > 65:      emotion_speed *= 1.1     # Agresion
if sadness > 65:    emotion_speed *= 0.85    # Lentitud
if happiness > 65:  emotion_speed *= 1.05    # Energia
elif happiness < 35: emotion_speed *= 0.9    # Desgana
```

**Combos extremos (sobreescriben):**

| Combo | Condicion | Speed |
|-------|-----------|------:|
| Panico | miedo > 70 Y felicidad < 35 | 1.25 |
| Depresion | tristeza > 70 Y felicidad < 35 | min(actual, 0.7) |

Clamp final: [0.5, 1.5]

### Modificadores adicionales (aplicados externamente)

| Factor | Fuente | Multiplicador |
|--------|--------|---------------|
| Lluvia fuerte | WeatherSystem | x0.85 |
| Nieve | WeatherSystem | x0.5 |
| Noche | TimeSystem | Segun `daylight_factor` |
| Duelo | SocialSystem | x`mourning_productivity_penalty` (0.5) |

---

## Suavizado de Heading (Smoothed Movement)

Los individuos no giran instantaneamente. El heading se interpola hacia la
direccion deseada usando lerp, produciendo trayectorias curvas y naturales.

### Implementacion (`_apply_smoothed_movement`)

```python
# Lerp del heading hacia la direccion deseada
hx += (desired_dx - hx) * turning_speed
hy += (desired_dy - hy) * turning_speed

# Re-normalizar
hmag = sqrt(hx^2 + hy^2)
hx /= hmag; hy /= hmag

# Aplicar movimiento en la direccion del heading suavizado
new_x = x + hx * speed
new_y = y + hy * speed
```

### Velocidades de giro

| Tipo de movimiento | turning_speed | Efecto |
|--------------------|--------------:|--------|
| Vagabundeo (wander) | 0.12 | Giros lentos, trayectorias curvas amplias |
| Movimiento dirigido (move_towards) | 0.25 | Giros rapidos, respuesta inmediata |

Si el heading no esta inicializado (primer movimiento), se ajusta instantaneamente
a la direccion deseada.

### Colision con agua (tiles RIVER)

Antes de aplicar la posicion final, se verifica `world.is_walkable_pos()`.
Si el tile destino es agua (RIVER), el individuo **no se mueve** y su heading
se refleja para alejarse:

```python
if not world.is_walkable_pos(clamped_x, clamped_y):
    heading_x = -hx
    heading_y = -hy
    return  # No actualizar posicion
```

En `_move_towards`, si el snap al objetivo caeria en agua, se cancela el movimiento.

### Colision con bordes del mundo

Si el movimiento se clampea por los limites del mundo, el heading se refleja:
```python
if abs(clamped_x - new_x) > 0.001:
    heading_x = -hx  # Rebote horizontal
if abs(clamped_y - new_y) > 0.001:
    heading_y = -hy  # Rebote vertical
```

### Persistencia

`heading_x` y `heading_y` **no se persisten** en JSON. Se re-establecen a (0, 0)
al cargar y se ajustan automaticamente en el primer movimiento.

---

## Pull Tribal Elastico

El movimiento de vagabundeo esta limitado por un sistema de traccion elastica
hacia el centro tribal.

### Zonas de traccion

```
Centro tribal
     |
     v
[--- 50% radio ---][--- 100% radio ---][--- mas alla ---]
   pull suave         pull cuadratico      pull fuerte
    (15%)              (distance/max)^2      (90%)
```

| Zona | Distancia | Pull |
|------|-----------|------|
| Interior (< 50% radio) | 0 - 10 tiles | 0.15 (suave, direccional) |
| Media (50-100%) | 10 - 20 tiles | (dist/max_radius)^2 (cuadratico) |
| Exterior (> 100%) | > 20 tiles | 0.9 (casi forzado hacia centro) |

### Radio efectivo

```python
max_radius = config.max_wander_radius * mods["wander_radius_mult"]
```

`wander_radius_mult` (rango [0.2, 3.0]) depende de emociones:

| Emocion / Combo | wander_radius_mult |
|-----------------|-------------------:|
| Miedo alto (>65) | x0.5 |
| Miedo bajo (<35) | x1.2 |
| Curiosidad alta (>65) | x1.5 |
| Curiosidad muy alta (>80) | x1.5 * 1.33 = ~x2.0 |
| Curiosidad baja (<35) | x0.7 |
| Combo Panico | 0.3 (fijo) |
| Combo Euforia exploradora | 2.5 (fijo) |

### Centro tribal

Se recalcula cada 100 ticks como la media de posiciones de todos los miembros vivos.

### Mezcla de wander + pull

```python
desired_dx = wander_dx * (1.0 - pull) + tribal_dx * pull
desired_dy = wander_dy * (1.0 - pull) + tribal_dy * pull
```

---

## Direccion de Vagabundeo

La direccion de vagabundeo no es completamente aleatoria; esta influenciada
por los Elementos Primordiales del individuo:

```python
angle = (PE[0] - PE[1] + PE[2] * 0.5) * 0.05 + random(-1.5, 1.5)
dx = cos(angle)
dy = sin(angle)
```

Esto produce un sesgo direccional unico para cada individuo, dando la impresion
de que cada uno tiene una "preferencia" de exploracion basada en su genetica.

---

## Penalizacion por Distancia al Campamento

Las necesidades decaen mas rapido cuanto mas lejos esta el individuo del
centro tribal. Implementado en `NeedsSystem.get_camp_distance_penalty()`.

```python
dist = distancia_al_centro_tribal
max_r = max_wander_radius  # 20 tiles
ratio = dist / max_r
```

| Distancia | Multiplicador de decay | Efecto |
|-----------|----------------------:|--------|
| 0 - 10 tiles | x1.0 | Sin penalizacion |
| 10 - 20 tiles | x1.0 a x2.0 | Creciente lineal |
| > 20 tiles | x2.0 a x8.0+ | Severa, muerte rapida |

**Formula:**
```python
if ratio <= 0.5:
    penalty = 1.0
elif ratio <= 1.0:
    penalty = 1.0 + (ratio - 0.5) * 2.0   # 1.0 -> 2.0
else:
    penalty = 2.0 + (ratio - 1.0) * 6.0   # 2.0 -> 8.0+
```

La penalizacion se aplica a: hambre, sueno, sed, social.

---

## Comportamiento Idle

Cuando no hay decisiones urgentes, el individuo decide entre quedarse quieto,
buscar comida/agua preventivamente, o vagar.

### Logica de `_decide_idle()`

```
1. Si sed < 75: buscar agua preventivamente
2. Si hambre < 75: buscar comida (radio 20) o cazar animal
3. Si necesidades basicas > 70:
   idle_chance = 0.15 + (avg_need/100) * 0.25 + idle_chance_mod
   Si random < idle_chance: quedarse quieto
4. Si no: vagabundeo dentro del radio tribal
```

### Rango de idle_chance

| Situacion | idle_chance aprox |
|-----------|------------------:|
| Necesidades ~70 | ~33% |
| Necesidades ~90 | ~38% |
| Necesidades ~100 | ~40% |
| + Contento alto (>65) | +20% |
| + Tristeza alta (>65) | +20% |
| + Combo Depresion | +35% |
| + Combo Apatia | +10% |

Clamp final: [0.0, 0.85]

---

## Movimiento Dirigido (`_move_towards`)

Para objetivos concretos (comida, edificio, companero):

```python
dx = target_x - individual.x
dy = target_y - individual.y
dist = sqrt(dx^2 + dy^2)
speed = _get_movement_speed(individual, world)

if dist < speed:
    # Snap al objetivo
    individual.x = target_x
    individual.y = target_y
else:
    # Movimiento suavizado con turning_speed=0.25
    _apply_smoothed_movement(individual, dx, dy, speed, world, 0.25)
```

El turning_speed de 0.25 (vs 0.12 para wander) hace que el individuo
gire mas rapido hacia su objetivo, pero sin saltos bruscos.

---

## Constantes de Configuracion

| Campo | Valor | Descripcion |
|-------|-------|-------------|
| `base_move_speed` | 0.08 | Velocidad base en tiles/tick |
| `tribe_pull_strength` | 0.5 | Fuerza del pull tribal base |
| `max_wander_radius` | 20.0 | Radio maximo de vagabundeo |
| `perspective_ratio` | 0.5 | Ratio isometrico 2:1 (solo renderizado, no afecta logica) |
