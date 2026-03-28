"""Configuración global, enums y constantes de la simulación INMORTALS."""

from dataclasses import dataclass, field
from enum import Enum, IntEnum
import numpy as np


class Sex(Enum):
    MALE = "M"
    FEMALE = "F"
    ASEXUAL = "A"


class LifeStage(IntEnum):
    GROWTH = 0        # 0% - 20%
    MATURATION = 1    # 20% - 40%
    FULLNESS = 2      # 40% - 65%
    DECLINE = 3       # 65% - 85%
    EXTINCTION = 4    # 85% - 100%


# Umbrales de progreso vital para cada etapa
LIFE_STAGE_THRESHOLDS = {
    LifeStage.GROWTH: (0.0, 0.2),
    LifeStage.MATURATION: (0.2, 0.4),
    LifeStage.FULLNESS: (0.4, 0.65),
    LifeStage.DECLINE: (0.65, 0.85),
    LifeStage.EXTINCTION: (0.85, 1.0),
}


class Biome(IntEnum):
    FOREST = 0
    JUNGLE = 1
    DESERT = 2
    TUNDRA = 3
    PRAIRIE = 4
    MOUNTAIN = 5
    COAST = 6
    SWAMP = 7
    RIVER = 8
    VOLCANIC = 9


BIOME_NAMES = {
    Biome.FOREST: "Bosque templado",
    Biome.JUNGLE: "Selva tropical",
    Biome.DESERT: "Desierto",
    Biome.TUNDRA: "Tundra",
    Biome.PRAIRIE: "Pradera",
    Biome.MOUNTAIN: "Montaña",
    Biome.COAST: "Costa",
    Biome.SWAMP: "Pantano",
    Biome.RIVER: "Río/Lago",
    Biome.VOLCANIC: "Volcánico",
}

# Colores RGB para cada bioma (renderizado)
BIOME_COLORS = {
    Biome.FOREST: (34, 139, 34),
    Biome.JUNGLE: (0, 100, 0),
    Biome.DESERT: (210, 180, 100),
    Biome.TUNDRA: (200, 220, 240),
    Biome.PRAIRIE: (124, 185, 50),
    Biome.MOUNTAIN: (139, 137, 137),
    Biome.COAST: (194, 178, 128),
    Biome.SWAMP: (70, 90, 60),
    Biome.RIVER: (65, 105, 225),
    Biome.VOLCANIC: (80, 30, 20),
}

# Modificadores de velocidad de movimiento por bioma
BIOME_SPEED_MODIFIER = {
    Biome.FOREST: 0.8,
    Biome.JUNGLE: 0.6,
    Biome.DESERT: 0.7,
    Biome.TUNDRA: 0.6,
    Biome.PRAIRIE: 1.2,
    Biome.MOUNTAIN: 0.4,
    Biome.COAST: 1.0,
    Biome.SWAMP: 0.5,
    Biome.RIVER: 0.3,
    Biome.VOLCANIC: 0.3,
}

# Fertilidad base por bioma (0-100)
BIOME_BASE_FERTILITY = {
    Biome.FOREST: 70,
    Biome.JUNGLE: 85,
    Biome.DESERT: 10,
    Biome.TUNDRA: 15,
    Biome.PRAIRIE: 60,
    Biome.MOUNTAIN: 20,
    Biome.COAST: 40,
    Biome.SWAMP: 50,
    Biome.RIVER: 75,
    Biome.VOLCANIC: 5,
}

# Peligrosidad base por bioma (0-100)
BIOME_BASE_DANGER = {
    Biome.FOREST: 20,
    Biome.JUNGLE: 50,
    Biome.DESERT: 40,
    Biome.TUNDRA: 45,
    Biome.PRAIRIE: 10,
    Biome.MOUNTAIN: 55,
    Biome.COAST: 15,
    Biome.SWAMP: 35,
    Biome.RIVER: 10,
    Biome.VOLCANIC: 80,
}


class Season(IntEnum):
    SPRING = 0
    SUMMER = 1
    AUTUMN = 2
    WINTER = 3


