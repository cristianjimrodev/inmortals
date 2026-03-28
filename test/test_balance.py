"""Test de equilibrio: verificar supervivencia, ratio sueño ~1/3, y construcción."""
import sys
sys.path.insert(0, ".")

from src.core.simulation import Simulation
from src.core.config import SimConfig

s = Simulation(SimConfig())
s.initialize_new()

# Rastrear ticks dormido vs despierto para varios individuos
trackers = {}
for ind in s.individuals[:5]:
    trackers[ind.id] = {"sleeping": 0, "awake": 0, "ate": 0}

total_ticks = 100000

for t in range(total_ticks):
    s._process_one_tick()
    s.time_system.tick_count += 1
    for ind_id, data in trackers.items():
        ind = s.individual_index.get(ind_id)
        if ind and ind.is_alive:
            if ind.current_action_id == -1 and ind.action_progress > 0:
                data["sleeping"] += 1
            else:
                data["awake"] += 1

alive = [i for i in s.individuals if i.is_alive]
dead = [i for i in s.individuals if not i.is_alive]
print(f"=== Tras {total_ticks} ticks ===")
print(f"Vivos: {len(alive)}/{len(s.individuals)}")
print(f"Muertos: {len(dead)}")
for d in dead:
    print(f"  {d.id}: {d.death_cause} (tick {d.death_tick})")

print(f"\nCestas en mapa: {len(s.world.food_items)}")

print(f"\n--- Individuos rastreados ---")
for ind_id, data in trackers.items():
    ind = s.individual_index[ind_id]
    total = data["sleeping"] + data["awake"]
    ratio = data["sleeping"] / total * 100 if total > 0 else 0
    status = "VIVO" if ind.is_alive else f"MUERTO ({ind.death_cause})"
    print(f"{ind_id} [{status}]:")
    print(f"  Dormido: {data['sleeping']} | Despierto: {data['awake']} | Ratio: {ratio:.1f}%")
    print(f"  Hambre: {ind.needs[0]:.1f} | Sueno: {ind.needs[1]:.1f} | Social: {ind.needs[3]:.1f}")
    print(f"  Facultades avg: {float(ind.faculties.mean()):.1f} | min: {float(ind.faculties.min()):.1f}")

print(f"\n--- Edificios ({len(s.building_system.buildings)}) ---")
for b in s.building_system.buildings:
    status = "OK" if b.completed else f"{b.build_progress:.1f}%"
    print(f"  {b.building_type.name} tribu={b.tribe_id} [{status}]")
