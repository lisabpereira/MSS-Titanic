"""Sensitivity analysis for Scenario 3 (Murdoch's rule on both sides)."""
from copy import deepcopy

import matplotlib.pyplot as plt

import config_S3
from model_S3 import run_simulation

# Works whether the dictionary is called BASELINE_PARAMS or PARAMS
BASE = getattr(config_S3, "BASELINE_PARAMS", None) or config_S3.PARAMS

SEEDS = range(100)  # same seeds everywhere, so the points are comparable

RULES = {
    "Murdoch on both sides (S3)": "women_and_children_priority_men_allowed_if_space",
    "Lightoller on port (baseline)": "women_and_children_only",
}


def scale_prob(p, keys, factor):
    for group in p["boarding_attempt_prob"].values():
        for key in keys:
            group[key] = min(1.0, group[key] * factor)


def set_men(p, factor):
    scale_prob(p, ["men"], factor)


def set_women(p, factor):
    scale_prob(p, ["women_and_children"], factor)


def set_load_factor(p, value):
    p["early_load_factor"] = value


FACTORS = [0.25, 0.5, 0.75, 1, 1.25, 1.5]
FACTOR_LABELS = ["x0.25", "x0.5", "x0.75", "x1", "x1.25", "x1.5"]

# (title, function that changes the parameter, values, labels, baseline position)
PANELS = [
    ("Men trying to board (x baseline)", set_men, FACTORS, FACTOR_LABELS, 3),
    ("Women and children trying to board (x baseline)", set_women, FACTORS, FACTOR_LABELS, 3),
    ("Share of seats filled before t = 80", set_load_factor,
     [0.5, 0.6, 0.74, 0.85, 1.0], ["0.50", "0.60", "0.74", "0.85", "1.00"], 2),
]


def mean_ci(params):
    saved = [run_simulation(params=params, seed=s)["saved"] for s in SEEDS]
    n = len(saved)
    mean = sum(saved) / n
    var = sum((x - mean) ** 2 for x in saved) / (n - 1)
    return mean, 1.96 * (var / n) ** 0.5


fig, axes = plt.subplots(1, 3, figsize=(15, 5), sharey=True)

for ax, (title, setter, values, labels, base_i) in zip(axes, PANELS):
    for name, port_rule in RULES.items():
        means, errors = [], []
        for label, value in zip(labels, values):
            params = deepcopy(BASE)
            params["side_rules"] = {"starboard": BASE["side_rules"]["starboard"], "port": port_rule}
            setter(params, value)
            mean, ci = mean_ci(params)
            means.append(mean)
            errors.append(ci)
            print(f"{title} | {label} | {name}: {mean:.1f} +/- {ci:.1f}")
        ax.errorbar(range(len(values)), means, yerr=errors, marker="o", capsize=3, label=name)
        ax.plot(base_i, means[base_i], "o", ms=13, mfc="none", mec="red", mew=2)
    ax.set_title(title)
    ax.set_xticks(range(len(values)), labels)
    ax.grid(axis="y", alpha=0.3)

axes[0].set_ylabel("People saved (mean of 100 replications, 95% CI)")
handles, names = axes[0].get_legend_handles_labels()
fig.legend(handles, names, loc="lower center", ncol=2)
fig.suptitle("Sensitivity analysis: variables linked to the boarding rule (red circle = baseline value)")
fig.tight_layout(rect=(0, 0.07, 1, 1))
fig.savefig("sensitivity_murdoch.png", dpi=200)
plt.show()
