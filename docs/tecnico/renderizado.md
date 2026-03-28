# Pipeline de Renderizado - INMORTALS

## Vista General

Vista cenital con perspectiva Y-comprimida (ratio 0.65). **NO es isometrica**.

### Orden de Renderizado (back-to-front)

```
1. Tiles (terreno con color de bioma + tinte estacional)
2. Objetos decorativos (piedras, arbustos, flores - clusters en bosques)
3. Cestas de fruta / Setas (comida silvestre)
4. Parcelas de cultivo (agricultura)
5. Animales cazables y depredadores
6. Recursos recolectables (madera, piedra, fibra, arcilla)
7. Hogueras tribales
8. Edificios (sprite o fallback 3D con parallelogramo)
9. Individuos (sprites animados, ordenados por Y)
10. Overlay nocturno (si daylight_factor < 0.95)
11. UI (paneles, logs, controles - siempre encima)
```

---

## Camera (`rendering/camera.py`)

Camara 2D con perspectiva sutil (Y comprimido).

### Campos
| Campo | Tipo | Descripcion |
|-------|------|-------------|
| `x`, `y` | `float` | Posicion en mundo (centro de vista) |
| `zoom` | `float` | Nivel de zoom actual (0.1-5.0) |
| `_target_zoom` | `float` | Zoom objetivo (suavizado) |
| `perspective` | `float` | Ratio de compresion Y (0.65) |
| `screen_w/h` | `int` | Dimensiones de pantalla |

### Metodos Clave

```python
world_to_screen(wx, wy) -> tuple[int, int]
    # tile_w = tile_size(32) * zoom
    # tile_h = tile_w * perspective(0.65)
    # screen_x = (wx - cam_x) * tile_w + screen_w/2
    # screen_y = (wy - cam_y) * tile_h + screen_h/2

screen_to_world(sx, sy) -> tuple[float, float]
    # Operacion inversa de world_to_screen

get_tile_screen_size() -> tuple[float, float]
    # RETORNA (tile_w, tile_h) -- NO un solo float
    # tile_w = tile_size * zoom
    # tile_h = tile_w * perspective

get_visible_bounds() -> tuple[int, int, int, int]
    # (min_x, min_y, max_x, max_y) en coordenadas de tile
    # Usado para culling (solo renderizar tiles visibles)

center_on(wx, wy)           # Centrar camara en posicion
handle_event(event, on_ui)  # Procesar input (drag, zoom)
update(dt)                   # Suavizado de zoom, teclas WASD
consume_user_moved() -> bool # Flag de movimiento manual
```

### Controles de Camara
- **WASD / Flechas**: Pan (velocidad inversamente proporcional al zoom)
- **Scroll raton**: Zoom suavizado (lerp hacia _target_zoom)
- **Click derecho / medio + drag**: Arrastre directo
- Umbral de drag: 5 pixeles minimos para distinguir click de arrastre

---

## TileRenderer (`rendering/tiles.py`)

Renderiza terreno, objetos, comida, edificios, animales, recursos y hogueras.

### Terreno
- Cada tile: rectangulo coloreado segun bioma (`BIOME_COLORS`)
- Tinte estacional superpuesto (overlay RGBA sutil)
- Solo tiles dentro de `camera.get_visible_bounds()` (culling)

### Objetos Decorativos
- Definidos por bioma en `BIOME_OBJECTS` (sprite_loader.py)
- Clusters densos en bosques, distribucion dispersa en otros biomas
- Evitan posiciones de edificios (`building_positions` set)
- Sprites cargados desde `src/assets/` con fallback geometrico

### Comida Silvestre
- **Cestas de fruta**: sprite `cesta_frutas.png` o circulo marron
- **Setas**: sprite `seta.png` o circulo gris

### Parcelas de Cultivo (CropPlots)
- Colores por etapa: marron (EMPTY), verde claro (SEEDED), verde (GROWING), dorado (MATURE)
- Indicador visual de progreso de crecimiento
- Overlay rojo para plagas (pest_level > 30)
- Barra azul para nivel de agua

### Animales
- **Presas**: sprite o triangulo coloreado en direccion del heading
  - Conejo: (180,150,100), Ciervo: (140,100,60), Jabali: (80,60,40)
- **Depredadores**: triangulos mas grandes con borde rojo
  - Lobo: (100,100,110), Oso: (90,70,50)
  - Hibernando: semi-transparente
- **Domesticos**: colores mas claros que sus contrapartes salvajes

