"""
config_S2.py  —  SCENARIO 2: faster evacuation (better-prepared crew)
Stand-alone copy of the baseline config.py, used ONLY by model_S2.py.
Time reference: t = 0 corresponds to collision (23:40); sinking occurs at t = 160 min (02:20).

Story: the crew is better trained and better organised. The boats are prepared faster,
the officers give their orders earlier and more lowering teams are available.

Differences with the baseline config.py (search for ">>> S2" in this file):
  (i)   boat_prep_duration_min     : (10, 20)  -> (5, 10)   (shorter boat preparation)
  (ii)  prep_order_min             : 25        -> 15        (earlier order to prepare the boats)
        boarding_start_min         : 45        -> 35        (earlier order to board)
  (iii) lowering_teams_per_side    : 3 / 2     -> 4 / 4     (four lowering teams on each side)
Everything else is identical to the baseline (arrival times, 74% cap and slow loading before
t = 80, boarding_attempt_prob, boarding rules, collapsibles, rowers, side choice 50/50).
The passengers are NOT warned earlier: their arrival times on deck do not change.
The new values in (i), (ii), (iii) are ASSUMPTIONS, not historical data.
"""

from copy import deepcopy

PARAMS = {
    # --- Simulation Horizon & Key Milestones (minutes from collision at t = 0) ---
    "sim_horizon_min": 160,
    "damage_assessment_min": 20,
    "prep_order_min": 15,       # >>> S2 (ii): baseline 25 -> earlier order to prepare the boats
    "main_boats_prep_duration_min": 15,
    "main_boats_swung_out_min": 40,
    "boarding_start_min": 35,   # >>> S2 (ii): baseline 45 -> earlier order to board the boats
    "list_apparent_min": 80,
    "engine_room_abandon_min": 100,
    "sinking_window_min": (155, 160),

    # --- Population & Demographics ---
    "total_population": 2223,
    "demographics": {
        "total_passengers": 1324,
        "total_crew": 899,
        "total_women_and_children": 531,
        "total_men": 1692,
        "by_group": {
            "first_class": {
                "women_and_children": 156,
                "men": 173,
                "total": 329,
                "share_of_total": 329 / 2223,
            },
            "second_class": {
                "women_and_children": 128,
                "men": 157,
                "total": 285,
                "share_of_total": 285 / 2223,
            },
            "third_class": {
                "women_and_children": 224,
                "men": 476,
                "total": 710,
                "share_of_total": 710 / 2223,
            },
            "crew": {
                "women_and_children": 23,
                "men": 876,
                "total": 899,
                "share_of_total": 899 / 2223,
            },
        },
        "average_age": 30.04,
        "text_summary_shares": {
            "male_share": 0.78,
            "female_share": 0.22,
            "survivor_female_share": 0.724,
            "survivor_male_share": 0.206,
        },
        "crew_survival_rate_range": (0.08, 0.09),
    },

    # --- Historical Outcomes Benchmark (for validation / comparison) ---
    "historical_outcomes": {
        "saved": {
            "first_class": {"women_and_children": 145, "men": 54, "total": 199, "pct_saved": 60},
            "second_class": {"women_and_children": 104, "men": 15, "total": 119, "pct_saved": 42},
            "third_class": {"women_and_children": 105, "men": 69, "total": 174, "pct_saved": 25},
            "total_passengers": {"women_and_children": 354, "men": 138, "total": 492},
            "crew": {"women_and_children": 20, "men": 194, "total": 214, "pct_saved": 24},
            "total": {"women_and_children": 374, "men": 332, "total": 706, "pct_saved": 32},
        },
        "lost": {
            "first_class": {"women_and_children": 11, "men": 119, "total": 130},
            "second_class": {"women_and_children": 24, "men": 142, "total": 166},
            "third_class": {"women_and_children": 119, "men": 417, "total": 536},
            "total_passengers": {"women_and_children": 154, "men": 678, "total": 832},
            "crew": {"women_and_children": 3, "men": 682, "total": 685},
            "total": {"women_and_children": 157, "men": 1360, "total": 1517},
        },
    },

    # --- Arrival Windows & Phased Schedule (minutes from collision) ---
    "arrival_windows_min": {
        "first_class_initial": (35, 40),
        "first_class_ramp_from": 50,
        "second_class": (45, 60),
        "third_class_move_up": 40,
        "third_class_boat_deck": (65, 95),
        "crew_late_surge_from": 100,
    },
    # Arrival times on the Boat Deck: SAME as the baseline (passengers are not warned earlier).
    "arrival_phases_min": {
        "first_class": [
            {"start": 35, "end": 50, "share": 0.25},
            {"start": 50, "end": 80, "share": 0.75},
        ],
        "second_class": [
            {"start": 45, "end": 60, "share": 1.00},
        ],
        "third_class": [
            {"start": 55, "end": 85, "share": 0.15},
            {"start": 85, "end": 125, "share": 0.85},
        ],
        "crew": [
            {"start": 50, "end": 100, "share": 0.30},
            {"start": 100, "end": 130, "share": 0.70},
        ],
    },

    # --- Resources: Davits & Lifeboats ---
    "davits": {
        "total": 16,
        "starboard": 8,
        "port": 8,
    },
    "lifeboat_types": {
        "standard": {"count": 14, "capacity": 65, "dedicated_davit": True},
        "emergency": {"count": 2, "capacity": 40, "dedicated_davit": True},
        "collapsible": {"count": 4, "capacity": 47, "dedicated_davit": False},
    },
    "total_lifeboats": 20,
    "total_nominal_capacity": 1178,

    # --- Boarding, Loading & Lowering Durations (minutes) ---
    "collapsible_setup_duration_min": (45, 75),
    "early_load_factor": 0.74,                 # same as baseline: max 74% of the seats before t = 80
    "loading_duration_early_min": (15, 30),    # same as baseline: slow loading before t = 80
    "loading_duration_late_min": (5, 15),
    "lowering_duration_min": (5, 10),
    "lowering_duration_fast_min": 5,
    "lowering_duration_slow_min": (8, 10),

    # --- Officer Boarding Rules & Environmental Assumptions ---
    "side_rules": {
        "starboard": "women_and_children_priority_men_allowed_if_space",  # Murdoch
        "port": "women_and_children_only",  # Lightoller
    },
    "water_temp_c": 2.0,
    "water_temp_f": 35.0,
    "include_extra_ocean_saves": False,

    # ==========================================================================
    # >>> NEW (Ann-Laure) — crew resources, collapsibles and calibrated behaviour
    # ==========================================================================
    # Deck crew (seamen) who uncover and swing out the 16 davit boats.
    # Available from prep_order_min (t = 25). Several groups work in parallel per side.
    "deck_crew_per_side": 4,
    "boat_prep_duration_min": (5, 10),           # >>> S2 (i): baseline (10, 20) -> shorter boat preparation

    # Lowering teams (officer + seamen). A team is held for the WHOLE boat cycle
    # (loading + lowering) and then moves to the next boat. This is the bottleneck
    # that spreads the departures over time.
    # Chosen by a small grid search on the historical departure times (see calibrate.py):
    # Murdoch's starboard side worked faster than Lightoller's port side.
    "lowering_teams_per_side": {"starboard": 4, "port": 4},   # >>> S2 (iii): baseline 3 / 2 -> 4 teams per side
    # Teams take boats in the historical launch order (rank in historical_departures).
    "use_historical_launch_order": True,

    # Collapsibles C and D can only use the davits of Boats 1 and 2 once those are lowered.
    "collapsible_davit_source": {"Collapsible C": "Boat 1", "Collapsible D": "Boat 2"},
    "collapsible_attach_duration_min": (3, 8),   # hooking the collapsible to the freed davit
    # A and B were never launched from a davit: they floated off at the sinking.
    "launch_collapsibles_AB": False,

    # Crew rowers: each boat leaves with crew members on board (counted as saved, part of capacity).
    # Taken from the historical log (crew column); default values for boats not in the log.
    "use_historical_crew_rowers": True,
    "default_rowers": {"standard": 4, "emergency": 4, "collapsible": 3},

    # Probability that a person reaches the Boat Deck AND actively seeks a seat
    # (the rest stay below, cannot find the way, or stand back and let others go).
    # CALIBRATED with calibrate.py so that saved-by-group matches historical_outcomes.
    # -> must be reported as CALIBRATION, not validation (guidelines 7.1).
    "boarding_attempt_prob": {
        "first_class":  {"women_and_children": 0.93, "men": 0.64},
        "second_class": {"women_and_children": 0.81, "men": 0.18},
        "third_class":  {"women_and_children": 0.48, "men": 0.58},
        "crew":         {"women_and_children": 0.94, "men": 0.70},
    },

    # >>> END NEW
    # ==========================================================================

    # --- Historical Departure Log: (boat_id, side, departure_min, cap, crew, male_pax, w_and_c, total) ---
    "historical_departures": [
        ("Boat 7", "starboard", 65, 65, 3, 4, 20, 27),
        ("Boat 6", "port", 75, 65, 2, 2, 24, 28),
        ("Boat 5", "starboard", 75, 65, 5, 6, 30, 41),
        ("Boat 3", "starboard", 80, 65, 15, 10, 25, 50),
        ("Boat 1", "starboard", 90, 40, 7, 8, 2, 17),
        ("Boat 8", "port", 90, 65, 4, 0, 35, 39),
        ("Boat 9", "starboard", 100, 65, 8, 6, 42, 56),
        ("Boat 10", "port", 100, 65, 5, 0, 50, 55),
        ("Boat 11", "starboard", 105, 65, 9, 1, 60, 70),
        ("Boat 12", "port", 105, 65, 2, 0, 40, 42),
        ("Boat 14", "port", 110, 65, 8, 2, 53, 63),
        ("Boat 13", "starboard", 115, 65, 5, 0, 59, 64),
        ("Boat 15", "starboard", 115, 65, 13, 4, 53, 70),
        ("Boat 16", "port", 115, 65, 6, 0, 50, 56),
        ("Collapsible C", "starboard", 120, 47, 5, 2, 64, 71),
        ("Boat 2", "port", 125, 40, 4, 1, 21, 26),
        ("Boat 4", "port", 135, 65, 4, 0, 36, 40),
        ("Collapsible D", "port", 145, 47, 2, 2, 40, 44),
    ],
    "collapsible_sinking_outcomes": {
        "Collapsible A": "floated_as_raft_at_sinking",
        "Collapsible B": "floated_upside_down_at_sinking",
    },
}


def get_params(overrides: dict | None = None) -> dict:
    """Return a deep copy of the Scenario 2 PARAMS (optionally with extra overrides, e.g. for sensitivity tests)."""
    params = deepcopy(PARAMS)
    if overrides:
        for key, value in overrides.items():
            if key in params and isinstance(params[key], dict) and isinstance(value, dict):
                params[key].update(value)
            else:
                params[key] = value
    return params