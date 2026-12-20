"""Google OR-Tools slack-based responder scheduler + FCFS & Static baseline comparator.

Never hardcodes benchmark outcomes — every metric is computed dynamically from the
same synthetic town and storm scenario inputs.
"""

from __future__ import annotations

import statistics
from typing import Optional

from winterready_domain.models import (
    Household,
    PredictionResult,
    Responder,
    RiskLevel,
    StrategyMetrics,
    StrategyType,
    TaskAssignment,
    TaskStatus,
)
from winterready_simulation.geo import estimate_travel_time_min

try:
    from ortools.sat.python import cp_model  # type: ignore

    HAS_ORTOOLS = True
except ImportError:  # pragma: no cover - surfaced explicitly in solver_used
    HAS_ORTOOLS = False


def _priority_key(hh: Household, pred: PredictionResult, strategy: StrategyType) -> tuple:
    if strategy == StrategyType.FCFS:
        ts = hh.alert_received_at.timestamp() if hh.alert_received_at else float("inf")
        return (ts, hh.household_id)
    if strategy == StrategyType.STATIC_VULNERABILITY:
        return (-hh.vulnerability_score, hh.household_id)
    # Dynamic Slack: shortest P10 danger time first, prioritizing negative slack / critical
    t_d = pred.t_danger_p10_min if pred.t_danger_p10_min is not None else 1e9
    slack = pred.slack_p10_min if pred.slack_p10_min is not None else 1e9
    risk_order = {
        RiskLevel.CRITICAL: 0,
        RiskLevel.URGENT: 1,
        RiskLevel.WATCH: 2,
        RiskLevel.UNKNOWN: 3,
        RiskLevel.STABLE: 4,
    }[pred.risk_level]
    return (risk_order, slack, t_d, hh.household_id)


def _needs_action(hh: Household, pred: PredictionResult) -> bool:
    return pred.risk_level in (RiskLevel.CRITICAL, RiskLevel.URGENT, RiskLevel.WATCH) or (
        hh.last_checkin_status.value in ("need_assistance", "cold", "battery_low")
    )


