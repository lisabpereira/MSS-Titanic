from __future__ import annotations

from dataclasses import dataclass
import random
import simpy

<<<<<<< HEAD:model_S4.py
from config_S4 import PARAMS, get_params   # Scenario 4 parameters (stand-alone file)
=======
from config_S4 import PARAMS, get_params   
>>>>>>> 1d3c615bd3233b53b535078db5af62e368bde436:model_S4



# ==============================================================================
# 1. DATA STRUCTURE FOR EACH PERSON
# ==============================================================================
# Represents a person on board (passenger or crew member) during the simulation.
@dataclass
class Person:
    person_id: int       # Unique identifier of the person (1..2223)
    group: str           # Group: first_class, second_class, third_class or crew
    is_priority: bool    # True = woman or child; False = adult man
    arrival_time: float  # Minute (from t = 0) at which the person reaches the deck
# Represents a lifeboat during the simulation.
@dataclass
class Lifeboat:
    boat_id: str          # Historical name of the boat (e.g. "Boat 7", "Collapsible C")
    side: str             # Side: "starboard" or "port"
    boat_type: str        # Type: "standard", "emergency" or "collapsible"
    capacity: int         # Maximum nominal capacity (65, 40 or 47)
    dedicated_davit: bool # True for the 16 main boats; False for the 4 collapsibles

# "emergency" = the 2 emergency cutters (Boats 1 and 2): smaller boats (40 seats)
# kept already swung out over the side during the voyage, so they could be lowered
# quickly to rescue someone who had fallen overboard.

# ==============================================================================
# 2. HELPER FUNCTIONS TO GENERATE PEOPLE AND ARRIVALS
# ==============================================================================
def _split_group_priority(group_data: dict, rng: random.Random) -> list[bool]:
    """Creates a shuffled list of priorities (women/children vs. men) for one group."""
    wc_count = int(group_data.get("women_and_children", 0))
    men_count = int(group_data.get("men", 0))

    # Creates as many True as there are women/children and as many False as there are men,
    # then shuffles the list so that people are not sorted by priority before they arrive.
    flags = [True] * wc_count + [False] * men_count
    rng.shuffle(flags)
    return flags


def _sample_phase_counts(total: int, phases: list[dict]) -> list[int]:
    """Converts the percentage (share) of each phase into whole numbers that add up to `total`."""
    # If the group has no phases defined, everybody is put in a single phase.
    if not phases:
        return [total]

    counts: list[int] = []
    assigned = 0

    for idx, phase in enumerate(phases):
        if idx == len(phases) - 1:
            # In the last phase, assign the exact remainder to avoid rounding errors
            # and make sure the total always matches the size of the group.
            count = max(total - assigned, 0)
        else:
            count = max(round(total * float(phase.get("share", 0.0))), 0)
            assigned += count
        counts.append(count)

    return counts


def _generate_people(params: dict, rng: random.Random) -> list[Person]:
    """Creates all the entities of the simulation, each with its arrival time on the deck."""
    demographics = params.get("demographics", {})
    by_group: dict = demographics.get("by_group", {}) #number per group (156 woman and childeren and 176 MAN)
    phases_by_group: dict = params.get("arrival_phases_min", {}) # arrival window per group

    people: list[Person] = []
    next_id = 1

    # Loop over each demographic group (1st, 2nd, 3rd class and crew)
    # Who is priority per group 
    for group_name, group_info in by_group.items():
        group_total = int(group_info.get("total", 0))
        priority_flags = _split_group_priority(group_info, rng)
        phases = phases_by_group.get(group_name, [])
        phase_counts = _sample_phase_counts(group_total, phases)

        # For each phase [start, end], draw a uniform arrival time for each person
        timestamps: list[float] = []
        for phase, count in zip(phases, phase_counts):
            start = float(phase.get("start", 0.0))
            end = float(phase.get("end", start))
            for _ in range(count):
                t_arr = rng.uniform(start, end) if end > start else start
                timestamps.append(t_arr)

        # Safety fallback: if some arrival times are missing (i.e. the phases cover fewer
        # people than the group total), the missing ones are drawn at random between
        # t = 0 and t = 160 (the simulation horizon). In practice, this is almost never used.
        if len(timestamps) < group_total:
            horizon = float(params.get("sim_horizon_min", 160.0))
            for _ in range(group_total - len(timestamps)):
                timestamps.append(rng.uniform(0.0, horizon))

        # Sort the arrival times within the group
        timestamps.sort()

        # Build the Person objects of the group
        for idx in range(group_total):
            is_prio = priority_flags[idx] if idx < len(priority_flags) else False
            people.append(
                Person(
                    person_id=next_id,
                    group=group_name,
                    is_priority=is_prio,
                    arrival_time=timestamps[idx],
                )
            )
            next_id += 1

    # Sort all people chronologically by their arrival time on the deck
    people.sort(key=lambda p: p.arrival_time)
    return people