SEASON_NAMES = {
    Season.SPRING: "Primavera",
    Season.SUMMER: "Verano",
    Season.AUTUMN: "Otoño",
    Season.WINTER: "Invierno",
}

# Modificadores estacionales sobre fertilidad del terreno
SEASON_FERTILITY_MOD = {
    Season.SPRING: 1.3,
    Season.SUMMER: 1.1,
    Season.AUTUMN: 0.8,
    Season.WINTER: 0.5,
}

# Intensidad del efecto ambiental en herencia genética por estación
SEASON_ENV_INTENSITY = {
    Season.SPRING: 0.8,
    Season.SUMMER: 1.0,
    Season.AUTUMN: 0.8,
    Season.WINTER: 1.5,  # Invierno = más presión selectiva
}


class CatastropheType(Enum):
    DROUGHT = "drought"
    FLOOD = "flood"
    EARTHQUAKE = "earthquake"
    ERUPTION = "eruption"
    STORM = "storm"
    PLAGUE = "plague"
    WILDFIRE = "wildfire"


class Precipitation(IntEnum):
    """Tipo de precipitación climática."""
    NONE = 0
    LIGHT_RAIN = 1
    HEAVY_RAIN = 2
    SNOW = 3


# Temperatura base por bioma (grados Celsius)
BIOME_BASE_TEMPERATURE = {
    Biome.FOREST: 18.0,
    Biome.JUNGLE: 30.0,
    Biome.DESERT: 38.0,
    Biome.TUNDRA: -5.0,
    Biome.PRAIRIE: 20.0,
    Biome.MOUNTAIN: 5.0,
    Biome.COAST: 22.0,
    Biome.SWAMP: 25.0,
    Biome.RIVER: 18.0,
    Biome.VOLCANIC: 35.0,
}

# Biomas que proveen agua potable
WATER_BIOMES = {Biome.RIVER, Biome.COAST, Biome.SWAMP}

# Modificador de temperatura por estación (grados Celsius)
SEASON_TEMPERATURE_MOD = {
    Season.SPRING: 0.0,
    Season.SUMMER: 8.0,
    Season.AUTUMN: -3.0,
    Season.WINTER: -10.0,
}

# Roles emergentes (constantes de string)
ROLE_GATHERER = "gatherer"
ROLE_BUILDER = "builder"
ROLE_GUARDIAN = "guardian"
ROLE_CARETAKER = "caretaker"
ROLE_FARMER = "farmer"
ROLE_CRAFTER = "crafter"
ROLE_HUNTER = "hunter"
ROLE_TEACHER = "teacher"


class AnimalCategory(IntEnum):
    """Categoría de animal."""
    PREY = 0
    PREDATOR = 1
    DOMESTIC = 2


class AnimalType(IntEnum):
    """Tipos de animales."""
    CONEJO = 0
    CIERVO = 1
    JABALI = 2
    LOBO = 3
    OSO = 4
    # Domésticos
    CONEJO_DOMESTICO = 10
    CIERVO_DOMESTICO = 11
    LOBO_DOMESTICO = 12


