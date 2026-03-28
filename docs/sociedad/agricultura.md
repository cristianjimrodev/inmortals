# Sistema de Agricultura

Fuente unica de verdad para cultivos, parcelas, irrigacion, plagas, cosechas
y su integracion con la IA. Implementacion en `AgricultureSystem`
(`src/systems/agriculture.py`).

---

## 1. Descubrimiento

La agricultura se activa cuando la **media de facultades** de una tribu
alcanza >= `farm_discovery_faculty_threshold` (**25.0**).

- Se verifica cada **1,000 ticks**.
- Una vez descubierta, `tribe.agriculture_discovered = True` (persistente).

```python
avg_faculty = mean([mean(m.faculties) for m in alive_members])
if avg_faculty >= 25.0:
    tribe.agriculture_discovered = True
```

---

## 2. Flujo Completo

```
Descubrir agricultura (F_avg >= 25)
  -> Construir Huerto (BuildingType.FARM, 80,000 ticks)
    -> 9 CropPlots (3x3) se crean automaticamente
      -> Sembrar (farmer lleva semilla a parcela vacia)
        -> Crecer (automatico, modulado por estacion/agua/suelo/plagas)
          -> Cosechar (farmer recoge cultivo maduro)
            -> FoodItem aparece en el mapa
```

---

## 3. Tipos de Cultivo

Definidos en `CropType` enum y `CROP_DEFS` en `config.py`:

| Cultivo   | CropType   | Hambre base | Ticks crecimiento | Descripcion      |
|-----------|------------|-------------|-------------------|------------------|
| Grano     | GRAIN      | +50         | 60,000            | Equilibrado      |
| Tuberculo | TUBER      | +40         | 40,000            | Rapido, menor valor |
| Fruta     | FRUIT      | +60         | 80,000            | Lento, mayor valor |

---

## 4. Etapas de Crecimiento

| Etapa    | CropStage | Progreso  | Transicion a siguiente |
|----------|-----------|-----------|------------------------|
| EMPTY    | 0         | -         | Al sembrar             |
| SEEDED   | 1         | 0-25%     | Al alcanzar 25%        |
| GROWING  | 2         | 25-100%   | Al alcanzar 100%       |
| MATURE   | 3         | 100%      | Al cosechar → EMPTY    |

---

## 5. Dataclass CropPlot

```python
@dataclass
class CropPlot:
    x: int                              # Posicion en el mapa
    y: int
    farm_x: int                         # Posicion del huerto padre
    farm_y: int
    tribe_id: int
    crop_type: Optional[CropType] = None
    growth_stage: CropStage = CropStage.EMPTY
    growth_progress: float = 0.0        # 0-100
    soil_quality: float = 50.0          # 0-100
    water_level: float = 50.0           # 0-100
    planted_tick: int = 0
    last_watered_tick: int = 0
    pest_level: float = 0.0             # 0-100
    last_crop_type: Optional[CropType] = None  # Para rotacion
```

Al completar un edificio FARM, `on_farm_completed()` crea **9 parcelas** en
una cuadricula 3x3 centrada en el huerto:

```python
for dy in range(-1, 2):
    for dx in range(-1, 2):
        px, py = farm_x + dx, farm_y + dy
        plot = CropPlot(x=px, y=py, farm_x=fx, farm_y=fy, tribe_id=tid,
                        soil_quality=tile.effective_fertility, water_level=40.0)
```

---

## 6. Formula de Crecimiento

La actualizacion se ejecuta cada **10 ticks**:

```
growth = base_growth * season_mod * soil_mod * water_mod * pest_mod
```

Donde `base_growth = (100 / growth_ticks) * 10`.

### 6.1 Modificadores

| Modificador    | Formula                                | Rango        |
|----------------|----------------------------------------|--------------|
| `season_mod`   | `SEASON_FERTILITY_MOD[season]`         | 0.5 - 1.3    |
| `soil_mod`     | `soil_quality / 100.0`                 | 0.0 - 1.0    |
| `water_mod`    | `min(1.0, water_level / min_water)`    | 0.0 - 1.0    |
| `pest_mod`     | `max(0.1, 1.0 - pest_level / 100.0)`  | 0.1 - 1.0    |

### 6.2 Modificadores Estacionales

| Estacion   | Modificador |
|------------|-------------|
| Primavera  | x1.3        |
| Verano     | x1.1        |
| Otono      | x0.8        |
| Invierno   | x0.5        |

---

## 7. Sistema de Agua

| Fuente               | Efecto por 10 ticks                |
|----------------------|------------------------------------|
| Decay natural        | `-crop_water_decay * 10` (-0.01)   |
| Lluvia leve          | `+crop_water_rain_light * 0.1`     |
| Lluvia fuerte        | `+crop_water_rain_heavy * 0.1`     |
| Riego manual         | `+crop_water_manual` (+40)         |

El agua se clampea entre 0 y 100. Si `water_level < crop_min_water_for_growth`,
el crecimiento se reduce proporcionalmente.

---

## 8. Sistema de Suelo

| Evento              | Efecto                             |
|---------------------|------------------------------------|
| Cosecha             | `-crop_soil_harvest_penalty` (-15) |
| Parcela vacia       | `+crop_soil_fallow_recovery * 10` (+0.005/10 ticks) |
| Rotacion de cultivo | `+crop_rotation_bonus` (+5)        |

**Rotacion**: si se siembra un tipo diferente al anterior (`last_crop_type`),
el suelo recibe un bonus de +5.

---

## 9. Sistema de Plagas

| Evento               | Efecto                                    |
|----------------------|-------------------------------------------|
| Crecimiento pasivo   | `+crop_pest_growth_rate * 10` por 10 ticks|
| Infeccion espontanea | 15% chance cada 5,000 ticks: `+15`        |
| Tratamiento manual   | `-crop_pest_treatment_rate * 100`         |

