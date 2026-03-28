# IA y Sistema de Decisiones — Utility AI

> Fuente de verdad para el sistema de inteligencia artificial de INMORTALS.
> Implementacion: `src/systems/utility.py` (`UtilityEngine`) + `src/systems/ai.py` (`AISystem`)

---

## Arquitectura General

El sistema de IA usa **Utility AI**: cada tick evalua todas las acciones candidatas,
les asigna un puntaje de utilidad, y ejecuta la de mayor score.

```
Cada tick por individuo:
  1. Calcular EmotionalProfile (estado emocional normalizado)
  2. Calcular PersonalityProfile (pesos por categoria de accion)
  3. Ejecutar 15 scorers → genera lista de ActionCandidate(tipo, params, score)
  4. Post-procesar: penalizar candidatos en zonas de peligro
  5. Añadir ruido aleatorio (±3.0) para variedad
  6. Elegir candidato con mayor score → decision dict | None (idle)
```

**Diferencia clave vs cadena if-else:** no hay prioridades fijas. La personalidad
y las emociones determinan dinamicamente que accion es mas valiosa en cada momento.
Un individuo industrioso priorizara construir, uno curioso priorizara explorar,
uno sociable priorizara interactuar — sin un orden estricto codificado.

---

## Scorers (15 funciones de puntuacion)

Cada scorer genera una lista de `ActionCandidate` con su puntaje:

### Supervivencia

| Scorer | Score maximo | Descripcion |
|--------|-------------|-------------|
| `score_eat` | ~100 | Comer: almacen, comida mapa, cazar, memoria, vagabundeo buscando |
| `score_drink` | ~100 | Beber: agua natural o pozo |
| `score_sleep` | ~100 | Dormir: refugio, punto reunion, o suelo |

**Curva de urgencia (exponencial):**
```python
urgency = (1.0 - value / comfort) ^ 2.5   # 0-1.0
# value=100 → 0.0, value=50 → 0.06, value=20 → 0.46, value=10 → 0.70, value=0 → 1.0
```

**Descuento por distancia (hiperbolico):**
```python
discount = 1.0 / (1.0 + dist / max_useful * 3.0)
# dist=0 → 1.0, dist=5 → 0.67, dist=15 → 0.40, dist=30 → 0.25
```

**Prioridad de busqueda de comida:**
1. Almacen tribal (bonus x1.2 por inmediatez)
2. Comida visible en mapa (radio 30-200 segun hambre)
3. Caza de animal (x0.7 base, + bonus por SKILL_HUNTING)
4. Memoria de comida (x0.6, ir a ubicacion recordada)
5. Vagabundeo buscando (x0.7, si no hay nada visible)

### Social

| Scorer | Score maximo | Descripcion |
|--------|-------------|-------------|
| `score_social` | ~26 | Social espontaneo + por necesidad. Inter-tribal bonus x1.3-2.0 |

La urgencia social combina dos fuentes:
- **Por necesidad:** curva exponencial de NEED_SOCIAL (x0.6 porque no mata)
- **Espontanea:** proximidad + sociabilidad (0-25% base)

Inter-tribal recibe bonus de curiosidad: `cross_bonus = 1.3 + curiosity * 0.7`

### Productividad

| Scorer | Score maximo | Descripcion |
|--------|-------------|-------------|
| `score_build` | ~49 | Construccion: edificios incompletos o nuevos necesarios |
| `score_farm` | ~45 | Agricultura: cosechar > plagas > regar > sembrar |
| `score_craft` | ~50 | Crafting: hoguera > herramienta > ropa > recolectar recursos |
| `score_skill_activity` | ~15 | Actividad por mejor habilidad (recolectar/cazar) |

Requisitos comunes: etapa Maduracion/Plenitud, necesidades > 45.
Roles (farmer/crafter) aplican bonus x1.5.

### Combate y proteccion

| Scorer | Score maximo | Descripcion |
|--------|-------------|-------------|
| `score_protect` | ~67 | Proteger companeros vulnerables o atacar en furia |
| `score_danger_avoidance` | ~40 | Huir de enemigos hostiles (relacion < -50) |

### Reproduccion

| Scorer | Score maximo | Descripcion |
|--------|-------------|-------------|
| `score_reproduce` | ~50 | Buscar pareja si NEED_REPRO > umbral |

Umbral modulado: `threshold = repro_threshold * (1.0 - sociability * 0.2)`