# Definiciones de animales
ANIMAL_DEFS = {
    AnimalType.CONEJO: {
        "name": "Conejo",
        "category": AnimalCategory.PREY,
        "hunger_value": 25.0,
        "speed": 0.06,
        "spawn_biomes": {Biome.FOREST, Biome.PRAIRIE, Biome.JUNGLE},
        "color_fallback": (180, 150, 100),
        "wander_radius": 4.0,
        "danger_level": 0,
        "attack_damage": 0,
        "attack_range": 0,
        "detection_radius": 8.0,
        "pack_size": 1,
        "health": 20.0,
        "hide_yield": 1,
        "seasonal_activity": {Season.SPRING: 1.3, Season.SUMMER: 1.0, Season.AUTUMN: 0.8, Season.WINTER: 0.5},
        "hibernates": False,
    },
    AnimalType.CIERVO: {
        "name": "Ciervo",
        "category": AnimalCategory.PREY,
        "hunger_value": 55.0,
        "speed": 0.04,
        "spawn_biomes": {Biome.FOREST, Biome.PRAIRIE, Biome.SWAMP},
        "color_fallback": (140, 100, 60),
        "wander_radius": 6.0,
        "danger_level": 0,
        "attack_damage": 0,
        "attack_range": 0,
        "detection_radius": 10.0,
        "pack_size": 2,
        "health": 40.0,
        "hide_yield": 2,
        "seasonal_activity": {Season.SPRING: 1.2, Season.SUMMER: 1.0, Season.AUTUMN: 0.7, Season.WINTER: 0.4},
        "hibernates": False,
    },
    AnimalType.JABALI: {
        "name": "Jabalí",
        "category": AnimalCategory.PREY,
        "hunger_value": 80.0,
        "speed": 0.03,
        "spawn_biomes": {Biome.FOREST, Biome.JUNGLE, Biome.SWAMP},
        "color_fallback": (80, 60, 40),
        "wander_radius": 5.0,
        "danger_level": 10,
        "attack_damage": 5,
        "attack_range": 1.2,
        "detection_radius": 6.0,
        "pack_size": 1,
        "health": 60.0,
        "hide_yield": 2,
        "seasonal_activity": {Season.SPRING: 1.0, Season.SUMMER: 1.0, Season.AUTUMN: 1.2, Season.WINTER: 0.6},
        "hibernates": False,
    },
    AnimalType.LOBO: {
        "name": "Lobo",
        "category": AnimalCategory.PREDATOR,
        "hunger_value": 0.0,
        "speed": 0.07,
        "spawn_biomes": {Biome.FOREST, Biome.TUNDRA, Biome.MOUNTAIN},
        "color_fallback": (100, 100, 110),
        "wander_radius": 8.0,
        "danger_level": 40,
        "attack_damage": 12,
        "attack_range": 1.5,
        "detection_radius": 12.0,
        "pack_size": 3,
        "health": 50.0,
        "hide_yield": 1,
        "seasonal_activity": {Season.SPRING: 1.0, Season.SUMMER: 0.8, Season.AUTUMN: 1.2, Season.WINTER: 1.3},
        "hibernates": False,
    },
    AnimalType.OSO: {
        "name": "Oso",
        "category": AnimalCategory.PREDATOR,
        "hunger_value": 0.0,
        "speed": 0.035,
        "spawn_biomes": {Biome.FOREST, Biome.MOUNTAIN},
        "color_fallback": (90, 70, 50),
        "wander_radius": 7.0,
        "danger_level": 70,
        "attack_damage": 25,
        "attack_range": 1.8,
        "detection_radius": 8.0,
        "pack_size": 1,
        "health": 100.0,
        "hide_yield": 3,
        "seasonal_activity": {Season.SPRING: 1.2, Season.SUMMER: 1.0, Season.AUTUMN: 1.3, Season.WINTER: 0.0},
        "hibernates": True,
    },
    AnimalType.CONEJO_DOMESTICO: {
        "name": "Conejo doméstico",
        "category": AnimalCategory.DOMESTIC,
        "hunger_value": 25.0,
        "speed": 0.03,
        "spawn_biomes": set(),
        "color_fallback": (200, 180, 140),
        "wander_radius": 3.0,
        "danger_level": 0,
        "attack_damage": 0,
        "attack_range": 0,
        "detection_radius": 4.0,
        "pack_size": 1,
        "health": 20.0,
        "hide_yield": 1,
        "seasonal_activity": {Season.SPRING: 1.0, Season.SUMMER: 1.0, Season.AUTUMN: 1.0, Season.WINTER: 1.0},
        "hibernates": False,
    },
    AnimalType.CIERVO_DOMESTICO: {
        "name": "Ciervo doméstico",
        "category": AnimalCategory.DOMESTIC,
        "hunger_value": 55.0,
        "speed": 0.02,
        "spawn_biomes": set(),
        "color_fallback": (170, 140, 90),
        "wander_radius": 4.0,
        "danger_level": 0,
        "attack_damage": 0,
        "attack_range": 0,
        "detection_radius": 6.0,
        "pack_size": 1,
        "health": 40.0,
        "hide_yield": 2,
        "seasonal_activity": {Season.SPRING: 1.0, Season.SUMMER: 1.0, Season.AUTUMN: 1.0, Season.WINTER: 1.0},
        "hibernates": False,
    },
    AnimalType.LOBO_DOMESTICO: {
        "name": "Lobo doméstico",
        "category": AnimalCategory.DOMESTIC,
        "hunger_value": 0.0,
        "speed": 0.05,
        "spawn_biomes": set(),
        "color_fallback": (130, 130, 140),
        "wander_radius": 5.0,
        "danger_level": 20,
        "attack_damage": 8,
        "attack_range": 1.5,
        "detection_radius": 14.0,
        "pack_size": 1,
        "health": 45.0,
        "hide_yield": 1,
        "seasonal_activity": {Season.SPRING: 1.0, Season.SUMMER: 1.0, Season.AUTUMN: 1.0, Season.WINTER: 1.0},
        "hibernates": False,
    },
}


