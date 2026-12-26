"""Reproducible experiments and explicit numerical acceptance criteria."""

from math import atan, degrees, log2, radians, sin, sqrt, tan

from src.physics_core import (
    EARTH_RADIUS, Profile, apparent_conditions, bisect, continuous_leg, layered_turn, trace,
)


EYE = 0.5
BASE = Profile()
TARGET_X = 280.0
TARGET_Z = 0.65


def trajectory(profile, angle, *, eye=EYE, distance=360, step=0.25):
    def optics(z):
        return profile.index(z), profile.index_gradient(z)
    return trace(optics, eye, radians(angle), distance, step)


def profile_rows():
    return [
        (z, BASE.temperature(z) - 273.15, BASE.index(z), BASE.index_gradient(z))
        for z in (0, 0.005, 0.01, 0.02, 0.04, 0.06, 0.10, 0.20, 0.50, 1, 2)
    ]


def scenario_rows():
    for eye in (0.3, 0.5, 1.5):
        for scale in (0.02, 0.08, 0.20):
            for excess in (5, 10, 20, 30):
                beta = Profile(excess, scale).critical_angle(eye)
                yield eye, scale, excess, degrees(beta), eye / tan(beta)


def distance_rows():
    for distance in (100, 1000, 10000):
        cases = (("flat", 0.5), ("sphere", 0.5))
        if distance == 10000:
            cases += (("sphere", 20.0),)
        for geometry, eye in cases:
            for turn in (0.0, 0.005):
                angle, delta, horizon = apparent_conditions(
                    distance, eye, turn, BASE.scale, sphere=geometry == "sphere",
                )
                x_turn = None
                residual = None
                if delta is not None:
                    profile = Profile(delta, BASE.scale)
                    if geometry == "flat":
                        q = profile.index(turn)
                        x_turn = continuous_leg(profile, turn, eye, q, panels=4096)
                        residual = profile.index_difference(eye, turn) - 2 * profile.index(eye) * sin(angle / 2) ** 2
                    else:
                        q = profile.normalized_spherical_index(turn)
                        residual = profile.spherical_index_difference(eye, turn) - (
                            2 * profile.normalized_spherical_index(eye) * sin(angle / 2) ** 2
                        )
                        # d(Rφ)/dz = (R/r)q/sqrt(Q(z)^2-q²).
                        panels = 4096
                        du = sqrt(eye - turn) / panels
                        gradient = profile.spherical_index_gradient(turn)
                        total = 2 * q / (1 + turn / EARTH_RADIUS) / sqrt(2 * q * gradient)
                        for j in range(1, panels + 1):
                            u = j * du
                            z = turn + u * u
                            diff = profile.spherical_index_difference(z, turn)
                            value = profile.normalized_spherical_index(z)
                            integrand = 2 * u * q / ((1 + z / EARTH_RADIUS) * sqrt(diff * (value + q)))
                            weight = 1 if j == panels else (4 if j % 2 else 2)
                            total += weight * integrand
                        x_turn = total * du / 3
                    assert abs(residual) < 5e-14
                status = "grazing_limit" if turn == 0 else "interior_turn"
                if angle is None:
                    status = "beyond_geometric_horizon"
                elif delta is None:
                    status = "no_solution_in_0_to_70_K"
                yield (
                    geometry, distance, eye, turn, status,
                    None if angle is None else degrees(angle), delta, horizon, x_turn, residual,
                )


def imaging():
    angles = [i / 1000 for i in range(-300, 351)]
    mapping = []

    def endpoint(angle, step=0.25):
        return trajectory(BASE, angle, distance=TARGET_X, step=step)[-1]

    for angle in angles:
        x, height, alpha = endpoint(angle)
        if x == TARGET_X:
            mapping.append((angle, height, degrees(alpha)))
    solutions = []
    for (a, za, _), (b, zb, _) in zip(mapping, mapping[1:]):
        if b - a > 0.001001 or (za - TARGET_Z) * (zb - TARGET_Z) >= 0:
            continue
        angle = bisect(lambda candidate: endpoint(candidate, 0.125)[1] - TARGET_Z, a, b)
        x, z, alpha = endpoint(angle, 0.125)
        derivative = -(endpoint(angle + 0.00001)[1] - endpoint(angle - 0.00001)[1]) / 0.00002
        orientation = "upright" if derivative > 0 else "inverted"
        turn = BASE.turn(EYE, radians(angle))
        assert x == TARGET_X and abs(z - TARGET_Z) < 1e-10
        assert (turn is None) == (orientation == "upright")
        solutions.append((orientation, TARGET_X, TARGET_Z, angle, derivative, turn))
    assert {row[0] for row in solutions} == {"upright", "inverted"}
    return mapping, solutions


def convergence():
    angle = radians(0.28)
    turn = BASE.turn(EYE, angle)
    q = BASE.index(turn)
    reference = continuous_leg(BASE, turn, EYE, q, panels=8192)
    assert abs(reference - continuous_leg(BASE, turn, EYE, q, panels=4096)) < 1e-8
    # Independently locate alpha = 0 in the full temperature-profile RK4 run.
    def near_turn(x):
        return trajectory(BASE, 0.28, distance=x, step=0.25)[-1]

    rk_turn_x = bisect(lambda x: near_turn(x)[2], reference - 1, reference + 1)
    assert abs(rk_turn_x - reference) < 2e-7
    assert abs(near_turn(rk_turn_x)[1] - turn) < 1e-9
    rows = []
    for count in (10, 20, 40, 80, 160, 320, 640, 1280):
        for linear in (False, True):
            z, x = layered_turn(BASE, EYE, angle, count, linear=linear)
            rows.append((
                "linear_n2" if linear else "midpoint_n", count, EYE / count,
                z, x, None if z is None else abs(z - turn),
                None if z is None else abs(x - reference), turn, reference,
            ))
    assert rows[-1][5] < rows[1][5] and rows[-1][6] < rows[1][6]
    assert rows[-1][5] < rows[-2][5] and rows[-1][6] < rows[-2][6]

    # Homogeneous straight-line case and an exact, non-zero gradient benchmark.
    uniform_slope = 0.005
    z_flat = trace(lambda z: (1.00026, 0), EYE, atan(uniform_slope), 70, 4)[-1][1]
    flat_error = abs(z_flat - (EYE - 70 * uniform_slope))
    assert flat_error < 2e-14
    n0, gradient_n2, case_angle = 1.00026, 0.003, 0.03
    p = n0 / sqrt(1 + tan(case_angle) ** 2)
    curvature = gradient_n2 / (2 * p * p)
    x_end = 35
    eye = 1
    z_exact = eye - tan(case_angle) * x_end + 0.5 * curvature * x_end**2

    def optics(z):
        n = sqrt(n0**2 + gradient_n2 * (z - eye))
        return n, gradient_n2 / (2 * n)

    rk = []
    for steps in (8, 16, 32, 64):
        h = x_end / steps
        z_num = trace(optics, eye, case_angle, x_end, h)[-1][1]
        error = abs(z_num - z_exact)
        rk.append((steps, h, z_exact, z_num, error, None if not rk else log2(rk[-1][4] / error)))
    assert all(3.8 < row[-1] < 4.2 for row in rk[1:])
    return rows, rk, flat_error