### Comportamiento contextual

| Scorer | Score maximo | Descripcion |
|--------|-------------|-------------|
| `score_flee` | ~85 | Huida en panico al refugio (solo si panicking) |
| `score_childcare` | ~91 | Cuidado parental: alimentar bebe, acercarse, llevar a refugio |
| `score_night_behavior` | ~35 | Ritmo circadiano: dormir de noche, volver al campamento al anochecer |
| `score_mourning` | ~15 | Duelo: idle + buscar compania |
| `score_return_to_camp` | ~65 | Volver si esta fuera del radio tribal |

### Fallbacks

| Scorer | Score maximo | Descripcion |
|--------|-------------|-------------|
| `score_explore` | ~116 | Vagabundeo: base baja (~18) pero muy alta para curiosos+felices |
| `score_idle` | ~9 | Quedarse quieto: score mas bajo, solo si necesidades > 55 |

---

## EmotionalProfile

Calculado una vez por tick. Normaliza las 6 emociones a [-1, +1] y detecta
estados combinados:

| Estado | Condicion | Efectos en scores |
|--------|-----------|-------------------|
| Panico | fear > 70 AND happiness < 35 | score_flee activo, speed x1.25, wander_radius x0.3 |
| Furia | anger > 70 AND fear < 40 | score_protect x1.8, speed x1.2 |
| Depresion | sadness > 70 AND happiness < 35 AND contentment < 40 | Todo x0.2-0.3, idle x2.0, speed x0.7 |
| Euforia | curiosity > 70 AND happiness > 65 | score_explore x3.0, speed x1.1, wander_radius x2.5 |
| Coraje desesperado | fear > 60 AND anger > 60 | score_protect x1.5 si valiente |
| Apatia | Todas 40-60 | explore x0.7, idle x1.3 |

**Modulacion continua (gradiente, no binaria):**
- Miedo alto reduce score de comer y explorar (x0.6)
- Depresion reduce motivacion para todo excepto idle y social
- Contentment alto reduce social y construccion
- Curiosidad alta amplifica exploracion continuamente

---

## PersonalityProfile

Pesos fijos por categoria de accion, derivados de personalidad:

| Peso | Formula | Rango |
|------|---------|-------|
| `w_survival` | `1.0 + (1 - courage) * 0.3` | 1.0 - 1.3 |
| `w_social` | `0.7 + sociability * 0.6` | 0.7 - 1.3 |
| `w_build` | `0.6 + industriousness * 0.8` | 0.6 - 1.4 |
| `w_farm` | `0.6 + industriousness * 0.6` | 0.6 - 1.2 |
| `w_craft` | `0.6 + industriousness * 0.5 + curiosity * 0.3` | 0.6 - 1.4 |
| `w_explore` | `0.5 + curiosity * 1.0` | 0.5 - 1.5 |
| `w_protect` | `0.5 + courage * 0.7 + aggression * 0.3` | 0.5 - 1.5 |
| `w_reproduce` | `0.8 + sociability * 0.4` | 0.8 - 1.2 |

**Ejemplo:** Un individuo con curiosidad=95 tiene w_explore=1.45, lo que hace que
su score de explorar sea ~26 vs ~12 de un individuo con curiosidad=50. Con
euforia exploradora activa, puede llegar a ~116, dominando completamente.

---

## Memoria Integrada en Decisiones

### Comida recordada

Si no hay comida visible pero hay `food_memory`, se genera un candidato
"wander hacia ubicacion recordada" con score = urgencia_hambre * 0.6 * descuento_distancia.

### Zonas de peligro (post-procesamiento)

Todos los candidatos que llevan a zonas de `danger_memory` (radio 5 tiles)
reciben penalizacion proporcional a la cercania:

```python
for candidato in candidatos:
    if destino_cerca_de_peligro:
        penalty = 1.0 - (dist_sq / 25.0)
        candidato.score *= max(0.2, 1.0 - penalty * 0.6)
```

---

## Ritmo Circadiano

De noche (time_of_day < 0.20 o > 0.80):
- Bonus al score de dormir: hasta +35 puntos (modulado por cansancio y coraje)
- Individuos valientes ignoran mas la noche

Al anochecer (0.70-0.80):
- Tendencia a volver al campamento (+15 puntos)

---

## IA de Bebes (GROWTH)