def _build_lifeboats(params: dict) -> list[Lifeboat]:
    """Creates the 20 lifeboats (10 per side) with their historical names and capacities from the config."""
    #information about the boat with info from config
    types_cfg = params.get("lifeboat_types", {})
    std_info = types_cfg.get("standard", {"capacity": 65, "dedicated_davit": True})
    emg_info = types_cfg.get("emergency", {"capacity": 40, "dedicated_davit": True})
    col_info = types_cfg.get("collapsible", {"capacity": 47, "dedicated_davit": False})

    # Odd-numbered boats are on the starboard side; even-numbered boats are on the port side (as on the Titanic)
    specs = [
        ("Boat 1", "starboard", "emergency", emg_info),
        ("Boat 2", "port", "emergency", emg_info),
    ]
    #boat 3 to 16 ; if number even then boat is port, and if odd number the boat is starboard
    for num in range(3, 17):
        side = "starboard" if num % 2 == 1 else "port"
        specs.append((f"Boat {num}", side, "standard", std_info))

    specs.extend(
        [
            ("Collapsible A", "starboard", "collapsible", col_info),
            ("Collapsible B", "port", "collapsible", col_info),
            ("Collapsible C", "starboard", "collapsible", col_info),
            ("Collapsible D", "port", "collapsible", col_info),
        ]
    )

    #creation of list
    lifeboats: list[Lifeboat] = []
    for boat_id, side, b_type, info in specs:
        lifeboats.append(
            Lifeboat(
                boat_id=boat_id,
                side=side,
                boat_type=b_type,
                capacity=int(info.get("capacity", 65)),
                dedicated_davit=bool(info.get("dedicated_davit", True)),
            )
        )
    return lifeboats


# >>> historical information used by the lifeboat process ----------------
def _historical_rank_and_crew(params: dict) -> tuple[dict[str, int], dict[str, int]]:
    """Launch rank (0 = first boat) and number of crew rowers per boat, from historical_departures."""
    rank: dict[str, int] = {}
    crew: dict[str, int] = {}
    ## each boat leavew with the historical number of crew/rowers
    for idx, row in enumerate(params.get("historical_departures", [])):
        boat_id, _side, _dep, _cap, n_crew = row[0], row[1], row[2], row[3], row[4]
        rank[boat_id] = idx
        crew[boat_id] = int(n_crew)
    return rank, crew

## chose the rowers of the boat 
def _take_rowers(
    n: int,
    crew_pool: list[Person], ## list of all crew people sorted in order of arrival
    saved_ids: set[int], ## all crew already saved
    queues_by_side: dict[str, list[Person]],
) -> list[Person]:
    """Takes n crew men who are not yet saved to row the boat (removes them from any queue)."""
    rowers: list[Person] = []
    for person in crew_pool:
        if len(rowers) >= n:
            break
        if person.person_id not in saved_ids:
            rowers.append(person)
            saved_ids.add(person.person_id)
    ## removed from waiting list people saved in the boat 
    ids = {p.person_id for p in rowers}
    for side in queues_by_side:
        queues_by_side[side][:] = [p for p in queues_by_side[side] if p.person_id not in ids]
    return rowers



