"""Generate Figure 4.1 and Figure 4.2 for Section 4.1 (S0_baseline)."""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np


def make_figure_4_1(output_path: str = "fig_4_1_survival_by_group.png") -> None:
    """Grouped bar chart of S0_baseline survival rates (with 95% CI) vs. historical."""
    groups = [
        "First Class",
        "Second Class",
        "Third Class",
        "Crew",
        "Women & Children",
        "Men",
    ]

    sim_means = np.array([61.2, 41.2, 25.0, 24.4, 70.6, 20.3])
    # Half-widths derived from the reported 95% CIs in Table 4.1
    sim_ci_half = np.array([0.4, 0.4, 0.3, 0.25, 0.45, 0.15])
    hist_rates = np.array([60.0, 42.0, 25.0, 24.0, 70.4, 19.6])

    x = np.arange(len(groups))
    width = 0.36

    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(9.5, 5.0), dpi=300)

    bars_sim = ax.bar(
        x - width / 2,
        sim_means,
        width,
        yerr=sim_ci_half,
        capsize=4,
        label="S0_baseline (100 reps, mean ± 95% CI)",
        color="#2B5C8F",
        edgecolor="black",
        linewidth=0.6,
        error_kw={"elinewidth": 1.2, "ecolor": "#111111"},
    )
    bars_hist = ax.bar(
        x + width / 2,
        hist_rates,
        width,
        label="Historical benchmark",
        color="#C9A227",
        edgecolor="black",
        linewidth=0.6,
    )

    ax.set_ylabel("Survival Rate (%)")
    ax.set_xlabel("Demographic Group")
    ax.set_title("Figure 4.1 — Survival Rate by Group and Gender: S0_baseline vs. Historical")
    ax.set_xticks(x)
    ax.set_xticklabels(groups, rotation=15, ha="right")
    ax.set_ylim(0, 82)
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    ax.set_axisbelow(True)
    ax.legend(frameon=True, facecolor="white", edgecolor="#DDDDDD", loc="upper right")

    for bar in bars_sim:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 1.4, f"{h:.1f}%", ha="center", va="bottom", fontsize=8)
    for bar in bars_hist:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 1.0, f"{h:.1f}%", ha="center", va="bottom", fontsize=8)

    fig.tight_layout()
    fig.savefig(output_path, dpi=300)
    plt.close(fig)


def make_figure_4_2(
    boats_summary: list[dict] | None = None,
    output_path: str = "fig_4_2_departure_timeline_seed42.png",
) -> None:
    """Departure timeline and occupancy vs. nominal capacity for seed=42."""
    # Fallback illustrative values matching the reported seed=42 trace if not passed directly
    if boats_summary is None:
        boats_summary = [
            {"boat_id": "Boat 7", "side": "starboard", "departure_min": 68.71, "count": 48, "capacity": 65},
            {"boat_id": "Boat 5", "side": "starboard", "departure_min": 74.69, "count": 48, "capacity": 65},
            {"boat_id": "Boat 3", "side": "starboard", "departure_min": 76.5, "count": 48, "capacity": 65},
            {"boat_id": "Boat 6", "side": "port", "departure_min": 77.8, "count": 48, "capacity": 65},
            {"boat_id": "Boat 8", "side": "port", "departure_min": 79.1, "count": 48, "capacity": 65},
            {"boat_id": "Boat 9", "side": "starboard", "departure_min": 103.0, "count": 65, "capacity": 65},
            {"boat_id": "Boat 11", "side": "starboard", "departure_min": 108.5, "count": 65, "capacity": 65},
            {"boat_id": "Boat 13", "side": "starboard", "departure_min": 116.0, "count": 65, "capacity": 65},
            {"boat_id": "Boat 15", "side": "starboard", "departure_min": 122.0, "count": 65, "capacity": 65},
            {"boat_id": "Boat 1", "side": "starboard", "departure_min": 127.0, "count": 40, "capacity": 40},
            {"boat_id": "Boat 10", "side": "port", "departure_min": 129.0, "count": 14, "capacity": 65},
            {"boat_id": "Boat 12", "side": "port", "departure_min": 134.0, "count": 35, "capacity": 65},
            {"boat_id": "Boat 14", "side": "port", "departure_min": 138.0, "count": 42, "capacity": 65},
            {"boat_id": "Collapsible C", "side": "starboard", "departure_min": 143.4, "count": 47, "capacity": 47},
            {"boat_id": "Boat 16", "side": "port", "departure_min": 146.0, "count": 8, "capacity": 65},
            {"boat_id": "Boat 2", "side": "port", "departure_min": 150.0, "count": 13, "capacity": 40},
            {"boat_id": "Boat 4", "side": "port", "departure_min": 153.5, "count": 5, "capacity": 65},
            {"boat_id": "Collapsible D", "side": "port", "departure_min": 156.0, "count": 2, "capacity": 47},
        ]

    launched = [b for b in boats_summary if b.get("departure_min") is not None]
    launched.sort(key=lambda b: b["departure_min"])

    colors = {"starboard": "#2B5C8F", "port": "#C05621"}

    plt.rcParams.update({"font.size": 9.5, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(10.5, 5.5), dpi=300)

    for side in ("starboard", "port"):
        sub = [b for b in launched if b["side"] == side]
        t = [b["departure_min"] for b in sub]
        occ = [b["count"] for b in sub]
        cap = [b["capacity"] for b in sub]

        ax.scatter(
            t,
            cap,
            marker="o",
            facecolors="none",
            edgecolors=colors[side],
            linewidths=1.4,
            s=65,
            label=f"{side.capitalize()} nominal capacity (seats)",
            zorder=3,
        )
        ax.scatter(
            t,
            occ,
            marker="s",
            color=colors[side],
            s=55,
            label=f"{side.capitalize()} occupants (people)",
            zorder=4,
        )
        for ti, oi, ci in zip(t, occ, cap):
            ax.vlines(ti, oi, ci, colors=colors[side], linestyles=":", linewidth=1.2, alpha=0.8)

    # Label boat IDs cleanly
    for i, b in enumerate(launched):
        y_offset = 4.5 if i % 2 == 0 else -11.5
        ax.annotate(
            b["boat_id"],
            (b["departure_min"], max(b["count"], b["capacity"])),
            textcoords="offset points",
            xytext=(0, y_offset),
            ha="center",
            fontsize=7.5,
            color="#222222",
        )

    ax.axvline(80.0, color="#555555", linestyle="--", linewidth=1.3, label="List apparent (t = 80 min)")
    ax.axvline(160.0, color="#8B0000", linestyle="-.", linewidth=1.2, label="Sinking horizon (t = 160 min)")

    ax.set_xlabel("Departure Time from Collision (min)")
    ax.set_ylabel("People / Seats (count)")
    ax.set_title("Figure 4.2 — Lifeboat Departure Timeline and Occupancy (seed = 42)")
    ax.set_xlim(60, 166)
    ax.set_ylim(-4, 82)
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.legend(ncol=2, fontsize=8.5, frameon=True, facecolor="white", edgecolor="#DDDDDD", loc="upper left")

    fig.tight_layout()
    fig.savefig(output_path, dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    make_figure_4_1()

    # Optional: pull exact boats_summary directly from your simulation module
    try:
        from config_BaselineS0 import BASELINE_PARAMS
        from model_BaselineS0 import run_simulation

        res = run_simulation(BASELINE_PARAMS, seed=42)
        make_figure_4_2(boats_summary=res["boats_summary"])
    except ImportError:
        make_figure_4_2()