Bebes con cuidador asignado usan IA simplificada (sin Utility):
1. Dormir si sueno < 55
2. Recoger comida si hambre < 50 y hay comida a < 1.2 tiles
3. Seguir al cuidador si distancia > 1.5 tiles
4. 70% quedarse quieto, 30% vagar ligeramente

---

## Ruido y Variedad

Se añade ruido gaussiano (σ=3.0) a todos los scores antes de elegir.
Esto garantiza que individuos en situaciones similares no hagan exactamente
lo mismo, creando comportamiento natural y variado.

---

## Tipos de Decision (dict)

| type | Campos adicionales | Descripcion |
|------|-------------------|-------------|
| `move_to_food` | food_item | Moverse a comida y recogerla |
| `hunt_animal` | animal | Moverse a animal y cazarlo |
| `move_to_storage` | storage | Ir al almacen tribal |
| `withdraw_food` | storage | Retirar comida del almacen |
| `move_to_water` | target_x, target_y | Ir a fuente de agua |
| `drink_water` | source ("tile"/"well") | Beber agua |
| `move_to_shelter` | target_pos | Ir a edificio de descanso |
| `sleep` | building_pos | Dormir en edificio o suelo (None) |
| `move_to_tribe` | - | Volver al centro tribal |
| `wander` | dx, dy, radius_mult | Vagabundeo exploratorio |
| `work_on_building` | target_pos | Trabajar en edificio incompleto |
| `start_building` | building_type, pos | Iniciar nueva construccion |
| `protect` | target, threat | Proteger companero de amenaza |
| `follow_caretaker` | target_x, target_y | Bebe sigue al cuidador |
| `farm_*` | plot, crop_type | Tarea agricola |
| `craft_tool` | tool_type | Fabricar herramienta |
| `craft_clothing` | clothing_type | Fabricar vestimenta |
| `gather_resource` | node | Recolectar recurso |
| `refuel_campfire` | - | Reabastecer hoguera |
| `move_to_campfire` | target_x, target_y | Ir a la hoguera |
| `seek_mate` | candidates | Buscar pareja reproductiva |
| `interact` | target | Interaccion social directa |
| `move_to_individual` | target | Acercarse a otro individuo |
| `move_to_baby` | target_x, target_y | Cuidador va hacia bebe |

---

## Integracion con Otros Sistemas

| Sistema | Acceso | Momento |
|---------|--------|---------|
| ActionSystem | `AISystem._actions` | `__init__` |
| NeedsSystem | `AISystem._needs` | `__init__` |
| BuildingSystem | `AISystem._building` | `__init__` |
| EmotionSystem | `AISystem._emotions` | `__init__` |
| AgricultureSystem | `AISystem._agriculture` | Post-creacion en `simulation.py` |
| CraftingSystem | `AISystem._crafting` | Post-creacion en `simulation.py` |
| UtilityEngine | `AISystem._utility` | `__init__` |

---

## Debug / Inspeccion

```python
ai_system.enable_debug(True)
# Despues de un tick:
ctx = ai_system.get_decision_context(individual.id)
# ctx.candidates_summary: [(action, score, category), ...] top 8
# ctx.chosen_action, ctx.chosen_score, ctx.chosen_category
# ctx.emotional_state: "normal"/"panic"/"rage"/"depression"/"euphoria"/"apathy"
# ctx.personality_weights: {"survival": 1.15, "social": 0.94, ...}
```

---

## Notas de Implementacion

- Decisiones se aplican en `AISystem.apply_decision()` (en ai.py, no utility.py)
- `_wander()` y `_move_towards()` siguen en ai.py (usados por simulation.py)
- Busy actions: -1 (dormir), -2 (construir), -3 (agricultura), -4 (crafting), -5 (socializar)
- Socializacion (-5) es la unica busy action interrumpible por supervivencia urgente
- Comida compartida con bebe: si cuidador recoge comida y bebe a <= 3 tiles,
  ambos reciben 60% del valor

---

## Archivos Relevantes

| Archivo | Contenido |
|---------|-----------|
| `src/systems/utility.py` | UtilityEngine, 15 scorers, EmotionalProfile, PersonalityProfile |
| `src/systems/ai.py` | AISystem: decide() delegado, apply_decision(), movimiento |
| `src/systems/emotions.py` | EmotionSystem: decay, eventos |
| `src/systems/memory.py` | MemorySystem: comida, peligro, spots seguros |
| `src/core/config.py` | SimConfig, constantes |