# ==============================================================================
# 3. ARRIVAL PROCESS OF EACH PERSON IN SIMPY
# ==============================================================================
def _person_arrival_process(
    env: simpy.Environment,
    person: Person,
    queues_by_side: dict[str, list[Person]],
    event_log: list[dict],
    rng: random.Random,
    params: dict,                      # read boarding_attempt_prob
) -> simpy.Generator:
    """Waits until `person.arrival_time` and sends the person to the queue of one side."""
    # does this person reach the Boat Deck and actively seek a seat?
    category = "women_and_children" if person.is_priority else "men"
    p_attempt = float(
        params.get("boarding_attempt_prob", {}).get(person.group, {}).get(category, 1.0)
    )
    # Random draw: rng.random() returns a random number between 0 and 1.
    # Example for a third-class woman (p_attempt = 0.48):
    #   - if the draw is 0.31 (less than 0.48), she seeks a seat and the code continues;
    #   - if the draw is 0.72 (0.48 or more), she does not seek a seat.
    # On average, 48% of third-class women seek a seat and 52% do not.
    if rng.random() >= p_attempt:
        # The person does NOT seek a seat:
        # - we record in the event log that this person did not try ("no_attempt"),
        #   with the time, ID, group and category (women/children or men);
        # - "return" stops the process here: the person will never join a queue,
        #   so he/she can never board a lifeboat and will be counted as lost at the end.
        event_log.append(
            {"time": round(person.arrival_time, 2), "event": "no_attempt",
             "person_id": person.person_id, "group": person.group, "priority": person.is_priority}
        )
        return

    # Advance the simulation clock until the moment this person reaches the deck
    delay = max(person.arrival_time - env.now, 0.0) ## the time when the people arrive
    if delay > 0:
        # yield env.timeout(delay) is the core of SimPy: it means "pause this process for
        # `delay` minutes and wake it up at its arrival time" (e.g. t = 63.7).
        # It schedules an event in the future event list (same role as schedule() in the
        # three-phase approach); SimPy advances the clock (phase A) and wakes the person up.
        yield env.timeout(delay) ##

    # Random choice (50% / 50%) between starboard and port on arrival on the deck
    chosen_side = rng.choice(["starboard", "port"])
    queues_by_side[chosen_side].append(person) ##Append : add at the end of the queue FIFO

    # Record the arrival event (useful for debugging, analysis or a future animation)
    event_log.append(
        {
            "time": round(env.now, 2),
            "event": "arrival",
            "person_id": person.person_id,
            "group": person.group,
            "priority": person.is_priority,
            "side": chosen_side,
        }
    )

##rule of boarding : called when a boat finish the loading and decide who goes first 
def _board_passengers(
    queue: list[Person],
    capacity: int,
    rule: str,
) -> list[Person]:
    """Takes people out of the queue in order of arrival (FIFO), following the rule of that side."""
    boarded: list[Person] = []
    remaining: list[Person] = []

    # First, women and children board in order of arrival
    for person in queue:
        if person.is_priority and len(boarded) < capacity:
            boarded.append(person)
        else:
            remaining.append(person)

    # On starboard, if seats are left, adult men board in order of arrival
    if rule == "women_and_children_priority_men_allowed_if_space" and len(boarded) < capacity:
        still_remaining: list[Person] = []
        for person in remaining:
            if not person.is_priority and len(boarded) < capacity:
                boarded.append(person)
            else:
                still_remaining.append(person)
        remaining = still_remaining

    # Update the original queue, keeping only the people who could not board
    queue[:] = remaining
    return boarded