class ResourceType(IntEnum):
    """Tipos de recursos recolectables en el mapa."""
    WOOD = 0
    STONE = 1
    FIBER = 2
    CLAY = 3
    HIDE = 4  # No spawna: se obtiene al cazar


class ToolType(IntEnum):
    """Tipos de herramientas fabricables."""
    STONE_AXE = 0
    SPEAR = 1
    GATHERING_BASKET = 2
    STONE_KNIFE = 3


class ClothingType(IntEnum):
    """Tipos de vestimenta."""
    BASIC_GARMENT = 0


# Biomas de spawn para cada recurso (HIDE no spawna, se obtiene al cazar)
RESOURCE_SPAWN_BIOMES = {
    ResourceType.WOOD: {Biome.FOREST, Biome.JUNGLE},
    ResourceType.STONE: {Biome.MOUNTAIN, Biome.PRAIRIE},
    ResourceType.FIBER: {Biome.PRAIRIE, Biome.SWAMP},
    ResourceType.CLAY: {Biome.RIVER, Biome.COAST},
}

# Colores de fallback para renderizado de recursos
RESOURCE_COLORS = {
    ResourceType.WOOD: (139, 90, 43),
    ResourceType.STONE: (160, 160, 160),
    ResourceType.FIBER: (180, 200, 100),
    ResourceType.CLAY: (190, 130, 80),
    ResourceType.HIDE: (150, 120, 80),
}

# Nombres de recursos
RESOURCE_NAMES = {
    ResourceType.WOOD: "Madera",
    ResourceType.STONE: "Piedra",
    ResourceType.FIBER: "Fibra",
    ResourceType.CLAY: "Arcilla",
    ResourceType.HIDE: "Piel",
}

# Recetas de herramientas: {ToolType: {"resources": {ResourceType: cantidad}, "min_faculty_avg": float, "durability": float, "craft_ticks": int}}
TOOL_RECIPES = {
    ToolType.STONE_AXE: {
        "name": "Hacha de piedra",
        "resources": {ResourceType.STONE: 2, ResourceType.WOOD: 1},
        "min_faculty_avg": 15.0,
        "durability": 150.0,
        "craft_ticks": 30,
    },
    ToolType.SPEAR: {
        "name": "Lanza",
        "resources": {ResourceType.WOOD: 2, ResourceType.STONE: 1},
        "min_faculty_avg": 18.0,
        "durability": 120.0,
        "craft_ticks": 35,
    },
    ToolType.GATHERING_BASKET: {
        "name": "Cesta de recolección",
        "resources": {ResourceType.FIBER: 3},
        "min_faculty_avg": 12.0,
        "durability": 80.0,
        "craft_ticks": 20,
    },
    ToolType.STONE_KNIFE: {
        "name": "Cuchillo de piedra",
        "resources": {ResourceType.STONE: 2},
        "min_faculty_avg": 20.0,
        "durability": 100.0,
        "craft_ticks": 25,
    },
}

