"""Research experiments for the expanded inferior-mirage study."""

import csv
from dataclasses import dataclass
from math import acos, asin, ceil, cos, degrees, pi, sin, sqrt

import numpy as np

from src.analysis import BASE, EYE, TARGET_X, TARGET_Z, convergence, distance_rows, imaging
from src.physics_core import (
    A, EARTH_RADIUS, P0, T_INF, Profile, apparent_conditions, bisect, continuous_leg, layered_turn,
)


SOURCE_HEIGHTS = np.round(np.arange(0.05, 1.501, 0.025), 3)
SOURCE_DISTANCES = np.arange(60, 651, 10)
EYE_HEIGHTS = (0.25, 0.50, 1.00, 1.50)
SEED = 20261224
DRAWS = 12_000


@dataclass(frozen=True)
class ThermalLayer:
    shape: str = "exponential"
    delta: float = 20.0
    scale: float = 0.02
    ambient: float = T_INF
    pressure: float = P0

    def excess_shape(self, z):
        if self.shape == "exponential":
            return np.exp(-z / self.scale)
        return (1 + z / (2 * self.scale)) ** -2

    def optics(self, z):
        excess = self.delta * self.excess_shape(z)
        temperature = self.ambient + excess
        falloff = self.scale if self.shape == "exponential" else self.scale + z / 2
        n = 1 + A * self.pressure / temperature
        return n, A * self.pressure * excess / (falloff * temperature**2)

    def edge(self, eye):
        eye_index, _ = self.optics(eye)
        eye_temp = self.ambient + self.delta * self.excess_shape(eye)
        ground_temp = self.ambient + self.delta
        contrast = A * self.pressure * (ground_temp - eye_temp) / (ground_temp * eye_temp)
        return eye / np.tan(2 * np.arcsin(np.sqrt(contrast / (2 * eye_index))))


def bundle(layer, eye, distances, *, resolution=1, step=0.5, angles=None):
    """RK4 ray fan at fixed output planes; mask after contact with z=0."""
    critical = np.arctan2(eye, layer.edge(eye))
    angle = np.unique(np.concatenate((
        np.linspace(-np.arctan2(eye, 50), -1.01 * critical, 401 * resolution),
        np.linspace(-1.01 * critical, critical, 801 * resolution),
        np.linspace(critical, 0.049, 241 * resolution),
    ))) if angles is None else np.asarray(angles, dtype=float)
    z = np.full_like(angle, eye)
    alpha = angle.copy()
    active = np.ones_like(angle, dtype=bool)

    def field(height, slope):
        # Values below the absorbing boundary are only provisional RK stages.
        index, gradient = layer.optics(np.maximum(height, 0))
        return np.tan(slope), gradient / index

    x = 0.0
    for target in distances:
        count = ceil((target - x) / step)
        h = (target - x) / count
        for _ in range(count):
            v1, a1 = field(z, alpha)
            v2, a2 = field(z + h * v1 / 2, alpha + h * a1 / 2)
            v3, a3 = field(z + h * v2 / 2, alpha + h * a2 / 2)
            v4, a4 = field(z + h * v3, alpha + h * a3)
            previous_z = z.copy()
            previous_slope = v1
            z += h * (v1 + 2 * v2 + 2 * v3 + v4) / 6
            alpha += h * (a1 + 2 * a2 + 2 * a3 + a4) / 6
            end_slope = np.tan(alpha)
            c3 = 2 * previous_z - 2 * z + h * (previous_slope + end_slope)
            c2 = -3 * previous_z + 3 * z - h * (2 * previous_slope + end_slope)
            c1 = h * previous_slope
            disc = c2 * c2 - 3 * c3 * c1
            with np.errstate(divide="ignore", invalid="ignore"):
                t = np.where(np.abs(c3) > 1e-20,
                             (-c2 + np.sqrt(np.maximum(disc, 0))) / (3 * c3),
                             -c1 / (2 * c2))
            is_min = (np.abs(c3) > 1e-20) | (c2 > 0)
            candidate = (disc >= 0) & is_min & np.isfinite(t) & (t > 0) & (t < 1)
            safe_t = np.where(candidate, t, 0.0)
            minimum = ((c3 * safe_t + c2) * safe_t + c1) * safe_t + previous_z
            interior_ground = candidate & (minimum <= 0)
            active &= (z > 0) & ~interior_ground
            z[~active] = 0
            alpha[~active] = 0
        yield target, angle, np.where(active, z, np.nan)
        x = target


def crossings(angle, height, targets):
    """Find all adjacent brackets and estimate apparent angle per source height."""
    valid = np.isfinite(height[:-1]) & np.isfinite(height[1:])
    indices = np.flatnonzero(valid & (height[:-1] != height[1:]))
    results = []
    for target in targets:
        roots = []
        for i in indices[(target >= np.minimum(height[indices], height[indices + 1])) &
                         (target < np.maximum(height[indices], height[indices + 1]))]:
            slope = (angle[i + 1] - angle[i]) / (height[i + 1] - height[i])
            roots.append((float(angle[i] + slope * (target - height[i])), float(slope)))
        results.append(roots)
    return results


