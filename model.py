from __future__ import annotations

from dataclasses import dataclass
import random
import simpy

from config import BASELINE_PARAMS, get_scenario_params


# ==============================================================================
# 1. ESTRUTURA DE DADOS DE CADA PESSOA
# ==============================================================================
# Representa uma pessoa a bordo (passageiro ou tripulante) durante a simulação.
@dataclass
class Person:
    person_id: int       # Identificador único da pessoa (1..2223)
    group: str           # Grupo: first_class, second_class, third_class ou crew
    is_priority: bool    # True = mulher ou criança; False = homem adulto
    arrival_time: float  # Minuto (a partir de t = 0) em que chega ao convés
# Representa um bote salva-vidas durante a simulação.
@dataclass
class Lifeboat:
    boat_id: str          # Nome histórico do bote (ex.: "Boat 7", "Collapsible C")
    side: str             # Bordo: "starboard" ou "port"
    boat_type: str        # Tipo: "standard", "emergency" ou "collapsible"
    capacity: int         # Capacidade nominal máxima (65, 40 ou 47)
    dedicated_davit: bool # True para os 16 principais; False para os 4 dobráveis

# ==============================================================================
# 2. FUNÇÕES AUXILIARES DE GERAÇÃO DE PESSOAS E CHEGADAS
# ==============================================================================
def _split_group_priority(group_data: dict, rng: random.Random) -> list[bool]:
    """Cria uma lista baralhada de prioridades (mulheres/crianças vs. homens) para um grupo."""
    wc_count = int(group_data.get("women_and_children", 0))
    men_count = int(group_data.get("men", 0))

    # Gera tantos True quantos mulheres/crianças e tantos False quantos homens,
    # e baralha para não ficarem todos ordenados por prioridade antes de chegar.
    flags = [True] * wc_count + [False] * men_count
    rng.shuffle(flags)
    return flags


def _sample_phase_counts(total: int, phases: list[dict]) -> list[int]:
    """Converte as percentagens (share) de cada fase em quantidades inteiras que somam `total`."""
    # Se o grupo não tiver fases definidas, todas as pessoas ficam numa única fase.
    if not phases:
        return [total]

    counts: list[int] = []
    assigned = 0

    for idx, phase in enumerate(phases):
        if idx == len(phases) - 1:
            # Na última fase, atribui o resto exato para evitar erros de arredondamento
            # e garantir que a soma bate sempre certa no total do grupo.
            count = max(total - assigned, 0)
        else:
            count = max(round(total * float(phase.get("share", 0.0))), 0)
            assigned += count
        counts.append(count)

    return counts


def _generate_people(params: dict, rng: random.Random) -> list[Person]:
    """Cria todas as entidades da simulação com o respetivo instante de chegada ao convés."""
    demographics = params.get("demographics", {})
    by_group: dict = demographics.get("by_group", {})
    phases_by_group: dict = params.get("arrival_phases_min", {})

    people: list[Person] = []
    next_id = 1

    # Percorre cada grupo demográfico (1.ª, 2.ª, 3.ª classe e tripulação)
    for group_name, group_info in by_group.items():
        group_total = int(group_info.get("total", 0))
        priority_flags = _split_group_priority(group_info, rng)
        phases = phases_by_group.get(group_name, [])
        phase_counts = _sample_phase_counts(group_total, phases)

        # Para cada fase [start, end], sorteia um instante de chegada uniforme por pessoa
        timestamps: list[float] = []
        for phase, count in zip(phases, phase_counts):
            start = float(phase.get("start", 0.0))
            end = float(phase.get("end", start))
            for _ in range(count):
                t_arr = rng.uniform(start, end) if end > start else start
                timestamps.append(t_arr)

        # Fallback de segurança caso o total seja maior que a soma das fases
        if len(timestamps) < group_total:
            horizon = float(params.get("sim_horizon_min", 160.0))
            for _ in range(group_total - len(timestamps)):
                timestamps.append(rng.uniform(0.0, horizon))

        # Ordena os instantes de chegada dentro do grupo
        timestamps.sort()

        # Constrói os objetos Person do grupo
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

    # Ordena todas as pessoas cronologicamente pela hora de chegada ao convés
    people.sort(key=lambda p: p.arrival_time)
    return people