### Recursos Recolectables
Fallback geometrico cuando no hay sprite:
| Recurso | Forma | Color |
|---------|-------|-------|
| Madera | Cuadrado | (139, 90, 43) |
| Piedra | Rombo | (160, 160, 160) |
| Fibra | Triangulo | (180, 200, 100) |
| Arcilla | Circulo | (190, 130, 80) |

### Hogueras Tribales
- Brillo naranja/amarillo en el tile de la hoguera
- Solo visible si `tribe.fire_discovered` y `campfire_fuel > 0`

### Edificios
- **En construccion**: efecto de andamiaje + barra de progreso
- **Completados**: sprite cargado o **fallback 3D**:
  - Cara frontal (rectangulo base con color tribal mezclado)
  - Techo (parallelogramo inclinado)
  - Pared lateral (parallelogramo vertical)
  - Altura segun tipo (0.3 a 1.2 tiles)
- **Seleccionado**: borde resaltado
- Zona de exclusion: 3x3 tiles alrededor de cada edificio

---

## SpriteRenderer (`rendering/sprites.py`)

Renderiza individuos como sprites animados sobre el mapa.

### Ordenamiento Y-Sort
Los individuos se ordenan por coordenada Y antes de dibujar (back-to-front).

### Sprites Animados Direccionales
- 3 direcciones: abajo, arriba, lateral (espejado para izquierda)
- Mortales: 10 frames de animacion
- Inmortales: 11 frames de animacion
- Velocidad de animacion: cada 6 ticks cambia de frame
- Direccion determinada por `heading_x`, `heading_y`

### Fallback Geometrico
Cuando no hay sprite disponible:
- **Mortal**: circulo (cuerpo) + triangulo (direccion), color tribal
- **Inmortal**: rombo + aura brillante
- **Bebe GROWTH**: escala 0.4x del tamano normal

### Escala por Etapa Vital
| Etapa | Escala |
|-------|--------|
| GROWTH | 0.4x |
| MATURATION | 0.7x |
| FULLNESS | 1.0x |
| DECLINE | 0.9x |
| EXTINCTION | 0.6x |

### Indicadores Visuales
- **Barras de necesidades**: hambre (rojo) y sueno (azul) visibles cuando zoom > 15px
- **Indicador de accion**: punto amarillo cuando ejecuta accion
- **Label de ID**: texto visible cuando zoom > 40px
- **Seleccion**: circulo de resalte alrededor del individuo seleccionado

### Metodos
```python
render(screen, individuals, tribes, camera, tick)
set_selected(individual_id)
get_individual_at_screen_pos(sx, sy, individuals, camera) -> Individual | None
```

---

## SpriteLoader (`rendering/sprite_loader.py`)

Carga y cachea sprites desde `src/assets/`.

### Estructura de Assets
```
src/assets/
├── tiles/          # Sprites de biomas
├── individuos/     # Sprites animados (mortales e inmortales)
│   ├── mortal_down_01.png ... mortal_down_10.png
│   ├── mortal_up_01.png ... mortal_up_10.png
│   ├── mortal_side_01.png ... mortal_side_10.png
│   ├── immortal_down_01.png ... immortal_down_11.png
│   └── ...
├── edificios/      # Sprites de edificios por tipo
├── objetos/        # Comida, recursos, decorativos
│   ├── cesta_frutas.png
│   ├── seta.png
│   ├── conejo.png, ciervo.png, jabali.png
│   └── ...
└── decorativos/    # Objetos de bioma (arboles, rocas, etc.)
```

### Cache por Zoom
- Los sprites se re-escalan al cambiar de zoom
- Cache invalidada cuando `zoom_key` cambia: `int(tile_w * 2)`
- Metodo: `on_zoom_changed(tile_w)` limpia cache

### Fallback
Si un sprite no existe, se usa renderizado geometrico (formas + colores).

---

## Overlay Nocturno

```python
if daylight_factor < 0.95:
    darkness = int((1.0 - daylight_factor) * 120)  # 0-120
    night_overlay = Surface(screen_size, SRCALPHA)
    night_overlay.fill((10, 10, 40, darkness))
    screen.blit(night_overlay, (0, 0))
```

- `daylight_factor`: 0.0 (noche profunda) a 1.0 (mediodia)
- Transicion sinusoidal suave
- Color del overlay: azul oscuro (10, 10, 40)
- Opacidad maxima: 120 (de 255)

---

## UIManager (`rendering/ui.py`)

