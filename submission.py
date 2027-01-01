"""Implement the TODO functions for Project 2 using the Python standard library.

Keep the public function names and signatures. See support/API.md for the
complete contract. Leave the instance and other input data unchanged.
"""
from __future__ import annotations
from collections import deque
import math
import random
import copy

def build_domains(instance):
    domains = {}

    instructors_by_id = {}
    for instructor in instance["instructors"]:
        instructors_by_id[instructor["id"]] = instructor

    closed_slots_by_room = {}
    for room in instance["rooms"]:
        closed_slots_by_room[room["id"]] = set()

    for closure in instance["closures"]:
        room_id = closure["room_id"]
        for slot in closure["slots"]:
            closed_slots_by_room[room_id].add(slot)

    num_slots = instance["num_slots"]

    for exam in instance["exams"]:
        exam_id = exam["id"]
        domains[exam_id] = []
        instructor = instructors_by_id[exam["instructor"]]
        for start_slot in range(1, num_slots + 1):
            last_slot = start_slot + exam["duration"] - 1
            if last_slot > num_slots:
                continue
            occupied_slots = []
            for slot in range(start_slot, last_slot + 1):
                occupied_slots.append(slot)
            valid_time = True
            for slot in occupied_slots:
                if slot not in exam["allowed_slots"]:
                    valid_time = False
                    break
                if slot not in instructor["available_slots"]:
                    valid_time = False
                    break
            if not valid_time:
                continue
            for room in instance["rooms"]:
                if room["capacity"] < exam["students"]:
                    continue
                has_features = True
                for feature in exam["required_features"]:
                    if feature not in room["features"]:
                        has_features = False
                        break
                if not has_features:
                    continue
                room_available = True
                room_id = room["id"]
                for slot in occupied_slots:
                    if slot not in room["available_slots"]:
                        room_available = False
                        break
                    if slot in closed_slots_by_room[room_id]:
                        room_available = False
                        break
                if room_available:
                    domains[exam_id].append([start_slot, room_id])

    return domains

def pair_conflicts(instance, a, va, b, vb):
    conflicts = []

    exams_by_id = {
        exam["id"]: exam
        for exam in instance["exams"]
    }

    exam_a = exams_by_id[a]
    exam_b = exams_by_id[b]
    ta, room_a = va
    tb, room_b = vb

    da = exam_a["duration"]
    db = exam_b["duration"]

    overlap = max(ta, tb) < min(ta + da, tb + db)

    if overlap:
        if room_a == room_b:
            conflicts.append("room")
        if exam_a["instructor"] == exam_b["instructor"]:
            conflicts.append("instructor")
        if set(exam_a["groups"]) & set(exam_b["groups"]):
            conflicts.append("students")

    for rule in instance["min_gaps"]:
        if ((rule["a"] == a and rule["b"] == b) or
                (rule["a"] == b and rule["b"] == a)):
            gap = rule["free_slots"]
            enough_gap = (
                ta + da + gap <= tb or
                tb + db + gap <= ta
            )
            if not enough_gap:
                conflicts.append("gap")

    for rule in instance["precedence"]:
        before = rule["before"]
        after = rule["after"]
        gap = rule["free_slots"]
        if before == a and after == b:
            before_end = ta + da
            after_start = tb
        elif before == b and after == a:
            before_end = tb + db
            after_start = ta
        else:
            continue
        if before_end + gap > after_start:
            conflicts.append(f"precedence:{before}>{after}")
    return conflicts


