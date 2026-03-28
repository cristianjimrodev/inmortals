# INMORTALS - Simulacion de Civilizacion

Simulacion en tiempo real: 3 tribus × 5 individuos, 1 inmortal oculto por tribu.
Genetica abstracta (PE), facultades dinamicas, necesidades emergentes, cultura emergente.

## Stack Tecnologico
- **Lenguaje:** Python 3.10+
- **Rendering:** Pygame (vista isometrica 3/4, ratio 2:1, zoom)
- **Persistencia:** JSON
- **Dependencias:** pygame, numpy

## Estructura del Proyecto
```
Inmortals/
├── CLAUDE.md
├── docs/
│   ├── INDEX.md                    # Indice con enlaces a todos los docs
│   ├── mundo/                      # Biomas, clima, catastrofes, recursos
│   ├── individuos/                 # Genetica, facultades, personalidad, necesidades, emociones
│   ├── comportamiento/             # IA, acciones, movimiento, cuidado parental
│   ├── sociedad/                   # Tribus, social, liderazgo, construccion, agricultura
│   ├── tecnico/                    # Arquitectura, entidades, sistemas, renderizado, config
│   └── ui/                         # Interfaz, controles, paneles
├── sprites/elements/               # Sprites pixel art
├── src/
│   ├── main.py
│   ├── assets/                     # Sprites cargados por sprite_loader
│   ├── core/
│   │   ├── config.py               # Enums, constantes, SimConfig
│   │   ├── simulation.py           # Loop principal
│   │   ├── world.py                # Mapa + FoodItem + ResourceNode + Animal
│   │   ├── time_system.py          # Ticks + ciclo dia/noche
│   │   ├── environment.py          # Estaciones, catastrofes
│   │   ├── weather.py              # Clima (precipitacion, viento, temperatura)
│   │   └── persistence.py          # Guardado/carga JSON
│   ├── entities/
│   │   ├── individual.py           # Individual (mortal)
│   │   ├── immortal.py             # Inmortal (hereda Individual)
│   │   ├── tribe.py                # Tribu + metricas culturales
│   │   └── genetics.py             # Herencia de PE
│   ├── systems/
│   │   ├── needs.py                # 5 necesidades reales
│   │   ├── actions.py              # 6 habilidades, crecimiento, ensenanza
│   │   ├── ai.py                   # AISystem: decide (delega), apply_decision, movimiento
│   │   ├── utility.py              # UtilityEngine: 15 scorers, Utility AI
│   │   ├── building.py             # 8 tipos de edificios
│   │   ├── agriculture.py          # Cultivos, parcelas, plagas
│   │   ├── social.py               # Interacciones, combate, reproduccion
│   │   ├── lifecycle.py            # Envejecimiento, etapas, muerte
│   │   ├── culture.py              # Cultura basica
│   │   ├── culture_advanced.py     # Proto-lenguaje, rituales, creencias
│   │   ├── technology.py           # CraftingSystem: herramientas, vestimenta, fuego
│   │   ├── ecology.py              # Depredadores, cadena alimentaria
│   │   ├── domestication.py        # Domesticacion, cria
│   │   ├── trade.py                # Comercio inter-tribal
│   │   ├── emotions.py             # 6 emociones dinamicas
│   │   ├── memory.py               # Memoria individual
│   │   ├── disease.py              # Enfermedades, contagio
│   │   └── leadership.py           # Liderazgo, roles, diplomacia
│   └── rendering/
│       ├── renderer.py             # Renderer principal
│       ├── camera.py               # Camara zoom + perspectiva
│       ├── sprite_loader.py        # Carga y cache de sprites
│       ├── tiles.py                # Terreno + edificios + objetos
│       ├── sprites.py              # Individuos animados
│       └── ui.py                   # Paneles, logs, controles
└── saves/
```