def focal_fold(angle, height):
    i = int(np.nanargmin(height))
    if not 0 < i < len(height) - 1 or not np.isfinite(height[i - 1:i + 2]).all():
        return None, None
    u = angle[i - 1:i + 2] - angle[i]
    a, b, c = np.polyfit(u, height[i - 1:i + 2], 2)
    if a <= 0:
        return None, None
    minimum = -b / (2 * a)
    if not u[0] <= minimum <= u[2]:
        return None, None
    return float(angle[i] + minimum), float(c - b*b/(4*a))


def imaging_grid():
    cells, folds, slices = [], [], []
    layer = ThermalLayer()
    for eye in EYE_HEIGHTS:
        ranges = sorted(set(SOURCE_DISTANCES) | {280})
        for distance, angle, heights in bundle(layer, eye, ranges):
            theta, fold = focal_fold(angle, heights)
            folds.append((eye, distance, None if theta is None else degrees(theta), fold))
            for source_z, roots in zip(SOURCE_HEIGHTS, crossings(angle, heights, SOURCE_HEIGHTS)):
                upright = sum(slope > 0 for _, slope in roots)
                inverted = len(roots) - upright
                separation = max((a for a, _ in roots), default=0) - min((a for a, _ in roots), default=0)
                cells.append((eye, distance, source_z, upright, inverted, degrees(separation) if len(roots) > 1 else None))
            if eye == EYE and distance in (100, 160, 280, 450):
                slices.extend((distance, degrees(a), None if not np.isfinite(z) else float(z)) for a, z in zip(angle, heights))
    return cells, folds, slices


def infer_profiles():
    """Fit equal apparent near-edge distance, then predict a second observable."""
    model_edge = float(ThermalLayer().edge(EYE))
    fitted = []
    for shape in ("exponential", "rational"):
        for scale in np.geomspace(0.006, 0.35, 34):
            delta = bisect(lambda d: ThermalLayer(shape, d, scale).edge(EYE) - model_edge, 0.1, 70)
            layer = ThermalLayer(shape, delta, scale)
            _, angle, height = next(bundle(layer, EYE, (TARGET_X,), step=0.75))
            roots = crossings(angle, height, (TARGET_Z,))[0]
            fold_angle, fold_z = focal_fold(angle, height)
            upright = [a for a, slope in roots if slope > 0]
            inverted = [a for a, slope in roots if slope < 0]
            separation = degrees(upright[-1] - inverted[0]) if upright and inverted else None
            fitted.append((shape, scale, delta, layer.edge(EYE), fold_z, separation, len(roots)))
    return fitted


def inversion_resolution():
    _, target_solutions = imaging()
    target = sorted(-row[3] for row in target_solutions)
    records = []
    for resolution, step in ((1, 0.75), (2, 0.375), (4, 0.1875)):
        _, angle, height = next(bundle(ThermalLayer(), EYE, (TARGET_X,), resolution=resolution, step=step))
        roots = sorted(degrees(a) for a, _ in crossings(angle, height, (TARGET_Z,))[0])
        assert len(roots) == 2
        _, fold_z = focal_fold(angle, height)
        records.append((resolution, step, *roots, max(abs(a - b) for a, b in zip(roots, target)), fold_z))
    assert records[-1][4] < 2e-6 and abs(records[-1][5] - records[-2][5]) < 1e-4
    return records


def verify_visibility(cells):
    all_counts = {r[:3]: r[3:5] for r in cells}
    targets = (0.05, 0.15, 0.35, 0.65, 1.25)
    rows = []
    for eye in EYE_HEIGHTS:
        for distance, angle, heights in bundle(
            ThermalLayer(), eye, (100, 280, 450, 650), resolution=2, step=0.25,
        ):
            for source_z, roots in zip(targets, crossings(angle, heights, targets)):
                up = sum(slope > 0 for _, slope in roots)
                down = len(roots) - up
                coarse = all_counts[eye, distance, source_z]
                rows.append((eye, distance, source_z, *coarse, up, down, coarse == (up, down)))
    return rows


def layer_risk():
    rows = []
    critical = BASE.critical_angle(EYE)
    fractions = (*np.linspace(0.15, 0.9, 10), 0.94, 0.965, 0.98, 0.99, 1.005, 1.03)
    for ratio in fractions:
        angle = critical * ratio
        benchmark_z = BASE.turn(EYE, angle)
        benchmark_x = None if benchmark_z is None else continuous_leg(
            BASE, benchmark_z, EYE, BASE.index(benchmark_z), panels=4096,
        )
        for count in (10, 20, 40, 80, 160, 320, 640, 1280):
            for linear in (False, True):
                z, x = layered_turn(BASE, EYE, angle, count, linear=linear)
                status = ("turn" if z is not None else "ground")
                if (z is None) != (benchmark_z is None):
                    status = "missed_turn" if z is None else "false_turn"
                rows.append((
                    "linear_n2" if linear else "midpoint_n", count, ratio, degrees(angle), status,
                    benchmark_z, benchmark_x, z, x,
                    None if z is None or benchmark_z is None else z - benchmark_z,
                    None if z is None or benchmark_x is None else x - benchmark_x,
                ))
    return rows