def evaluate(instance, assignment):
    exams = instance["exams"]
    exam_ids = [exam["id"] for exam in exams]

    if not isinstance(assignment, dict):
        raise ValueError("Assignment must be a dictionary.")

    if set(assignment.keys()) != set(exam_ids):
        raise ValueError("Assignment must contain all exams.")

    domains = build_domains(instance)

    for exam_id in exam_ids:
        value = assignment[exam_id]
        if not isinstance(value, list) or len(value) != 2:
            raise ValueError("Invalid assignment value.")
        start_slot, room_id = value
        if isinstance(start_slot, bool) or not isinstance(start_slot, int):
            raise ValueError("Start slot must be an integer.")
        if not isinstance(room_id, str):
            raise ValueError("Room ID must be a string.")
        if value not in domains[exam_id]:
            raise ValueError("Assignment value is not in the domain.")

    hard_violations = 0
    for i in range(len(exams)):
        for j in range(i + 1, len(exams)):
            exam_a = exams[i]["id"]
            exam_b = exams[j]["id"]

            conflicts = pair_conflicts(
                instance,
                exam_a, assignment[exam_a],
                exam_b, assignment[exam_b]
            )

            hard_violations += len(conflicts)

    changed_exams = 0
    for exam_id in exam_ids:
        if assignment[exam_id] != instance["original_schedule"][exam_id]:
            changed_exams += 1

    n = len(exams)
    cost = (n + 1) * hard_violations + changed_exams

    return {
        "hard_violations": hard_violations,
        "changed_exams": changed_exams,
        "cost": cost
    }


def evaluate_move(instance, state, exam, new_value, current_metrics):
    exam_ids = [item["id"] for item in instance["exams"]]
    if exam not in exam_ids:
        raise ValueError("Unknown exam.")
    if not isinstance(state, dict) or set(state) != set(exam_ids):
        raise ValueError("State must contain all exams.")
    if not isinstance(new_value, list) or len(new_value) != 2:
        raise ValueError("Invalid assignment value.")
    start_slot, room_id = new_value
    if isinstance(start_slot, bool) or not isinstance(start_slot, int):
        raise ValueError("Start slot must be an integer.")
    if not isinstance(room_id, str):
        raise ValueError("Room ID must be a string.")

    domains = build_domains(instance)
    if new_value not in domains[exam]:
        raise ValueError("Assignment value is not in the domain.")

    old_value = state[exam]
    old_pair_violations = 0
    new_pair_violations = 0

    for other_id in exam_ids:
        if other_id == exam:
            continue
        other_value = state[other_id]
        old_pair_violations += len(pair_conflicts(
            instance, exam, old_value, other_id, other_value
        ))
        new_pair_violations += len(pair_conflicts(
            instance, exam, new_value, other_id, other_value
        ))

    hard_violations = (
        current_metrics["hard_violations"]
        - old_pair_violations
        + new_pair_violations
    )
    original_value = instance["original_schedule"][exam]
    changed_exams = (
        current_metrics["changed_exams"]
        - int(old_value != original_value)
        + int(new_value != original_value)
    )
    n = len(exam_ids)
    return {
        "hard_violations": hard_violations,
        "changed_exams": changed_exams,
        "cost": (n + 1) * hard_violations + changed_exams
    }

def _select_mrv_counted(instance, assignment, domains):
    selected_exam = None
    min_values = None
    constraint_checks = 0

    for exam in instance["exams"]:
        exam_id = exam["id"]
        if exam_id in assignment:
            continue

        compatible_count = 0
        for value in domains[exam_id]:
            compatible = True
            for other_id, other_value in assignment.items():
                constraint_checks += 1
                if pair_conflicts(
                    instance,
                    exam_id, value,
                    other_id, other_value
                ):
                    compatible = False
                    break
            if compatible:
                compatible_count += 1
        if min_values is None or compatible_count < min_values:
            min_values = compatible_count
            selected_exam = exam_id

    return selected_exam, constraint_checks

def select_mrv(instance, assignment, domains):
    selected_exam, _ = _select_mrv_counted(instance, assignment, domains)
    return selected_exam

