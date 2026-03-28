# Sistema de Construccion

Fuente unica de verdad para edificios, proceso de construccion, prioridades
de aldea y almacenamiento. Implementacion en `BuildingSystem`
(`src/systems/building.py`).

---

## 1. Tipos de Edificio

8 tipos definidos en el enum `BuildingType`:

| Tipo         | Enum | Ticks   | Dias aprox | Altura | Coste | Requisito F_avg | Salud max |
|--------------|------|---------|------------|--------|-------|-----------------|-----------|
| Refugio      | 0    | 50,000  | ~2-3       | 0.6    | 10    | 15.0            | 100       |
| Cabana       | 1    | 100,000 | ~4-5       | 0.8    | 20    | 25.0            | 150       |
| Punto reunion| 2    | 80,000  | ~3-4       | 0.5    | 15    | 20.0            | 80        |
| Almacen      | 3    | 60,000  | ~3         | 0.5    | 15    | 20.0            | 120       |
| Atalaya      | 4    | 120,000 | ~5-6       | 1.2    | 25    | 30.0            | 100       |
| Muro         | 5    | 40,000  | ~2         | 0.4    | 8     | 15.0            | 200       |
| Pozo         | 6    | 70,000  | ~3         | 0.3    | 12    | 20.0            | 120       |
| Huerto       | 7    | 80,000  | ~3-4       | 0.3    | 15    | 25.0            | 80        |

Cada tipo se define en `BUILDING_DEFS` con colores base/techo para renderizado.

---

## 2. Dataclass Building

```python
@dataclass
class Building:
    building_type: BuildingType
    x: int
    y: int
    tribe_id: int
    build_progress: float = 0.0     # 0-100
    health: float = 100.0           # Salud del edificio
    builder_ids: list[str] = []     # Workers actuales
    food_stored: float = 0.0        # Solo para STORAGE

    @property
    def completed(self) -> bool:
        return self.build_progress >= 100.0
```

---

## 3. Prioridad de Aldea

`get_village_needs()` determina que construir a continuacion:

| Prioridad | Tipo              | Condicion                                   |
|-----------|-------------------|---------------------------------------------|
| 1         | Refugio           | Menos camas que miembros (`shelters + huts*2 < members`) |
| 2         | Punto de reunion  | Si no existe y miembros >= 3               |
| 2b        | Pozo              | Si no existe y no hay agua natural cerca    |
| 3         | Cabana            | Si no existe y miembros > 3                |
| 4         | Almacen           | Si no existe y miembros >= 4               |
| 5         | Atalaya           | Si no existe y miembros >= 5               |
| 6         | Huerto            | Si agricultura descubierta y no existe     |

Si no se necesita nada, retorna `None`.

---

## 4. Restricciones de Posicion

### 4.1 Zona de Exclusion

Los edificios **no pueden superponerse**. Se verifica una zona de **3x3 tiles**:

```python
def can_build_at(self, x: int, y: int) -> bool:
    for dx in range(-1, 2):
        for dy in range(-1, 2):
            if (x + dx, y + dy) in self._building_map:
                return False
    return True
```

### 4.2 Busqueda de Posicion

Se realizan hasta **25 intentos** en un radio de **+-8 tiles** del centro tribal.

---

## 5. Proceso de Construccion

### 5.1 Quien Construye

- Individuos en **Maduracion** o **Plenitud**.
- Con `hambre > 55` y `sueno > 55`.
- `avg_faculty >= 50%` del requisito minimo del edificio.

### 5.2 Inicio

**30% de probabilidad** de iniciar construccion (modulado por `industriousness`
y emociones).

### 5.3 Trabajo

El trabajador se mueve hacia el edificio y entra en modo **busy**:
- `action_id = -2` (construccion).
- Duracion: 40-80 ticks por periodo de trabajo.

### 5.4 Progreso

```python
progress_per_tick = (100.0 / build_ticks) * (1.0 + 0.3 * max(0, worker_count - 1))
building.build_progress = min(100.0, building.build_progress + progress_per_tick)
```

| Trabajadores | Multiplicador | Ejemplo (Refugio, 50k ticks) |
|--------------|---------------|------------------------------|
| 1            | x1.0          | ~50,000 ticks                |
| 2            | x1.3          | ~38,500 ticks                |
| 3            | x1.6          | ~31,250 ticks                |

### 5.5 Interrupcion

Solo se interrumpe si:
- `hambre < 40`
- `sueno < 35`

### 5.6 Efecto de Fuerza

El rasgo fisico `strength` afecta la velocidad de construccion.

---

## 6. Edificios Especiales

### 6.1 Refugio / Cabana (Descanso)

