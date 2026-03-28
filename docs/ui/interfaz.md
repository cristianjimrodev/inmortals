# Interfaz de Usuario

## Vista Principal

- Vista **cenital (top-down)** con compresion Y (ratio 0.65 para efecto de profundidad)
- **NO isometrica** — los tiles son rectangulos horizontales, no rombos
- Pantalla: 1280x720 por defecto, redimensionable
- FPS objetivo: 60

### Orden de Renderizado
```
1. Tiles          → Terreno con color de bioma + tinte estacional + indicador de recursos
2. Objetos decor. → Arboles, arbustos, rocas (solo con zoom > 8px)
3. Comida         → Cestas de fruta, setas (sprites o fallback geometrico)
4. Edificios      → Sprites con fallback 3D (paralelogramo), ordenados por Y
5. Animales       → Presas y depredadores (sprites o triangulos coloreados)
6. Individuos     → Sprites animados direccionales, ordenados por Y
7. Overlay noche  → Tinte azul oscuro proporcional a (1 - daylight_factor)
8. UI             → Paneles, logs, controles superpuestos
```

---

## Controles

| Tecla | Accion |
|---|---|
| **WASD / Flechas** | Mover camara |
| **Scroll raton** | Zoom (0.1x a 5.0x) |
| **Click izquierdo** | Seleccionar elemento (individuo, edificio, animal, comida, recurso, parcela, tile) |
| **Click derecho / medio** | Arrastrar mapa |
| **Espacio** | Pausar / reanudar |
| **+/-** | Cambiar velocidad (max x200) |
| **Tab** | Mostrar/ocultar panel lateral |
| **L** | Mostrar/ocultar logs |
| **M** | Mostrar/ocultar minimapa |
| **Esc** | Deseleccionar |
| **Boton "Reiniciar"** | Nuevo seed, nuevo mapa, nuevas tribus |

---

## Velocidad de Simulacion

| Opcion | Multiplicador | Ticks/segundo |
|---|---|---|
| Pausa | x0.0 | 0 |
| Lenta | x0.5 | 5 |
| Normal | x1.0 | 10 |
| Rapida | x2.0 | 20 |
| Muy rapida | x5.0 | 50 |
| Ultra | x10.0 | 100 |
| Acelerada | x50.0 | 500 |
| Maxima | x100.0 | 1,000 |
| Turbo | x200.0 | 2,000 |

- Velocidad base (`base_tps`): 10.0 ticks/segundo real a x1
- Velocidad maxima: x200.0 (limite en `TimeSystem.set_speed()`)
- Velocidad inicial por defecto: **x10** (100 ticks/segundo)
- En pausa se puede inspeccionar todo sin avance de tiempo
- Maximo 200 ticks procesados por frame para mantener fluidez

---

## Paneles de Informacion

### Barra Superior
- Tick actual, dia simulado, estacion
- Velocidad actual
- Poblacion total
- **Hora del dia** (formato HH:MM)
- **Indicador dia/noche** (sol/luna)
- **Clima actual**: precipitacion + temperatura global

### Panel Individual (derecha, al seleccionar)
- **Identidad**: ID, sexo, tribu, etapa vital, progreso vital, posicion (x, y)
- **Salud**: barra de health (0-100)
- **Temperatura corporal**: valor en °C con indicador de zona segura
- **Necesidades basicas**: barras de color para hambre, sueno, sed, social, impulso reproductivo
- **Necesidades primordiales**: 6 barras con nombres (Equilibrio, Arraigo, etc.)
- **Elementos primordiales**: 10 valores PE[0]-PE[9]
- **Facultades**: 20 barras con nombres
- **Personalidad**: 5 rasgos (curiosidad, agresion, sociabilidad, coraje, industriosidad)
- **Emociones**: 6 barras (felicidad, miedo, ira, tristeza, curiosidad, contento)
- **Rol actual**: gatherer, builder, guardian, caretaker, farmer, crafter
- **Estado de duelo**: si aplica, nombre del fallecido y duracion restante
- **Enfermedades activas**: lista con nombre y duracion restante
- Para inmortales: estado de revelacion (revelado/oculto)

### Panel Edificio (derecha, al seleccionar edificio)
- Tipo, tribu propietaria, estado (en construccion/completado)
- Barra de progreso (si en construccion) con porcentaje
- Salud del edificio
- Para STORAGE: barra "Comida almacenada: X / 300"
- Para FARM completado: resumen de parcelas (etapas, suelo, agua, plagas)

### Panel Animal (derecha, al seleccionar animal)
- Nombre del animal, categoria coloreada (Presa=verde, Depredador=rojo, Domestico=azul)
- Posicion, velocidad, valor de comida, nivel de peligro, dano de ataque, rendimiento de piel
- Barra de salud
- Estado: Salvaje / Domestico (+ tribu) / Hibernando
- Biomas donde habita

### Panel Comida (derecha, al seleccionar comida)
- Tipo: Cesta de frutas (dorado), Seta (purpura), Cosecha (verde)
- Posicion
- Valor nutricional con barra visual

### Panel Recurso (derecha, al seleccionar recurso)
- Tipo de recurso en espanol (Madera, Piedra, Fibra, Arcilla, Piel) con color tematico
- Posicion
- Cantidad restante con barra visual