def _forward_check_counted(instance, assignment, domains, assigned_exam):
    new_domains = {
        exam_id: [value[:] for value in values]
        for exam_id, values in domains.items()
    }

    assigned_value = assignment[assigned_exam]
    new_domains[assigned_exam] = [assigned_value[:]]

    constraint_checks = 0
    pruned_values = 0

    for exam in instance["exams"]:
        exam_id = exam["id"]
        if exam_id in assignment:
            continue
        remaining_values = []

        for value in domains[exam_id]:
            constraint_checks += 1
            conflicts = pair_conflicts(
                instance,
                assigned_exam, assigned_value,
                exam_id, value
            )

            if not conflicts:
                remaining_values.append(value[:])
            else:
                pruned_values += 1

        new_domains[exam_id] = remaining_values

        if not remaining_values:
            return None, constraint_checks, pruned_values

    return new_domains, constraint_checks, pruned_values

def forward_check(instance, assignment, domains, assigned_exam):
    new_domains, _, _ = _forward_check_counted(
        instance, assignment, domains, assigned_exam
    )
    return new_domains


def _neighbor_count(instance, domains=None):
    if domains is None:
        domains = build_domains(instance)
    return sum(len(domains[exam["id"]]) - 1 for exam in instance["exams"])


def _best_neighbor(instance, state, current_metrics=None, domains=None):
    if domains is None:
        domains = build_domains(instance)
    if current_metrics is None:
        current_metrics = evaluate(instance, state)

    best_state = None
    best_metrics = None

    for exam in instance["exams"]:
        exam_id = exam["id"]
        for value in domains[exam_id]:
            if value == state[exam_id]:
                continue
            candidate_metrics = evaluate_move(
                instance, state, exam_id, value, current_metrics
            )
            if best_metrics is None or candidate_metrics["cost"] < best_metrics["cost"]:
                best_state = {key: item[:] for key, item in state.items()}
                best_state[exam_id] = value[:]
                best_metrics = candidate_metrics

    return best_state, best_metrics


def hill_step(instance, state):
    current_metrics = evaluate(instance, state)
    best_state, best_metrics = _best_neighbor(
        instance, state, current_metrics, build_domains(instance)
    )
    if best_state is None or best_metrics["cost"] >= current_metrics["cost"]:
        return None
    return best_state


def choose_neighbor(instance, state, rng):
    domains = build_domains(instance)
    total = _neighbor_count(instance, domains)

    if total == 0:
        return None

    selected = rng.randrange(total)

    for exam in instance["exams"]:
        exam_id = exam["id"]

        for value in domains[exam_id]:
            if value == state[exam_id]:
                continue

            if selected == 0:
                neighbor = {
                    key: item[:]
                    for key, item in state.items()
                }
                neighbor[exam_id] = value[:]
                return neighbor

            selected -= 1

    raise RuntimeError("Neighbor index is out of range.")

def accept_move(delta, temperature, u):
    if (isinstance(temperature, bool) or not isinstance(temperature, (int, float))
            or not math.isfinite(temperature) or temperature <= 0):
        raise ValueError("temperature must be positive and finite.")
    if (isinstance(u, bool) or not isinstance(u, (int, float))
            or not math.isfinite(u) or not 0 <= u < 1):
        raise ValueError("u must be in [0, 1).")
    if isinstance(delta, bool) or not isinstance(delta, (int, float)) or not math.isfinite(delta):
        raise ValueError("delta must be finite and numeric.")
    if delta <= 0:
        return True
    return u < math.exp(-delta / temperature)

def _copy_state(state):
    return {
        key: value[:]
        for key, value in state.items()
    }


