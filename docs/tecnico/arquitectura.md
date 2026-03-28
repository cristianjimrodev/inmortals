# Arquitectura Tecnica - INMORTALS

## Patron Arquitectonico

El proyecto sigue un patron ECS-like (Entity-Component-System) adaptado:

- **Entities** (`entities/`): Clases de datos con estado (Individual, Immortal, Tribe)
- **Systems** (`systems/`): Logica pura que opera sobre entidades (NeedsSystem, AISystem, etc.)
- **Core** (`core/`): Infraestructura transversal (simulacion, mundo, tiempo, clima, persistencia)
- **Rendering** (`rendering/`): Motor grafico Pygame (camara, tiles, sprites, UI)

```
                         main.py
                           |
              +------------+------------+
              |                         |
     Simulation Loop              Rendering Engine
       (core/)                     (rendering/)
              |                         |
   +----------+---------+     +--------+---------+
   |          |         |     |        |         |
TimeSystem  World  Environment Camera  Tiles   Sprites
WeatherSystem       Persistence        UI
              |
    +---------+---------+---------+---------+
    |         |         |         |         |
 Needs     Actions     AI       Building   Social
          (Skills)   Utility
 Emotions  Memory    Disease  Leadership Lifecycle
 Agriculture Ecology  Technology Trade  Culture
 Domestication  CultureAdvanced
              |
    +---------+---------+
    |         |         |
Individual  Immortal   Tribe
 (entities/)
```

## Flujo del Loop Principal (main.py)

```python
config = SimConfig()
sim = Simulation(config)

# Cargar guardado o inicializar nueva simulacion
if sim.persistence.save_exists():
    sim.load()        # Regenera mundo + deserializa estado + offline catchup
else:
    sim.initialize_new()  # Genera mundo + tribus + individuos + spawn inicial

renderer = Renderer(config)
sim.renderer = renderer

# Loop principal
while sim.running:
    dt = time.time() - last_time   # Limitado a max 0.1s
    commands = renderer.handle_events()
    # Procesar comandos: pause, speed, click, restart, follow, etc.
    sim.tick(dt)
    renderer.render(world, individuals, tribes, tick, season, ...)
```

## Flujo de Tick: Simulation.tick(dt)

```python
def tick(self, dt: float):
    ticks_advanced = time_system.advance(dt)  # Acumulador float
    ticks_to_process = min(ticks_advanced, 200)  # Cap por frame
    for _ in range(ticks_to_process):
        self._process_one_tick()
```

El cap de 200 ticks por frame garantiza que el renderizado no se bloquee
incluso a velocidades altas (x200).

## Secuencia Detallada: _process_one_tick()

### Paso 1: Clima y Entorno

| Frecuencia | Sistema | Descripcion |
|---|---|---|
| Cada tick | `WeatherSystem.update()` | Precipitacion, temperatura global, viento |
| Cada 50 ticks | `Environment.update()` | Catastrofes (dano a edificios via building_system) |
| Cada 50 ticks | `World.update_tile_temperatures()` | Temp efectiva = bioma + estacion + hora + clima |
| Cada 100 ticks | `World.update_water_from_rain()` | Agua de lluvia en tiles |
| Cada 100 ticks | `World.evaporate_water()` | Evaporacion de agua |

### Paso 2: Spawn de Recursos

| Frecuencia | Recurso | Max | Modificadores |
|---|---|---|---|
| Cada 150 ticks | Cestas de fruta | 60 | seasonal_food_cesta x ag_reduction |
| Cada 200 ticks | Setas | 30 | seasonal_food_seta x ag_reduction |
| Cada 300 ticks | Animales (presas) | 8 | - |
| Cada 250 ticks | Recursos (WOOD/STONE/FIBER/CLAY) | 40/tipo | HIDE excluido |
| Cada 800 ticks | Depredadores (lobo/oso) | 6 | - |

`ag_reduction = max(0.3, 1.0 - num_tribus_agricolas x 0.15)`

### Paso 3: Sistemas Ecologicos

| Frecuencia | Sistema | Descripcion |
|---|---|---|
| Cada 2 ticks | `World.update_animals()` | Vagabundeo de presas |
| Cada 2 ticks | `EcologySystem.update_predators()` | Caza, ataque, huida de depredadores |
| Cada 2 ticks | `EcologySystem.update_prey_behavior()` | Presas huyen de individuos y depredadores |
| Cada 10 ticks | `AgricultureSystem.update()` | Crecimiento cultivos, agua, plagas |
| Cada 1000 ticks | Descubrimientos tribales | Agricultura, fuego, domesticacion |

### Paso 4: Procesamiento Per-Individuo (cada tick, solo vivos)

Secuencia por cada individuo:

1. **Necesidades**: `NeedsSystem.decay()` (con penalizacion por distancia), `reduce_social_decay()`
2. **Emociones**: `EmotionSystem.update()` (decay hacia 50, acelerado en extremos)
3. **Temperatura y salud**: Calcular tile_temp + vestimenta + hoguera, `update_body_temperature()`, `check_temperature_damage()`, `update_health()`, `update_clothing_wear()`
4. **Hoguera**: Reduccion de miedo nocturno por proximidad a hoguera
5. **Ciclo de vida**: `LifecycleSystem.update()`, deteccion GROWTH->MATURATION (independizar bebe)
6. **Muerte**: `check_death()` (hambre/sueno/sed/salud=0), inmortales excluidos
7. **Inmortales**: `enforce_immortal_rules()`, `check_revelation()` (cada 1000 ticks)
8. **Acciones busy**: Segun `current_action_id`:
   - `-1`: Dormir (recuperacion segun edificio: shelter +0.0032, gathering +0.0028, sin edificio +0.0005)
   - `-2`: Construir (avanzar progreso del edificio)
   - `-3`: Agricultura (decrementar progress, al llegar a 0 ejecutar tarea)
   - `-4`: Fabricacion (decrementar progress, al llegar a 0 completar craft)
   - `>=0`: Accion normal (tick_action)
9. **Habilidades**: Decay de habilidades (cada 10 ticks), ensenanza social (cada 100 ticks)
10. **IA (Utility AI)**: `AISystem.decide()` delega a `UtilityEngine.decide()` que puntua ~15 scorers y elige el mejor candidato. `apply_decision()` ejecuta. Interacciones sociales: propagacion de tokens + inter-tribal bidireccional
11. **Cambio de tribu**: `check_tribe_change()` (cada 500 ticks)

### Paso 5: Post-procesamiento (cada tick)

| Frecuencia | Sistema | Descripcion |
|---|---|---|
| Cada tick | Edificios completados | Log + crear CropPlots si FARM |
| Cada tick | `CultureSystem.update()` | Metricas culturales (internamente cada 100) |
| Cada tick | Hogueras tribales | Consumo de combustible |
| Cada 200 ticks | `update_tech_levels()` | Niveles tecnologicos tribales |
| Cada 10 ticks | `DiseaseSystem.update()` | Contagio, recuperacion, inmunidad |
| Cada 500 ticks | `LeadershipSystem.update_leaders()` | Lideres emergentes |
| Cada 2000 ticks | `LeadershipSystem.update_roles()` | 6 roles emergentes |
| Cada 500 ticks | `LeadershipSystem.update_diplomacy()` | Relaciones inter-tribales |
| Cada 10 ticks | `DomesticationSystem.update_domestic_animals()` | Animales domesticos |
| Cada 50000 ticks | `DomesticationSystem.try_breed()` | Cria en corrales |
| Cada tick | `CultureAdvancedSystem` | Lenguaje, rituales, creencias, educacion |
| Cada 1000 ticks | `TradeSystem.update()` | Comercio inter-tribal |
| Cada 500 ticks | `MemorySystem.expire_old_memories()` | Expiracion de memorias |
| Cada tick | `SocialSystem.update_mourning()` | Estado de duelo |
| Cada tick | Catastrofes log | Registrar nuevas catastrofes |
| Periodico | `Persistence.should_autosave()` | Autoguardado cada 300s reales |

## Inicializacion (initialize_new)

1. `World.generate()`: Generar mapa 200x200 con ruido de valor propio
2. `_create_initial_tribes()`: 3 tribus con posiciones separadas (>20 tiles), punto de reunion ya construido
3. `_create_initial_individuals()`: 5 por tribu (2M + 2F + 1 Inmortal), todos en Plenitud (45% vida)
4. Spawn: 20 cestas (5 por tribu + 15 aleatorias), 10 setas, 4 animales, 2 depredadores, 15 por tipo de recurso

## Reinicio (reset)

Nuevo seed aleatorio, limpia todo (individuos, tribus, edificios, animales, cultivos, recursos),
reinstancia sistemas dependientes del estado, y ejecuta `initialize_new()`.

## Dependencias Externas

| Paquete | Version | Uso |
|---|---|---|
| `pygame` | >=2.5.0 | Renderizado, eventos, audio |
| `numpy` | >=1.24.0 | Arrays numericos: PE, facultades, necesidades, matrices W/V |

No se usa ninguna libreria externa de ruido. La generacion del mundo utiliza una implementacion
propia de ruido de valor (value noise) en `World.generate()`.

## Conexiones Post-Inicializacion

Algunos sistemas se conectan despues de la construccion:

```python
# En Simulation.__init__():
self.ai_system._agriculture = self.agriculture_system
self.ai_system._crafting = self.tech_system
```

Esto evita dependencias circulares: AISystem se crea antes que AgricultureSystem y CraftingSystem,
y se les asigna despues.