# SimPy process of a lifeboat: the model starts one for each of the 20 lifeboats.
# It describes the whole life of a lifeboat, from the moment it is stowed on the deck
# until it is launched into the water.
def _lifeboat_process(
    env: simpy.Environment,
    boat: Lifeboat,
    davits_by_side: dict[str, simpy.Resource],
    queues_by_side: dict[str, list[Person]],
    launched_boats: list[dict],
    event_log: list[dict],
    params: dict,
    rng: random.Random,
    deck_crew_by_side: dict[str, simpy.PriorityResource],
    teams_by_side: dict[str, simpy.PriorityResource],
    davit_freed: dict[str, simpy.Event],
    crew_pool: list[Person],
    saved_ids: set[int],
    hist_rank: dict[str, int],
    hist_crew: dict[str, int],
) -> simpy.Generator:
    """Life cycle of a lifeboat: waits, takes a davit, loads, is lowered and frees the davit."""
    boarding_start = float(params.get("boarding_start_min", 50.0))
    list_apparent = float(params.get("list_apparent_min", 80.0))
    # priority = historical launch rank (lower = served first)
    rank = hist_rank.get(boat.boat_id, 99) if params.get("use_historical_launch_order", True) else 0
    collapsible_sources: dict = params.get("collapsible_davit_source", {})

    # Collapsibles A and B are not launched from a davit (they floated off)
    if boat.boat_id not in collapsible_sources and not boat.dedicated_davit:
        if not params.get("launch_collapsibles_AB", False):
            event_log.append({"time": None, "event": "floated_off", "boat_id": boat.boat_id})
            return

    # 1. Wait for the start of boarding (and for the assembly if it is a collapsible)
    #   - davit boats: wait for the prep order, use a deck-crew group to uncover/swing out,
    #     then wait for the boarding order;
    #   - collapsibles C/D: assemble , then wait until the davit of Boat 1/2 is free.

    ##preparation of the boat before having passengers
    if boat.dedicated_davit:
        ## waiting for order of preparation
        prep_order = float(params.get("prep_order_min", 25.0))
        if prep_order > env.now:
            yield env.timeout(prep_order - env.now)
        ## ask for a group of rowers : if group free = take it ; otherwise wait for a group is free
        with deck_crew_by_side[boat.side].request(priority=rank) as crew_req:
            yield crew_req
            ## time to prepare 
            p_low, p_high = params.get("boat_prep_duration_min", (10, 20))
            yield env.timeout(rng.uniform(float(p_low), float(p_high)))
        event_log.append({"time": round(env.now, 2), "event": "boat_ready", "boat_id": boat.boat_id})
        ## waiting for boarding time 
        if boarding_start > env.now:
            yield env.timeout(boarding_start - env.now)
    else:
        setup_low, setup_high = params.get("collapsible_setup_duration_min", (20, 30))
        wait_time = max(boarding_start - env.now, 0.0) + rng.uniform(float(setup_low), float(setup_high))
        yield env.timeout(wait_time)
        yield davit_freed[collapsible_sources[boat.boat_id]]      # davit of Boat 1 / Boat 2
        a_low, a_high = params.get("collapsible_attach_duration_min", (3, 8))
        yield env.timeout(rng.uniform(float(a_low), float(a_high)))

    # A lowering team (officer + seamen) is needed for loading AND lowering.
    # Tiny offset (rank x 0.001 min) so that boats ready at the same instant queue in
    # historical order (SimPy grants a free resource to whoever asks first).
    yield env.timeout(0.001 * rank)
    team_request_time = env.now          # (KPI): the boat starts waiting for a lowering team
    with teams_by_side[boat.side].request(priority=rank) as team_req:
        yield team_req
        team_start_time = env.now        # (KPI): a team takes the boat (start of loading)

        # 2. Take a free davit on its side
        with davits_by_side[boat.side].request() as req:
            yield req

            # 3. Loading time (slower before the list is visible, faster after)
            if env.now < list_apparent:
                load_low, load_high = params.get("loading_duration_early_min", (15, 30))
            else:
                load_low, load_high = params.get("loading_duration_late_min", (5, 15))
            yield env.timeout(rng.uniform(float(load_low), float(load_high)))
            board_time = env.now         # (KPI): end of loading = moment people board

            # Take passengers from the queue of this side, following the officer's rule
            side_rule = params.get("side_rules", {}).get(boat.side, "women_and_children_only")
            ## capacity depend on the phase
            effective_capacity = boat.capacity
            if env.now < list_apparent:
                effective_capacity = max(1, round(boat.capacity * float(params.get("early_load_factor", 1.0))))

            # crew rowers board first and take part of the capacity
            if params.get("use_historical_crew_rowers", True) and boat.boat_id in hist_crew:
                n_rowers = hist_crew[boat.boat_id]
            else:
                n_rowers = int(params.get("default_rowers", {}).get(boat.boat_type, 0))
            rowers = _take_rowers(min(n_rowers, effective_capacity), crew_pool, saved_ids, queues_by_side)
            # capacity left for passengers = effective capacity - rowers
            passengers = _board_passengers(
                queues_by_side[boat.side], effective_capacity - len(rowers), side_rule
            )
            ## add to saved list in order to be not saved twice 
            saved_ids.update(p.person_id for p in passengers)
            occupants = rowers + passengers

            # 4. Lowering to the water : take between 5 and 10 min
            lower_low, lower_high = params.get("lowering_duration_min", (5, 10))
            yield env.timeout(rng.uniform(float(lower_low), float(lower_high)))

            # 5. Record the launch of the boat and free the davit when leaving the \with` block`
            record = {
                "boat_id": boat.boat_id,
                "side": boat.side,
                "boat_type": boat.boat_type,
                "capacity": boat.capacity,
                "departure_min": round(env.now, 2),
                "occupants": occupants,
                "count": len(occupants),
                "rowers": len(rowers),
                "team_request_min": team_request_time,
                "team_start_min": team_start_time,
                "board_min": board_time,
                "passengers": passengers,          
            }
            launched_boats.append(record)
            event_log.append(
                {
                    "time": round(env.now, 2),
                    "event": "boat_launched",
                    "boat_id": boat.boat_id,
                    "side": boat.side,
                    "count": len(occupants),
                    "capacity": boat.capacity,
                }
            )
            # Boat 1 / Boat 2 free their davit for Collapsible C / D
            if boat.boat_id in davit_freed and not davit_freed[boat.boat_id].triggered:
                davit_freed[boat.boat_id].succeed()