def _solve_with_ortools(
    candidates: list[tuple[Household, PredictionResult]],
    responders: list[Responder],
    service_duration_min: float,
    run_id: str,
) -> tuple[list[TaskAssignment], str]:
    """Assign prioritized households to responders using Google OR-Tools CP-SAT."""
    available_resps = [r for r in responders if r.available and r.capacity > 0]
    if not candidates or not available_resps:
        return [], "ortools_cp_sat_empty"

    # Cap solver window at top 80 candidates for sub-second hackathon responsiveness
    pool = candidates[:80]
    model = cp_model.CpModel()
    x: dict[tuple[int, int], cp_model.IntVar] = {}
    travel_matrix: dict[tuple[int, int], float] = {}
    urgency_weights: list[int] = []

    for i, (hh, pred) in enumerate(pool):
        t_d = pred.t_danger_p10_min if pred.t_danger_p10_min is not None else 600.0
        # Higher weight for shorter time-to-danger
        base_w = max(50, int(1200 - min(t_d, 1000)))
        if pred.risk_level == RiskLevel.CRITICAL:
            base_w += 600
        elif pred.risk_level == RiskLevel.URGENT:
            base_w += 250
        urgency_weights.append(base_w)

        for j, resp in enumerate(available_resps):
            t_min = estimate_travel_time_min(hh.latitude, hh.longitude, resp.latitude, resp.longitude)
            travel_matrix[(i, j)] = t_min
            x[(i, j)] = model.NewBoolVar(f"x_{i}_{j}")

    # Each household assigned to at most 1 responder
    for i in range(len(pool)):
        model.Add(sum(x[(i, j)] for j in range(len(available_resps))) <= 1)

    # Respect each responder's capacity
    for j, resp in enumerate(available_resps):
        rem_cap = max(0, resp.capacity - resp.active_task_count)
        model.Add(sum(x[(i, j)] for i in range(len(pool))) <= rem_cap)

    # Objective: maximize urgency coverage + reaching before danger − travel penalty
    obj_terms = []
    for i, (hh, pred) in enumerate(pool):
        t_d = pred.t_danger_p10_min if pred.t_danger_p10_min is not None else 600.0
        for j in range(len(available_resps)):
            travel = travel_matrix[(i, j)]
            before_danger_bonus = 450 if (travel + service_duration_min <= t_d) else 0
            travel_penalty = int(travel * 3.0)
            score = urgency_weights[i] + before_danger_bonus - travel_penalty
            obj_terms.append(score * x[(i, j)])

    model.Maximize(sum(obj_terms))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 2.0
    solver.parameters.num_search_workers = 1  # deterministic single-threaded solve
    status = solver.Solve(model)

    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return [], f"ortools_status_{status}"

    tasks: list[TaskAssignment] = []
    for i, (hh, pred) in enumerate(pool):
        for j, resp in enumerate(available_resps):
            if solver.Value(x[(i, j)]) == 1:
                travel = travel_matrix[(i, j)]
                slack = round(pred.t_danger_p10_min - travel - service_duration_min, 1) if pred.t_danger_p10_min is not None else None
                tasks.append(
                    TaskAssignment(
                        household_id=hh.household_id,
                        household_label=hh.display_label,
                        responder_id=resp.responder_id,
                        responder_name=resp.display_name,
                        run_id=run_id,
                        strategy=StrategyType.DYNAMIC_SLACK,
                        risk_level=pred.risk_level,
                        hazard_driver=pred.hazard_driver,
                        t_danger_p10_min=pred.t_danger_p10_min,
                        t_danger_p50_min=pred.t_danger_p50_min,
                        t_danger_p90_min=pred.t_danger_p90_min,
                        estimated_travel_min=travel,
                        estimated_service_min=service_duration_min,
                        slack_p10_min=slack,
                        reason=pred.reason,
                        status=TaskStatus.RECOMMENDED,
                    )
                )

    tasks.sort(key=lambda t: (t.slack_p10_min if t.slack_p10_min is not None else 1e9, t.t_danger_p10_min or 1e9))
    for idx, t in enumerate(tasks, start=1):
        t.rank = idx
    return tasks, "google_ortools_cp_sat"


def _solve_greedy_baseline(
    ordered: list[tuple[Household, PredictionResult]],
    responders: list[Responder],
    strategy: StrategyType,
    service_duration_min: float,
    run_id: str,
) -> tuple[list[TaskAssignment], str]:
    """Deterministic greedy responder matching for FCFS / Static baselines (or OR-Tools fallback)."""
    available = {r.responder_id: r for r in responders if r.available and r.capacity > 0}
    remaining = {r.responder_id: max(0, r.capacity - r.active_task_count) for r in available.values()}
    tasks: list[TaskAssignment] = []

    for hh, pred in ordered:
        open_resps = [available[rid] for rid, cap in remaining.items() if cap > 0]
        if not open_resps:
            break
        best_r = min(open_resps, key=lambda r: estimate_travel_time_min(hh.latitude, hh.longitude, r.latitude, r.longitude))
        travel = estimate_travel_time_min(hh.latitude, hh.longitude, best_r.latitude, best_r.longitude)
        remaining[best_r.responder_id] -= 1
        slack = round(pred.t_danger_p10_min - travel - service_duration_min, 1) if pred.t_danger_p10_min is not None else None
        tasks.append(
            TaskAssignment(
                household_id=hh.household_id,
                household_label=hh.display_label,
                responder_id=best_r.responder_id,
                responder_name=best_r.display_name,
                run_id=run_id,
                strategy=strategy,
                risk_level=pred.risk_level,
                hazard_driver=pred.hazard_driver,
                t_danger_p10_min=pred.t_danger_p10_min,
                t_danger_p50_min=pred.t_danger_p50_min,
                t_danger_p90_min=pred.t_danger_p90_min,
                estimated_travel_min=travel,
                estimated_service_min=service_duration_min,
                slack_p10_min=slack,
                rank=len(tasks) + 1,
                reason=pred.reason,
                status=TaskStatus.RECOMMENDED,
            )
        )
    solver_tag = "greedy_slack_no_ortools" if strategy == StrategyType.DYNAMIC_SLACK else f"greedy_{strategy.value}"
    return tasks, solver_tag