def spherical_ranges():
    rows = []
    for distance in (100, 1000, 10000):
        for eye in (0.2, 0.5, 1, 1.5, 2, 5, 8, 10, 15, 20):
            for scale in (0.02, 0.08, 0.2):
                beta, delta, horizon = apparent_conditions(distance, eye, 0.005, scale, sphere=True)
                status = "outside_horizon" if beta is None else ("feasible" if delta is not None else "outside_bracket")
                rows.append((distance, eye, scale, horizon, None if beta is None else degrees(beta), delta, status))
    return rows


def input_uncertainty():
    rng = np.random.default_rng(SEED)
    nominal = np.array([0.5, 20, 0.02, 303.15, 101325])
    deviation = np.array([0.01, 2, 0.004, 2, 800])
    names = ("eye_m", "delta_K", "scale_m", "ambient_K", "pressure_Pa")
    values = nominal + rng.uniform(-1, 1, (DRAWS, len(nominal))) * deviation

    def near_edge(inputs):
        eye, delta, scale, ambient, pressure = inputs.T
        return ThermalLayer("exponential", delta, scale, ambient, pressure).edge(eye)

    def summary(name, output):
        low, median, high = np.percentile(output, (2.5, 50, 97.5))
        return name, float(low), float(median), float(high), float(np.std(output))

    all_runs = near_edge(values)
    rows = [summary("all_inputs", all_runs)]
    for index, name in enumerate(names):
        one = np.broadcast_to(nominal, values.shape).copy()
        one[:, index] = values[:, index]
        rows.append(summary(name, near_edge(one)))
    beta = np.arctan2(0.5, ThermalLayer().edge(0.5))
    angular_error = rng.uniform(-0.01, 0.01, DRAWS) * pi / 180
    rows.append(summary("angle_readout", 0.5 / np.tan(beta + angular_error)))
    samples = [(*sample, distance) for sample, distance in zip(values.tolist(), all_runs.tolist())]
    return rows, samples


def field_angles(path):
    rows = []
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            eye = float(row["eye_m"])
            observed = float(row["optical_horizon_depression_mrad"])
            caustic = float(row["caustic_depression_mrad"])
            geometry = acos(EARTH_RADIUS / (EARTH_RADIUS + eye)) * 1e3
            rows.append((
                row["day_july_1978"], row["time_est"], row["target"], eye,
                observed, caustic, geometry, observed - geometry, observed - caustic,
                1e6 * (2 * sin(observed / 2000) ** 2 - eye / EARTH_RADIUS * cos(observed / 1000)),
            ))
    assert len(rows) == 9 and all(r[7] > 0 and r[8] > 0 for r in rows)
    return rows


def experiments(root):
    cells, folds, slices = imaging_grid()
    inverse = infer_profiles()
    checks = inversion_resolution()
    grid_checks = verify_visibility(cells)
    risk = layer_risk()
    ranges = spherical_ranges()
    uncertainty, samples = input_uncertainty()
    angles = field_angles(root / "data/raw/fraser_1979_angles.csv")
    dist = list(distance_rows())
    verification, rk, flat = convergence()
    assert len(cells) == len(EYE_HEIGHTS) * len(SOURCE_DISTANCES) * len(SOURCE_HEIGHTS)
    assert len(inverse) == 68 and len(risk) == 256 and len(ranges) == 90 and len(samples) == DRAWS
    assert all(abs(row[3] - ThermalLayer().edge(EYE)) < 1e-9 for row in inverse)
    return {
        "visibility": ("eye_m distance_m source_height_m upright_count inverted_count separation_deg", cells),
        "fold": ("eye_m distance_m fold_elevation_deg fold_height_m", folds),
        "angular_slices": ("distance_m elevation_deg source_height_m", slices),
        "inverse": ("profile H_m delta_T_K apparent_edge_m fold_height_m separation_deg image_count", inverse),
        "ray_verification": ("angular_density dx_m inverted_angle_deg upright_angle_deg max_abs_error_deg fold_height_m", checks),
        "grid_verification": ("eye_m distance_m source_height_m base_upright base_inverted refined_upright refined_inverted agree", grid_checks),
        "layer_risk": ("method layers angle_over_critical depression_deg state reference_turn_m reference_range_m layer_turn_m layer_event_range_m signed_height_error_m signed_range_error_m", risk),
        "spherical_grid": ("apparent_m eye_m H_m horizon_m depression_deg delta_T_K state", ranges),
        "input_budget": ("factor p025_m median_m p975_m standard_deviation_m", uncertainty),
        "input_draws": ("eye_m delta_T_K H_m ambient_K pressure_Pa near_edge_m", samples),
        "fraser_comparison": ("day time target eye_m measured_horizon_mrad measured_caustic_mrad geometric_horizon_mrad horizon_excess_mrad caustic_to_horizon_mrad effective_contrast_ppm", angles),
    }, (dist, verification, rk, flat)