# ==============================================================================
# KPIs OF ONE REPLICATION (only the KPIs used in the report, sections 4.2)
# ==============================================================================
# Units: minutes for times, persons for counts, % for rates.
#
# REMOVED (not used in the report text) — were in the previous version of _compute_kpis:
#   - reached_deck, rowers                          (intermediate counts)
#   - time_in_system_saved_passengers_mean_min      (arrival on deck -> boat in the water)
#   - time_on_deck_left_mean_min                    (time on deck of the people left behind)
#   - pct_saved_of_reached_{group}, wait_saved_mean_min_{group}   (results by group, conditional)
#   - queue_arrivals / queue_L_mean / queue_W_mean_min / queue_L_max per side   (deck queues)
#   - team_boats_served / team_service_mean_min / team_boat_wait_mean_min /
#     team_utilisation_pct / team_boats_waiting_mean per side   (lowering-team subsystem)
#   !! The team_* KPIs were used to compare the simulation with the theoretical queueing
#   !! model of section 3 (team_clearing_prediction). If that comparison is still in the
#   !! report, keep a copy of the old _compute_kpis for it.
# REMOVED: the argument teams_cfg (only needed by the team_* KPIs).
#
# Who is counted in each KPI:
#   - "saved": everybody in a launched boat (passengers + crew rowers);
#   - "saved passengers": people who queued on the deck and boarded as passengers
#     (crew rowers are excluded: they never wait in a queue);
#   - "reached the deck": people who decided to seek a seat (boarding_attempt_prob)
#     and joined the queue of one side.
def _mean(values) -> float:
    values = list(values)
    return sum(values) / len(values) if values else float("nan")


def _compute_kpis(cfg: dict, people: list[Person], launched_boats: list[dict],
                  event_log: list[dict], horizon: float) -> dict:
    """Returns a flat dictionary with the KPIs used in the report, for one replication."""
    by_group = cfg.get("demographics", {}).get("by_group", {})
    saved = [p for rec in launched_boats for p in rec["occupants"]]
    k: dict[str, float] = {}

    # ---- 1. Number and rate of survival (overall, by class, by gender) ----------------
    # Survival rate = people saved / people on board in that group (from the config).
    # "Gender" is approximated by the model's two categories: women & children vs men.
    k["saved"] = len(saved)
    k["survival_rate_pct"] = 100 * len(saved) / len(people)
    for g, info in by_group.items():
        n_saved_g = sum(1 for p in saved if p.group == g)
        k[f"survival_rate_pct_{g}"] = 100 * n_saved_g / int(info["total"])
    n_wc = sum(int(i.get("women_and_children", 0)) for i in by_group.values())
    n_men = sum(int(i.get("men", 0)) for i in by_group.values())
    k["survival_rate_pct_women_children"] = 100 * sum(1 for p in saved if p.is_priority) / n_wc
    k["survival_rate_pct_men"] = 100 * sum(1 for p in saved if not p.is_priority) / n_men
    # people saved on each side of the ship (used to show where a gain is made)
    for side in ("starboard", "port"):
        k[f"saved_{side}"] = sum(len(r["occupants"]) for r in launched_boats if r["side"] == side)

    # ---- 2. Lifeboats launched in time and occupancy ------------------------------------
    # A boat counts only if it reached the water before the sinking (t = horizon).
    # Occupancy rate = people in the launched boats / seats of the launched boats
    # (rowers included). Empty seats = seats of the launched boats - people in them.
    k["boats_launched"] = len(launched_boats)
    seats = sum(r["capacity"] for r in launched_boats)
    k["seats_launched"] = seats
    k["empty_seats"] = seats - len(saved)
    k["occupancy_rate_pct"] = 100 * len(saved) / seats if seats else float("nan")
    # time (min after the collision) at which the first and the last boat reached the water
    k["first_departure_min"] = min((r["departure_min"] for r in launched_boats), default=float("nan"))
    k["last_departure_min"] = max((r["departure_min"] for r in launched_boats), default=float("nan"))

    # ---- 3. Cycle time per lifeboat -------------------------------------------------------
    # Time during which a lowering team works on one boat = loading + lowering
    # (from the moment a team takes the boat to the moment the boat is in the water).
    k["cycle_time_mean_min"] = _mean(r["departure_min"] - r["team_start_min"] for r in launched_boats)

    # ---- 4. Waiting time in the deck queues -------------------------------------------------
    # arrival time on the deck of every person who joined a queue
    arrivals = {e["person_id"]: e["time"] for e in event_log if e["event"] == "arrival"}
    # moment each queued person left the queue (= end of loading of his/her boat)
    leave: dict[int, float] = {}
    for rec in launched_boats:
        for p in rec["occupants"]:
            if p.person_id in arrivals:
                leave[p.person_id] = rec["board_min"]
    # (a) Wait of the SAVED passengers: arrival on deck -> boarding (rowers excluded)
    k["wait_saved_passengers_mean_min"] = _mean(
        rec["board_min"] - arrivals[p.person_id] for rec in launched_boats for p in rec["passengers"])
    # (b) Time on deck of EVERYBODY who reached the deck: until boarding, or until the
    #     sinking for the people who were never taken (one value per person, so it is a
    #     properly weighted mean).
    k["time_on_deck_all_reached_mean_min"] = _mean(leave.get(pid, horizon) - t for pid, t in arrivals.items())

    # ---- 5. People stranded on board at the sinking -------------------------------------------
    # stranded = everybody not in a launched boat, split into:
    #   - still waiting on the deck (in a queue at t = horizon);
    #   - never sought a seat (stayed below or elsewhere on the ship).
    # Note: the second number is computed as stranded - on deck, NOT as the number of
    # "no_attempt" events: about 40-60 crew men who did not seek a seat were still taken
    # as rowers (rowers are chosen among all the crew), so they are saved.
    k["stranded_total"] = len(people) - len(saved)
    k["stranded_on_deck"] = sum(1 for pid in arrivals if pid not in leave)
    k["stranded_never_sought_seat"] = k["stranded_total"] - k["stranded_on_deck"]
    return k