### Panel Parcela de Cultivo (derecha, al seleccionar parcela)
- Tipo de cultivo actual (Grano, Tuberculo, Fruta cultivada, o Ninguno)
- Etapa de crecimiento coloreada (Vacia/Sembrada/Creciendo/Madura)
- Posicion de la parcela y del huerto asociado, tribu
- Barras: progreso de crecimiento, calidad del suelo, nivel de agua, nivel de plagas
- Ultimo cultivo plantado (para rotacion)

### Panel Tile (derecha, al seleccionar terreno vacio)
- Nombre del bioma coloreado (Bosque templado, Selva tropical, etc.)
- Posicion (tile x, y)
- Temperatura efectiva del tile (con color indicador: frio=azul, templado=verde, caliente=naranja)
- Presencia de agua (Si/No)
- Estado especial: QUEMADO (rojo), INUNDADO (azul)
- Barras: fertilidad, peligro, recursos, nivel de agua (si aplica)

### Prioridad de Seleccion (click izquierdo)
Al hacer click, se busca en este orden y se selecciona el primer elemento encontrado:
1. **Individuo** — radio basado en sprite
2. **Edificio** — coincidencia de tile
3. **Animal** — radio de tile_w x 0.45
4. **Comida** (FoodItem) — radio de tile_w x 0.45
5. **Recurso** (ResourceNode) — radio de tile_w x 0.45
6. **Parcela** (CropPlot) — coincidencia de tile
7. **Tile** (terreno) — fallback, siempre selecciona algo

### Resumen de Tribus (superior derecha)
- Visible cuando no hay ningun elemento seleccionado
- Color, nombre y numero de miembros de cada tribu

### Logs de Eventos (inferior izquierda)
Ultimos 10 eventos con codificacion por color:

| Color | Categoria |
|---|---|
| Verde | Nacimientos |
| Rojo | Muertes |
| Amarillo | Catastrofes |
| Dorado | Revelaciones de inmortales |
| Marron | Construccion completada |
| Gris | Informacion general |

Capacidad: 200 entradas en buffer, se muestran las ultimas 10.

### Hints de Controles (inferior)
- Indicadores visuales de teclas disponibles

---

## Renderizado de Entidades

### Individuos
- **Sprites animados**: 3 direcciones (abajo/arriba/lateral) con flip horizontal
- 10 frames mortales, 11 frames inmortales, ciclo cada 6 ticks
- Escalados por etapa vital: Growth 0.4x, Maturation 0.7x, Fullness 1.0x, Decline 0.9x, Extinction 0.8x
- **Fallback geometrico**: mortales = circulo (cabeza) + triangulo (cuerpo), inmortales = diamante
- Barras de necesidades (hambre y sueno) visibles con zoom > 15px
- Indicador amarillo durante ejecucion de accion
- Label con ID visible con zoom > 40px
- Seleccion: circulo pulsante amarillo alrededor

### Edificios
- **Sprites** con fallback a efecto 3D (paralelogramo: cara frontal + techo + lateral derecha)
- En construccion: semi-transparente + lineas diagonales + barra de progreso verde
- Completados: colores base mezclados con color tribal (2/3 edificio + 1/3 tribu)
- Bordes oscuros, puerta visible con zoom > 15px
- Altura proporcional al tipo de edificio

### Comida y Recursos
- Cestas de fruta: sprite `cesta_frutas.png` o circulo naranja (fallback)
- Setas: sprite `seta.png` o circulo marron (fallback)
- Recursos: formas geometricas coloreadas (cuadrado=madera, rombo=piedra, triangulo=fibra, circulo=arcilla)

### Animales
- Presas: sprites o triangulos coloreados en direccion del heading
- Depredadores: triangulos mas grandes con borde rojo
- Hibernando: semi-transparentes

### Efectos Visuales
- Overlay nocturno: surface SRCALPHA azul oscuro (10, 10, 40, darkness) donde darkness = (1 - daylight_factor) * 120
- Hoguera: brillo naranja/amarillo en el tile
- Parcelas agricolas: colores por etapa (marron/verde claro/verde/dorado), overlay rojo para plagas, barra azul de agua
- Inmortales revelados: aura dorada pulsante

---

## Implementacion

- `src/rendering/renderer.py` — Renderer principal, orquesta todo el pipeline
- `src/rendering/camera.py` — Camara con zoom, pan, perspectiva Y-comprimida
- `src/rendering/sprite_loader.py` — SpriteLoader: carga desde `src/assets/`, cache por nivel de zoom, fallback geometrico
- `src/rendering/tiles.py` — Renderizado de terreno, edificios, cestas, objetos decorativos
- `src/rendering/sprites.py` — Renderizado de individuos (sprites animados + fallback)
- `src/rendering/ui.py` — UIManager: paneles, estadisticas, controles, logs

### Notas Tecnicas
- `camera.get_tile_screen_size()` retorna `tuple[float, float]` (tile_w, tile_h), NO un solo float
- Culling de tiles: solo renderiza los visibles via `camera.get_visible_bounds()`
- Culling de sprites y edificios: descarta entidades fuera de pantalla
- Ordenamiento por Y: edificios y sprites se dibujan de atras hacia adelante
- EventLog: deque con maxlen=200, categorias codificadas por color