Las plagas solo afectan parcelas **no vacias** (SEEDED, GROWING, MATURE).

---

## 10. Cosecha

Solo posible en etapa **MATURE** (`growth_progress >= 100`):

```python
base_value = CROP_DEFS[crop_type]["hunger_value"]
final_value = base_value * soil_mod * pest_mod * storage_bonus

# Crear FoodItem en la posicion de la parcela
world.spawn_food_at(plot.x + 0.5, plot.y + 0.5, "cosecha", final_value)
```

### 10.1 Modificadores de Cosecha

| Factor          | Formula                                 |
|-----------------|-----------------------------------------|
| `soil_mod`      | `soil_quality / 100.0`                  |
| `pest_mod`      | `max(0.2, 1.0 - pest_level / 100.0)`   |
| `storage_bonus` | `1.0 + 0.2` si tribu tiene almacen     |

### 10.2 Post-cosecha

Despues de cosechar:
- `soil_quality -= 15` (penalizacion)
- Bonus rotacion aplicado si corresponde
- `last_crop_type = crop_type` (registrar para rotacion)
- Parcela vuelve a EMPTY

---

## 11. Integracion con IA

### 11.1 Rol Farmer

1-2 miembros asignados (los mas industriosos + endurance) cuando
`tribe.agriculture_discovered = True`.

### 11.2 Prioridad de Tareas (en ai.py)

Cuando la IA evalua agricultura (paso 2b de la cadena):

| Prioridad | Tarea             | Condicion                    |
|-----------|-------------------|------------------------------|
| 1         | Cosechar          | Parcelas en MATURE           |
| 2         | Regar             | Parcelas con `water < 40`    |
| 3         | Tratar plagas     | Parcelas con `pest > 30`     |
| 4         | Sembrar           | Parcelas vacias con suelo ok |

Los farmers tienen mayor probabilidad para tareas 2-4.
Cualquier individuo en Maduracion/Plenitud puede cosechar (prioridad 1).

### 11.3 Accion Busy

- `action_id = -3` (agricultura).
- Duracion: 20-40 ticks.
- `individual._farm_task` almacena el tipo de tarea:
  `"farm_harvest"`, `"farm_water"`, `"farm_treat_pests"`, `"farm_plant"`.

### 11.4 Restricciones IA

No se realiza agricultura si:
- `hambre < 55` o `sueno < 55` o `sed < 55` (necesidades basicas primero).

---

## 12. Reduccion de Comida Silvestre

Conforme mas tribus descubren agricultura, el spawn de comida silvestre se reduce:

```
spawn_multiplier = max(0.3, 1.0 - num_agricultural_tribes * 0.15)
```

| Tribus agricolas | Multiplicador de spawn |
|------------------|------------------------|
| 0                | x1.0                   |
| 1                | x0.85                  |
| 2                | x0.70                  |
| 3                | x0.55                  |

Minimo: x0.30 (siempre hay algo de comida silvestre).

---

## 13. Consultas para IA

```python
class AgricultureSystem:
    def get_plots_needing_water(tribe_id) -> list[CropPlot]    # water < 40
    def get_plots_needing_harvest(tribe_id) -> list[CropPlot]  # MATURE
    def get_plots_with_pests(tribe_id) -> list[CropPlot]       # pest > 30
    def get_empty_plots(tribe_id) -> list[CropPlot]            # EMPTY + suelo ok
    def get_tribe_plots(tribe_id) -> list[CropPlot]            # Todas
```

---

## 14. Renderizado

| Etapa   | Color                  | Indicador         |
|---------|------------------------|--------------------|
| EMPTY   | Marron (tierra)        | -                  |
| SEEDED  | Verde claro            | Brotes pequenos    |
| GROWING | Verde                  | Plantas medianas   |
| MATURE  | Dorado                 | Cultivo listo      |

Overlays adicionales:
- **Rojo semi-transparente**: nivel de plagas alto.
- **Barra azul**: nivel de agua de la parcela.

---

## 15. Persistencia

El estado se serializa con `get_state_dict()` y restaura con `load_state_dict()`:

```python
# Serializado por parcela:
{
    "x", "y", "farm_x", "farm_y", "tribe_id",
    "crop_type", "growth_stage", "growth_progress",
    "soil_quality", "water_level", "planted_tick",
    "last_watered_tick", "pest_level", "last_crop_type"
}
```

---

## 16. Parametros de Configuracion (SimConfig)

| Parametro                     | Valor   | Descripcion                         |
|-------------------------------|---------|-------------------------------------|
| `farm_discovery_faculty_threshold` | 25.0 | F_avg minimo para descubrir        |
| `crop_water_decay`            | 0.001   | Decay de agua por tick             |
| `crop_water_rain_light`       | 0.01    | Agua por lluvia leve               |
| `crop_water_rain_heavy`       | 0.025   | Agua por lluvia fuerte             |
| `crop_water_manual`           | 40.0    | Agua por riego manual              |
| `crop_soil_harvest_penalty`   | 15.0    | Penalizacion de suelo al cosechar  |
| `crop_soil_fallow_recovery`   | 0.0005  | Recuperacion suelo en barbecho     |
| `crop_rotation_bonus`         | 5.0     | Bonus por rotacion de cultivo      |
| `crop_pest_growth_rate`       | 0.0003  | Crecimiento pasivo de plagas       |
| `crop_pest_chance_per_5000`   | 0.15    | Prob. infeccion espontanea         |
| `storage_harvest_bonus`       | 0.2     | +20% valor si tribu tiene almacen  |
| `farm_food_spawn_reduction`   | 0.15    | Reduccion spawn por tribu agricola |
