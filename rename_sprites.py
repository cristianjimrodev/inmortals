"""Script para renombrar sprites de individuos_m: rellenar huecos _frameXX."""
import os
import re
from pathlib import Path

DIR = Path(r"C:\Users\crist\Documents\Inmortals\src\assets\individuos_m")

groups = {}

frame_pattern = re.compile(r"^(individuo_m_tribu_\w+?_(abajo|arriba|lateral))_frame(\d+)\.png$")
unframed_pattern = re.compile(r"^(individuo_m_tribu_\w+?_(abajo|arr?iba|lateral))(\d*)\.png$")

for f in sorted(os.listdir(DIR)):
    if not f.endswith(".png"):
        continue
    m = frame_pattern.match(f)
    if m:
        key = m.group(1)
        frame_num = int(m.group(3))
        if key not in groups:
            groups[key] = {"framed": [], "unframed": []}
        groups[key]["framed"].append(frame_num)
        continue
    m = unframed_pattern.match(f)
    if m:
        prefix = m.group(1)
        fixed_prefix = prefix.replace("_ariba", "_arriba")
        if fixed_prefix not in groups:
            groups[fixed_prefix] = {"framed": [], "unframed": []}
        groups[fixed_prefix]["unframed"].append(f)
        continue
    print(f"IGNORADO: {f}")

renames = []

for key in sorted(groups):
    data = groups[key]
    framed = sorted(data["framed"])
    unframed = sorted(data["unframed"])
    if not unframed:
        continue

    # Rango total: al menos max_frame+1 o frames+unframed
    max_existing = max(framed) if framed else -1
    total_needed = max(max_existing + 1, len(framed) + len(unframed))

    occupied = set(framed)
    gaps = sorted(set(range(total_needed)) - occupied)

    # Si hay mas archivos que huecos, los sobrantes van al final
    extra_start = total_needed
    all_targets = gaps[:]
    if len(unframed) > len(gaps):
        for i in range(len(unframed) - len(gaps)):
            all_targets.append(extra_start + i)

    print(f"\n{key}:")
    print(f"  Existentes ({len(framed)}): {framed}")
    print(f"  Sin frame ({len(unframed)}): {[os.path.basename(f) for f in unframed]}")
    print(f"  Huecos: {gaps}")
    for i, target in enumerate(all_targets[:len(unframed)]):
        old_name = unframed[i]
        new_name = f"{key}_frame{target:02d}.png"
        renames.append((old_name, new_name))
        print(f"  {old_name} -> {new_name}")

print(f"\n{'='*60}")
print(f"Total renombramientos: {len(renames)}")

# Ejecutar renombramientos
for old_name, new_name in renames:
    old_path = DIR / old_name
    new_path = DIR / new_name
    if new_path.exists():
        print(f"CONFLICTO (ya existe): {new_name}")
        continue
    os.rename(old_path, new_path)
    print(f"OK: {old_name} -> {new_name}")

print("\nRenombrado completado.")
