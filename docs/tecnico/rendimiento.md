# Rendimiento y Optimizaciones - INMORTALS

## Operaciones Vectorizadas (NumPy)

Los arrays criticos usan `numpy.ndarray` para operaciones eficientes:

| Array | Tamano | Operaciones |
|---|---|---|
| `primordial_elements` | float64[10] | Herencia, personalidad, rasgos fisicos |
| `faculties` | float64[20] | Decay, recovery, efectos de acciones, techos |
| `needs` | float64[16] | Decay, calculo primordial/facultativo |
| `faculty_ceilings` | float64[20] | Clamp de crecimiento |

### Multiplicacion Matricial
- **W** (6x10): `primordial_needs = clip(W @ PE, 0, 100)` -- una operacion por individuo
- **V** (5x20): `faculty_needs = clip(V @ faculties, 0, 100)` -- una operacion por individuo

---

## Acumulador de Tiempo Float

`TimeSystem._accumulator` almacena fracciones de tick para precision sub-tick:

```python
def advance(self, dt: float) -> int:
    ticks_per_second = base_tps * speed_multiplier
    self._accumulator += dt * ticks_per_second
    ticks = int(self._accumulator)
    self._accumulator -= ticks
    return ticks
```

Evita acumulacion de error con dt variables y velocidades fraccionarias.

---

## Cap de Ticks por Frame

```python
ticks_to_process = min(ticks_advanced, 200)
```

Calculo a velocidades tipicas (base_tps=10.0, 60 FPS):

| Velocidad | Ticks/seg | Ticks/frame | Cap aplicado? |
|---|---|---|---|
| x1 | 10 | ~0.17 | No |
| x10 | 100 | ~1.7 | No |
| x50 | 500 | ~8.3 | No |
| x100 | 1000 | ~16.7 | No |
| x200 | 2000 | ~33.3 | No |
| Lag (dt=0.1s) | 2000 | 200 | Si |

### Cap de dt
```python
dt = min(dt, 0.1)  # En main.py
```
Previene saltos enormes si un frame tarda mucho (cambio de pestana, etc.).

---

## Culling (Descarte Fuera de Pantalla)

### Tiles
Solo se renderizan tiles dentro del rectangulo visible:
```python
min_x, min_y, max_x, max_y = camera.get_visible_bounds()
for ty in range(max(0, min_y), min(world_height, max_y)):
    for tx in range(max(0, min_x), min(world_width, max_x)):
        # renderizar tile
```

### Sprites, Edificios, Animales, Comida, Recursos
Antes de renderizar: verificar posicion en pantalla con margen. Descartar si fuera de vista.

### Y-Sort
Edificios e individuos se ordenan por coordenada Y antes de dibujar (back-to-front).
Esto asegura occlusion correcta en la perspectiva Y-comprimida.

---

## Actualizaciones Perezosas (Lazy Updates)

No todos los sistemas ejecutan cada tick. Intervalos:

| Sistema | Intervalo (ticks) | Razon |
|---|---|---|
| EcologySystem (depredadores/presas) | 2 | Movimiento no necesita granularidad 1-tick |
| AgricultureSystem (parcelas) | 10 | Crecimiento lento |
| DiseaseSystem (contagio) | 10 | Contagio gradual |
| DomesticationSystem | 10 | Movimiento domesticos |
| ActionSystem.check_discoveries | 10 | Descubrimientos infrecuentes |
| Environment (catastrofes) | 50 | Eventos raros |
| World.update_tile_temperatures | 50 | Temperatura cambia lento |
| World.update_water | 100 | Hidrologia lenta |
| ActionSystem.social_discovery | 100 | Transmision social |
| CultureSystem | 100 | Metricas culturales |
| CraftingSystem.update_tech_levels | 200 | Niveles tecnologicos |
| MemorySystem.expire | 500 | Limpieza periodica |
| LeadershipSystem.leaders | 500 | Liderazgo estable |
| LeadershipSystem.diplomacy | 500 | Diplomacia gradual |
| SocialSystem.check_tribe_change | 500 | Cambio tribal raro |
| CultureAdvancedSystem.beliefs | 500 | Correlaciones lentas |
| TradeSystem | 1000 | Comercio infrecuente |
| Descubrimientos tribales | 1000 | Agricultura/fuego/domesticacion |
| LeadershipSystem.roles | 2000 | Roles estables |
| CultureAdvancedSystem.education | 2000 | Educacion gradual |
| DomesticationSystem.breed | 50000 | Reproduccion animal lenta |

