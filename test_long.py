"""Test largo: 100k ticks (~1.2 días simulados) con flush incremental."""
import sys, time, traceback

def flush_print(*args, **kwargs):
    print(*args, **kwargs, flush=True)

try:
    from src.core.config import SimConfig
    from src.core.simulation import Simulation

    cfg = SimConfig()
    cfg.world_width = 50
    cfg.world_height = 50
    cfg.num_tribes = 2
    cfg.individuals_per_tribe = 5
    cfg.tribe_colors = [(220, 50, 50), (50, 120, 220)]

    sim = Simulation(cfg)
    sim.initialize_new()

    total_ind = len(sim.individuals)
    flush_print(f"=== INICIO: {total_ind} individuos, 2 tribus ===")
    flush_print(f"1 dia = 86400 ticks | 1 estacion = {cfg.ticks_per_season:,} ticks")
    flush_print(f"Food: {len(sim.world.food_items)} | Animals: {len(sim.world.animals)}")
    flush_print()

    t0 = time.time()
    milestones = [5_000, 20_000, 50_000, 86_400, 100_000]

    for milestone in milestones:
        prev = sim.time_system.tick_count
        to_run = milestone - prev
        if to_run <= 0:
            continue
        for _ in range(to_run):
            sim._process_one_tick()

        elapsed_real = time.time() - t0
        tick = sim.time_system.tick_count
        sim_hours = tick / 3600
        season = sim.time_system.season

        alive = [i for i in sim.individuals if i.is_alive]
        total_now = len(sim.individuals)
        born = total_now - total_ind

        dead_causes = {}
        for i in sim.individuals:
            if not i.is_alive:
                c = i.death_cause or "?"
                dead_causes[c] = dead_causes.get(c, 0) + 1

        food_count = len(sim.world.food_items)
        buildings = len(sim.building_system.buildings)

        flush_print(f"--- Tick {tick:,} ({sim_hours:.1f}h sim) | {season.name} | {elapsed_real:.0f}s real ---")
        flush_print(f"  Vivos: {len(alive)}/{total_now} | Nacidos: {born} | Muertes: {dead_causes}")
        flush_print(f"  Comida: {food_count} | Edificios: {buildings} | Animales: {len(sim.world.animals)}")

        for ind in alive[:5]:
            stage = ind.life_stage.name[:4]
            flush_print(f"  {ind.id} [{stage}]: "
                  f"H={ind.needs[0]:.0f} T={ind.needs[4]:.0f} S={ind.needs[1]:.0f} "
                  f"Soc={ind.needs[3]:.0f} HP={ind.health:.0f} "
                  f"sk=[{','.join(f'{s:.0f}' for s in ind.skills)}]")
        flush_print()

    flush_print("=== COMPLETADO ===")

except Exception as e:
    flush_print(f"\nERROR: {e}")
    traceback.print_exc()
    sys.exit(1)
