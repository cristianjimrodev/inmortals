# Sistema de Cuidado Parental

> Fuente de verdad para la mecanica de cuidado parental en INMORTALS.
> Implementacion: `src/systems/ai.py` (`_decide_baby`, `_check_childcare`),
> `src/systems/social.py` (nacimiento), `src/systems/needs.py` (decay reducido),
> `src/systems/lifecycle.py` (independizacion)

---

## Ciclo de Vida del Cuidado

```
Nacimiento → Asignacion de cuidador → GROWTH (~518k ticks)
    |                                      |
    |   Bebe sigue al cuidador             |
    |   Comida compartida 60%              |
    |   Decay hambre reducido 50%          |
    |                                      v
    |                              Independizacion (MATURATION)
    |                              Limpieza de caretaker_id / dependent_id
    v
    Muerte del cuidador → Reasignacion
    Muerte del bebe → Liberacion del cuidador
```

---

## Asignacion al Nacer

### Seleccion del cuidador

Al nacer un individuo:
1. Se elige un cuidador entre los **progenitores**
2. **Preferencia**: el padre/madre que **no tenga** ya un dependiente (`dependent_id is None`)
3. Si ambos estan libres: se elige aleatoriamente
4. Si ambos estan ocupados: se busca otro adulto de la tribu

### Spawn del bebe

- El bebe se crea **cerca de los padres** (posicion media + offset aleatorio +/-1.5 tiles)
- No spawna en ubicacion aleatoria del mapa

### Campos vinculantes

```python
# En el bebe:
child.caretaker_id = "id_del_cuidador"

# En el cuidador:
caretaker.dependent_id = "id_del_bebe"
```

Ambos campos se persisten en JSON para guardado/carga.

---

## IA del Bebe (GROWTH)

Implementado en `AISystem._decide_baby()`. Esta IA simplificada se ejecuta
**antes** del calculo de modificadores emocionales (los bebes no usan emociones
para decidir).

### Prioridades del bebe

| Prioridad | Condicion | Accion |
|-----------|-----------|--------|
| 1 | Sueno < 55 | Buscar lugar de descanso cercano |
| 2 | Hambre < 50 Y comida a < 1.2 tiles | Recoger comida |
| 3 | Cuidador vivo Y distancia > 1.5 | `follow_caretaker` |
| 4 | Cerca del cuidador (< 1.5) | 70% quedarse quieto, 30% vagar ~0.5 tiles |

### Restricciones del bebe

El bebe en GROWTH **no puede**:
- Construir edificios
- Proteger a companeros
- Reproducirse
- Socializar activamente
- Ejecutar acciones abstractas
- Hacer tareas agricolas o de crafting

### Cuidador ausente

Si `caretaker_id` apunta a un individuo muerto o no encontrado:
- `_decide_baby()` retorna `None`
- El bebe cae en la IA normal (sera reasignado por el sistema de ciclo de vida)

---

## IA del Cuidador

Implementado en `score_childcare()` (utility.py). El cuidado parental tiene
score base ~70, compitiendo con supervivencia propia (~100) y dominando sobre
construccion (~49), social (~26) y demas actividades.

### Prioridades del cuidador

| Prioridad | Condicion | Accion |
|-----------|-----------|--------|
| 1 | Bebe hambre < 60 | Buscar comida |
| 2 | Bebe lejos > 5 tiles | Moverse hacia el bebe |
| 3 | Bebe sueno < 55 | Ir al refugio (bebe sigue) |
| - | Bebe bien | Retorna None (continua cadena normal) |

### Radio de busqueda de comida (motivado por el bebe)

| Hambre del bebe | Radio de busqueda |
|----------------|------------------:|
| < 20 | 200 tiles |
| < 40 | 80 tiles |
| < 60 | 40 tiles |

El cuidador busca comida para el bebe con la misma urgencia que tendria
para si mismo, pero motivado por el estado del dependiente.

### Prioridad vs supervivencia propia

El cuidado parental **cede** ante la supervivencia del propio cuidador:
```
Nivel 0: Supervivencia propia (hambre, sed, sueno criticos)
Nivel 1: Volver al campamento
Nivel 1b: >>> Cuidado parental <<<
Nivel 2+: Construccion, agricultura, etc.
```

Si el cuidador tiene hambre < 55 o sueno < 25, atendera sus propias
necesidades primero.

---

## Comida Compartida

### Mecanica

Cuando el cuidador recoge cualquier tipo de comida y el bebe esta a <= 3 tiles:

```python
if distance_to(baby) <= 3.0:
    shared_value = food.hunger_value * 0.6
    caretaker.needs[HUNGER] += shared_value  # 60% para el cuidador
    baby.needs[HUNGER]      += shared_value  # 60% para el bebe
```

### Valores compartidos por tipo de alimento

