# Inmortales

Fuente unica de verdad para la clase Inmortal, sus reglas especiales,
revelacion y efecto en la simulacion. Implementacion en `Immortal`
(`src/entities/immortal.py`), que hereda de `Individual`.

---

## 1. Descripcion

Cada tribu tiene exactamente **1 inmortal** (3 en total). Son individuos
especiales que nunca mueren, nunca envejecen y acumulan experiencia
indefinidamente. Al inicio nadie sabe quienes son: su identidad se revela
gradualmente.

---

## 2. Caracteristicas Fundamentales

| Propiedad              | Valor                                       |
|------------------------|---------------------------------------------|
| Cantidad               | 1 por tribu (3 en total)                    |
| Sexo                   | Asexual (`Sex.ASEXUAL`)                     |
| Etapa vital            | Siempre Plenitud (`LifeStage.FULLNESS`)     |
| Reproduccion           | Nunca (`needs[NEED_REPRO] = 0` siempre)     |
| Salud                  | Siempre 100.0                               |
| Temperatura corporal   | Siempre 37.0C (normal)                      |
| Enfermedades           | Limpiadas automaticamente cada tick          |
| Muerte                 | Imposible (`die()` es no-op)                |
| Techo de facultades    | Fijo en 95 para todas (vs 40-95 de mortales)|
| Cambio de tribu        | No permitido                                |

---

## 3. Clase Immortal (`src/entities/immortal.py`)

### 3.1 Herencia

```python
class Immortal(Individual):
    __slots__ = ("is_revealed", "reveal_tick")
```

Hereda todos los campos de `Individual` y anade:
- `is_revealed: bool` - Si la tribu sabe que es inmortal.
- `reveal_tick: Optional[int]` - Tick en que fue revelado.

### 3.2 Constructor

```python
def __init__(self, individual_id, tribe_id, birth_tick, x, y,
             primordial_elements, config):
    super().__init__(
        individual_id=individual_id,
        sex=Sex.ASEXUAL,
        tribe_id=tribe_id,
        birth_tick=birth_tick,
        x=x, y=y,
        primordial_elements=primordial_elements,
        config=config,
        parent_ids=None,
    )
    self.is_revealed = False
    self.reveal_tick = None

    # Facultades iniciales x1.5
    self.faculties = np.clip(self.faculties * 1.5, 0.0, 100.0)
    self.life_stage = LifeStage.FULLNESS

    # Techo alto para todas las facultades
    self.faculty_ceilings = np.full(len(self.faculty_ceilings), 95.0)

    # Sin impulso reproductivo
    self.needs[NEED_REPRO] = 0.0
```

**Nota**: los PE se generan de forma normal (no son especiales). Lo que hace
especial al inmortal son las reglas que se aplican sobre el.

---

## 4. Reglas de Inmortalidad

Aplicadas cada tick via `enforce_immortal_rules()`:

```python
def enforce_immortal_rules(self):
    # Necesidades basicas: suelo minimo
    floor = self._config.immortal_need_floor  # 10.0
    self.needs[NEED_HUNGER] = max(self.needs[NEED_HUNGER], floor)
    self.needs[NEED_SLEEP]  = max(self.needs[NEED_SLEEP], floor)
    self.needs[NEED_SOCIAL] = max(self.needs[NEED_SOCIAL], floor)
    self.needs[NEED_THIRST] = max(self.needs[NEED_THIRST], floor)

    # Sin reproduccion
    self.needs[NEED_REPRO] = 0.0

    # Siempre en Plenitud
    self.life_stage = LifeStage.FULLNESS

    # Salud maxima, temperatura normal, sin enfermedades
    self.health = self._config.health_initial        # 100.0
    self.body_temperature = self._config.body_temp_normal  # 37.0
    self.diseases.clear()
```

### 4.1 Metodos Sobreescritos

| Metodo               | Comportamiento                              |
|----------------------|---------------------------------------------|
| `get_life_progress()`| Siempre retorna 0.5 (centro de Plenitud)   |
| `update_life_stage()`| Siempre fija FULLNESS                       |
| `die()`              | No-op (ignora toda causa de muerte)         |

---

## 5. Acumulacion de Facultades

Los inmortales **no sufren decay por edad**. Sus facultades solo crecen:

- No tienen degradacion por etapa vital (siempre Plenitud).
- El techo de 95 es fijo, no se reduce con la edad.
- Esto les permite acumular experiencia indefinidamente.
- Con el tiempo, un inmortal tendra las 20 facultades significativamente mas
  altas que cualquier mortal.

### 5.1 Comparacion de Techos

| Tipo      | Rango de techo | Decay por edad | Techo efectivo |
|-----------|----------------|----------------|----------------|
| Mortal    | 40-95 (por PE) | Si, en Declive/Extincion | Reducido por etapa |
| Inmortal  | 95 fijo        | Nunca          | Siempre 95     |

---

## 6. Revelacion

### 6.1 Mecanismo

Se verifica cada **1,000 ticks** via `check_revelation()`:

```python
def check_revelation(self, tribe_members, current_tick):
    if self.is_revealed:
        return

    # Buscar contemporaneos: mortales nacidos dentro del 15% del ciclo
    lifecycle = self._config.ticks_per_lifecycle  # 2,592,000
    window = lifecycle * 0.15  # ~388,800 ticks

    contemporaries = [
        m for m in tribe_members
        if m.id != self.id
        and abs(m.birth_tick - self.birth_tick) < window
        and not isinstance(m, Immortal)
    ]

    # Necesita >= revelation_min_witnesses (2) contemporaneos
    if len(contemporaries) < 2:
        return

    # Revelado cuando todos los contemporaneos estan muertos o en Extincion
    all_aged = all(
        not m.is_alive or m.life_stage == LifeStage.EXTINCTION
        for m in contemporaries
    )

    if all_aged:
        self.is_revealed = True
        self.reveal_tick = current_tick
```

### 6.2 Condiciones Resumidas

| Condicion                   | Detalle                                    |
|-----------------------------|--------------------------------------------|
| Contemporaneos necesarios   | >= 2 mortales nacidos en ventana del 15%   |
| Momento de revelacion       | Cuando todos los contemporaneos estan muertos o en Extincion |
| Ventana de nacimiento       | `|birth_tick_inmortal - birth_tick_mortal| < lifecycle * 0.15` |

### 6.3 Impacto de la Revelacion

- **Ancla cultural**: el inmortal acumula todo el conocimiento de la tribu
  (acciones, memoria, experiencia).
- Puede ser **venerado, temido o rechazado** por la tribu.
- No hay mecanismo automatico de reaccion tribal; el impacto es implicito
  a traves de la acumulacion de facultades y conocimiento.

---

## 7. Participacion en la Tribu

Los inmortales participan normalmente en la vida tribal:

| Actividad           | Participacion                               |
|---------------------|---------------------------------------------|
| Construccion        | Si (etapa Plenitud, puede construir siempre)|
| Proteccion          | Si (pueden ser guardianes)                  |
| Socializacion       | Si (ganan/pierden relaciones)               |
| Acciones            | Si (descubren y ejecutan acciones)          |
| Rituales            | Si (participan si estan cerca)              |
| Reproduccion        | No (asexual, repro siempre 0)               |
| Cambio de tribu     | No (bloqueado por isinstance check)         |

---

## 8. Visualizacion

### 8.1 Sprites Animados

Los inmortales tienen sprites propios:
- **11 frames** de animacion (vs 10 de mortales).
- **3 direcciones**: abajo, arriba, lateral.
- Cargados desde `src/assets/` por `SpriteLoader`.

### 8.2 Fallback Geometrico

Si no hay sprite disponible:
- Forma de **diamante** (rombo) en lugar del circulo de los mortales.

### 8.3 Indicadores Visuales

| Estado      | Indicador                                    |
|-------------|----------------------------------------------|
| No revelado | Borde blanco sutil alrededor del sprite      |
| Revelado    | **Aura dorada pulsante** alrededor del sprite|

---

## 9. Estadisticas Extendidas

`get_stats_dict()` anade campos adicionales:

```python
def get_stats_dict(self) -> dict:
    stats = super().get_stats_dict()
    stats["is_immortal"] = True
    stats["is_revealed"] = self.is_revealed
    stats["reveal_tick"] = self.reveal_tick
    return stats
```

---

## 10. Persistencia

Al guardar/cargar:
- Se serializa como un `Individual` normal con campos extra.
- `is_revealed` y `reveal_tick` se incluyen en el JSON.
- Al cargar, se recrea como instancia de `Immortal` (no `Individual`).

---

## 11. Parametros de Configuracion (SimConfig)

| Parametro                  | Valor | Descripcion                        |
|----------------------------|-------|------------------------------------|
| `immortal_need_floor`      | 10.0  | Necesidades nunca bajan de esto   |
| `revelation_min_witnesses` | 2     | Contemporaneos minimos necesarios |
| `ticks_per_lifecycle`      | 2,592,000 | Duracion total del ciclo vital |
| `health_initial`           | 100.0 | Salud maxima (siempre aplicada)   |
| `body_temp_normal`         | 37.0  | Temperatura corporal (siempre)    |

---

## 12. Representacion en Texto

```python
def __repr__(self) -> str:
    revealed = "REVEALED" if self.is_revealed else "HIDDEN"
    return f"Immortal({self.id}, {self.life_stage.name}, {revealed})"
```

Ejemplo: `Immortal(T0-G0-005, FULLNESS, HIDDEN)`

---

## 13. Notas de Implementacion

- `Immortal` hereda de `Individual`. Todos los campos de `Individual` aplican.
- `Individual.__slots__` debe incluir todos los campos nuevos (known_tokens,
  teaching_score, inventory_tools, inventory_resources, etc.) ya que `Immortal`
  hereda `__slots__`.
- `enforce_immortal_rules()` se llama desde `simulation.py` cada tick, **despues**
  de procesar necesidades y salud.
- El check de revelacion se integra en el loop de simulacion cada 1,000 ticks.
- La ventana del 15% del ciclo vital (~388,800 ticks) garantiza que al menos
  una generacion completa debe pasar antes de que pueda ocurrir la revelacion.
