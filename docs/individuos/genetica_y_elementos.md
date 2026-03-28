# Genetica y Elementos Primordiales

## Descripcion General

Los Elementos Primordiales (PE) constituyen la base genetica inmutable de cada individuo.
Son 10 valores abstractos que determinan el comportamiento, afinidades, resistencias y
cultura implicita de cada ser. NO estan mapeados a conceptos humanos: se denominan
PE[0] a PE[9] y su significado emerge de las interacciones entre sistemas.

---

## Estructura de los PE

| Propiedad | Valor |
|---|---|
| Cantidad | 10 (indices 0-9) |
| Tipo | `float64` (numpy ndarray) |
| Rango | 0.0 - 100.0 |
| Mutabilidad | **Inmutables** desde el nacimiento |
| Constante | `NUM_PRIMORDIAL_ELEMENTS = 10` |

Los PE se almacenan en `individual.primordial_elements` como un `np.ndarray` de 10 elementos.

---

## Generacion Inicial (Primera Generacion)

Para los individuos que no tienen padres (generacion fundadora), los PE se generan
aleatoriamente con distribucion uniforme:

```python
pe = rng.uniform(pe_initial_min, pe_initial_max, size=10)
# pe_initial_min = 20.0, pe_initial_max = 80.0
```

Esto produce individuos con PE en el rango [20, 80], evitando extremos que
desequilibrarian la simulacion desde el inicio.

**Implementacion:** `GeneticSystem.generate_initial_pe()` en `src/entities/genetics.py`

---

## Herencia (Descendientes)

Cuando dos individuos se reproducen, los PE del hijo se calculan combinando los
de ambos padres con influencia ambiental y mutacion aleatoria.

### Formula de Herencia

```
Child_PE[i] = clamp(
    lerp(P1[i], P2[i], w) + env_modifier(bioma, estacion) * 0.3 + normal(0, 2.5),
    0.0, 100.0
)
```

Donde:
- `w` = peso aleatorio entre padres, `uniform(0.3, 0.7)`
- `env_modifier` = vector de modificacion ambiental del bioma actual
- `0.3` = factor de escalado ambiental (evita dominar la herencia)
- `normal(0, 2.5)` = mutacion aleatoria gaussiana (`mutation_stddev = 2.5`)

### Desglose paso a paso

1. **Mezcla parental**: interpolacion lineal con peso aleatorio
   ```python
   base = parent1.pe[i] * w + parent2.pe[i] * (1 - w)
   ```

2. **Modificacion ambiental**: el bioma actual y la estacion afectan los PE
   ```python
   base += biome_mod[i] * season_intensity * 0.3
   ```

3. **Mutacion**: perturbacion gaussiana
   ```python
   base += normal(0, mutation_stddev)  # stddev = 2.5
   ```

4. **Clamping**: resultado final en [0, 100]

**Implementacion:** `GeneticSystem.inherit()` en `src/entities/genetics.py`

---

## Modificadores Ambientales por Bioma

Cada bioma tiene un vector de 10 modificadores generados proceduralmente a partir
del seed de la simulacion. Son **fijos por partida** (deterministicos por seed).

### Generacion de Modificadores

```python
# Para cada bioma:
#   - 3-4 PE favorecidos: modificador entre +2.0 y +8.0
#   - 3-4 PE penalizados: modificador entre -8.0 y -2.0
#   - PE restantes: 0 (sin efecto)
```

| Propiedad | Valor |
|---|---|
| PE favorecidos | 3-4 por bioma |
| Rango positivo | +2.0 a +8.0 |
| PE penalizados | 3-4 por bioma |
| Rango negativo | -2.0 a -8.0 |
| Seed RNG | `world_seed + 7777` |

Los biomas del juego son: Bosque, Selva, Desierto, Tundra, Pradera, Montana,
Costa, Pantano, Rio, Volcanico.

