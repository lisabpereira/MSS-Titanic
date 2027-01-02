"""
calibrate.py  (>>> NEW FILE, Ann-Laure)
Reproduces the calibration of the new parameters in config.py and prints the
validation tables (departure times and boat occupancy vs the historical log).

IMPORTANT for the report (guidelines 7.1):
  - boarding_attempt_prob is CALIBRATED on historical saved-by-group -> matching
    those numbers is NOT validation.
  - Departure times and boat occupancy were not used to fit boarding_attempt_prob
    -> they are the validation check (the lowering-team numbers were chosen on
    departure times, so say so).

Run:  python calibrate.py
"""
import copy
import itertools
import statistics as st

import model_BaselineS0 as model
from config_BaselineS0 import get_scenario_params

GROUPS = ["first_class", "second_class", "third_class", "crew"]
CATS = ["women_and_children", "men"]


def departure_rmse(params: dict, n: int = 15) -> float:
    """RMSE (min) between mean simulated and historical departure time per boat (not launched = 170)."""
    hist = {row[0]: row[2] for row in params["historical_departures"]}
    dep: dict[str, list[float]] = {}
    for k in range(n):
        for b in model.run_simulation(params, seed=k)["boats_summary"]:
            dep.setdefault(b["boat_id"], []).append(b["departure_min"])
    err = []
    for bid, hd in hist.items():
        v = dep.get(bid, []) + [170.0] * (n - len(dep.get(bid, [])))
        err.append((st.mean(v) - hd) ** 2)
    return (sum(err) / len(err)) ** 0.5


def grid_search_teams(base: dict) -> None:
    """Step 1: number of lowering teams, early loading time and boarding start vs departure times."""
    res = []
    for ts, tp, early, bs in itertools.product([2, 3, 4], [2, 3], [(15, 30), (10, 20), (5, 15)], [45, 50]):
        p = copy.deepcopy(base)
        p["lowering_teams_per_side"] = {"starboard": ts, "port": tp}
        p["loading_duration_early_min"] = early
        p["boarding_start_min"] = bs
        res.append((round(departure_rmse(p), 1), ts, tp, early, bs))
    print("Best (RMSE min, teams stbd, teams port, early loading, boarding start):")
    for r in sorted(res)[:5]:
        print("  ", r)


def calibrate_attempt_probs(base: dict, iterations: int = 12, n: int = 40) -> dict:
    """Step 2: multiplicative fixed-point update of boarding_attempt_prob towards historical saved counts."""
    target = base["historical_outcomes"]["saved"]
    probs = {g: {c: 1.0 for c in CATS} for g in GROUPS}
    p = copy.deepcopy(base)
    for it in range(iterations):
        p["boarding_attempt_prob"] = copy.deepcopy(probs)
        runs = [model.run_simulation(p, seed=1000 + k) for k in range(n)]   # seeds 1000+ (not the experiment seeds)
        for g in GROUPS:
            for c in CATS:
                obs = st.mean(r["saved_by_group"][g][c] for r in runs)
                probs[g][c] = min(1.0, max(0.01, probs[g][c] * (target[g][c] / max(obs, 0.5)) ** 0.8))
    return {g: {c: round(probs[g][c], 2) for c in CATS} for g in GROUPS}


def validation_report(params: dict, n: int = 100) -> None:
    """Prints saved by group and departure/occupancy per boat vs history (seeds 0..n-1)."""
    target = params["historical_outcomes"]["saved"]
    runs = [model.run_simulation(params, seed=k) for k in range(n)]
    saved = [r["saved"] for r in runs]
    print(f"Saved: mean {st.mean(saved):.1f} (sd {st.stdev(saved):.1f}) vs historical {target['total']['total']}")
    for g in GROUPS:
        for c in CATS:
            m = st.mean(r["saved_by_group"][g][c] for r in runs)
            print(f"  {g:13s} {c:19s} sim {m:6.1f}  hist {target[g][c]:4d}")
    dep: dict[str, list[tuple[float, int]]] = {}
    for r in runs:
        for b in r["boats_summary"]:
            dep.setdefault(b["boat_id"], []).append((b["departure_min"], b["count"]))
    print("\nBoat            sim_dep hist_dep  sim_count hist_count  launched")
    for row in params["historical_departures"]:
        bid, hd, hc = row[0], row[2], row[7]
        v = dep.get(bid, [])
        if v:
            print(f"  {bid:14s} {st.mean(x[0] for x in v):6.1f} {hd:6d} {st.mean(x[1] for x in v):9.1f} {hc:8d} {len(v):6d}/{n}")
        else:
            print(f"  {bid:14s}   (never launched)")


if __name__ == "__main__":
    base = get_scenario_params()
    grid_search_teams(base)
    print("\nCalibrated boarding_attempt_prob:", calibrate_attempt_probs(base))
    print()
    validation_report(base)