# ==============================================================================
# 4. MAIN FUNCTION OF A SIMULATION REPLICATION
# ==============================================================================
def run_simulation(params: dict | None = None, seed: int = 42) -> dict:
    """Runs one replication of the simulation (t = 0 to `sim_horizon_min`) and returns the metrics."""
    # Makes sure PARAMS (Scenario 4) is not modified directly if no parameters are given
    cfg = get_params() if params is None else params

    # Dedicated random generator with `seed`, so that the replication is reproducible
    rng = random.Random(seed)

    # Main SimPy environment
    env = simpy.Environment()

    # Simulation horizon (160 minutes by default: from the collision to the sinking)
    horizon = float(cfg.get("sim_horizon_min", 160.0))

    # Davit resources per side (8 starboard, 8 port by default)
    davits_cfg = cfg.get("davits", {})
    davits_by_side = {
        "starboard": simpy.Resource(env, capacity=int(davits_cfg.get("starboard", 8))),
        "port": simpy.Resource(env, capacity=int(davits_cfg.get("port", 8))),
    }

    # crew resources (priority queues: boats served in historical launch order)
    n_deck = int(cfg.get("deck_crew_per_side", 4))
    deck_crew_by_side = {s: simpy.PriorityResource(env, capacity=n_deck) for s in ("starboard", "port")}
    teams_cfg = cfg.get("lowering_teams_per_side", {"starboard": 2, "port": 2})
    if isinstance(teams_cfg, int):
        teams_cfg = {"starboard": teams_cfg, "port": teams_cfg}
    teams_by_side = {s: simpy.PriorityResource(env, capacity=int(teams_cfg[s])) for s in ("starboard", "port")}
    davit_freed = {src: env.event() for src in cfg.get("collapsible_davit_source", {}).values()}
    hist_rank, hist_crew = _historical_rank_and_crew(cfg)
    saved_ids: set[int] = set()
    

    # Waiting queues on each side and event log
    queues_by_side: dict[str, list[Person]] = {"starboard": [], "port": []}
    event_log: list[dict] = []

    # Generate all the people and start one SimPy process for each arrival
    people = _generate_people(cfg, rng)
    for person in people:
        env.process(_person_arrival_process(env, person, queues_by_side, event_log, rng, cfg))  # >>> CHANGED: + cfg

    # pool of crew men who can be assigned as rowers
    crew_pool = [p for p in people if p.group == "crew" and not p.is_priority]

    # Create the 20 lifeboats and start one SimPy process for each one
    launched_boats: list[dict] = []
    lifeboats = _build_lifeboats(cfg)
    for boat in lifeboats:
        env.process(
            _lifeboat_process(
                env,
                boat,
                davits_by_side,
                queues_by_side,
                launched_boats,
                event_log,
                cfg,
                rng,
                deck_crew_by_side, teams_by_side, davit_freed,      
                crew_pool, saved_ids, hist_rank, hist_crew,        
            )
        )

    # Run the simulation until the end of the horizon (160 min)
    env.run(until=horizon)

        # Count all the survivors in the boats launched before the sinking
    saved_people: list[Person] = []
    for record in launched_boats:
        saved_people.extend(record["occupants"])

    saved_count = len(saved_people)
    lost_count = len(people) - saved_count
    remaining_in_queues = sum(len(q) for q in queues_by_side.values())

    # Detail of people saved by group and sex (to compare with historical_outcomes)
    saved_by_group: dict[str, dict[str, int]] = {}
    for group_name in cfg.get("demographics", {}).get("by_group", {}):
        grp_saved = [p for p in saved_people if p.group == group_name]
        wc_saved = sum(1 for p in grp_saved if p.is_priority)
        men_saved = sum(1 for p in grp_saved if not p.is_priority)
        saved_by_group[group_name] = {
            "women_and_children": wc_saved,
            "men": men_saved,
            "total": len(grp_saved),
        }

    # Summary of the launched boats (without the detailed list of Person objects, to keep it readable)
    boats_summary = [
        {k: v for k, v in rec.items() if k not in ("occupants", "passengers")}   # also drop "passengers"
        for rec in launched_boats
    ]

    return {
        "seed": seed,
        "horizon_min": horizon,
        "total_people": len(people),
        "saved": saved_count,
        "lost": lost_count,
        "remaining_in_queues": remaining_in_queues,
        "boats_launched": len(launched_boats),
        "saved_by_group": saved_by_group,
        "boats_summary": boats_summary,
        "event_log": event_log,
<<<<<<< HEAD:model_S4.py
        # CHANGED: teams_cfg removed (only needed by the removed team_* KPIs)
        "kpis": _compute_kpis(cfg, people, launched_boats, event_log, horizon),
        
=======
        "kpis": _compute_kpis(cfg, people, launched_boats, event_log, horizon),        
>>>>>>> 1d3c615bd3233b53b535078db5af62e368bde436:model_S4
    }



