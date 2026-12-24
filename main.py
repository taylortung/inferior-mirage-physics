"""Run every experiment and generate the figures and local deliverables."""

import argparse
import csv
from pathlib import Path

from src.analysis import BASE, EYE, convergence, distance_rows, imaging, profile_rows, scenario_rows, trajectory
from src.physics_core import Profile
from src.plotting import render_figures


ROOT = Path(__file__).resolve().parent


def csv_output(folder, name, columns, rows):
    with (folder / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns.split())
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--latex", action="store_true", help="Compile the report with Tectonic")
    args = parser.parse_args()
    data = ROOT / "data" / "processed"
    data.mkdir(parents=True, exist_ok=True)
    profiles = profile_rows()
    scenarios = list(scenario_rows())
    distances = list(distance_rows())
    mapping, images = imaging()
    layers, rk, flat_error = convergence()
    results = (
        ("profile", "z_m temp_c n dn_dz_per_m", profiles),
        ("near_edge", "eye_m scale_m delta_t_k critical_depression_deg apparent_edge_m", scenarios),
        ("distance", "geometry apparent_m eye_m turn_height_m status depression_deg delta_t_k horizon_m turn_distance_m invariant_residual", distances),
        ("imaging_map", "depression_deg source_height_m source_slope_deg", mapping),
        ("imaging_solutions", "orientation source_distance_m source_height_m depression_deg dz_d_elevation_m_per_deg turn_height_m", images),
        ("layer_convergence", "method layers dz_m turn_z_m turn_x_m error_z_m error_x_m exact_z_m exact_x_m", layers),
        ("rk4_verification", "steps dx_m exact_z_m computed_z_m absolute_error_m observed_order", rk),
    )
    for name, columns, rows in results:
        csv_output(data, name + ".csv", columns, rows)
    ray_rows = []
    for experiment, cases in (
        ("angle", [(BASE, a) for a in (0.18, 0.28, 0.38)]),
        ("gradient", [(Profile(t), 0.28) for t in (10, 20, 30)]),
    ):
        for profile, angle in cases:
            ray_rows.extend(
                (experiment, EYE, angle, profile.delta_t, x, z, slope)
                for x, z, slope in trajectory(profile, angle, distance=200)
            )
    csv_output(data, "ray_paths.csv", "experiment eye_m depression_deg delta_t_k x_m z_m slope_rad", ray_rows)
    assert len(scenarios) == 36 and len(distances) == 14 and len(layers) == 16
    assert sum(row[3] is None for row in layers) == 2
    render_figures(ROOT, mapping, images, layers)

    from src.deliverables import render_deliverables
    render_deliverables(ROOT, profiles, distances, images, layers, rk, flat_error, latex=args.latex)
    print("Verified 36 observation scenarios, 14 inverse cases, 16 layer cases and two image branches.")


if __name__ == "__main__":
    main()