def _solve_local(instance, method, config):
    if method not in ("hill_climbing", "simulated_annealing"):
        raise ValueError("Unknown local search method.")

    stats = {
        "nodes": 0,
        "backtracks": 0,
        "constraint_checks": 0,
        "pruned_values": 0,
        "objective_evaluations": 0,
        "accepted_moves": 0,
        "accepted_worse": 0,
        "iterations": 0,
        "ac3_pruned_values": 0
    }

    trace = []
    exams = instance["exams"]
    exam_ids = [exam["id"] for exam in exams]
    domains = build_domains(instance)

    for exam_id in exam_ids:
        if not domains[exam_id]:
            return {
                "status": "UNSAT",
                "assignment": None,
                "reason": "empty_domain",
                "metrics": None,
                "stats": stats,
                "trace": trace
            }

    max_evaluations = config.get("max_evaluations", 10000)

    if (isinstance(max_evaluations, bool)
            or not isinstance(max_evaluations, int)
            or max_evaluations <= 0):
        raise ValueError("max_evaluations must be a positive integer.")

    seed = config.get("seed", 0)

    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer.")

    rng = random.Random(seed)

    initial_assignment = config.get("initial_assignment")

    if initial_assignment is None:
        state = {
            exam_id: rng.choice(domains[exam_id])[:]
            for exam_id in exam_ids
        }
    else:
        if (not isinstance(initial_assignment, dict)
                or set(initial_assignment) != set(exam_ids)):
            raise ValueError("initial_assignment must contain all exams.")

        state = _copy_state(initial_assignment)

        for exam_id in exam_ids:
            value = state[exam_id]

            if not isinstance(value, list) or len(value) != 2:
                raise ValueError("Invalid initial assignment value.")

            start_slot, room_id = value

            if isinstance(start_slot, bool) or not isinstance(start_slot, int):
                raise ValueError("Start slot must be an integer.")

            if not isinstance(room_id, str) or value not in domains[exam_id]:
                raise ValueError("Initial assignment value is not in the domain.")

    current_metrics = evaluate(instance, state)
    stats["objective_evaluations"] = 1

    trace_enabled = config.get("trace", False)

    if trace_enabled:
        trace.append({
            "event": "initial",
            "state": _copy_state(state),
            "metrics": dict(current_metrics),
            "evaluations": 1
        })

    best_state = _copy_state(state)
    best_metrics = dict(current_metrics)

    reason = None

    if best_metrics["cost"] == 0:
        reason = "zero_cost"

    if method == "hill_climbing":
        while reason is None:
            remaining = _neighbor_count(instance, domains)

            if remaining == 0:
                reason = "no_neighbors"
                break

            if max_evaluations - stats["objective_evaluations"] < remaining:
                reason = "evaluation_budget"
                break

            before = _copy_state(state)

            candidate, candidate_metrics = _best_neighbor(
                instance,
                state,
                current_metrics,
                domains
            )

            stats["objective_evaluations"] += remaining
            stats["iterations"] += 1

            accepted = (
                candidate is not None
                and candidate_metrics["cost"] < current_metrics["cost"]
            )

            if trace_enabled:
                trace.append({
                    "event": "hill_step",
                    "before": before,
                    "candidate": (
                        None if candidate is None
                        else _copy_state(candidate)
                    ),
                    "accepted": accepted,
                    "evaluations": stats["objective_evaluations"]
                })

            if not accepted:
                reason = "local_optimum"
                break

            state = candidate
            current_metrics = candidate_metrics
            stats["accepted_moves"] += 1

            if current_metrics["cost"] < best_metrics["cost"]:
                best_state = _copy_state(state)
                best_metrics = dict(current_metrics)

            if best_metrics["cost"] == 0:
                reason = "zero_cost"

    else:
        temperature = config.get("temperature", len(exams) + 1)
        alpha = config.get("alpha", 0.995)
        min_temperature = config.get("min_temperature", 0.000001)

        if (isinstance(temperature, bool)
                or not isinstance(temperature, (int, float))
                or not math.isfinite(temperature)
                or temperature <= 0):
            raise ValueError("temperature must be positive and finite.")

        if (isinstance(alpha, bool)
                or not isinstance(alpha, (int, float))
                or not math.isfinite(alpha)
                or not 0 < alpha < 1):
            raise ValueError("alpha must be between zero and one.")

        if (isinstance(min_temperature, bool)
                or not isinstance(min_temperature, (int, float))
                or not math.isfinite(min_temperature)
                or min_temperature <= 0
                or min_temperature >= temperature):
            raise ValueError("min_temperature must be positive and below temperature.")

        step = 0

        while reason is None:
            current_temperature = temperature * (alpha ** step)

            if current_temperature < min_temperature:
                reason = "temperature"
                break

            if _neighbor_count(instance, domains) == 0:
                reason = "no_neighbors"
                break

            if stats["objective_evaluations"] >= max_evaluations:
                reason = "evaluation_budget"
                break

            before = _copy_state(state)
            candidate = choose_neighbor(instance, state, rng)

            if candidate is None:
                reason = "no_neighbors"
                break

            u = rng.random()

            changed_exam = next(
                exam_id
                for exam_id in exam_ids
                if candidate[exam_id] != state[exam_id]
            )

            candidate_metrics = evaluate_move(
                instance,
                state,
                changed_exam,
                candidate[changed_exam],
                current_metrics
            )

            stats["objective_evaluations"] += 1
            stats["iterations"] += 1

            delta = candidate_metrics["cost"] - current_metrics["cost"]

            accepted = accept_move(
                delta,
                current_temperature,
                u
            )

            if candidate_metrics["cost"] < best_metrics["cost"]:
                best_state = _copy_state(candidate)
                best_metrics = dict(candidate_metrics)

            if accepted:
                state = candidate
                current_metrics = candidate_metrics
                stats["accepted_moves"] += 1

                if delta > 0:
                    stats["accepted_worse"] += 1

            if trace_enabled:
                trace.append({
                    "event": "proposal",
                    "step": step,
                    "before": before,
                    "candidate": _copy_state(candidate),
                    "delta": delta,
                    "temperature": current_temperature,
                    "u": u,
                    "accepted": accepted,
                    "evaluations": stats["objective_evaluations"]
                })

            step += 1

            if best_metrics["cost"] == 0:
                reason = "zero_cost"

    if reason is None:
        reason = "evaluation_budget"

    if best_metrics["hard_violations"] == 0:
        status = "SOLVED"
    else:
        status = "STOPPED"

    return {
        "status": status,
        "assignment": _copy_state(best_state),
        "reason": reason,
        "metrics": dict(best_metrics),
        "stats": stats,
        "trace": trace
    }