- Para dormir, el individuo debe **entrar al edificio** (posicionarse en su tile).
- Refugio: `+0.0032/tick` de sueno (~12,500 ticks dormido).
- Cabana: mismo valor, pero con 2 plazas.
- Atenuacion termica: `+/-5C hacia 20-25C`.

### 6.2 Punto de Reunion (Social)

- Descanso secundario: `+0.002/tick` de sueno.
- Lugar de rituales y socializacion.
- Pre-construido al inicio de la partida.

### 6.3 Almacen (ver `almacenamiento.md`)

- Campo extra: `food_stored: float = 0.0`.
- Capacidad maxima: 300 unidades.

### 6.4 Pozo (Fuente de Agua)

- Proporciona agua sin fuentes naturales: `+80 sed`.
- Detectado por la IA cuando `sed < 60`.

### 6.5 Huerto (Agricultura)

- Requiere `agriculture_discovered = True`.
- Al completarse: `agriculture_system.on_farm_completed()` crea 9 parcelas (3x3).
- Ver `agricultura.md` para detalles.

### 6.6 Atalaya (Deteccion)

- Funcion defensiva: mejora deteccion de amenazas.

### 6.7 Muro (Defensa)

- Proteccion perimetral.
- Salud maxima mas alta (200).
- Construccion rapida (40,000 ticks).

---

## 7. Dano a Edificios

### 7.1 Catastrofes

| Catastrofe     | Dano   | Efecto Adicional               |
|----------------|--------|--------------------------------|
| Inundacion     | 30 HP  | Crea tiles temporales de agua  |
| Terremoto      | 40 HP  | -                              |
| Incendio       | Var.   | Deja tierra quemada            |

### 7.2 Destruccion

Cuando `health <= 0`:
```python
def _remove_building(self, building):
    self.buildings.remove(building)
    self._building_map.pop((building.x, building.y), None)
```

---

## 8. Propiedad Tribal

- Los edificios pertenecen a una tribu (`tribe_id`).
- **Solo miembros de la tribu** pueden usar los edificios.
- Al cambiar de tribu, un individuo pierde acceso a los edificios anteriores.

---

## 9. Spawn Inicial

Cada tribu:
1. Se genera un punto de reunion **pre-construido** (completed = True).
2. Los 5 individuos spawnean alrededor de ese punto.
3. La prioridad inmediata es construir **1 refugio por miembro**.

---

## 10. Visualizacion

### 10.1 Sprites

Se buscan sprites en `src/assets/edificios/`. Si no existen, se usa fallback.

### 10.2 Fallback 3D

Efecto de perspectiva con paralelogramos:
- Cara frontal (base) + techo + pared lateral.
- Color: mezcla 2/3 color del edificio + 1/3 color tribal.

### 10.3 Construccion en Progreso

- Scaffolding (andamio) visible.
- Barra de progreso sobre el edificio.

---

## 11. API de BuildingSystem

```python
class BuildingSystem:
    # Consultas
    def get_building_at(x, y) -> Optional[Building]
    def get_tribe_buildings(tribe_id) -> list[Building]
    def get_completed_tribe_buildings(tribe_id) -> list[Building]
    def count_type(tribe_id, btype) -> int
    def can_build_at(x, y) -> bool

    # Construccion
    def start_building(btype, x, y, tribe_id) -> Building
    def work_on_building(building, worker_count=1) -> bool  # True si completado
    def find_incomplete_building(tribe_id) -> Optional[Building]

    # Busqueda por tipo
    def find_nearest_shelter(tribe_id, x, y) -> Optional[Building]
    def find_nearest_gathering(tribe_id, x, y) -> Optional[Building]
    def find_nearest_well(tribe_id, x, y) -> Optional[Building]
    def find_nearest_farm(tribe_id, x, y) -> Optional[Building]
    def find_tribe_farms(tribe_id) -> list[Building]

    # Almacen
    def find_nearest_storage(tribe_id, x, y) -> Optional[Building]
    def find_nearest_storage_with_space(tribe_id, x, y, max_capacity) -> Optional[Building]
    def deposit_food(building, amount, max_capacity) -> float
    def withdraw_food(building, amount) -> float

    # Planificacion
    def get_village_needs(tribe_id, member_count, has_natural_water, agriculture_discovered) -> Optional[BuildingType]

    # Dano
    def damage_building(building, amount) -> None
```

---

## 12. Estructura de Datos Interna

```python
self.buildings: list[Building]                          # Lista principal
self._building_map: dict[tuple[int, int], Building]     # Mapa posicion -> edificio
```

El `_building_map` permite busqueda O(1) por posicion, usado por `can_build_at()`
y `get_building_at()`.