def _build_lifeboats(params: dict) -> list[Lifeboat]:
    """Cria os 20 botes salva-vidas (10 por bordo) com nomes históricos e capacidades do config."""
    types_cfg = params.get("lifeboat_types", {})
    std_info = types_cfg.get("standard", {"capacity": 65, "dedicated_davit": True})
    emg_info = types_cfg.get("emergency", {"capacity": 40, "dedicated_davit": True})
    col_info = types_cfg.get("collapsible", {"capacity": 47, "dedicated_davit": False})

    # Botes numerados ímpares ficam a estibordo; pares ficam a bombordo (como no Titanic)
    specs = [
        ("Boat 1", "starboard", "emergency", emg_info),
        ("Boat 2", "port", "emergency", emg_info),
    ]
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

# ==============================================================================
# 3. PROCESSO DE CHEGADA DE CADA PESSOA NO SIMPY
# ==============================================================================
def _person_arrival_process(
    env: simpy.Environment,
    person: Person,
    queues_by_side: dict[str, list[Person]],
    event_log: list[dict],
    rng: random.Random,
) -> simpy.Generator:
    """Espera até `person.arrival_time` e encaminha a pessoa para a fila de um bordo."""
    # Avança o tempo da simulação até ao instante em que esta pessoa chega ao convés
    delay = max(person.arrival_time - env.now, 0.0)
    if delay > 0:
        yield env.timeout(delay)

    # Escolha aleatória (50% / 50%) entre estibordo e bombordo na chegada ao convés
    chosen_side = rng.choice(["starboard", "port"])
    queues_by_side[chosen_side].append(person)

    # Regista o evento de chegada (útil para depuração, análise ou animação futura)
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

def _board_passengers(
    queue: list[Person],
    capacity: int,
    rule: str,
) -> list[Person]:
    """Retira pessoas da fila por ordem de chegada (FIFO) conforme a regra do bordo."""
    boarded: list[Person] = []
    remaining: list[Person] = []

    # Primeiro embarcam mulheres e crianças por ordem de chegada
    for person in queue:
        if person.is_priority and len(boarded) < capacity:
            boarded.append(person)
        else:
            remaining.append(person)

    # A estibordo, se sobrarem lugares, embarcam homens adultos por ordem de chegada
    if rule == "women_and_children_priority_men_allowed_if_space" and len(boarded) < capacity:
        still_remaining: list[Person] = []
        for person in remaining:
            if not person.is_priority and len(boarded) < capacity:
                boarded.append(person)
            else:
                still_remaining.append(person)
        remaining = still_remaining

    # Atualiza a fila original deixando apenas quem não conseguiu embarcar
    queue[:] = remaining
    return boarded