---

## Busquedas Espaciales Optimizadas

### Indice de Edificios O(1)
```python
BuildingSystem._building_map: dict[tuple[int,int], Building]
```
Busqueda por posicion de tile. Usado por `get_building_at()`, `can_build_at()`.

### Indice de Individuos O(1)
```python
Simulation.individual_index: dict[str, Individual]
```
Busqueda por ID. Usado por IA (cuidador, dependiente), social (interacciones), muerte (reasignar cuidadores), etc.

### Busqueda de Vecinos O(n)
```python
def _get_nearby(individual, alive, radius=8.0):
    return [other for other in alive
            if other.id != ind.id
            and individual.distance_to(other) <= radius]
```
Linear scan. Aceptable con 15-50 individuos. Podria necesitar spatial hashing si la poblacion crece significativamente (>100).

---

## Simulacion Offline Simplificada

Al cargar con tiempo transcurrido, se ejecuta un tick simplificado:

```python
def _offline_tick(self):
    for individual in alive:
        needs_system.decay(individual, 1.0)    # Sin distancia
        lifecycle_system.update(individual, tick)
        check_death(individual)                 # Solo mortales
        enforce_immortal_rules()                # Solo inmortales
```

NO ejecuta: IA, movimiento, construccion, agricultura, ecologia, cultura, comercio, emociones, clima, entorno, renderizado.

Limite: max 259,200 ticks (3 dias simulados). Procesado en chunks de 100.

---

## Cache de Sprites por Zoom

```python
tile_w, _ = camera.get_tile_screen_size()
zoom_key = int(tile_w * 2)
if zoom_key != self._last_zoom_key:
    sprite_loader.on_zoom_changed(tile_w)  # Invalida cache
    self._last_zoom_key = zoom_key
```

Sprites re-escalados solo cuando el zoom cambia significativamente (cada 0.5px de tile_w).

---

## Escalabilidad

### Estado Inicial
- 15 individuos (5 por tribu), 200x200 tiles estaticos
- ~20 cestas + 10 setas + 4 animales + 2 depredadores + 60 recursos

### Limites del Mapa
| Tipo | Maximo en Mapa |
|---|---|
| Cestas de fruta | 60 |
| Setas | 30 |
| Animales (presas) | 8 |
| Depredadores | 6 |
| Recursos por tipo | 40 (200 total) |
| Domesticos por tribu | 6 |

### Crecimiento de Poblacion
Controlado por mortalidad natural (ciclo vital, hambre, sed, salud, enfermedades, depredadores).
Sin limite duro. Estimacion: 20-60 individuos en una partida tipica.

### Crecimiento de Edificios
Prioridad de aldea: refugios (1 por miembro) -> punto reunion -> pozo -> cabana -> almacen -> atalaya -> huerto.
Estimacion: 5-20 edificios por tribu madura.

### Cuello de Botella Estimado
Con ~100 individuos y 200 ticks/frame:
- `_get_nearby()`: ~100 llamadas x 100 comparaciones = ~10,000/tick x 200 = ~2M/frame
- Mitigacion posible: spatial hashing (no implementado, no necesario aun)

---

## Perfil de Memoria Estimado

| Componente | Por Unidad | Cantidad Max | Total |
|---|---|---|---|
| Individual (__slots__ + ndarrays) | ~2 KB | ~100 | ~200 KB |
| Tile (struct basico) | ~100 bytes | 40,000 (200x200) | ~4 MB |
| Building (dataclass) | ~200 bytes | ~60 | ~12 KB |
| Animal (dataclass) | ~100 bytes | ~20 | ~2 KB |
| CropPlot (dataclass) | ~150 bytes | ~30 | ~5 KB |
| ResourceNode (dataclass) | ~50 bytes | ~200 | ~10 KB |

**Total estimado en pico: ~5-10 MB** de datos de simulacion (sin contar surfaces de Pygame).

---

## Recomendaciones de Ejecucion

- **Velocidad x10** (por defecto): 100 ticks/seg. Fluida, sin lag.
- **Velocidad x50**: 500 ticks/seg. Acepta bien, ~8 ticks/frame.
- **Velocidad x100**: 1000 ticks/seg. Posible lag con >50 individuos.
- **Velocidad x200**: 2000 ticks/seg. Solo para avanzar rapido con poca poblacion.
- **`--debug`**: muestra tick/FPS en consola cada 1000 ticks para monitorear rendimiento.
