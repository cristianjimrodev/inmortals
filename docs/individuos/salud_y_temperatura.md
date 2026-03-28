# Salud, Temperatura Corporal y Enfermedades

## Descripcion General

El sistema biologico del individuo abarca tres subsistemas interconectados:
salud (puntos de vida), termorregulacion (temperatura corporal vs ambiente)
y enfermedades (contagio, progresion, inmunidad). Juntos determinan la
viabilidad fisica del individuo mas alla de las necesidades basicas.

---

## Salud (Health)

### Propiedades

| Propiedad | Valor |
|---|---|
| Rango | 0.0 - 100.0 |
| Valor inicial | 100.0 |
| Muerte | `health = 0` → "health_failure" |
| Almacenamiento | `individual.health` |

### Regeneracion

```python
# Regeneracion base
regen = health_natural_regen * dt          # 0.001/tick

# En refugio: regeneracion mejorada
if in_shelter:
    regen = health_shelter_regen * dt      # 0.003/tick

# Nutricion alta potencia regeneracion
avg_nutrition = (hunger + thirst) / 2.0
if avg_nutrition > 60:
    regen *= 1.5
```

| Condicion | Regeneracion/tick |
|---|---|
| Al aire libre, nutricion baja | 0.001 |
| Al aire libre, nutricion alta | 0.0015 |
| En refugio, nutricion baja | 0.003 |
| En refugio, nutricion alta | 0.0045 |

### Fuentes de Dano

| Fuente | Dano/tick | Condicion |
|---|---|---|
| Hambre critica | 0.005 | `hunger < 15` |
| Sed critica | 0.005 | `thirst < 15` |
| Temperatura extrema | 0.008 * severidad | Hipo/hipertermia |
| Conflicto (derrota) | 5 + strength*0.15 | Evento unico |
| Enfermedad | variable | Segun tipo y severidad |

**Implementacion:** `NeedsSystem.update_health()` en `src/systems/needs.py`

---

## Temperatura Corporal

### Modelo Termorregulador

El cuerpo mantiene una homeostasis de 37C contra la temperatura ambiental.
Dos fuerzas tiran de la temperatura corporal en direcciones opuestas:

```python
# Fuerza hacia homeostasis (37C)
homeostasis_pull = (37.0 - body_temp) * 0.004 * dt

# Fuerza ambiental (hacia temp_ambiente)
env_factor = 1.0 - resilience/100 * 0.4   # 0.6 a 1.0
env_pull = (env_temp - body_temp) * 0.0004 * env_factor * dt

body_temperature += homeostasis_pull + env_pull
body_temperature = clamp(25.0, 45.0)
```

### Ratio Homeostasis vs Ambiente

| Parametro | Valor |
|---|---|
| `homeostasis_pull` | 0.004/tick |
| `env_pull` (body_temp_adapt_rate) | 0.0004/tick |
| Ratio | ~10:1 a favor de homeostasis |

El cuerpo resiste bien en condiciones normales. Solo ambientes extremos
(tundra invernal, montana de noche) superan la homeostasis.

### Temperatura Ambiental

La temperatura efectiva en un tile se calcula como:

```
temp_tile = biome_base + season_mod + day_mod + weather_mod
```

| Componente | Ejemplo | Rango |
|---|---|---|
| biome_base | Bosque: 18C, Tundra: -5C, Desierto: 38C | -5C a 38C |
| season_mod | Primavera: 0, Verano: +8, Invierno: -10 | -10C a +8C |
| day_mod | Mediodia: +5, Medianoche: -5 | -5C a +5C |
| weather_mod | Fluctuacion global +/-3C | -3C a +3C |

### Efecto del Refugio

Dentro de un edificio, la temperatura ambiental se atenua hacia una zona
de confort (22.5C):

```python
if in_shelter:
    comfort = 22.5
    env_temp += (comfort - env_temp) * 0.4
```

**Ejemplo:** Si `env_temp = -5C`, en refugio: `-5 + (22.5 - (-5)) * 0.4 = -5 + 11 = 6C`

### Resiliencia y Temperatura

El rasgo fisico `resilience` reduce el impacto ambiental:

```python
env_factor = 1.0 - resilience/100 * 0.4
# resilience = 0   → env_factor = 1.0 (impacto completo)
# resilience = 50  → env_factor = 0.8
# resilience = 100 → env_factor = 0.6 (40% menos impacto)
```

### Hipotermia (< 34C)

| Propiedad | Valor |
|---|---|
| Umbral | `body_temp_min_safe = 34.0` |
| Dano a salud | `0.008 * severidad` por tick |
| Dano a facultades | `0.0001 * severidad` por tick |
| Severidad | `(34 - temp) / 5.0` (rango 0 a ~2) |

### Hipertermia (> 40C)

| Propiedad | Valor |
|---|---|
| Umbral | `body_temp_max_safe = 40.0` |
| Dano a salud | `0.008 * severidad` por tick |
| Dano a facultades | `0.0001 * severidad` por tick |
| Severidad | `(temp - 40) / 5.0` (rango 0 a ~1) |

**Implementacion:** `NeedsSystem.update_body_temperature()` y `check_temperature_damage()`

---

## Proteccion Termica

### Vestimenta

La vestimenta basica (`BASIC_GARMENT`) anade resistencia termica:

| Propiedad | Valor |
|---|---|
| Resistencia | +3.0C |
| Efecto | Reduce el rango de temperatura peligrosa |
| Durabilidad | Decae a `clothing_durability_decay`/tick |
| Receta | 2 pieles + 1 fibra + cuchillo, F_avg >= 18 |

### Hoguera (Campfire)

La hoguera tribal proporciona calor en un radio:

| Propiedad | Valor |
|---|---|
| Bonus termico | +4.0C hacia confort |
| Radio de efecto | 6.0 tiles |
| Consume | Madera como combustible (0.0005/tick) |
| Efecto adicional | Cocinar comida x1.3, miedo -8 de noche |

---

## Enfermedades

### Los 4 Tipos

| Enfermedad | Severidad | Radio Contagio | Prob. Transmision | Duracion (ticks) |
|---|---|---|---|---|
| Fiebre | 0.3 (leve) | 3.0 tiles | 0.0005 | 20,000 - 60,000 |
| Peste | 0.7 (grave) | 5.0 tiles | 0.001 | 40,000 - 120,000 |
| Escalofrios | 0.2 (menor) | 2.0 tiles | 0.0003 | 10,000 - 30,000 |
| Debilidad | 0.4 (media) | 2.0 tiles | 0.0002 | 30,000 - 80,000 |

### Efectos por Enfermedad

| Enfermedad | Health drain/tick | Faculty drain/tick |
|---|---|---|
| Fiebre | 0.0005 * sev | 0.00005 * sev |
| Peste | 0.002 * sev | 0.0002 * sev |
| Escalofrios | 0.0003 * sev | 0.00003 * sev |
| Debilidad | 0.0008 * sev | 0.0001 * sev |

(`sev` = severidad individual, rango 0.5-1.5 del base)

### Contagio

El contagio ocurre por proximidad entre individuos:

```python
for neighbor in nearby:
    for disease in neighbor.diseases:
        dist = individual.distance_to(neighbor)
        if dist < contagion_radius:
            # Verificar inmunidad
            if has_immunity(disease.type):
                continue
            # Probabilidad reducida por resiliencia
            chance = transmission_chance * (1.0 - resilience / 200.0)
            if random() < chance * dt:
                infect(individual, disease.type)
```

### Inmunidad

Tras recuperarse de una enfermedad, el individuo obtiene inmunidad temporal:

| Propiedad | Valor |
|---|---|
| Duracion | 500,000 ticks |
| Almacenamiento | `individual.immunity: dict[str, int]` (tipo → tick de recuperacion) |

### Restricciones

| Restriccion | Valor |
|---|---|
| Maximo enfermedades simultaneas | 2 (`disease_max_concurrent`) |
| Infeccion espontanea | Probabilidad base 0.00001/tick |
| Catastrofe PLAGUE | Siembra peste directamente |

### Inmortales y Enfermedades

Los inmortales tienen enfermedades limpiadas automaticamente y salud
siempre restaurada a 100.

---

## Flujo de Procesamiento por Tick

```
1. update_body_temperature(ind, tile_temp, in_shelter)
   → Homeostasis vs ambiente
   → Efecto refugio, resiliencia

2. check_temperature_damage(ind)
   → Dano por hipo/hipertermia si fuera de rango seguro

3. update_health(ind, in_shelter)
   → Regeneracion (base/refugio/nutricion)
   → Dano por hambre/sed critica

4. DiseaseSystem.update(ind, nearby, tick)
   → Progresion de enfermedades activas
   → Contagio desde vecinos
   → Recuperacion e inmunidad
```

---

## Escenarios Extremos

### Tundra en Invierno de Noche

```
biome_base = -5C
season_mod = -10C
day_mod = -5C
weather_mod = -3C (posible)
→ env_temp = -23C

Sin refugio, resilience = 50:
env_factor = 0.8
env_pull = (-23 - 37) * 0.0004 * 0.8 = -0.0192/tick
homeostasis_pull = (37 - body_temp) * 0.004

Equilibrio: body_temp ≈ 32-33C → hipotermia leve a moderada
```

### Desierto en Verano a Mediodia

```
biome_base = 38C
season_mod = +8C
day_mod = +5C
→ env_temp = 51C

Sin refugio: hipertermia posible, body_temp sube a ~39-40C
En refugio: env_temp atenuado a ~39.6C, mas manejable
```

---

## Configuracion Relacionada (SimConfig)

| Campo | Valor | Descripcion |
|---|---|---|
| `body_temp_normal` | 37.0 | Temperatura homeostasis |
| `body_temp_min_safe` | 34.0 | Umbral hipotermia |
| `body_temp_max_safe` | 40.0 | Umbral hipertermia |
| `body_temp_adapt_rate` | 0.0004 | Tasa de adaptacion ambiental |
| `health_initial` | 100.0 | Salud inicial |
| `health_natural_regen` | 0.001 | Regen base/tick |
| `health_shelter_regen` | 0.003 | Regen en refugio/tick |
| `health_starvation_drain` | 0.005 | Dano por hambre/sed critica |
| `health_temp_damage` | 0.008 | Dano por temperatura extrema |
| `disease_max_concurrent` | 2 | Max enfermedades simultaneas |
| `disease_immunity_duration` | 500,000 | Ticks de inmunidad |
| `clothing_temp_resistance` | 3.0 | Resistencia termica ropa |
| `fire_warmth_bonus` | 4.0 | Bonus termico hoguera |
| `fire_warmth_radius` | 6.0 | Radio efecto hoguera |

---

## Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/systems/needs.py` | `update_body_temperature()`, `check_temperature_damage()`, `update_health()` |
| `src/systems/disease.py` | `DiseaseSystem`: contagio, progresion, inmunidad, `DISEASE_TYPES` |
| `src/entities/individual.py` | `health`, `body_temperature`, `diseases`, `immunity`, `physical_traits` |
| `src/core/config.py` | `BIOME_BASE_TEMPERATURE`, `SEASON_TEMPERATURE_MOD`, constantes de salud |
| `src/core/weather.py` | `temperature_global_mod` (fluctuacion climatica) |