def solve(instance, method, config=None):
    if config is None:
        config = {}

    if not isinstance(config, dict):
        raise ValueError("config must be a dictionary.")

    if method in ("hill_climbing", "simulated_annealing"):
        return _solve_local(instance, method, config)

    if method not in (
        "bt", "bt_mrv", "bt_fc", "bt_mrv_fc", "bt_mrv_fc_ac3"
    ):
        raise ValueError("Unknown solving method.")

    max_nodes = config.get("max_nodes", 100000)
    trace_enabled = config.get("trace", False)

    if isinstance(max_nodes, bool) or not isinstance(max_nodes, int) or max_nodes <= 0:
        raise ValueError("max_nodes must be a positive integer.")

    exams = instance["exams"]
    exam_ids = [exam["id"] for exam in exams]

    domains = build_domains(instance)

    assignment = {}
    trace = []

    stats = {
        "nodes": 0,
        "backtracks": 0,
        "constraint_checks": 0,
        "pruned_values": 0,
        "objective_evaluations": 0,
        "accepted_moves": 0,
        "accepted_worse": 0,
        "iterations": 0,
        "ac3_pruned_values": 0
    }

    for exam_id in exam_ids:
        if not domains[exam_id]:
            return {
                "status": "UNSAT",
                "assignment": None,
                "reason": "empty_domain",
                "metrics": None,
                "stats": stats,
                "trace": trace
            }

    if method == "bt_mrv_fc_ac3":
        before_ac3 = {
            exam_id: [value[:] for value in values]
            for exam_id, values in domains.items()
        }

        filtered_domains = ac3(instance, domains)

        if trace_enabled:
            trace.append({
                "event": "ac3",
                "before": before_ac3,
                "after": None if filtered_domains is None else {
                    exam_id: [value[:] for value in values]
                    for exam_id, values in filtered_domains.items()
                }
            })

        if filtered_domains is None:
            return {
                "status": "UNSAT",
                "assignment": None,
                "reason": "ac3_inconsistent",
                "metrics": None,
                "stats": stats,
                "trace": trace
            }

        stats["ac3_pruned_values"] = sum(
            len(before_ac3[exam_id]) -
            len(filtered_domains[exam_id])
            for exam_id in exam_ids
        )

        domains = filtered_domains

    stopped = False

    def backtrack(domains):
        nonlocal stopped

        stats["nodes"] += 1

        if len(assignment) == len(exam_ids):
            return {
                exam_id: value[:]
                for exam_id, value in assignment.items()
            }

        exam_id = None

        if method in ("bt", "bt_fc"):
            for exam in exams:
                if exam["id"] not in assignment:
                    exam_id = exam["id"]
                    break

        elif method in ("bt_mrv", "bt_mrv_fc", "bt_mrv_fc_ac3"):
            exam_id, checks = _select_mrv_counted(
                instance, assignment, domains
            )
            stats["constraint_checks"] += checks

        if trace_enabled:
            trace.append({
                "event": "select",
                "assignment": {
                    key: value[:]
                    for key, value in assignment.items()
                },
                "domains": {
                    key: [value[:] for value in values]
                    for key, values in domains.items()
                },
                "exam": exam_id
            })

        for value in domains[exam_id]:
            compatible = True

            for other_id, other_value in assignment.items():
                stats["constraint_checks"] += 1

                if pair_conflicts(
                    instance,
                    exam_id, value,
                    other_id, other_value
                ):
                    compatible = False
                    break

            if not compatible:
                continue

            assignment[exam_id] = value[:]

            if trace_enabled:
                trace.append({
                    "event": "assign",
                    "exam": exam_id,
                    "value": value[:]
                })

            next_domains = domains

            if method in ("bt_fc", "bt_mrv_fc", "bt_mrv_fc_ac3"):
                next_domains, checks, pruned = _forward_check_counted(
                    instance, assignment, domains, exam_id
                )

                stats["constraint_checks"] += checks
                stats["pruned_values"] += pruned

                if trace_enabled:
                    trace.append({
                        "event": "forward_check",
                        "exam": exam_id,
                        "assignment": {
                            key: value[:]
                            for key, value in assignment.items()
                        },
                        "before": {
                            key: [value[:] for value in values]
                            for key, values in domains.items()
                        },
                        "after": None if next_domains is None else {
                            key: [value[:] for value in values]
                            for key, values in next_domains.items()
                        }
                    })

            if next_domains is not None:
                if stats["nodes"] >= max_nodes:
                    stopped = True
                else:
                    result = backtrack(next_domains)

                    if result is not None:
                        return result

            del assignment[exam_id]

            if trace_enabled:
                trace.append({
                    "event": "undo",
                    "exam": exam_id
                })

            if stopped:
                return None

        stats["backtracks"] += 1
        return None

    result = backtrack(domains)

    if result is not None:
        return {
            "status": "SOLVED",
            "assignment": result,
            "reason": "feasible",
            "metrics": evaluate(instance, result),
            "stats": stats,
            "trace": trace
        }

    if stopped:
        status = "STOPPED"
        reason = "node_budget"
    else:
        status = "UNSAT"
        reason = "exhausted"

    return {
        "status": status,
        "assignment": None,
        "reason": reason,
        "metrics": None,
        "stats": stats,
        "trace": trace
    }