def _lifeboat_process(
    env: simpy.Environment,
    boat: Lifeboat,
    davits_by_side: dict[str, simpy.Resource],
    queues_by_side: dict[str, list[Person]],
    launched_boats: list[dict],
    event_log: list[dict],
    params: dict,
    rng: random.Random,
) -> simpy.Generator:
    """Ciclo de vida de um bote: espera, ocupa davit, embarca, desce e liberta o davit."""
    boarding_start = float(params.get("boarding_start_min", 50.0))
    list_apparent = float(params.get("list_apparent_min", 80.0))

    # 1. Espera pelo início do embarque (e pela montagem se for bote dobrável)
    wait_time = max(boarding_start - env.now, 0.0)
    if not boat.dedicated_davit:
        setup_low, setup_high = params.get("collapsible_setup_duration_min", (20, 30))
        wait_time += rng.uniform(float(setup_low), float(setup_high))

    if wait_time > 0:
        yield env.timeout(wait_time)

    # 2. Ocupa uma grua (davit) disponível do seu bordo
    with davits_by_side[boat.side].request() as req:
        yield req

        # 3. Tempo de carregamento (mais lento antes da inclinação evidente, mais rápido depois)
        if env.now < list_apparent:
            load_low, load_high = params.get("loading_duration_early_min", (15, 30))
        else:
            load_low, load_high = params.get("loading_duration_late_min", (5, 15))
        yield env.timeout(rng.uniform(float(load_low), float(load_high)))

        # Recolhe passageiros da fila desse bordo segundo as regras do oficial
        side_rule = params.get("side_rules", {}).get(boat.side, "women_and_children_only")
        effective_capacity = boat.capacity
        if env.now < list_apparent:
            effective_capacity = max(1, round(boat.capacity * float(params.get("early_load_factor", 1.0))))
        occupants = _board_passengers(queues_by_side[boat.side], effective_capacity, side_rule)

        # 4. Descida até à água
        lower_low, lower_high = params.get("lowering_duration_min", (5, 10))
        yield env.timeout(rng.uniform(float(lower_low), float(lower_high)))

        # 5. Regista o lançamento do bote na água e liberta o davit ao sair do bloco `with`
        record = {
            "boat_id": boat.boat_id,
            "side": boat.side,
            "boat_type": boat.boat_type,
            "capacity": boat.capacity,
            "departure_min": round(env.now, 2),
            "occupants": occupants,
            "count": len(occupants),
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

# ==============================================================================
# 4. FUNÇÃO PRINCIPAL DE UMA REPLICAÇÃO DA SIMULAÇÃO
# ==============================================================================
def run_simulation(params: dict | None = None, seed: int = 42) -> dict:
    """Executa uma replicação da simulação (t = 0 até `sim_horizon_min`) e devolve métricas."""
    # Garante que não se altera BASELINE_PARAMS diretamente se não forem passados parâmetros
    cfg = get_scenario_params() if params is None else params

    # Gerador aleatório dedicado com `seed` para tornar a replicação reprodutível
    rng = random.Random(seed)

    # Ambiente principal do SimPy
    env = simpy.Environment()

    # Horizonte temporal da simulação (160 minutos por omissão: colisão ao afundamento)
    horizon = float(cfg.get("sim_horizon_min", 160.0))

    # Recursos de davits por bordo (8 estibordo, 8 bombordo por omissão)
    davits_cfg = cfg.get("davits", {})
    davits_by_side = {
        "starboard": simpy.Resource(env, capacity=int(davits_cfg.get("starboard", 8))),
        "port": simpy.Resource(env, capacity=int(davits_cfg.get("port", 8))),
    }

    # Filas de espera em cada bordo e histórico de eventos
    queues_by_side: dict[str, list[Person]] = {"starboard": [], "port": []}
    event_log: list[dict] = []

    # Gera todas as pessoas e lança um processo SimPy para cada chegada
    people = _generate_people(cfg, rng)
    for person in people:
        env.process(_person_arrival_process(env, person, queues_by_side, event_log, rng))

    # Cria os 20 botes salva-vidas e lança um processo SimPy para cada um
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
            )
        )

    # Corre a simulação até ao fim do horizonte temporal (160 min)
    env.run(until=horizon)

    # Contabiliza todos os sobreviventes nos botes lançados antes do afundamento
    saved_people: list[Person] = []
    for record in launched_boats:
        saved_people.extend(record["occupants"])

    saved_count = len(saved_people)
    lost_count = len(people) - saved_count
    remaining_in_queues = sum(len(q) for q in queues_by_side.values())

    # Detalhe de salvos por grupo e género (para comparar com historical_outcomes)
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

    # Resumo dos botes lançados (sem a lista detalhada de objetos Person para ficar legível)
    boats_summary = [
        {k: v for k, v in rec.items() if k != "occupants"}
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
    }


# ==============================================================================
# 5. TESTE RÁPIDO QUANDO O FICHEIRO É CORRIDO DIRETAMENTE
# ==============================================================================
if __name__ == "__main__":
    result = run_simulation(BASELINE_PARAMS, seed=42)
    summary = {
        k: v
        for k, v in result.items()
        if k not in ("event_log", "boats_summary", "saved_by_group")
    }
    print("Baseline summary:", summary)
    print("Saved by group:", result["saved_by_group"])
    print("Boats launched:")
    for boat in result["boats_summary"]:
        print(" ", boat)
