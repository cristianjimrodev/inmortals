"""Verificar que acciones custom (10-49) no afectan necesidades básicas."""
from src.systems.actions import ActionSystem
from src.core.config import SimConfig, NUM_BASIC_NEEDS

a = ActionSystem(SimConfig())

# Verificar acciones 10-49: ninguna debe afectar necesidades basicas (0-4)
violations = []
for act in a.actions[10:]:
    for i in range(NUM_BASIC_NEEDS):
        if act.need_effects[i] != 0.0:
            violations.append((act.id, i, act.need_effects[i]))
if violations:
    print(f"FALLO: {len(violations)} violaciones:")
    for v in violations:
        print(f"  Accion {v[0]}, necesidad {v[1]}, efecto={v[2]:.2f}")
else:
    print("OK: Acciones 10-49 no tienen efectos en necesidades basicas")

# Verificar acciones 0-9: SI pueden afectar basicas excepto hambre
basic_effects = 0
hunger_violation = False
for act in a.actions[:10]:
    for i in range(1, NUM_BASIC_NEEDS):
        if act.need_effects[i] != 0.0:
            basic_effects += 1
    if act.need_effects[0] != 0.0:
        print(f"FALLO: Accion {act.id} afecta hambre con {act.need_effects[0]:.2f}")
        hunger_violation = True

if not hunger_violation:
    print(f"OK: Acciones 0-9 tienen {basic_effects} efectos en necesidades basicas (excepto hambre)")