### Paneles de Informacion

**Barra Superior** (32px):
- Tick actual, dia simulado, estacion
- Velocidad de simulacion (x0.1 a x200)
- Poblacion viva
- Hora del dia (HH:MM), indicador dia/noche
- Clima (precipitacion + temperatura)

**Panel de Individuo** (lateral derecho):
- ID, sexo, tribu, etapa vital
- Barras: hambre, sueno, sed, social, salud
- Temperatura corporal
- Personalidad (5 rasgos)
- Emociones (6 valores)
- Rasgos fisicos (4 valores)
- Rol actual, accion actual
- Enfermedades activas
- Inventario (herramientas, recursos, ropa)

**Panel de Edificio** (lateral derecho):
- Tipo, tribu, progreso/salud
- Barra "Comida almacenada: X / 300" (para STORAGE)
- Resumen de parcelas para FARM completado

**Panel de Animal** (lateral derecho):
- Nombre, categoria (presa/depredador/domestico), posicion, velocidad
- Valor comida, peligro, dano, piel
- Barra de salud, estado, biomas de habitat

**Panel de Comida** (lateral derecho):
- Tipo (cesta/seta/cosecha), posicion, valor nutricional con barra

**Panel de Recurso** (lateral derecho):
- Tipo (Madera/Piedra/Fibra/Arcilla/Piel), posicion, cantidad restante con barra

**Panel de Parcela** (lateral derecho):
- Tipo cultivo, etapa, progreso, suelo, agua, plagas (todo con barras)
- Posicion, huerto, tribu, ultimo cultivo

**Panel de Tile** (lateral derecho, fallback):
- Bioma, posicion, temperatura, agua, estado (quemado/inundado)
- Barras: fertilidad, peligro, recursos, nivel de agua

**Panel de Tribu** (resumen):
- Miembros, lider, roles
- Descubrimientos (agricultura, fuego, domesticacion)
- Diplomacia con otras tribus

### Log de Eventos (EventLog)
Max 500 entradas. Colores por categoria:
| Categoria | Color |
|-----------|-------|
| birth | Verde (100, 255, 100) |
| death | Rojo (255, 100, 100) |
| conflict | Naranja (255, 140, 80) |
| building | Marron (180, 140, 80) |
| agriculture | Verde claro (100, 200, 80) |
| catastrophe | Amarillo |
| revelation | Dorado |
| info | Gris (180, 180, 200) |

### Controles
| Tecla | Accion |
|-------|--------|
| WASD / Flechas | Mover camara |
| Scroll | Zoom |
| Click izquierdo | Seleccionar elemento (individuo/edificio/animal/comida/recurso/parcela/tile) |
| Click derecho/medio | Arrastrar mapa |
| Space | Pausar/reanudar |
| +/- | Cambiar velocidad |
| Tab | Mostrar/ocultar panel lateral |
| L | Mostrar/ocultar logs |
| Esc | Deseleccionar |
| Q/E | Siguiente/anterior individuo |

---

## Renderer (`rendering/renderer.py`)

Orquestador principal. Inicializa Pygame, crea sub-renderers, gestiona eventos.

```python
__init__(config)          # Pygame init, SpriteLoader, sub-renderers
handle_events() -> list   # Procesa eventos, retorna comandos
render(world, individuals, tribes, tick, season, speed, paused,
       buildings, daylight_factor, weather_info, crop_plots)
select_at(screen_pos, individuals, buildings, world, crop_plots)
    # Prioridad: Individual > Edificio > Animal > Comida > Recurso > Parcela > Tile
get_fps() -> float
cleanup()                 # pygame.quit()

# Metodos auxiliares de deteccion (internos)
_clear_all_selections()                          # Limpia todos los selected_* de UI
_get_building_at_screen_pos(pos, buildings)       # Coincidencia de tile
_get_animal_at_screen_pos(pos, world)             # Radio tile_w * 0.45
_get_food_at_screen_pos(pos, world)               # Radio tile_w * 0.45
_get_resource_at_screen_pos(pos, world)           # Radio tile_w * 0.45
_get_crop_plot_at_screen_pos(pos, crop_plots)     # Coincidencia de tile
_get_tile_at_screen_pos(pos, world) -> (Tile,x,y) # Fallback siempre retorna
```

### Configuracion de Pantalla
- Resolucion: 1280x720 (redimensionable con `RESIZABLE`)
- FPS objetivo: 60
- Color de fondo: (10, 10, 15) -- casi negro
