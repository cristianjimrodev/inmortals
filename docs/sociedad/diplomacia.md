# Diplomacia y Comercio Inter-Tribal

Fuente unica de verdad para las relaciones diplomaticas entre tribus,
sistema de comercio y sus efectos en la simulacion.

---

## 1. Relaciones Diplomaticas

### 1.1 Estructura

Cada tribu mantiene un diccionario de relaciones con las demas:

```python
tribe.tribe_relationships: dict[int, float]  # tribe_id -> valor [-100, +100]
```

### 1.2 Estados Diplomaticos

| Estado   | Condicion        | Efecto                                      |
|----------|------------------|---------------------------------------------|
| Alianza  | relacion >= +50  | Permite comercio de comida/recursos          |
| Neutral  | entre -50 y +50  | Comportamiento normal                        |
| Guerra   | relacion <= -50  | Mayor probabilidad de conflicto entre individuos |

Consulta:
```python
leadership_system.get_stance(tribe, other_tribe_id) -> "alliance"|"war"|"neutral"
```

### 1.3 Drift Diplomatico

Las relaciones tribales **derivan** hacia el promedio de las relaciones
interpersonales entre los miembros de ambas tribus. Se evalua cada
`diplomacy_update_interval` ticks (por defecto **500 ticks**).

```python
# Para cada par de tribus (A, B):
avg_interpersonal = avg_cross_relationships(members_A, members_B)
drift = avg_interpersonal * 0.01

tribe_A.tribe_relationships[B] = clamp(current_AB + drift, -100, +100)
tribe_B.tribe_relationships[A] = clamp(current_BA + drift, -100, +100)
```

### 1.4 Calculo de Relaciones Interpersonales Cruzadas

```python
@staticmethod
def _avg_cross_relationships(members_a, members_b) -> float:
    # Solo relaciones que un individuo de A tiene hacia alguno de B,
    # y viceversa.
    # Si no hay relaciones registradas: retorna 0.0 (neutral).
    total = sum(rel for m in alive_a for other_id, rel in m.relationships if other_id in b_ids)
    total += sum(rel for m in alive_b for other_id, rel in m.relationships if other_id in a_ids)
    return total / count if count > 0 else 0.0
```

### 1.5 Eventos Puntuales

| Evento    | Metodo             | Efecto                              |
|-----------|--------------------|-------------------------------------|
| Comercio  | `on_trade(t1, t2)` | Ambas relaciones +`diplomacy_trade_gain` |
| Conflicto | `on_conflict(t1, t2)` | Ambas relaciones -`diplomacy_conflict_loss` |

---

## 2. Sistema de Comercio (`src/systems/trade.py`)

### 2.1 Requisitos para un Intercambio

Se verifica cada `trade_check_interval` ticks (por defecto **1,000 ticks**):

| Requisito                  | Detalle                                           |
|----------------------------|---------------------------------------------------|
| Alianza minima             | `relacion >= trade_alliance_threshold` (30)       |
| Almacenes con comida       | Ambas tribus tienen STORAGE completado con comida |
| Comida suficiente          | Ambos almacenes tienen >= `trade_food_amount` (30)|
| Proximidad                 | Al menos 1 individuo de cada tribu a < `trade_max_distance` (30 tiles) |

### 2.2 Proceso de Intercambio

```python
# 1. Buscar almacenes con comida de ambas tribus
storage_a = building_system.find_nearest_storage(tribe_a.id, ...)
storage_b = building_system.find_nearest_storage(tribe_b.id, ...)

# 2. Verificar que ambos tienen suficiente comida
assert storage_a.food_stored >= trade_food_amount
assert storage_b.food_stored >= trade_food_amount

# 3. Buscar comerciantes cercanos (individuos a < 30 tiles)
for a in alive_a:
    for b in alive_b:
        if distance(a, b) < trade_max_distance:
            trader_a, trader_b = a, b
            break

# 4. Ejecutar intercambio simbolico (ambos pierden y ganan)
building_system.withdraw_food(storage_a, amount)
building_system.withdraw_food(storage_b, amount)
building_system.deposit_food(storage_a, amount, max_capacity)
building_system.deposit_food(storage_b, amount, max_capacity)
```

### 2.3 Efectos del Comercio Exitoso