## Conceptos Clave (ver docs/ para detalles)
- **10 PE** (fijos) → [individuos/genetica_y_elementos.md](docs/individuos/genetica_y_elementos.md)
- **20 Facultades** (dinamicas, techos 40-95) → [individuos/facultades.md](docs/individuos/facultades.md)
- **16 Necesidades** (5 basicas + 6 primordiales + 5 facultativas) → [individuos/necesidades.md](docs/individuos/necesidades.md)
- **5 Personalidad + 4 Fisico** (fijos, de PE) → [individuos/personalidad_y_fisico.md](docs/individuos/personalidad_y_fisico.md)
- **6 Emociones** (dinamicas, decay hacia 50) → [individuos/emociones.md](docs/individuos/emociones.md)
- **6 Habilidades** (crecen con practica, techos geneticos) → [comportamiento/acciones.md](docs/comportamiento/acciones.md)
- **Utility AI** (15 scorers, personalidad reordena prioridades) → [comportamiento/ia_y_decisiones.md](docs/comportamiento/ia_y_decisiones.md)
- **8 Edificios** (incl. Pozo, Huerto) → [sociedad/construccion.md](docs/sociedad/construccion.md)
- **Agricultura** (3 cultivos, 4 etapas) → [sociedad/agricultura.md](docs/sociedad/agricultura.md)
- **Crafting** (4 herramientas, vestimenta, fuego) → [tecnico/sistemas.md](docs/tecnico/sistemas.md)
- **Ecologia** (depredadores, domesticacion) → [sociedad/animales.md](docs/sociedad/animales.md)
- **Cultura avanzada** (proto-lenguaje, rituales, creencias) → [sociedad/tribus_y_cultura.md](docs/sociedad/tribus_y_cultura.md)
- **Comercio** inter-tribal → [sociedad/diplomacia.md](docs/sociedad/diplomacia.md)
- **SimConfig completo** → [tecnico/configuracion.md](docs/tecnico/configuracion.md)

## Comandos
```bash
python src/main.py          # Ejecutar simulacion
python src/main.py --debug  # Con debug (tick/FPS en consola)
```

## Controles
WASD/Flechas: camara | Scroll: zoom | Click izq: seleccionar | Click der: arrastrar
Space: pausa | +/-: velocidad (max x200) | Tab: panel | L: logs | Esc: deseleccionar

## Notas Tecnicas Criticas (gotchas)
- `camera.get_tile_screen_size()` retorna `tuple[float, float]` (tile_w, tile_h), NO un float
- `camera.world_to_screen()` retorna top-left del bounding box del rombo isometrico
- Tiles isometricos: rombo con vertices en (sx+hw,sy), (sx+tw,sy+hh), (sx+hw,sy+th), (sx,sy+hh)
- Centro del tile en pantalla: (sx + tile_w/2, sy + tile_h/2)
- `TimeSystem._accumulator`: usar float para precision sub-tick
- Windows bash: multiline Python en heredocs falla — usar archivos .py temporales
- `WeatherState.temperature_global_mod` (NO temperature_offset)
- Weather persistence: `get_state_dict()` / `load_state_dict()` (NO get_state/load_state)
- Needs array: 5 elementos. NEED_THIRST=4, NUM_BASIC_NEEDS=5
- Farming busy action: action_id=-3, `individual._farm_task` almacena tipo
- Crafting busy action: action_id=-4, `individual._craft_target` almacena objetivo
- `AISystem._agriculture` y `._crafting` se asignan post-creacion (no en __init__)
- Fire config: `fire_discovery_faculty_threshold`, `fire_fuel_consumption`, `fire_warmth_radius/bonus`, `fire_cook_food_mult`, `fire_fear_reduction`, `clothing_durability_decay`
- `Tribe` y `Individual` usan `__slots__` — hay que agregar TODOS los campos nuevos
- `AnimalCategory`: PREY, PREDATOR, DOMESTIC
- Eventos emocionales per-tick (como `on_hunger_critical`): valores deben ser ~0.015, NO 5-6
- `skill_ceilings`: ndarray[6], rango derivado de genetica. Techo efectivo = min(ceiling, stage_max_cap)
- Skill balance: base_decay=0.00002, passive_recovery=0.00003, growth_on_use=0.08
- Acciones NUNCA afectan hambre — solo cestas/setas/cosechas/caza
- Prioridad hambre en Utility AI: almacen (score x1.2) > comida mapa > cazar (x0.7+skill) > memoria (x0.6)
- `world.spawn_food_at(x, y, food_type, hunger_value)` para cosechas
- Al completar FARM: `agriculture_system.on_farm_completed()` crea 9 CropPlots
- **Utility AI**: `AISystem.decide()` delega a `UtilityEngine.decide()` en `utility.py`
- **Utility AI**: Scorers generan ActionCandidate, NO hay cadena if-else de prioridades
- **Utility AI**: Ruido gaussiano ±3.0 se añade a todos los scores para variedad
- **Utility AI**: `EmotionalProfile` y `PersonalityProfile` se calculan 1 vez/tick en utility.py
- **Utility AI**: danger_memory penaliza candidatos en post-procesamiento (NO bloquea)
- `_wander()` y `_move_towards()` siguen en ai.py (usados por simulation.py directamente)