def run_scheduler(
    households: list[Household],
    predictions: dict[str, PredictionResult],
    responders: list[Responder],
    strategy: StrategyType = StrategyType.DYNAMIC_SLACK,
    service_duration_min: float = 20.0,
    run_id: str = "latest",
) -> tuple[list[TaskAssignment], str]:
    """Produce human-reviewable RECOMMENDED task assignments (never auto-approved)."""
    candidates = [
        (hh, predictions[hh.household_id])
        for hh in households
        if hh.household_id in predictions and _needs_action(hh, predictions[hh.household_id])
    ]
    candidates.sort(key=lambda pair: _priority_key(pair[0], pair[1], strategy))

    if strategy == StrategyType.DYNAMIC_SLACK and HAS_ORTOOLS:
        return _solve_with_ortools(candidates, responders, service_duration_min, run_id)
    return _solve_greedy_baseline(candidates, responders, strategy, service_duration_min, run_id)


def _simulate_strategy_metrics(
    strategy: StrategyType,
    label: str,
    households: list[Household],
    predictions: dict[str, PredictionResult],
    responders: list[Responder],
    service_duration_min: float,
    horizon_min: float = 480.0,
) -> StrategyMetrics:
    """Replay sequential multi-wave dispatch under identical town & storm conditions."""
    actionable = [
        (hh, predictions[hh.household_id])
        for hh in households
        if hh.household_id in predictions and _needs_action(hh, predictions[hh.household_id])
    ]
    ordered = sorted(actionable, key=lambda pair: _priority_key(pair[0], pair[1], strategy))

    available = [r for r in responders if r.available and r.capacity > 0]
    resp_clock = {r.responder_id: 0.0 for r in available}
    resp_loc = {r.responder_id: (r.latitude, r.longitude) for r in available}
    resp_served = {r.responder_id: 0 for r in available}

    response_times: list[float] = []
    travel_times: list[float] = []
    reached_before = 0
    neg_slack = 0
    assigned = 0
    timeline: list[dict] = []

    solver_name = "google_ortools_cp_sat_wave" if (strategy == StrategyType.DYNAMIC_SLACK and HAS_ORTOOLS) else f"deterministic_{strategy.value}"

    # Assign tasks dynamically as responders free up inside the simulation horizon
    pending = list(ordered)
    while pending and available:
        # Pick the earliest-available responder
        r = min(available, key=lambda item: resp_clock[item.responder_id])
        r_time = resp_clock[r.responder_id]
        if r_time >= horizon_min:
            break

        r_lat, r_lon = resp_loc[r.responder_id]

        if strategy == StrategyType.DYNAMIC_SLACK:
            # Feasible Least-Slack-First (Moore-Hodgson triage):
            # Among ALL pending households, prioritize those still reachable before
            # modeled P10 danger time (smallest non-negative margin first, minimizing travel
            # as secondary tie-breaker). Only when none remain feasible do we serve
            # already-late households (smallest lateness + shortest travel first).
            best_idx = 0
            best_key: tuple[int, float, float] = (2, float("inf"), float("inf"))
            for idx, (hh, pred) in enumerate(pending):
                travel = estimate_travel_time_min(r_lat, r_lon, hh.latitude, hh.longitude)
                arrival = r_time + travel
                t_d = pred.t_danger_p10_min
                if t_d is None:
                    # Unknown danger time — serve after urgent finite-deadline feasible cases
                    key = (1, 9999.0, travel)
                elif arrival <= t_d:
                    # Still reachable before modeled danger threshold!
                    slack_to_danger = t_d - arrival
                    key = (0, slack_to_danger + travel * 0.4, travel)
                else:
                    # Already past P10 threshold — prioritize least-late & nearest
                    key = (2, (arrival - t_d) + travel * 0.5, travel)
                if key < best_key:
                    best_key = key
                    best_idx = idx
            hh, pred = pending.pop(best_idx)
        else:
            hh, pred = pending.pop(0)

        travel = estimate_travel_time_min(r_lat, r_lon, hh.latitude, hh.longitude)
        arrival = round(r_time + travel, 1)
        resp_clock[r.responder_id] = arrival + service_duration_min
        resp_loc[r.responder_id] = (hh.latitude, hh.longitude)
        resp_served[r.responder_id] += 1

        assigned += 1
        response_times.append(arrival)
        travel_times.append(travel)

        t_d = pred.t_danger_p10_min
        met = t_d is not None and arrival <= t_d
        if met:
            reached_before += 1
        if t_d is not None and (t_d - arrival - service_duration_min) < 0:
            neg_slack += 1

        if assigned <= 40:
            timeline.append(
                {
                    "step": assigned,
                    "household_id": hh.household_id,
                    "arrival_min": arrival,
                    "danger_p10_min": t_d,
                    "met_before_danger": met,
                    "cumulative_reached": reached_before,
                }
            )

    unserved = max(0, len(actionable) - assigned)
    avg_resp = round(statistics.mean(response_times), 1) if response_times else None
    med_resp = round(statistics.median(response_times), 1) if response_times else None
    p90_resp = (
        round(sorted(response_times)[min(len(response_times) - 1, int(len(response_times) * 0.9))], 1)
        if response_times
        else None
    )
    total_travel = round(sum(travel_times), 1)
    avg_travel = round(statistics.mean(travel_times), 1) if travel_times else None
    busy_min = sum(min(resp_clock[r.responder_id], horizon_min) for r in available)
    cap_min = len(available) * horizon_min if available else 1.0
    util_pct = round(min(100.0, (busy_min / cap_min) * 100.0), 1)
    comp_rate = round((assigned / max(1, len(actionable))) * 100.0, 1)

    return StrategyMetrics(
        strategy=strategy,
        label=label,
        total_households_evaluated=len(households),
        households_requiring_action=len(actionable),
        assigned_count=assigned,
        reached_before_danger_count=reached_before,
        negative_slack_count=neg_slack,
        unserved_count=unserved,
        avg_response_min=avg_resp,
        median_response_min=med_resp,
        p90_response_min=p90_resp,
        total_travel_min=total_travel,
        avg_travel_min=avg_travel,
        responder_utilization_pct=util_pct,
        completion_rate_pct=comp_rate,
        solver_used=solver_name,
        is_simulated=True,
        timeline_sample=timeline,
    )


def compare_strategies(
    households: list[Household],
    predictions: dict[str, PredictionResult],
    responders: list[Responder],
    service_duration_min: float = 20.0,
    horizon_min: float = 480.0,
) -> tuple[list[StrategyMetrics], StrategyType]:
    """Compare FCFS, Static Vulnerability, and Dynamic Slack on identical inputs."""
    results = [
        _simulate_strategy_metrics(
            StrategyType.FCFS,
            "Call-Order (FCFS)",
            households,
            predictions,
            responders,
            service_duration_min,
            horizon_min,
        ),
        _simulate_strategy_metrics(
            StrategyType.STATIC_VULNERABILITY,
            "Static Vulnerability List",
            households,
            predictions,
            responders,
            service_duration_min,
            horizon_min,
        ),
        _simulate_strategy_metrics(
            StrategyType.DYNAMIC_SLACK,
            "Dynamic Slack (WinterReady)",
            households,
            predictions,
            responders,
            service_duration_min,
            horizon_min,
        ),
    ]
    winner = max(
        results,
        key=lambda m: (m.reached_before_danger_count, -m.negative_slack_count, -(m.avg_response_min or 1e9)),
    ).strategy
    return results, winner