# ==============================================================================
# >>> NEW (Ann-Laure) — 5. THEORETICAL MODEL OF THE LOWERING-TEAM SUBSYSTEM (section 7.2)
# ==============================================================================
# Subsystem: on each side, c lowering teams (servers) serve the lifeboats (customers).
#   - service = loading + lowering (one boat per team; the team is held for both);
#   - customers do NOT arrive as a Poisson stream: the davit boats are all ready around
#     t = 45 (finite population of 8 boats + 1 collapsible per side);
#   - discipline: historical launch order (priority = rank); waiting room: unlimited
#     (boats simply wait at their davits);
#   - regime: transient "clearing" problem over a finite horizon (no steady state),
#     so a classical M/M/c formula does not apply.
# Analytical treatment: deterministic clearing model with every duration fixed at its
# mean. Teams take the next boat in historical order as soon as they are free.
# EXACT if all durations were deterministic (checked below); an APPROXIMATION for the
# real model, where durations are random (uniform).
def team_clearing_prediction(params: dict) -> tuple[dict[str, float], dict[str, float]]:
    """Predicted departure time of each boat and team utilisation (%) per side."""
    def mean_of(key: str, default: tuple) -> float:
        a, b = params.get(key, default)
        return (float(a) + float(b)) / 2

    prep_order = float(params.get("prep_order_min", 25.0))
    boarding_start = float(params.get("boarding_start_min", 45.0))
    list_apparent = float(params.get("list_apparent_min", 80.0))
    horizon = float(params.get("sim_horizon_min", 160.0))
    prep = mean_of("boat_prep_duration_min", (10, 20))
    early = mean_of("loading_duration_early_min", (15, 30))
    late = mean_of("loading_duration_late_min", (5, 15))
    lower = mean_of("lowering_duration_min", (5, 10))
    setup = mean_of("collapsible_setup_duration_min", (45, 75))
    attach = mean_of("collapsible_attach_duration_min", (3, 8))
    n_deck = int(params.get("deck_crew_per_side", 4))
    teams = params.get("lowering_teams_per_side", {"starboard": 2, "port": 2})
    if isinstance(teams, int):
        teams = {"starboard": teams, "port": teams}
    sources = params.get("collapsible_davit_source", {})
    rank, _ = _historical_rank_and_crew(params)
    boats = [b for b in _build_lifeboats(params) if b.dedicated_davit or b.boat_id in sources]
    side_of = {b.boat_id: b.side for b in boats}

    ready: dict[str, float] = {}
    departure: dict[str, float] = {}
    service: dict[str, float] = {}
    for side in ("starboard", "port"):
        # preparation by the deck-crew groups, in historical order
        crew_free = [prep_order] * n_deck
        for b in sorted((b for b in boats if b.side == side and b.dedicated_davit), key=lambda b: rank.get(b.boat_id, 99)):
            i = crew_free.index(min(crew_free))
            crew_free[i] += prep
            ready[b.boat_id] = max(crew_free[i], boarding_start)
        # loading + lowering by the c teams, lowest rank first among the ready boats
        team_free = [boarding_start] * int(teams[side])
        pending = {b.boat_id for b in boats if b.side == side and b.dedicated_davit}
        while pending:
            i = team_free.index(min(team_free))
            t0 = max(team_free[i], min(ready[x] for x in pending))
            boat_id = min((x for x in pending if ready[x] <= t0), key=lambda x: rank.get(x, 99))
            s = (early if t0 < list_apparent else late) + lower
            departure[boat_id], service[boat_id] = t0 + s, s
            team_free[i] = t0 + s
            pending.remove(boat_id)
            for col, src in sources.items():                  # Boat 1 / 2 frees the davit of C / D
                if src == boat_id and side_of.get(col) == side:
                    ready[col] = max(boarding_start + setup, t0 + s) + attach
                    pending.add(col)
    utilisation = {}
    for side in ("starboard", "port"):
        busy = sum(service[b] for b in departure if side_of[b] == side and departure[b] <= horizon)
        utilisation[side] = 100 * busy / (int(teams[side]) * (horizon - boarding_start))
    return departure, utilisation