def ac3(instance, domains):
    new_domains = {
        exam_id: [value[:] for value in values]
        for exam_id, values in domains.items()
    }

    exam_ids = [exam["id"] for exam in instance["exams"]]
    for exam_id in exam_ids:
        if not new_domains[exam_id]:
            return None

    queue = deque()
    for exam_a in exam_ids:
        for exam_b in exam_ids:
            if exam_a != exam_b:
                queue.append((exam_a, exam_b))

    while queue:
        exam_a, exam_b = queue.popleft()
        remaining_values = []
        for value_a in new_domains[exam_a]:
            supported = False
            for value_b in new_domains[exam_b]:
                if not pair_conflicts(
                    instance,
                    exam_a, value_a,
                    exam_b, value_b
                ):
                    supported = True
                    break

            if supported:
                remaining_values.append(value_a[:])

        if len(remaining_values) < len(new_domains[exam_a]):
            new_domains[exam_a] = remaining_values
            if not remaining_values:
                return None
            for exam_c in exam_ids:
                if exam_c != exam_a and exam_c != exam_b:
                    queue.append((exam_c, exam_a))

    return new_domains
def repair_sequence(instance, closure_batches, config=None):

    if config is None:
        config = {}

    if not isinstance(config, dict):
        raise ValueError("config must be a dictionary.")

    if not isinstance(closure_batches, list):
        raise ValueError("closure_batches must be a list.")

    seed = config.get("seed", 0)

    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer.")

    base_instance = copy.deepcopy(instance)

    original_announcement = _copy_state(base_instance["original_schedule"])
    current_reference = _copy_state(original_announcement)

    cumulative_closures = copy.deepcopy(base_instance["closures"])

    completed_stages = 0
    stages = []
    overall_status = "SOLVED"

    for index in range(len(closure_batches) + 1):

        if index > 0:
            batch = closure_batches[index - 1]

            if not isinstance(batch, list):
                raise ValueError("Each closure batch must be a list.")

            cumulative_closures.extend(copy.deepcopy(batch))

        stage_instance = copy.deepcopy(base_instance)

        stage_instance["closures"] = copy.deepcopy(cumulative_closures)
        stage_instance["original_schedule"] = _copy_state(current_reference)

        before = _copy_state(current_reference)

        stage_config = {
            key: copy.deepcopy(value)
            for key, value in config.items()
            if key != "initial_assignment"
        }

        stage_config["seed"] = seed + index

        baseline = solve(stage_instance, "bt_mrv_fc", stage_config)

        stage_result = {
            "index": index,
            "before": before,
            "closures": copy.deepcopy(cumulative_closures),
            "baseline": baseline,
            "hill_climbing": None,
            "simulated_annealing": None,
            "selected_method": None,
            "assignment": None,
            "metrics": None,
            "status": baseline["status"]
        }

        if baseline["status"] != "SOLVED":
            stages.append(stage_result)
            overall_status = baseline["status"]
            break

        local_config = {
            key: copy.deepcopy(value)
            for key, value in stage_config.items()
        }

        local_config["initial_assignment"] = _copy_state(
            baseline["assignment"]
        )

        hill = solve(stage_instance, "hill_climbing", local_config)

        annealing = solve(
            stage_instance,
            "simulated_annealing",
            local_config
        )

        stage_result["hill_climbing"] = hill
        stage_result["simulated_annealing"] = annealing

        candidates = [
            ("bt_mrv_fc", baseline),
            ("hill_climbing", hill),
            ("simulated_annealing", annealing)
        ]

        solved_candidates = [
            (name, result)
            for name, result in candidates
            if result["status"] == "SOLVED"
        ]

        if not solved_candidates:
            stages.append(stage_result)
            overall_status = "STOPPED"
            break

        selected_method, selected_result = min(
            solved_candidates,
            key=lambda item: item[1]["metrics"]["cost"]
        )

        stage_result["selected_method"] = selected_method

        stage_result["assignment"] = _copy_state(
            selected_result["assignment"]
        )

        stage_result["metrics"] = dict(
            selected_result["metrics"]
        )

        stage_result["status"] = "SOLVED"

        stages.append(stage_result)

        completed_stages += 1

        current_reference = _copy_state(
            selected_result["assignment"]
        )

    return {
        "status": overall_status,
        "completed_stages": completed_stages,
        "final_assignment": _copy_state(current_reference),
        "stages": stages
    }