# Receta de vestimenta
CLOTHING_RECIPES = {
    ClothingType.BASIC_GARMENT: {
        "name": "Vestimenta básica",
        "resources": {ResourceType.HIDE: 2, ResourceType.FIBER: 1},
        "requires_tool": ToolType.STONE_KNIFE,
        "min_faculty_avg": 18.0,
        "durability": 200.0,
        "craft_ticks": 40,
        "temp_resistance": 3.0,
    },
}


class CropType(IntEnum):
    """Tipos de cultivo para el sistema de agricultura."""
    GRANO = 0
    TUBERCULO = 1
    FRUTA_CULTIVADA = 2


class CropStage(IntEnum):
    """Etapas de crecimiento de un cultivo."""
    EMPTY = 0
    SEEDED = 1
    GROWING = 2
    MATURE = 3


# Definiciones de cultivos: nombre, valor de hambre al cosechar, ticks de crecimiento
CROP_DEFS = {
    CropType.GRANO: {
        "name": "Grano",
        "hunger_value": 50.0,
        "growth_ticks": 60000,
    },
    CropType.TUBERCULO: {
        "name": "Tubérculo",
        "hunger_value": 40.0,
        "growth_ticks": 40000,
    },
    CropType.FRUTA_CULTIVADA: {
        "name": "Fruta cultivada",
        "hunger_value": 60.0,
        "growth_ticks": 80000,
    },
}


# Modificadores por etapa vital
STAGE_MODIFIERS = {
    LifeStage.GROWTH: {
        "skill_growth_rate": 1.5,
        "skill_decay_rate": 0.1,
        "max_skill_cap": 40.0,
        "need_decay_multiplier": 0.6,
        "can_reproduce": False,
        "movement_speed": 0.6,
        # Retro-compat aliases
        "faculty_growth_rate": 1.5,
        "faculty_decay_rate": 0.1,
        "max_faculty_cap": 40.0,
    },
    LifeStage.MATURATION: {
        "skill_growth_rate": 1.3,
        "skill_decay_rate": 0.2,
        "max_skill_cap": 70.0,
        "need_decay_multiplier": 0.9,
        "can_reproduce": False,
        "movement_speed": 0.9,
        "faculty_growth_rate": 1.3,
        "faculty_decay_rate": 0.2,
        "max_faculty_cap": 70.0,
    },
    LifeStage.FULLNESS: {
        "skill_growth_rate": 1.0,
        "skill_decay_rate": 0.4,
        "max_skill_cap": 100.0,
        "need_decay_multiplier": 1.0,
        "can_reproduce": True,
        "movement_speed": 1.0,
        "faculty_growth_rate": 1.0,
        "faculty_decay_rate": 0.4,
        "max_faculty_cap": 100.0,
    },
    LifeStage.DECLINE: {
        "skill_growth_rate": 0.3,
        "skill_decay_rate": 0.7,
        "max_skill_cap": 90.0,
        "need_decay_multiplier": 0.85,
        "can_reproduce": False,
        "movement_speed": 0.7,
        "faculty_growth_rate": 0.3,
        "faculty_decay_rate": 0.7,
        "max_faculty_cap": 90.0,
    },
    LifeStage.EXTINCTION: {
        "skill_growth_rate": 0.1,
        "skill_decay_rate": 1.0,
        "max_skill_cap": 70.0,
        "need_decay_multiplier": 0.6,
        "can_reproduce": False,
        "movement_speed": 0.3,
        "faculty_growth_rate": 0.1,
        "faculty_decay_rate": 1.0,
        "max_faculty_cap": 70.0,
    },
}


# ---------------------------------------------------------------------------
# Índices de necesidades (5 reales)
# ---------------------------------------------------------------------------
NEED_HUNGER = 0
NEED_SLEEP = 1
NEED_REPRO = 2
NEED_SOCIAL = 3
NEED_THIRST = 4
NUM_BASIC_NEEDS = 5
NUM_TOTAL_NEEDS = 5   # Solo necesidades reales, sin abstractas

# Backward compat (archivos que aún importen las viejas constantes)
NUM_PRIMORDIAL_NEEDS = 0
NUM_FACULTY_NEEDS = 0