def _deterministic_copy(params: dict) -> dict:
    """Same parameters with every uniform duration fixed at its mean (for the exactness check)."""
    import copy
    p = copy.deepcopy(params)
    for key in ("boat_prep_duration_min", "loading_duration_early_min", "loading_duration_late_min",
                "lowering_duration_min", "collapsible_setup_duration_min", "collapsible_attach_duration_min"):
        a, b = p[key]
        p[key] = ((a + b) / 2, (a + b) / 2)
    return p

# ==============================================================================
# 5. QUICK TEST WHEN THE FILE IS RUN DIRECTLY
# ==============================================================================
if __name__ == "__main__":
    result = run_simulation(PARAMS, seed=42)
    summary = {
        k: v
        for k, v in result.items()
<<<<<<< HEAD:model_S4.py
        if k not in ("event_log", "boats_summary", "saved_by_group", "kpis")   # CHANGED: KPIs printed below
=======
        if k not in ("event_log", "boats_summary", "saved_by_group", "kpis")
>>>>>>> 1d3c615bd3233b53b535078db5af62e368bde436:model_S4
    }
    print("Scenario 4 summary:", summary)
    print("Saved by group:", result["saved_by_group"])
    print("Boats launched:")
    for boat in result["boats_summary"]:
        print(" ", boat)

    
    print("\n=== KPIs ===")
    for key, value in result["kpis"].items():
        if isinstance(value, float):
            value = round(value, 1)
        print(f"  {key}: {value}")
    

# ==============================================================================
# 6. RESULTS OVER N REPLICATIONS WHEN THE FILE IS RUN DIRECTLY
# ==============================================================================
if __name__ == "__main__":
    import math
    import statistics as st

    SCENARIO_NAME = "S4_combination"
    PARAMS_TO_USE = PARAMS
    N_REPLICATIONS = 100
    SEEDS = list(range(N_REPLICATIONS))     # same seeds in every model -> paired comparison
    T_975 = 1.984                           # Student t quantile (97.5%) for n - 1 = 99

<<<<<<< HEAD:model_S4.py
    # CHANGED: the table now shows the KPIs of the report (from run_simulation()["kpis"]).
    # REMOVED: the manual list (lost, saved per group and category); the same information is
    # now in the survival rates by class and by gender.
=======
>>>>>>> 1d3c615bd3233b53b535078db5af62e368bde436:model_S4
    rows = [run_simulation(PARAMS_TO_USE, seed=s)["kpis"] for s in SEEDS]

    # Mean and 95% confidence interval for each KPI
    print(f"=== {SCENARIO_NAME}: mean and 95% CI over {N_REPLICATIONS} replications ===")
    for k in rows[0]:
        values = [row[k] for row in rows]
        m, sd = st.mean(values), st.stdev(values)
        h = T_975 * sd / math.sqrt(len(values))
        print(f"  {k:36s} {m:8.1f}  (95% CI: {m - h:7.1f} to {m + h:7.1f})")