**Almacenamiento:** `GeneticSystem.biome_modifiers: dict[int, np.ndarray]`

---

## Intensidad Estacional

La estacion modula la intensidad del efecto ambiental sobre la herencia:

| Estacion | Intensidad | Explicacion |
|---|---|---|
| Primavera | 0.8 | Efecto moderado |
| Verano | 1.0 | Efecto completo |
| Otono | 0.8 | Efecto moderado |
| Invierno | 1.5 | **Mayor presion selectiva** |

El invierno amplifica los modificadores ambientales un 50%, simulando mayor
presion de seleccion natural en condiciones adversas.

**Constante:** `SEASON_ENV_INTENSITY` en `src/core/config.py`

---

## Derivaciones de PE

Los PE no tienen efecto directo sobre el comportamiento, sino que derivan en
multiples sistemas a traves de formulas especificas:

### Personalidad (5 rasgos fijos)

```python
curiosity       = PE[0]*0.6 + PE[2]*0.4
aggression      = PE[3]*0.55 + PE[7]*0.45
sociability     = PE[4]*0.5 + PE[8]*0.5
courage         = PE[1]*0.5 + PE[5]*0.5
industriousness = PE[6]*0.55 + PE[9]*0.45
```

### Rasgos Fisicos (4 rasgos fijos)

```python
strength  = PE[0]*0.4 + PE[3]*0.35 + PE[7]*0.25
endurance = PE[1]*0.4 + PE[4]*0.35 + PE[8]*0.25
agility   = PE[2]*0.5 + PE[5]*0.5
resilience = PE[6]*0.6 + PE[9]*0.4
```

### Techos de Facultades

```python
for i in range(20):
    pe_a = i % 10
    pe_b = (i * 3 + 7) % 10
    weighted = PE[pe_a]*0.6 + PE[pe_b]*0.4
    ceiling[i] = clamp(30 + weighted * 0.7, 40, 95)
```

### Necesidades Primordiales

Las 6 necesidades primordiales se derivan como `W @ PE` donde `W` es una matriz
6x10 de pesos generada al inicio de la simulacion (fija por seed).

---

## Metodos Disponibles

| Metodo | Descripcion |
|---|---|
| `generate_initial_pe()` | Genera PE para primera generacion (uniform 20-80) |
| `inherit(p1, p2, biome, season)` | Calcula PE del descendiente |
| `get_env_modifier(biome, season)` | Obtiene vector de modificacion ambiental total |

---

## Ejemplo Numerico

Dados dos padres con PE[0] = 60.0 y PE[0] = 40.0, en un bosque durante verano:

```
w = 0.55 (aleatorio)
base = 60*0.55 + 40*0.45 = 33 + 18 = 51.0
env_mod = +5.2 (bosque favorece PE[0])
season_intensity = 1.0 (verano)
base += 5.2 * 1.0 * 0.3 = 1.56 → 52.56
mutation = normal(0, 2.5) = -1.3 (ejemplo)
final = clamp(51.26, 0, 100) = 51.26
```

---

## Configuracion Relacionada (SimConfig)

| Campo | Valor | Descripcion |
|---|---|---|
| `pe_initial_min` | 20.0 | Minimo PE primera generacion |
| `pe_initial_max` | 80.0 | Maximo PE primera generacion |
| `mutation_stddev` | 2.5 | Desviacion estandar de mutacion |
| `inheritance_weight_min` | 0.3 | Peso minimo de interpolacion parental |
| `inheritance_weight_max` | 0.7 | Peso maximo de interpolacion parental |

---

## Archivos Relevantes

| Archivo | Contenido |
|---|---|
| `src/entities/genetics.py` | `GeneticSystem`: generacion, herencia, modificadores |
| `src/entities/individual.py` | `Individual.primordial_elements`: almacenamiento |
| `src/core/config.py` | `NUM_PRIMORDIAL_ELEMENTS`, `SEASON_ENV_INTENSITY`, `SimConfig` |
