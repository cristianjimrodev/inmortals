"""INMORTALS - Punto de entrada principal de la simulación."""

from __future__ import annotations

import os
import sys
import time

# Asegurar que el directorio raíz del proyecto está en el path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame

from src.core.config import SimConfig
from src.core.simulation import Simulation
from src.rendering.renderer import Renderer


def main():
    """Punto de entrada principal."""
    config = SimConfig()

    # Parsear argumentos simples
    debug = "--debug" in sys.argv

    print("=" * 50)
    print("  INMORTALS - Simulación de Civilización")
    print("=" * 50)

    # Crear simulación
    sim = Simulation(config)

    # Intentar cargar partida guardada
    if sim.persistence.save_exists():
        print("Cargando partida guardada...")
        if sim.load():
            offline_ticks = sim.persistence.get_offline_ticks(
                sim.persistence.load() or {},
            )
            if offline_ticks > 0:
                print(f"Simulando {offline_ticks:,} ticks offline...")
            print(f"Partida cargada. Tick: {sim.time_system.tick_count:,}")
        else:
            print("Error cargando partida. Iniciando nueva...")
            sim.initialize_new()
    else:
        print("Iniciando nueva simulación...")
        sim.initialize_new()

    # Inicializar renderer
    renderer = Renderer(config)
    sim.renderer = renderer

    # Centrar cámara en primera tribu
    if sim.tribes:
        first_tribe = list(sim.tribes.values())[0]
        renderer.camera.center_on(
            first_tribe.territory_center_x,
            first_tribe.territory_center_y,
        )

    # Velocidad inicial: ×10 (10 ticks/seg * 10 = 100 ticks/seg)
    sim.time_system.set_speed(10.0)
    renderer.ui.current_speed_idx = 5  # Índice de ×10 en speed_options

    # Log inicial
    alive = sim.get_alive_individuals()
    renderer.ui.event_log.add(
        sim.time_system.tick_count,
        f"Simulación iniciada: {len(alive)} individuos, {len(sim.tribes)} tribus",
        "info",
    )

    print(f"Individuos vivos: {len(alive)}")
    print("Controles: WASD=mover, Scroll=zoom, Click=seleccionar, Space=pausa")
    print()

    # Estado de seguimiento de individuo
    follow_index = -1

    # Loop principal
    last_time = time.time()

    try:
        while sim.running:
            current_time = time.time()
            dt = current_time - last_time
            last_time = current_time

            # Limitar dt para evitar saltos grandes
            dt = min(dt, 0.1)

            # Procesar eventos
            commands = renderer.handle_events()
            for cmd in commands:
                if cmd["command"] == "quit":
                    sim.running = False
                elif cmd["command"] == "toggle_pause":
                    sim.time_system.toggle_pause()
                elif cmd["command"] == "set_speed":
                    sim.time_system.set_speed(cmd["value"])
                elif cmd["command"] == "speed_up":
                    idx = renderer.ui.current_speed_idx
                    if idx < len(renderer.ui.speed_options) - 1:
                        renderer.ui.current_speed_idx = idx + 1
                        sim.time_system.set_speed(renderer.ui.speed_options[idx + 1])
                elif cmd["command"] == "speed_down":
                    idx = renderer.ui.current_speed_idx
                    if idx > 0:
                        renderer.ui.current_speed_idx = idx - 1
                        sim.time_system.set_speed(renderer.ui.speed_options[idx - 1])
                elif cmd["command"] in ("follow_next", "follow_prev"):
                    alive = [i for i in sim.individuals if i.is_alive]
                    if alive:
                        if cmd["command"] == "follow_next":
                            follow_index = (follow_index + 1) % len(alive)
                        else:
                            follow_index = (follow_index - 1) % len(alive)
                        target = alive[follow_index]
                        renderer.ui.selected_individual = target
                        renderer.ui.selected_building = None
                        renderer.ui.selected_animal = None
                        renderer.ui.selected_food = None
                        renderer.ui.selected_resource = None
                        renderer.ui.selected_crop_plot = None
                        renderer.ui.selected_tile = None
                        renderer.ui.following = True
                        renderer.sprite_renderer.set_selected(target.id)
                        renderer.camera.center_on(target.x, target.y)
                        renderer.camera.consume_user_moved()  # Limpiar flag
                elif cmd["command"] == "goto_day":
                    target_day = cmd["day"]
                    target_tick = target_day * 86400
                    if target_tick > sim.time_system.tick_count:
                        renderer.ui.fast_forwarding = True
                        renderer.ui.fast_forward_target_tick = target_tick
                        renderer.ui.fast_forward_start_tick = sim.time_system.tick_count
                        # Pausar el tiempo normal para que el avance rápido controle
                        sim.time_system.paused = True
                elif cmd["command"] == "restart":
                    follow_index = -1
                    renderer.ui.following = False
                    sim.reset()
                    sim.time_system.set_speed(10.0)
                    renderer.ui.current_speed_idx = 5
                    # Centrar cámara en primera tribu
                    if sim.tribes:
                        first_tribe = list(sim.tribes.values())[0]
                        renderer.camera.center_on(
                            first_tribe.territory_center_x,
                            first_tribe.territory_center_y,
                        )
                    print("Simulación reiniciada.")
                elif cmd["command"] == "click":
                    renderer.select_at(
                        cmd["pos"], sim.individuals,
                        buildings=sim.building_system.buildings,
                        world=sim.world,
                        crop_plots=sim.agriculture_system.crop_plots,
                    )
                    # Si se seleccionó un individuo con click, seguirlo
                    if renderer.ui.selected_individual:
                        renderer.ui.following = True
                        # Actualizar índice de seguimiento
                        alive = [i for i in sim.individuals if i.is_alive]
                        try:
                            follow_index = alive.index(renderer.ui.selected_individual)
                        except ValueError:
                            follow_index = -1
                    else:
                        renderer.ui.following = False

            # Avance rápido: procesar muchos ticks por frame sin renderizar mundo
            if renderer.ui.fast_forwarding:
                target = renderer.ui.fast_forward_target_tick
                ticks_per_frame = 2000
                for _ in range(ticks_per_frame):
                    if sim.time_system.tick_count >= target:
                        renderer.ui.fast_forwarding = False
                        sim.time_system.paused = False
                        break
                    if not renderer.ui.fast_forwarding:
                        # Cancelado por ESC
                        sim.time_system.paused = False
                        break
                    sim.time_system.tick_count += 1
                    sim._process_one_tick()

            # Tick de simulación
            sim.tick(dt)

            # Preparar info de clima para UI
            weather_state = sim.weather_system.state
            precip_names = {0: "", 1: "Lluvia leve", 2: "Lluvia fuerte", 3: "Nieve"}
            tile_center = sim.world.get_tile(
                sim.config.world_width // 2, sim.config.world_height // 2,
            )
            effective_temp = sim.weather_system.get_effective_temperature(
                tile_center.base_temperature if tile_center else 20.0,
                sim.time_system.season,
                sim.time_system.day_temperature_mod,
            )
            weather_info = {
                "precipitation": precip_names.get(weather_state.precipitation, ""),
                "temperature": effective_temp,
            }

            # Seguimiento de individuo: romper si el usuario movió la cámara
            if renderer.ui.following and renderer.camera.consume_user_moved():
                renderer.ui.following = False

            # Seguimiento de individuo: centrar cámara en el individuo seguido
            if renderer.ui.following and renderer.ui.selected_individual:
                target = renderer.ui.selected_individual
                if target.is_alive:
                    renderer.camera.center_on(target.x, target.y)
                else:
                    # El individuo murió, dejar de seguir
                    renderer.ui.following = False

            # Pasar referencia de parcelas a UI para panel de huerto
            renderer.ui.crop_plots = sim.agriculture_system.crop_plots

            # Renderizar
            renderer.render(
                sim.world,
                sim.individuals,
                sim.tribes,
                sim.time_system.tick_count,
                sim.time_system.season,
                sim.time_system.speed_multiplier,
                sim.time_system.paused,
                buildings=sim.building_system.buildings,
                daylight_factor=sim.time_system.daylight_factor,
                weather_info=weather_info,
                crop_plots=sim.agriculture_system.crop_plots,
            )

            # Debug info
            if debug and sim.time_system.tick_count % 1000 == 0:
                alive_count = sum(1 for i in sim.individuals if i.is_alive)
                fps = renderer.get_fps()
                print(
                    f"Tick: {sim.time_system.tick_count:,} | "
                    f"Vivos: {alive_count} | "
                    f"FPS: {fps:.0f}",
                )

    except KeyboardInterrupt:
        print("\nInterrumpido por el usuario.")

    finally:
        # Guardar antes de salir
        print("Guardando partida...")
        sim.save()
        renderer.cleanup()
        print("¡Hasta la próxima!")


if __name__ == "__main__":
    main()