# ---------------------------------------------------------------------------
# 8 rasgos genéticos (reemplazan 10 PE abstractos)
# ---------------------------------------------------------------------------
NUM_GENETIC_TRAITS = 8
NUM_PRIMORDIAL_ELEMENTS = NUM_GENETIC_TRAITS  # alias retro-compat

TRAIT_STRENGTH = 0      # Fuerza física
TRAIT_ENDURANCE = 1     # Resistencia / aguante
TRAIT_AGILITY = 2       # Agilidad / reflejos
TRAIT_INTELLIGENCE = 3  # Inteligencia / planificación
TRAIT_PERCEPTION = 4    # Percepción / sentidos
TRAIT_SOCIABILITY = 5   # Sociabilidad / empatía
TRAIT_COURAGE = 6       # Valor / coraje
TRAIT_CREATIVITY = 7    # Creatividad / innovación

GENETIC_TRAIT_NAMES = [
    "Fuerza", "Resistencia", "Agilidad", "Inteligencia",
    "Percepcion", "Sociabilidad", "Valor", "Creatividad",
]

# ---------------------------------------------------------------------------
# 6 habilidades concretas (reemplazan 20 facultades abstractas)
# ---------------------------------------------------------------------------
NUM_SKILLS = 6
NUM_FACULTIES = NUM_SKILLS  # alias retro-compat

SKILL_GATHERING = 0    # Recolección de comida y recursos
SKILL_HUNTING = 1      # Caza de animales
SKILL_BUILDING = 2     # Construcción de edificios
SKILL_CRAFTING = 3     # Fabricación de herramientas/ropa
SKILL_SOCIAL = 4       # Habilidad social / enseñanza / liderazgo
SKILL_FARMING = 5      # Agricultura

SKILL_NAMES = [
    "Recoleccion", "Caza", "Construccion", "Artesania", "Social", "Agricultura",
]

# Alias retro-compat para UI
FACULTY_NAMES = SKILL_NAMES
PRIMORDIAL_NEED_NAMES = []

# Mapeo: qué rasgos genéticos determinan el techo de cada habilidad
SKILL_GENETIC_WEIGHTS = {
    SKILL_GATHERING: [(TRAIT_PERCEPTION, 0.5), (TRAIT_AGILITY, 0.3), (TRAIT_ENDURANCE, 0.2)],
    SKILL_HUNTING:   [(TRAIT_STRENGTH, 0.4), (TRAIT_AGILITY, 0.3), (TRAIT_COURAGE, 0.3)],
    SKILL_BUILDING:  [(TRAIT_STRENGTH, 0.4), (TRAIT_CREATIVITY, 0.3), (TRAIT_ENDURANCE, 0.3)],
    SKILL_CRAFTING:  [(TRAIT_CREATIVITY, 0.4), (TRAIT_INTELLIGENCE, 0.4), (TRAIT_PERCEPTION, 0.2)],
    SKILL_SOCIAL:    [(TRAIT_SOCIABILITY, 0.5), (TRAIT_INTELLIGENCE, 0.3), (TRAIT_CREATIVITY, 0.2)],
    SKILL_FARMING:   [(TRAIT_INTELLIGENCE, 0.4), (TRAIT_ENDURANCE, 0.3), (TRAIT_PERCEPTION, 0.3)],
}

# Constante eliminada — alias para que no rompan imports
NUM_ACTIONS = 0


