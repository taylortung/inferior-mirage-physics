"""Check imaging boundaries and near-critical ground events."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from src.physics_core import Profile, continuous_leg, trace
from src.research import EYE_HEIGHTS, SOURCE_DISTANCES, SOURCE_HEIGHTS, ThermalLayer, bundle, crossings

root = Path(__file__).resolve().parents[1]
with (root / "data/processed/v2/visibility.csv").open(encoding="utf-8-sig", newline="") as file:
    old = {(float(r["eye_m"]), float(r["distance_m"]), float(r["source_height_m"])):
           (int(r["upright_count"]), int(r["inverted_count"])) for r in csv.DictReader(file)}

boundary_count = 0
changes = []
for eye in EYE_HEIGHTS:
    for distance, angles, heights in bundle(ThermalLayer(), eye, SOURCE_DISTANCES, resolution=2, step=0.25):
        original = [old[(eye, distance, z)] for z in SOURCE_HEIGHTS]
        selected = set()
        for i in range(len(original) - 1):
            if original[i] != original[i + 1]:
                selected.update((i, i + 1))
        distance_index = list(SOURCE_DISTANCES).index(distance)
        for neighbor in (distance_index - 1, distance_index + 1):
            if 0 <= neighbor < len(SOURCE_DISTANCES):
                other = SOURCE_DISTANCES[neighbor]
                selected.update(i for i, z in enumerate(SOURCE_HEIGHTS)
                                if original[i] != old[(eye, other, z)])
        for i in sorted(selected):
            roots = crossings(angles, heights, (SOURCE_HEIGHTS[i],))[0]
            refined = (sum(s > 0 for _, s in roots), sum(s < 0 for _, s in roots))
            boundary_count += 1
            if refined != original[i]:
                changes.append((eye, distance, SOURCE_HEIGHTS[i], original[i], refined))
print("boundary_cells", boundary_count, "changed", len(changes), "examples", changes[:10])
assert boundary_count > 0 and not changes

cases = 0
for eye in EYE_HEIGHTS:
    p = Profile()
    critical = p.critical_angle(eye)
    for ratio in (0.98, 0.999, 0.9999, 1.0000703281029493, 1.0001, 1.001, 1.02):
        angle = -critical * ratio
        if ratio > 1:
            q = p.index(eye) * np.cos(angle)
            ground = continuous_leg(p, 0, eye, q, turning=False, panels=8192)
            targets = (max(ground - 0.5, 0.01), ground + 0.5)
            expected = (True, False)
        else:
            targets = (650.0,)
            expected = (True,)
        results = [np.isfinite(z[0]) for _, _, z in
                   bundle(ThermalLayer(), eye, targets, step=0.25, angles=[angle])]
        if tuple(results) != expected:
            raise AssertionError((eye, ratio, targets, expected, results))
        if ratio > 1:
            path = trace(lambda z: (p.index(z), p.index_gradient(z)),
                         eye, -angle, ground + 1, 0.25)
            if abs(path[-1][0] - ground) > 0.01:
                raise AssertionError(("scalar_ground", eye, ratio, ground, path[-1]))
        cases += 1
print("near_critical_cases", cases, "passed")