| Alimento | Valor base | Valor compartido (cada uno) |
|----------|----------:|---------------------------:|
| Cesta de fruta | +70 | +42 |
| Seta | +30 | +18 |
| Conejo cazado | +25 | +15 |
| Ciervo cazado | +55 | +33 |
| Jabali cazado | +80 | +48 |
| Cosecha (Grano) | +50 | +30 |
| Cosecha (Tuberculo) | +40 | +24 |
| Cosecha (Fruta) | +60 | +36 |

### Bebe lejos

Si el bebe esta a **mas de 3 tiles**, el cuidador recibe el 100% del valor:
```python
else:
    caretaker.needs[HUNGER] += food.hunger_value  # 100%
```

### Aplica a caza

La comida compartida tambien funciona al cazar animales. El cuidador comparte
el valor de la carne con el bebe cercano.

---

## Decay Reducido

### Mecanica

Un bebe en GROWTH con cuidador vivo y cercano (< 3 tiles) tiene **50% menos
decay de hambre**:

```python
# En NeedsSystem.decay()
baby_care_mult = 1.0
if (life_stage == GROWTH
    and caretaker_id is not None
    and caretaker is alive
    and distance_to(caretaker) < 3.0):
    baby_care_mult = 0.5

hunger_decay = hunger_decay_rate * need_mult * camp_penalty * baby_care_mult * dt
```

### Efecto practico

| Situacion | Decay hambre/tick | Tiempo hasta hambre 0 (desde 80) |
|-----------|------------------:|---------------------------------:|
| Bebe sin cuidador | 0.0014 (GROWTH need_mult=0.7) | ~57k ticks |
| Bebe con cuidador cerca | 0.0007 | ~114k ticks |
| Adulto normal | 0.002 | ~40k ticks |

El bebe con cuidador tiene casi el triple de tiempo antes de morir de hambre
comparado con un adulto, dando margen amplio para que el cuidador busque comida.

### Solo hambre

El multiplicador `baby_care_mult` solo afecta al decay de hambre. El sueno,
la sed y otras necesidades decaen normalmente (con el multiplicador de etapa
GROWTH que ya es x0.7).

---

## Independizacion

### Momento

Cuando el bebe transiciona de GROWTH a MATURATION (~518,400 ticks desde el
nacimiento, 20% de `ticks_per_lifecycle`):

```python
child.caretaker_id = None
caretaker.dependent_id = None
# Log del evento
```

### Calculo del momento exacto

```
ticks_per_lifecycle = 2,592,000
GROWTH = 0% - 20% = 518,400 ticks
```

A velocidad x1 (10 ticks/segundo), GROWTH dura ~14.4 horas reales.

### Despues de la independizacion

- El ex-bebe entra en Maduracion: puede construir, socializar, descubrir acciones
- El ex-cuidador queda libre para aceptar otro dependiente
- No hay efecto emocional especifico por independizacion

---

## Muerte del Cuidador

### Reasignacion

Si el cuidador muere mientras tiene un bebe dependiente:

1. Se busca otro adulto de la tribu que cumpla:
   - Etapa Maduracion o Plenitud
   - Sin dependiente actual (`dependent_id is None`)
   - Vivo (`is_alive`)
2. Si se encuentra: se asigna como nuevo cuidador
3. Si no se encuentra: el bebe queda solo (`caretaker_id = None`)

### Bebe sin cuidador

Un bebe sin cuidador:
- Pierde el beneficio del decay reducido (50%)
- Pierde la comida compartida
- `_decide_baby()` retorna `None`, usando la IA normal
- Sobrevive mas dificilmente, pero no es muerte automatica

---

## Muerte del Bebe

Si el bebe muere (cualquier causa):
```python
caretaker.dependent_id = None
```

El cuidador queda libre inmediatamente. El duelo tribal se aplica normalmente
(intensidad proporcional a la relacion).

---

## Persistencia y Escenarios Limite

`caretaker_id` y `dependent_id` se serializan en JSON. Al cargar, si apuntan
a individuos muertos o fuera de GROWTH, se limpian en el primer tick.

- Un cuidador solo puede tener **un** dependiente
- Si todos los adultos tienen dependientes, el bebe nuevo queda sin cuidador
- Si el cuidador muere lejos del campamento, el bebe sufre penalizacion por
  distancia (hasta x8 decay) y pierde el cuidador simultaneamente

---

## Constantes Relevantes

| Parametro | Valor | Descripcion |
|-----------|-------|-------------|
| Duracion GROWTH | ~518,400 ticks | 20% del lifecycle |
| Radio comida compartida | 3.0 tiles | Distancia maxima bebe-cuidador |
| Decay reducido | x0.5 | Solo hambre, solo si cuidador < 3 tiles |
| Radio "bebe lejos" | 5.0 tiles | Cuidador se mueve hacia bebe |
| Umbral hambre bebe | 60 | Cuidador busca comida si bebe < 60 |
| Umbral sueno bebe | 55 | Cuidador lleva a bebe al refugio |
| Radio seguimiento | 1.5 tiles | Bebe sigue si mas lejos |
| Vagabundeo bebe | ~0.5 tiles | Wander minimo cerca del cuidador |
| Prob. quietud bebe | 70% | Cuando esta cerca del cuidador |
