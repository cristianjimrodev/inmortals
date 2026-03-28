# INMORTALS — Indice de Documentacion

Simulacion de civilizacion en tiempo real con 3 tribus humanoides de 5 individuos cada una.
Cada tribu contiene 1 inmortal oculto. Python + Pygame, vista cenital con perspectiva Y-comprimida.

---

## Mundo

| Archivo | Contenido |
|---|---|
| [mundo/biomas_y_mapa.md](mundo/biomas_y_mapa.md) | Mapa 200x200, 10 biomas, generacion procedural, tiles, recursos visibles |
| [mundo/clima_y_estaciones.md](mundo/clima_y_estaciones.md) | 4 estaciones, ciclo dia/noche, sistema climatico, temperatura ambiental, agua |
| [mundo/catastrofes.md](mundo/catastrofes.md) | 7 tipos de catastrofes, efectos, dano a edificios, generacion |
| [mundo/recursos_y_agua.md](mundo/recursos_y_agua.md) | 5 tipos de recursos recolectables, comida (cestas/setas), spawn, fuentes de agua |

## Individuos

| Archivo | Contenido |
|---|---|
| [individuos/genetica_y_elementos.md](individuos/genetica_y_elementos.md) | 8 rasgos geneticos, herencia, mutacion, modificadores de bioma |
| [individuos/facultades.md](individuos/facultades.md) | 6 habilidades dinamicas, techos individuales, recuperacion, decay por edad |
| [individuos/personalidad_y_fisico.md](individuos/personalidad_y_fisico.md) | 5 rasgos de personalidad, 4 rasgos fisicos, PersonalityProfile, pesos por categoria |
| [individuos/necesidades.md](individuos/necesidades.md) | 5 necesidades reales, decaimiento per-individuo, temperatura, salud |
| [individuos/emociones.md](individuos/emociones.md) | 6 emociones dinamicas, eventos, combos emergentes, EmotionalProfile, modulacion Utility AI |
| [individuos/memoria.md](individuos/memoria.md) | Memoria de comida/peligro/spots seguros/individuos de confianza |
| [individuos/salud_y_temperatura.md](individuos/salud_y_temperatura.md) | Salud, temperatura corporal, termorregulacion, enfermedades, contagio |
| [individuos/ciclo_de_vida.md](individuos/ciclo_de_vida.md) | 5 etapas vitales, envejecimiento, modificadores por etapa, causas de muerte |

## Comportamiento

| Archivo | Contenido |
|---|---|
| [comportamiento/ia_y_decisiones.md](comportamiento/ia_y_decisiones.md) | Utility AI: 15 scorers, EmotionalProfile, PersonalityProfile, puntuacion de candidatos |
| [comportamiento/acciones.md](comportamiento/acciones.md) | 6 habilidades concretas, crecimiento por practica, ensenanza social, techos geneticos |
| [comportamiento/movimiento.md](comportamiento/movimiento.md) | Velocidad, pull tribal elastico, wander, penalizacion por distancia |
| [comportamiento/cuidado_parental.md](comportamiento/cuidado_parental.md) | Sistema cuidador-bebe, comida compartida, independizacion |

## Sociedad

| Archivo | Contenido |
|---|---|
| [sociedad/tribus_y_cultura.md](sociedad/tribus_y_cultura.md) | Tribus, metricas culturales, proto-lenguaje, rituales, creencias, educacion |
| [sociedad/social_y_conflictos.md](sociedad/social_y_conflictos.md) | Interacciones, conflictos, combate, reproduccion, duelo, proteccion tribal |
| [sociedad/liderazgo_y_roles.md](sociedad/liderazgo_y_roles.md) | Lider emergente, 6 roles funcionales, desorganizacion |
| [sociedad/diplomacia.md](sociedad/diplomacia.md) | Relaciones inter-tribales, alianza/guerra/neutral, comercio |
| [sociedad/construccion.md](sociedad/construccion.md) | 8 tipos de edificios, prioridades de aldea, proceso de construccion |
| [sociedad/agricultura.md](sociedad/agricultura.md) | Descubrimiento, 3 cultivos, suelo, plagas, rotacion, cosecha |
| [sociedad/animales.md](sociedad/animales.md) | 3 presas cazables, 2 depredadores, domesticacion, ecologia |
| [sociedad/almacenamiento.md](sociedad/almacenamiento.md) | Edificio STORAGE, depositar/retirar comida, prioridad en IA |
| [sociedad/inmortales.md](sociedad/inmortales.md) | 1 por tribu, reglas de inmortalidad, revelacion, impacto cultural |

## Tecnico

| Archivo | Contenido |
|---|---|
| [tecnico/arquitectura.md](tecnico/arquitectura.md) | Patron ECS, flujo de tick, diagrama, main loop |
| [tecnico/entidades.md](tecnico/entidades.md) | Clases Individual, Immortal, Tribe, GeneticSystem (todos los campos) |
| [tecnico/sistemas.md](tecnico/sistemas.md) | API de todos los sistemas (firmas y responsabilidades) |
| [tecnico/renderizado.md](tecnico/renderizado.md) | Pipeline de renderizado, camara, sprites, tiles, UI, overlay nocturno |
| [tecnico/persistencia.md](tecnico/persistencia.md) | Formato JSON, autoguardado, offline catchup, retrocompatibilidad |
| [tecnico/rendimiento.md](tecnico/rendimiento.md) | Optimizaciones, lazy updates, culling, escalabilidad |
| [tecnico/configuracion.md](tecnico/configuracion.md) | SimConfig completo, enums, constantes, todas las variables |

## Interfaz

| Archivo | Contenido |
|---|---|
| [ui/interfaz.md](ui/interfaz.md) | Paneles, logs, controles, velocidad, renderizado de entidades |

---

## Principio Clave

Cada tema se documenta en **un solo archivo**. Diseno, formulas matematicas y API se fusionan en el mismo archivo tematico, eliminando duplicacion entre documentos.
