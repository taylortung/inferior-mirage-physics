"""Check imaging boundaries and near-critical ground events."""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from src.physics_core import Profile, continuous_leg, layered_turn, trace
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

# Verify steep-ray ground clamping in trace() avoids negative-z blowup.
for steep_profile, steep_angle, steep_step in (
    (Profile(), 5.0, 1.0),
    (Profile(), 15.0, 1.0),
    (Profile(), 45.0, 1.0),
    (Profile(scale=0.006), 45.0, 2.0),
):
    path = trace(lambda z, pr=steep_profile: (pr.index(z), pr.index_gradient(z)),
                 0.5, np.radians(steep_angle), 50.0, steep_step)
    assert abs(path[-1][1]) < 1e-10, ("steep_ground", steep_angle, steep_step, path[-1])
print("steep_ground_cases 4 passed")

# Verify layered_turn rejects non-positive depression angles.
for bad_angle in (0.0, -0.001):
    for use_linear in (False, True):
        try:
            layered_turn(Profile(), 0.5, bad_angle, 10, linear=use_linear)
        except ValueError:
            pass
        else:
            raise AssertionError(("layered_turn_guard", bad_angle, use_linear))
print("layered_turn_guard 4 passed")

# Independently verify all feasible spherical distance cases via RK4.
from math import atan2, exp, log1p, sin, tan
from src.physics_core import A, EARTH_RADIUS, G, P0, R_AIR, T_INF

# Verify cancellation-free spherical helpers at tiny altitude steps.
p_check = Profile(0.1544, 0.02)
dq_tiny = p_check.spherical_index_difference(0.005 + 1e-9, 0.005)
dq_grad = p_check.spherical_index_gradient(0.005)
assert dq_tiny > 0 and abs(dq_tiny / 1e-9 - dq_grad) / dq_grad < 1e-5, ("sph_tiny_diff", dq_tiny, dq_grad)
print("spherical_helper_precision passed")

with (root / "data/processed/distance.csv").open(encoding="utf-8-sig", newline="") as file:
    sph_rows = [
        r for r in csv.DictReader(file)
        if r["geometry"] == "sphere" and r["delta_t_k"]
    ]
assert len(sph_rows) == 6
for sph_row in sph_rows:
    d_app = float(sph_row["apparent_m"])
    eye_sph = float(sph_row["eye_m"])
    z_turn_exp = float(sph_row["turn_height_m"])
    dt_sph = float(sph_row["delta_t_k"])
    expected_x_turn = float(sph_row["turn_distance_m"])
    phi_sph = d_app / EARTH_RADIUS
    beta_sph = atan2(eye_sph + 2 * EARTH_RADIUS * sin(phi_sph / 2) ** 2, EARTH_RADIUS * sin(phi_sph))

    def sph_rhs(zv, av, dt=dt_sph):
        zc = max(zv, 0.0)
        temp = T_INF + dt * exp(-zc / 0.02)
        dtemp = -(dt / 0.02) * exp(-zc / 0.02)
        exc = dt / T_INF
        integ = (zc + 0.02 * (log1p(exc * exp(-zc / 0.02)) - log1p(exc))) / T_INF
        press = P0 * exp(-G * integ / R_AIR)
        dpress = -press * G / (R_AIR * temp)
        idx = 1.0 + A * press / temp
        didx = A * (dpress * temp - press * dtemp) / (temp * temp)
        radius = EARTH_RADIUS + zv
        return (radius / EARTH_RADIUS) * tan(av), (radius / EARTH_RADIUS) * (didx / idx) + 1.0 / EARTH_RADIUS

    sh = 0.25 if d_app <= 1000.0 else 1.0
    sx, sz, sa = 0.0, eye_sph, -beta_sph
    found_turn = None
    while sx < expected_x_turn + 50.0:
        k1z, k1a = sph_rhs(sz, sa)
        k2z, k2a = sph_rhs(sz + sh * k1z / 2, sa + sh * k1a / 2)
        k3z, k3a = sph_rhs(sz + sh * k2z / 2, sa + sh * k2a / 2)
        k4z, k4a = sph_rhs(sz + sh * k3z, sa + sh * k3a)
        sz_new = sz + sh * (k1z + 2 * k2z + 2 * k3z + k4z) / 6
        sa_new = sa + sh * (k1a + 2 * k2a + 2 * k3a + k4a) / 6
        if sa < 0.0 <= sa_new:
            frac = -sa / (sa_new - sa)
            found_turn = (sx + sh * frac, sz + frac * (sz_new - sz))
            break
        sx, sz, sa = sx + sh, sz_new, sa_new
    assert found_turn is not None, ("sph_no_turn", d_app, eye_sph, z_turn_exp)
    assert abs(found_turn[0] - expected_x_turn) < 1e-3, ("sph_x_turn", d_app, z_turn_exp, found_turn, expected_x_turn)
    assert abs(found_turn[1] - z_turn_exp) < 1e-5, ("sph_z_turn", d_app, z_turn_exp, found_turn)
print("spherical_all_6_rk4 passed")