| Efecto                          | Valor                         |
|---------------------------------|-------------------------------|
| Diplomacia entre tribus         | +`trade_diplomacy_gain` (2.0) |
| Relacion entre comerciantes     | +5.0 para ambos              |
| Historial                       | Registro anadido a `tribe.trade_history` |

### 2.4 Historial de Comercio

Se mantiene un maximo de **20 registros** por tribu:

```python
trade_record = {
    "partner": int,    # ID de la tribu socia
    "tick": int,       # Tick del intercambio
    "amount": float,   # Cantidad intercambiada
}
```

### 2.5 Mensaje de Log

Un comercio exitoso genera un evento:

```
"Comercio: Tribu 1 <-> Tribu 2 (T0-G0-001 <-> T1-G0-003, 30 comida)"
```

---

## 3. Efectos en la Simulacion

### 3.1 Alianza

- Permite comercio automatico de comida.
- Individuos de tribus aliadas tienden a tener mejores relaciones.
- Reduce probabilidad de conflicto interpersonal.

### 3.2 Guerra

- Aumenta probabilidad de conflicto cuando individuos de ambas tribus se encuentran.
- No hay mecanismo de "batalla" formal; los conflictos siguen siendo 1v1.
- Los conflictos empeoran las relaciones diplomaticas (ciclo negativo).

### 3.3 Neutral

- Comportamiento por defecto.
- Las relaciones pueden mejorar o empeorar segun las interacciones individuales.

---

## 4. Dinamica Temporal

### 4.1 Escenario Tipico

```
Tick 0:       Relaciones entre tribus = 0 (neutral)
Tick 500:     Drift basado en interacciones interpersonales
              (positivas si similitud PE alta, negativas si baja)
Tick 5,000:   Posible alianza entre tribus con culturas similares
Tick 10,000:  Primer comercio entre tribus aliadas
Tick 50,000:  Relaciones estabilizadas por ciclo de comercio/conflicto
```

### 4.2 Ciclos de Retroalimentacion

**Ciclo positivo (alianza)**:
```
Relaciones interpersonales buenas
  -> Drift diplomatico positivo
    -> Alianza
      -> Comercio
        -> Diplomacia +2 por comercio
          -> Relaciones personales +5 entre comerciantes
```

**Ciclo negativo (guerra)**:
```
Conflicto entre individuos
  -> Relaciones interpersonales negativas
    -> Drift diplomatico negativo
      -> Guerra
        -> Mas conflictos
          -> Diplomacia empeora
```

---

## 5. API de TradeSystem

```python
class TradeSystem:
    def update(tribes, individuals_by_tribe, building_system, tick) -> list[str]
    # Retorna lista de mensajes de comercio exitoso
```

El metodo `_try_trade()` se llama internamente para cada par de tribus.

---

## 6. Parametros de Configuracion (SimConfig)

| Parametro                    | Valor  | Descripcion                            |
|------------------------------|--------|----------------------------------------|
| `diplomacy_update_interval`  | 500    | Ticks entre actualizacion de drift     |
| `alliance_threshold`         | 50.0   | Relacion para alianza                  |
| `war_threshold`              | -50.0  | Relacion para guerra                   |
| `diplomacy_trade_gain`       | 2.0    | Mejora diplomatica por comercio        |
| `trade_check_interval`       | 1000   | Ticks entre checks de comercio         |
| `trade_alliance_threshold`   | 30.0   | Relacion minima para comerciar         |
| `trade_food_amount`          | 30.0   | Unidades intercambiadas                |
| `trade_diplomacy_gain`       | 2.0    | Mejora diplomatica por comercio exitoso|
| `trade_max_distance`         | 30.0   | Distancia maxima entre comerciantes    |

---

## 7. Notas de Implementacion

- `TradeSystem` en `src/systems/trade.py`. `LeadershipSystem` gestiona diplomacia
  en `src/systems/leadership.py`.
- El comercio actual es un intercambio **simbolico**: ambas tribus pierden y ganan
  la misma cantidad, lo relevante son los bonos diplomaticos y relacionales.
- `trade_alliance_threshold` (30) es menor que `alliance_threshold` (50), permitiendo
  comercio antes de alianza formal.
- El campo `tribe.trade_history` almacena los ultimos 20 registros de comercio.
- Ambos sistemas se integran en `simulation.py` en el loop principal de ticks.