@dataclass
class SimConfig:
    """Configuración global de la simulación."""

    # Mundo
    world_width: int = 200
    world_height: int = 200
    world_seed: int = 42

    # Tiempo
    ticks_per_lifecycle: int = 2_592_000  # 30 días × 86400 seg
    ticks_per_season: int = 648_000       # 7.5 días
    base_tps: float = 10.0                # Ticks por segundo real (×1 = 10 ticks/seg)

    # Tribus
    num_tribes: int = 3
    individuals_per_tribe: int = 5
    tribe_colors: list = field(default_factory=lambda: [
        (220, 50, 50),    # Rojo
        (50, 120, 220),   # Azul
        (50, 200, 80),    # Verde
    ])

    # Necesidades - tasas BASE de decaimiento por tick (cada individuo varía ±20%)
    hunger_decay_rate: float = 0.001
    sleep_decay_rate: float = 0.0008
    social_decay_rate: float = 0.0005
    repro_growth_rate: float = 0.0003
    repro_threshold: float = 70.0
    need_initial_value: float = 90.0
    need_critical_threshold: float = 20.0

    # Genética
    mutation_stddev: float = 3.0
    inheritance_weight_min: float = 0.3
    inheritance_weight_max: float = 0.7
    pe_initial_min: float = 30.0
    pe_initial_max: float = 70.0

    # Habilidades
    base_skill_decay: float = 0.00002
    skill_growth_on_use: float = 0.08
    skill_passive_recovery: float = 0.00003

    # Compatibilidad de pareja
    compat_pe_weight: float = 0.30
    compat_f_weight: float = 0.25
    compat_need_weight: float = 0.20
    compat_action_weight: float = 0.25

    # Catástrofes
    catastrophe_base_prob: float = 0.0001
    catastrophe_min_interval: int = 10000

    # Movimiento
    base_move_speed: float = 0.08
    tribe_pull_strength: float = 0.5
    max_wander_radius: float = 20.0   # Radio máximo de vagabundeo desde centro tribal

    # Perspectiva
    perspective_ratio: float = 0.5    # Ratio isométrico 2:1 estándar (3/4 view)

    # Inmortales
    immortal_need_floor: float = 10.0
    revelation_min_witnesses: int = 2

    # Habilidades (skills) — decay/recovery
    base_faculty_decay: float = 0.00002    # alias retro-compat
    faculty_pe_influence: float = 0.1      # alias retro-compat
    faculty_passive_recovery_rate: float = 0.00003  # alias retro-compat

    # Persistencia
    autosave_interval_seconds: int = 300

    # Sed (thirst)
    thirst_decay_rate: float = 0.0012
    thirst_drink_amount: float = 80.0
    thirst_rain_bonus: float = 5.0
    water_drink_range: float = 1.5

    # Temperatura corporal
    body_temp_normal: float = 37.0
    body_temp_min_safe: float = 34.0
    body_temp_max_safe: float = 40.0
    body_temp_adapt_rate: float = 0.0004
    shelter_temp_buffer: float = 5.0

    # Salud
    health_initial: float = 100.0
    health_natural_regen: float = 0.001
    health_shelter_regen: float = 0.003
    health_starvation_drain: float = 0.005
    health_temp_damage: float = 0.003

    # Enfermedades
    disease_base_chance: float = 0.00001
    disease_contagion_radius: float = 3.0
    disease_transmission_chance: float = 0.0005
    disease_max_concurrent: int = 2
    disease_immunity_duration: int = 500000

    # Día/noche
    ticks_per_day: int = 86400

    # Clima
    weather_change_min_ticks: int = 500
    weather_change_max_ticks: int = 2000
    rain_speed_penalty: float = 0.85
    snow_speed_penalty: float = 0.5
    wind_max_speed: float = 1.0

    # Spawn dinámico de alimentos
    food_spawn_fertility_threshold: float = 30.0
    winter_food_spawn_mult: float = 0.5
    food_decay_winter_rate: float = 0.0001

    # Emociones
    emotion_decay_rate: float = 0.008
    emotion_event_strength: float = 5.0

    # Memoria
    max_food_memories: int = 10
    max_danger_memories: int = 10
    max_safe_spots: int = 8
    memory_expiry_ticks: int = 50000

    # Liderazgo
    leader_update_interval: int = 500
    leader_death_disorg_ticks: int = 1000

    # Roles
    role_update_interval: int = 2000

    # Diplomacia inter-tribal
    diplomacy_update_interval: int = 300
    alliance_threshold: float = 50.0
    war_threshold: float = -50.0
    diplomacy_trade_gain: float = 0.5
    diplomacy_conflict_loss: float = 2.0

    # Duelo
    mourning_base_ticks: int = 500
    mourning_scale_ticks: int = 5000
    mourning_productivity_penalty: float = 0.5

    # Enseñanza y conocimiento
    elder_teaching_multiplier: float = 2.0
    gathering_learning_radius: float = 5.0
    gathering_learning_multiplier: float = 1.5

    # Rendering
    tile_size: int = 32
    screen_width: int = 1280
    screen_height: int = 720
    target_fps: int = 60
    min_zoom: float = 0.1
    max_zoom: float = 5.0
    zoom_speed: float = 0.1

    # Agricultura
    farm_discovery_faculty_threshold: float = 45.0
    farm_build_ticks: int = 80000
    farm_resource_cost: float = 15.0
    crop_water_decay: float = 0.001
    crop_water_rain_light: float = 10.0
    crop_water_rain_heavy: float = 25.0
    crop_water_manual: float = 40.0
    crop_min_water_for_growth: float = 20.0
    crop_soil_harvest_penalty: float = 15.0
    crop_soil_fallow_recovery: float = 0.0005
    crop_soil_min_for_planting: float = 20.0
    crop_pest_chance_per_5000: float = 0.15
    crop_pest_growth_rate: float = 0.0003
    crop_pest_treatment_rate: float = 0.05
    crop_rotation_bonus: float = 5.0
    storage_harvest_bonus: float = 0.2
    farm_food_spawn_reduction: float = 0.15

    # Animales cazables
    animal_spawn_interval: int = 300
    animal_max_count: int = 8
    animal_initial_count: int = 4
    animal_catch_range: float = 0.8

    # Almacenamiento de comida en STORAGE
    storage_max_capacity: float = 300.0
    storage_deposit_hunger_threshold: float = 80.0
    storage_withdraw_range: float = 1.5
    storage_deposit_range: float = 1.5

    # Recursos recolectables
    resource_spawn_interval: int = 250
    resource_max_per_type: int = 40
    resource_initial_per_type: int = 15
    resource_collect_range: float = 1.2
    resource_amount_per_node: int = 3

    # Herramientas y crafting
    tool_durability_decay: float = 0.001
    tool_axe_build_mult: float = 1.3
    tool_spear_hunt_range_mult: float = 1.5
    tool_basket_food_mult: float = 1.4
    tool_knife_hide_mult: int = 2

    # Vestimenta
    clothing_durability_decay: float = 0.0001
    clothing_temp_resistance: float = 3.0

    # Fuego
    fire_discovery_faculty_threshold: float = 30.0
    fire_fuel_consumption: float = 0.0005
    fire_warmth_radius: float = 6.0
    fire_warmth_bonus: float = 4.0
    fire_cook_food_mult: float = 1.3
    fire_fear_reduction: float = 8.0

    # Depredadores
    predator_spawn_interval: int = 800
    predator_max_count: int = 6
    predator_initial_count: int = 2
    predator_flee_group_size: int = 4
    prey_flee_radius: float = 8.0

    # Domesticación
    domestication_faculty_threshold: float = 50.0
    corral_breed_interval: int = 50000
    corral_max_animals: int = 6

    # Comida estacional (multiplicadores por estación y tipo)
    seasonal_food_cesta: dict = field(default_factory=lambda: {0: 1.3, 1: 1.0, 2: 0.7, 3: 0.5})
    seasonal_food_seta: dict = field(default_factory=lambda: {0: 0.8, 1: 0.6, 2: 1.5, 3: 0.4})

    # Parámetros per-individual (rangos de variación respecto a base)
    individual_param_variation: float = 0.20  # ±20% de variación genética

    # Recuperación de sueño (por tick mientras duerme)
    sleep_recovery_ground: float = 0.0020    # Dormir en el suelo funciona
    sleep_recovery_shelter: float = 0.0050   # Refugio es mejor
    sleep_recovery_gathering: float = 0.0038  # Punto de reunión intermedio

    # Cultura avanzada
    language_spread_chance: float = 0.15
    ritual_cooldown_ticks: int = 5000
    belief_decay_rate: float = 0.0001
    belief_analysis_interval: int = 500

    # Comercio
    trade_check_interval: int = 1000
    trade_alliance_threshold: float = 30.0
    trade_food_amount: float = 30.0
    trade_diplomacy_gain: float = 2.0
    trade_max_distance: float = 30.0
