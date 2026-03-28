"""Mundo: mapa basado en tiles con generación procedural de biomas por zonas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import numpy as np

from src.core.config import (
    AnimalType,
    AnimalCategory,
    ANIMAL_DEFS,
    Biome,
    BIOME_BASE_FERTILITY,
    BIOME_BASE_DANGER,
    BIOME_BASE_TEMPERATURE,
    WATER_BIOMES,
    ResourceType,
    RESOURCE_SPAWN_BIOMES,
    SimConfig,
    NUM_PRIMORDIAL_ELEMENTS,
)


@dataclass
class FoodItem:
    """Alimento en el mapa (cesta de fruta o seta)."""
    item_id: int
    x: float
    y: float
    food_type: str = "cesta_frutas"   # "cesta_frutas" o "seta"
    hunger_value: float = 70.0         # +70 fruta, +30 seta


@dataclass
class ResourceNode:
    """Nodo de recurso recolectable en el mapa."""
    node_id: int
    resource_type: ResourceType
    x: float
    y: float
    amount: int = 3  # Unidades restantes


@dataclass
class Animal:
    """Animal en el mapa (presa, depredador o doméstico)."""
    animal_id: int
    animal_type: AnimalType
    x: float
    y: float
    origin_x: float        # Punto de origen para vagabundeo
    origin_y: float
    heading_x: float = 0.0
    heading_y: float = 0.0
    health: float = -1.0   # -1 = usar default de ANIMAL_DEFS
    is_hibernating: bool = False
    tribe_id: int = -1     # -1 = salvaje, >=0 = doméstico de tribu

    @property
    def hunger_value(self) -> float:
        return ANIMAL_DEFS[self.animal_type]["hunger_value"]

    @property
    def speed(self) -> float:
        return ANIMAL_DEFS[self.animal_type]["speed"]

    @property
    def wander_radius(self) -> float:
        return ANIMAL_DEFS[self.animal_type]["wander_radius"]


@dataclass
class Tile:
    """Unidad mínima del mapa."""
    biome: Biome
    fertility: float
    danger: float
    resources: float
    env_modifier: np.ndarray  # Vector de 10 floats para influencia en PE
    occupant_ids: list[str] = field(default_factory=list)
    objects: list = field(default_factory=list)

    # Agua y temperatura
    has_water: bool = False
    water_level: float = 0.0           # 0-100, nivel de agua disponible
    base_temperature: float = 20.0     # Temperatura base del bioma (°C)
    temperature_modifier: float = 0.0  # Modificador acumulado (estación + hora + clima)

    # Estado modificado por catástrofes/estaciones
    fertility_modifier: float = 0.0
    danger_modifier: float = 0.0
    resource_modifier: float = 0.0

    # Desastres mejorados
    is_scorched: bool = False
    scorched_recovery: float = 0.0  # 0-100, al llegar a 100 se limpia
    temp_water_ticks: int = 0       # Ticks de agua temporal (inundación)

    @property
    def effective_fertility(self) -> float:
        return max(0.0, min(100.0, self.fertility + self.fertility_modifier))

    @property
    def effective_danger(self) -> float:
        return max(0.0, min(100.0, self.danger + self.danger_modifier))

    @property
    def effective_resources(self) -> float:
        return max(0.0, min(100.0, self.resources + self.resource_modifier))

    @property
    def effective_temperature(self) -> float:
        """Temperatura efectiva del tile (base + modificadores)."""
        return self.base_temperature + self.temperature_modifier


def _smoothstep(t: np.ndarray) -> np.ndarray:
    """Interpolación cúbica suave: 3t² - 2t³."""
    return t * t * (3.0 - 2.0 * t)


# Pool de biomas con pesos para la distribución de zonas.
# COAST no está: se genera como franja automática alrededor de RIVER.
_BIOME_POOL = (
    [Biome.FOREST] * 7
    + [Biome.PRAIRIE] * 7
    + [Biome.MOUNTAIN] * 4
    + [Biome.DESERT] * 3
    + [Biome.JUNGLE] * 2
    + [Biome.TUNDRA] * 2
    + [Biome.SWAMP] * 2
    + [Biome.VOLCANIC] * 1
    + [Biome.RIVER] * 2
)


class World:
    """Mapa del mundo con generación procedural por zonas Voronoi."""

    def __init__(self, config: SimConfig):
        self._config = config
        self.width = config.world_width
        self.height = config.world_height
        self.tiles: list[list[Optional[Tile]]] = []

        # Sistema de cestas de fruta
        self.food_items: list[FoodItem] = []
        self._next_food_id: int = 0
        self._food_rng = np.random.default_rng(config.world_seed + 5555)

        # Sistema de recursos recolectables
        self.resource_nodes: list[ResourceNode] = []
        self._next_resource_id: int = 0
        self._resource_rng = np.random.default_rng(config.world_seed + 7777)

        # Sistema de animales
        self.animals: list[Animal] = []
        self._next_animal_id: int = 0
        self._animal_rng = np.random.default_rng(config.world_seed + 6666)

    def generate(self, biome_modifiers: dict[int, np.ndarray]):
        """Genera el mapa: primero zonas de bioma, luego parámetros internos."""
        rng = np.random.default_rng(self._config.world_seed)

        # --- Fase 1: Generar zonas de bioma ---
        biome_grid = self._generate_biome_zones(rng)

        # --- Fase 2: Suavizar fronteras entre zonas ---
        biome_grid = self._smooth_biomes(biome_grid, passes=3)

        # --- Fase 2b: Generar costas alrededor del agua ---
        biome_grid = self._generate_coastline(biome_grid)

        # --- Fase 3: Generar parámetros internos acorde a cada bioma ---
        variation = self._generate_noise_map(rng, scale=0.04, octaves=2)
        # Mapa de ruido separado para depósitos de recursos (escasos, agrupados)
        resource_noise = self._generate_noise_map(
            np.random.default_rng(self._config.world_seed + 42),
            scale=0.08, octaves=3,
        )

        self.tiles = []
        for y in range(self.height):
            row = []
            for x in range(self.width):
                biome = Biome(biome_grid[y, x])
                v = variation[y, x]  # 0.0 - 1.0

                # Fertilidad y peligro base del bioma + variación local
                base_fert = BIOME_BASE_FERTILITY[biome]
                base_danger = BIOME_BASE_DANGER[biome]
                fertility = base_fert + (v - 0.5) * 20.0 + rng.uniform(-5, 5)
                danger = base_danger + ((1.0 - v) - 0.5) * 10.0 + rng.uniform(-3, 3)
                # Recursos concentrados en depósitos (~20% de tiles)
                rn = resource_noise[y, x]
                if rn > 0.72:
                    # Depósito rico
                    resources = 50.0 + (rn - 0.72) / 0.28 * 50.0 + rng.uniform(-5, 10)
                elif rn > 0.58:
                    # Depósito moderado
                    resources = 20.0 + (rn - 0.58) / 0.14 * 30.0 + rng.uniform(-5, 5)
                else:
                    # Sin recursos significativos
                    resources = max(0.0, rng.uniform(-3, 5))

                env_mod = biome_modifiers.get(
                    biome.value,
                    np.zeros(NUM_PRIMORDIAL_ELEMENTS),
                )

                tile = Tile(
                    biome=biome,
                    fertility=float(np.clip(fertility, 0, 100)),
                    danger=float(np.clip(danger, 0, 100)),
                    resources=float(np.clip(resources, 0, 100)),
                    env_modifier=env_mod.copy(),
                    has_water=biome in WATER_BIOMES,
                    water_level=100.0 if biome in WATER_BIOMES else 0.0,
                    base_temperature=BIOME_BASE_TEMPERATURE.get(biome, 20.0),
                )
                row.append(tile)
            self.tiles.append(row)

    def _generate_biome_zones(self, rng: np.random.Generator) -> np.ndarray:
        """Genera zonas de bioma usando Voronoi distorsionado.

        1. Coloca ~30 semillas en posiciones aleatorias
        2. Asigna un bioma a cada semilla
        3. Cada tile se asigna a la semilla más cercana (con distorsión por ruido)
        Resultado: zonas grandes, coherentes y con bordes orgánicos.
        """
        num_zones = 30
        w, h = self.width, self.height

        # Colocar semillas de zona
        seeds_x = rng.uniform(5, w - 5, num_zones).astype(np.float64)
        seeds_y = rng.uniform(5, h - 5, num_zones).astype(np.float64)

        # Asignar bioma a cada semilla (del pool con pesos)
        pool = list(_BIOME_POOL)
        rng.shuffle(pool)
        seed_biomes = np.array(
            [pool[i % len(pool)].value for i in range(num_zones)],
            dtype=np.int32,
        )

        # Restricción: VOLCANIC siempre adyacente a MOUNTAIN.
        # Mover semillas volcánicas cerca de una semilla de montaña.
        mountain_indices = np.where(seed_biomes == Biome.MOUNTAIN.value)[0]
        volcanic_indices = np.where(seed_biomes == Biome.VOLCANIC.value)[0]
        if len(mountain_indices) > 0:
            for vi in volcanic_indices:
                # Mover volcánico junto a la montaña más cercana
                mi = mountain_indices[rng.integers(len(mountain_indices))]
                offset = rng.uniform(-8, 8, 2)
                seeds_x[vi] = np.clip(seeds_x[mi] + offset[0], 5, w - 5)
                seeds_y[vi] = np.clip(seeds_y[mi] + offset[1], 5, h - 5)

        # Generar ruido para distorsionar bordes de zonas
        border_noise = self._generate_noise_map(rng, scale=0.03, octaves=2)
        # Factor de distorsión por semilla (cada borde se deforma diferente)
        seed_noise_factor = rng.uniform(-12.0, 12.0, num_zones)

        # Coordenadas del mapa
        ys = np.arange(h, dtype=np.float64)
        xs = np.arange(w, dtype=np.float64)
        grid_x, grid_y = np.meshgrid(xs, ys)  # (h, w)

        # Calcular distancia a cada semilla (vectorizado)
        # Shape: (num_zones, h, w)
        dist = np.empty((num_zones, h, w), dtype=np.float64)
        for i in range(num_zones):
            dx = grid_x - seeds_x[i]
            dy = grid_y - seeds_y[i]
            dist[i] = np.sqrt(dx * dx + dy * dy)
            # Distorsionar bordes con ruido
            dist[i] += border_noise * seed_noise_factor[i]

        # Asignar cada tile a la semilla más cercana
        nearest_seed = np.argmin(dist, axis=0)  # (h, w)
        biome_grid = seed_biomes[nearest_seed]  # (h, w)

        return biome_grid

    def _generate_noise_map(
        self,
        rng: np.random.Generator,
        scale: float,
        octaves: int,
    ) -> np.ndarray:
        """Genera un mapa de ruido 2D con interpolación smoothstep."""
        h, w = self.height, self.width
        result = np.zeros((h, w), dtype=np.float64)

        ys = np.arange(h)
        xs = np.arange(w)
        grid_x, grid_y = np.meshgrid(xs, ys)

        for octave in range(octaves):
            freq = scale * (2 ** octave)
            amp = 1.0 / (2 ** octave)

            noise_w = max(2, int(w * freq) + 2)
            noise_h = max(2, int(h * freq) + 2)
            noise_grid = rng.random((noise_h, noise_w))

            nx = grid_x * freq
            ny = grid_y * freq

            x0 = np.floor(nx).astype(int) % noise_w
            y0 = np.floor(ny).astype(int) % noise_h
            x1 = (x0 + 1) % noise_w
            y1 = (y0 + 1) % noise_h

            fx = _smoothstep(nx - np.floor(nx))
            fy = _smoothstep(ny - np.floor(ny))

            v00 = noise_grid[y0, x0]
            v10 = noise_grid[y0, x1]
            v01 = noise_grid[y1, x0]
            v11 = noise_grid[y1, x1]

            v0 = v00 * (1.0 - fx) + v10 * fx
            v1 = v01 * (1.0 - fx) + v11 * fx
            result += (v0 * (1.0 - fy) + v1 * fy) * amp

        # Normalizar a [0, 1]
        mn, mx = result.min(), result.max()
        if mx > mn:
            result = (result - mn) / (mx - mn)

        return result

    def _smooth_biomes(self, grid: np.ndarray, passes: int = 3) -> np.ndarray:
        """Suaviza biomas eliminando tiles aislados por voto mayoritario.

        Cada tile mira a sus 8 vecinos. Si su bioma tiene menos de 3
        vecinos iguales, adopta el bioma más común entre los vecinos.
        """
        h, w = grid.shape
        result = grid.copy()

        for _ in range(passes):
            new_grid = result.copy()
            for y in range(h):
                for x in range(w):
                    current = result[y, x]
                    counts: dict[int, int] = {}
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if dy == 0 and dx == 0:
                                continue
                            ny, nx = y + dy, x + dx
                            if 0 <= ny < h and 0 <= nx < w:
                                b = int(result[ny, nx])
                                counts[b] = counts.get(b, 0) + 1

                    same_count = counts.get(int(current), 0)
                    if same_count < 3:
                        best = max(counts, key=lambda k: counts[k])
                        new_grid[y, x] = best

            result = new_grid

        return result

    def _generate_coastline(self, grid: np.ndarray) -> np.ndarray:
        """Genera costa como franja de 2 tiles alrededor de zonas de agua.

        Cualquier tile terrestre adyacente a RIVER se convierte en COAST.
        Se aplican 2 capas para dar anchura natural a la playa.
        """
        h, w = grid.shape
        result = grid.copy()
        river_val = Biome.RIVER.value
        coast_val = Biome.COAST.value

        for layer in range(2):
            new_grid = result.copy()
            for y in range(h):
                for x in range(w):
                    current = int(result[y, x])
                    # Solo convertir tiles terrestres (no agua ni costa ya puesta)
                    if current == river_val or current == coast_val:
                        continue
                    # ¿Tiene algún vecino de agua o costa?
                    touches_water = False
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if dy == 0 and dx == 0:
                                continue
                            ny, nx = y + dy, x + dx
                            if 0 <= ny < h and 0 <= nx < w:
                                nb = int(result[ny, nx])
                                if nb == river_val or (layer > 0 and nb == coast_val):
                                    touches_water = True
                                    break
                        if touches_water:
                            break
                    if touches_water:
                        new_grid[y, x] = coast_val
            result = new_grid

        return result

    def get_tile(self, x: int, y: int) -> Optional[Tile]:
        """Obtiene un tile por coordenadas."""
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.tiles[y][x]
        return None

    def get_tile_at_pos(self, fx: float, fy: float) -> Optional[Tile]:
        """Obtiene el tile en una posición flotante."""
        return self.get_tile(int(fx), int(fy))

    def get_biome_at(self, x: int, y: int) -> Optional[Biome]:
        """Obtiene el bioma en una posición."""
        tile = self.get_tile(x, y)
        return tile.biome if tile else None

    def find_nearest_biome(self, fx: float, fy: float, target_biome: Biome, max_radius: int = 50) -> Optional[tuple[int, int]]:
        """Busca el tile más cercano de un bioma específico."""
        cx, cy = int(fx), int(fy)

        for radius in range(1, max_radius + 1):
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    if abs(dx) != radius and abs(dy) != radius:
                        continue
                    tx, ty = cx + dx, cy + dy
                    tile = self.get_tile(tx, ty)
                    if tile and tile.biome == target_biome:
                        return (tx, ty)
        return None

    def find_nearest_resource(self, fx: float, fy: float, min_resources: float = 30.0, max_radius: int = 20) -> Optional[tuple[int, int]]:
        """Busca el tile más cercano con recursos suficientes."""
        cx, cy = int(fx), int(fy)

        best = None
        best_dist = float("inf")

        for radius in range(0, max_radius + 1):
            for dx in range(-radius, radius + 1):
                for dy in range(-radius, radius + 1):
                    if abs(dx) != radius and abs(dy) != radius and radius > 0:
                        continue
                    tx, ty = cx + dx, cy + dy
                    tile = self.get_tile(tx, ty)
                    if tile and tile.effective_resources >= min_resources:
                        dist = (dx * dx + dy * dy) ** 0.5
                        if dist < best_dist:
                            best_dist = dist
                            best = (tx, ty)

            if best is not None:
                return best

        return best

    def consume_resources(self, x: int, y: int, amount: float):
        """Consume recursos de un tile."""
        tile = self.get_tile(x, y)
        if tile:
            tile.resources = max(0, tile.resources - amount)

    def regenerate_resources(self, season_fertility_mod: float):
        """Regenera recursos en tiles que ya tienen depósitos (no crea nuevos)."""
        for row in self.tiles:
            for tile in row:
                if tile and tile.resources > 5.0:
                    # Solo regeneran tiles que ya son depósitos
                    cap = tile.effective_fertility * 0.7
                    if tile.resources < cap:
                        regen = tile.effective_fertility * 0.0001 * season_fertility_mod
                        tile.resources = min(cap, tile.resources + regen)

    def clamp_position(self, x: float, y: float) -> tuple[float, float]:
        """Asegura que una posición esté dentro del mapa."""
        return (
            max(0.0, min(x, self.width - 0.01)),
            max(0.0, min(y, self.height - 0.01)),
        )

    def is_walkable(self, x: int, y: int) -> bool:
        """¿Se puede caminar sobre este tile?"""
        tile = self.get_tile(x, y)
        if tile is None:
            return False
        # Los tiles de agua (río/lago) no son transitables
        if tile.biome == Biome.RIVER:
            return False
        return True

    def is_walkable_pos(self, fx: float, fy: float) -> bool:
        """¿Se puede caminar sobre esta posición flotante?"""
        return self.is_walkable(int(fx), int(fy))

    # ------------------------------------------------------------------
    # Alimentos (cestas de fruta y setas)
    # ------------------------------------------------------------------

    def spawn_food_item(self) -> Optional[FoodItem]:
        """Spawna una cesta de fruta en una posición aleatoria caminable."""
        for _ in range(20):
            x = float(self._food_rng.integers(2, self.width - 2))
            y = float(self._food_rng.integers(2, self.height - 2))
            if self.is_walkable(int(x), int(y)):
                item = FoodItem(item_id=self._next_food_id, x=x + 0.5, y=y + 0.5)
                self._next_food_id += 1
                self.food_items.append(item)
                return item
        return None

    def spawn_mushroom(self) -> Optional[FoodItem]:
        """Spawna una seta en una posición aleatoria caminable (biomas húmedos preferidos)."""
        # Biomas donde aparecen setas con más frecuencia
        mushroom_biomes = {Biome.FOREST, Biome.JUNGLE, Biome.SWAMP}
        for _ in range(30):
            x = float(self._food_rng.integers(2, self.width - 2))
            y = float(self._food_rng.integers(2, self.height - 2))
            ix, iy = int(x), int(y)
            if not self.is_walkable(ix, iy):
                continue
            tile = self.get_tile(ix, iy)
            if tile is None:
                continue
            # 70% probabilidad en biomas húmedos, 30% en cualquier otro
            if tile.biome not in mushroom_biomes and self._food_rng.random() > 0.3:
                continue
            item = FoodItem(
                item_id=self._next_food_id, x=x + 0.5, y=y + 0.5,
                food_type="seta", hunger_value=30.0,
            )
            self._next_food_id += 1
            self.food_items.append(item)
            return item
        return None

    def spawn_food_near(
        self, cx: float, cy: float, radius: float = 15.0,
    ) -> Optional[FoodItem]:
        """Spawna una cesta de fruta cerca de una posición."""
        for _ in range(20):
            dx = float(self._food_rng.uniform(-radius, radius))
            dy = float(self._food_rng.uniform(-radius, radius))
            x = cx + dx
            y = cy + dy
            x = max(1.0, min(x, self.width - 2.0))
            y = max(1.0, min(y, self.height - 2.0))
            if self.is_walkable(int(x), int(y)):
                item = FoodItem(item_id=self._next_food_id, x=x + 0.5, y=y + 0.5)
                self._next_food_id += 1
                self.food_items.append(item)
                return item
        return None

    def find_nearest_food(
        self, fx: float, fy: float, max_radius: float = 30.0,
    ) -> Optional[FoodItem]:
        """Busca el alimento más cercano dentro del radio."""
        best = None
        best_dist = max_radius
        for item in self.food_items:
            dist = ((item.x - fx) ** 2 + (item.y - fy) ** 2) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best = item
        return best

    def consume_food(self, item_id: int) -> bool:
        """Consume (elimina) un alimento. Retorna True si existía."""
        for i, item in enumerate(self.food_items):
            if item.item_id == item_id:
                self.food_items.pop(i)
                return True
        return False

    def count_food_by_type(self, food_type: str) -> int:
        """Cuenta alimentos de un tipo específico en el mapa."""
        return sum(1 for item in self.food_items if item.food_type == food_type)

    def spawn_food_at(
        self, x: float, y: float, food_type: str, hunger_value: float,
    ) -> FoodItem:
        """Crea un alimento en una posición exacta (para cosechas agrícolas)."""
        item = FoodItem(
            item_id=self._next_food_id,
            x=x, y=y,
            food_type=food_type,
            hunger_value=hunger_value,
        )
        self._next_food_id += 1
        self.food_items.append(item)
        return item

    # ------------------------------------------------------------------
    # Agua y temperatura
    # ------------------------------------------------------------------

    def find_nearest_water(
        self, fx: float, fy: float, max_radius: int = 30,
    ) -> Optional[tuple[int, int]]:
        """Busca el tile con agua más cercano (River/Coast/Swamp o pozo)."""
        cx, cy = int(fx), int(fy)
        best = None
        best_dist_sq = float("inf")

        r_limit = min(max_radius, max(self.width, self.height))
        for r in range(0, r_limit + 1):
            for dx in range(-r, r + 1):
                for dy in range(-r, r + 1):
                    if abs(dx) != r and abs(dy) != r and r > 0:
                        continue
                    tx, ty = cx + dx, cy + dy
                    tile = self.get_tile(tx, ty)
                    if tile and tile.has_water and tile.water_level > 10.0:
                        d2 = dx * dx + dy * dy
                        if d2 < best_dist_sq:
                            best_dist_sq = d2
                            best = (tx, ty)
            if best is not None:
                return best
        return best

    def update_tile_temperatures(
        self, season_temp_mod: float, day_temp_mod: float, weather_temp_offset: float,
    ):
        """Actualiza temperature_modifier de todos los tiles.

        Se llama cada ~50 ticks para no sobrecargar.
        """
        combined = season_temp_mod + day_temp_mod + weather_temp_offset
        for row in self.tiles:
            for tile in row:
                if tile:
                    tile.temperature_modifier = combined

    def update_water_from_rain(self, is_raining: bool, is_heavy: bool):
        """La lluvia llena tiles temporalmente con agua."""
        if not is_raining:
            return
        amount = 5.0 if is_heavy else 2.0
        for row in self.tiles:
            for tile in row:
                if tile and not tile.has_water:
                    tile.water_level = min(100.0, tile.water_level + amount)
                    if tile.water_level > 10.0:
                        tile.has_water = True

    def evaporate_water(self):
        """Evapora agua temporal de tiles no-acuáticos."""
        for row in self.tiles:
            for tile in row:
                if tile and tile.biome not in WATER_BIOMES:
                    if tile.water_level > 0:
                        tile.water_level = max(0.0, tile.water_level - 0.5)
                        if tile.water_level <= 0:
                            tile.has_water = False

    # ------------------------------------------------------------------
    # Recursos recolectables
    # ------------------------------------------------------------------

    def spawn_resource(self, resource_type: Optional[ResourceType] = None) -> Optional[ResourceNode]:
        """Spawna un nodo de recurso en un bioma apropiado."""
        if resource_type is None:
            # Elegir tipo aleatorio (excluir HIDE, no spawna)
            spawnable = [ResourceType.WOOD, ResourceType.STONE, ResourceType.FIBER, ResourceType.CLAY]
            resource_type = ResourceType(self._resource_rng.choice([r.value for r in spawnable]))

        spawn_biomes = RESOURCE_SPAWN_BIOMES.get(resource_type)
        if not spawn_biomes:
            return None

        for _ in range(30):
            x = float(self._resource_rng.integers(3, self.width - 3))
            y = float(self._resource_rng.integers(3, self.height - 3))
            ix, iy = int(x), int(y)
            if not self.is_walkable(ix, iy):
                continue
            tile = self.get_tile(ix, iy)
            if tile is None or tile.biome not in spawn_biomes:
                continue

            node = ResourceNode(
                node_id=self._next_resource_id,
                resource_type=resource_type,
                x=x + 0.5,
                y=y + 0.5,
                amount=self._config.resource_amount_per_node,
            )
            self._next_resource_id += 1
            self.resource_nodes.append(node)
            return node
        return None

    def find_nearest_resource_node(
        self, fx: float, fy: float, resource_type: Optional[ResourceType] = None,
        max_radius: float = 30.0,
    ) -> Optional[ResourceNode]:
        """Busca el nodo de recurso más cercano (opcionalmente de un tipo)."""
        best = None
        best_dist = max_radius
        for node in self.resource_nodes:
            if resource_type is not None and node.resource_type != resource_type:
                continue
            if node.amount <= 0:
                continue
            dist = ((node.x - fx) ** 2 + (node.y - fy) ** 2) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best = node
        return best

    def consume_resource_node(self, node_id: int, amount: int = 1) -> int:
        """Consume unidades de un nodo. Retorna cantidad consumida. Elimina si vacío."""
        for i, node in enumerate(self.resource_nodes):
            if node.node_id == node_id:
                taken = min(amount, node.amount)
                node.amount -= taken
                if node.amount <= 0:
                    self.resource_nodes.pop(i)
                return taken
        return 0

    def count_resources_by_type(self, resource_type: ResourceType) -> int:
        """Cuenta nodos de recurso de un tipo en el mapa."""
        return sum(1 for n in self.resource_nodes if n.resource_type == resource_type and n.amount > 0)

    # ------------------------------------------------------------------
    # Animales
    # ------------------------------------------------------------------

    def spawn_animal(self, animal_type: Optional[AnimalType] = None) -> Optional[Animal]:
        """Spawna un animal en un bioma apropiado."""
        if animal_type is None:
            # Solo presas salvajes para spawn normal
            prey_types = [AnimalType.CONEJO, AnimalType.CIERVO, AnimalType.JABALI]
            animal_type = AnimalType(self._animal_rng.choice([t.value for t in prey_types]))

        adef = ANIMAL_DEFS.get(animal_type)
        if adef is None:
            return None
        spawn_biomes = adef["spawn_biomes"]
        if not spawn_biomes:
            return None

        for _ in range(30):
            x = float(self._animal_rng.integers(3, self.width - 3))
            y = float(self._animal_rng.integers(3, self.height - 3))
            ix, iy = int(x), int(y)
            if not self.is_walkable(ix, iy):
                continue
            tile = self.get_tile(ix, iy)
            if tile is None:
                continue
            if tile.biome not in spawn_biomes:
                continue

            animal = Animal(
                animal_id=self._next_animal_id,
                animal_type=animal_type,
                x=x + 0.5,
                y=y + 0.5,
                origin_x=x + 0.5,
                origin_y=y + 0.5,
                health=adef["health"],
            )
            self._next_animal_id += 1
            self.animals.append(animal)
            return animal
        return None

    def spawn_predator(self, animal_type: Optional[AnimalType] = None) -> Optional[Animal]:
        """Spawna un depredador (lobo u oso)."""
        if animal_type is None:
            predator_types = [AnimalType.LOBO, AnimalType.OSO]
            animal_type = AnimalType(self._animal_rng.choice([t.value for t in predator_types]))
        return self.spawn_animal(animal_type)

    def update_animals(self):
        """Actualiza el movimiento de todos los animales (vagabundeo simple)."""
        for animal in self.animals:
            # Movimiento aleatorio con pull hacia el origen
            dx_to_origin = animal.origin_x - animal.x
            dy_to_origin = animal.origin_y - animal.y
            dist_to_origin = (dx_to_origin ** 2 + dy_to_origin ** 2) ** 0.5

            # Pull proporcional a la distancia
            pull = min(dist_to_origin / animal.wander_radius, 1.0) ** 2

            # Dirección aleatoria
            angle = float(self._animal_rng.uniform(0, 6.28))
            rand_dx = float(np.cos(angle))
            rand_dy = float(np.sin(angle))

            # Mezclar aleatorio con pull al origen
            if dist_to_origin > 0.1:
                norm_ox = dx_to_origin / dist_to_origin
                norm_oy = dy_to_origin / dist_to_origin
            else:
                norm_ox, norm_oy = 0.0, 0.0

            desired_dx = rand_dx * (1.0 - pull) + norm_ox * pull
            desired_dy = rand_dy * (1.0 - pull) + norm_oy * pull

            # Suavizado de heading
            hx = animal.heading_x + (desired_dx - animal.heading_x) * 0.1
            hy = animal.heading_y + (desired_dy - animal.heading_y) * 0.1
            hmag = (hx ** 2 + hy ** 2) ** 0.5
            if hmag > 0.01:
                hx /= hmag
                hy /= hmag
            animal.heading_x = hx
            animal.heading_y = hy

            # Mover
            new_x = animal.x + hx * animal.speed
            new_y = animal.y + hy * animal.speed
            new_x = max(1.0, min(new_x, self.width - 1.01))
            new_y = max(1.0, min(new_y, self.height - 1.01))
            animal.x = new_x
            animal.y = new_y

    def find_nearest_animal(
        self, fx: float, fy: float, max_radius: float = 30.0,
        category: Optional[AnimalCategory] = None,
    ) -> Optional[Animal]:
        """Busca el animal más cercano dentro del radio, opcionalmente filtrando por categoría."""
        best = None
        best_dist = max_radius
        for animal in self.animals:
            if animal.is_hibernating:
                continue
            if category is not None:
                adef = ANIMAL_DEFS.get(animal.animal_type)
                if adef and adef.get("category") != category:
                    continue
            dist = ((animal.x - fx) ** 2 + (animal.y - fy) ** 2) ** 0.5
            if dist < best_dist:
                best_dist = dist
                best = animal
        return best

    def find_animals_near(
        self, fx: float, fy: float, radius: float,
        category: Optional[AnimalCategory] = None,
    ) -> list[Animal]:
        """Busca todos los animales dentro del radio, opcionalmente filtrando por categoría."""
        result = []
        for animal in self.animals:
            if animal.is_hibernating:
                continue
            if category is not None:
                adef = ANIMAL_DEFS.get(animal.animal_type)
                if adef and adef.get("category") != category:
                    continue
            dist = ((animal.x - fx) ** 2 + (animal.y - fy) ** 2) ** 0.5
            if dist <= radius:
                result.append(animal)
        return result

    def remove_animal(self, animal_id: int) -> bool:
        """Elimina un animal cazado. Retorna True si existía."""
        for i, animal in enumerate(self.animals):
            if animal.animal_id == animal_id:
                self.animals.pop(i)
                return True
        return False
