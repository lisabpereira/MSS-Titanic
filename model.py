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


# ==============================================================================
# 3. PROCESSO DE CHEGADA DE CADA PESSOA NO SIMPY
# ==============================================================================
def _person_arrival_process(
    env: simpy.Environment,
    person: Person,
    queues_by_side: dict[str, list[Person]],
    event_log: list[dict],
) -> simpy.Generator:
    """Espera até `person.arrival_time` e encaminha a pessoa para a fila de um bordo."""
    # Avança o tempo da simulação até ao instante em que esta pessoa chega ao convés
    delay = max(person.arrival_time - env.now, 0.0)
    if delay > 0:
        yield env.timeout(delay)

    # TODO (Lisa & Bia): substituir esta escolha simples (ímpar/par) pela lógica
    # real de escolha de bordo/fila quando definirem as regras de acesso.
    chosen_side = "starboard" if person.person_id % 2 == 1 else "port"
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
    davits_per_side = int(davits_cfg.get("per_side", 8))

    davits_by_side = {
        "starboard": simpy.Resource(env, capacity=davits_per_side),
        "port": simpy.Resource(env, capacity=davits_per_side),
    }

    # Filas de espera em cada bordo e histórico de eventos
    queues_by_side: dict[str, list[Person]] = {"starboard": [], "port": []}
    event_log: list[dict] = []

    # Gera todas as pessoas e lança um processo SimPy para cada chegada
    people = _generate_people(cfg, rng)
    for person in people:
        env.process(_person_arrival_process(env, person, queues_by_side, event_log))

    # TODO (Lisa & Bia): adicionar aqui os processos dos botes (montagem dos dobráveis,
    # embarque segundo side_rules de estibordo/bombordo, tempos de carga e descida).
    _ = davits_by_side

    # Corre a simulação até ao fim do horizonte temporal
    env.run(until=horizon)

    # Contagens finais provisórias (enquanto o embarque nos botes ainda não está ligado)
    remaining_in_queues = sum(len(q) for q in queues_by_side.values())
    saved_count = 0
    lost_count = len(people) - saved_count

    return {
        "seed": seed,
        "horizon_min": horizon,
        "total_people": len(people),
        "saved": saved_count,
        "lost": lost_count,
        "remaining_in_queues": remaining_in_queues,
        "event_log": event_log,
    }


# ==============================================================================
# 5. TESTE RÁPIDO QUANDO O FICHEIRO É CORRIDO DIRETAMENTE
# ==============================================================================
if __name__ == "__main__":
    result = run_simulation(BASELINE_PARAMS, seed=42)
    summary = {k: v for k, v in result.items() if k != "event_log"}
    print("Baseline dry-run summary:", summary)
    print("Total arrival events logged:", len(result["event_log"]))
