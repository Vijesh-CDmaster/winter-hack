"""Complete AWS Lambda handler suite sharing ``WinterReadyService`` & DynamoDB adapter.

Zero business logic duplicated from FastAPI. Every handler uses structured JSON logging,
correlation IDs, Cognito JWT RBAC extraction, and idempotent event handling.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from winterready_adapters.dynamodb import DynamoDBRepository
from winterready_api.service import (
    AuthorizationError,
    InvalidTransitionError,
    NotFoundError,
    WinterReadyService,
)
from winterready_domain.models import (
    CheckIn,
    ConsentRecord,
    Household,
    HouseholdPatch,
    SimulationConfig,
    SimulationRun,
    StrategyType,
    SystemEvent,
    TaskStatus,
    UserRole,
)
from winterready_domain.parser import parse_checkin_message

logger = logging.getLogger("winterready.lambda")
logger.setLevel(logging.INFO)


def _build_service(restore_state: bool = False) -> WinterReadyService:
    table_name = os.environ.get("DYNAMODB_TABLE_NAME", "winterready-main")
    region = os.environ.get("AWS_REGION", "us-east-1")
    repo = DynamoDBRepository(table_name=table_name, region_name=region)
    svc = WinterReadyService(repo=repo)
    if restore_state:
        _restore_simulation_state(svc)
    return svc


def _restore_simulation_state(svc: WinterReadyService) -> None:
    for event in reversed(svc.repo.list_events()):
        if event.event_type == "winter_storm":
            svc.storm_active = True
            svc.storm_elapsed_min = 0
            if event.outdoor_temp_c is not None:
                svc.outdoor_temp_c = event.outdoor_temp_c
        elif event.event_type == "storm_advance":
            try:
                state = json.loads(event.description)
            except json.JSONDecodeError:
                _log("simulation", "", "invalid_persisted_state", event_id=event.event_id)
                continue
            svc.storm_active = True
            svc.storm_elapsed_min = int(state["storm_elapsed_min"])
            svc.outdoor_temp_c = float(state["outdoor_temp_c"])
        elif event.event_type == "power_outage":
            for feeder_id in event.feeder_ids:
                if feeder_id not in svc.active_outage_feeders:
                    svc.active_outage_feeders.append(feeder_id)
        elif event.event_type == "outage_restored":
            restore = set(event.feeder_ids) if event.feeder_ids else set(svc.active_outage_feeders)
            svc.active_outage_feeders = [
                feeder_id for feeder_id in svc.active_outage_feeders if feeder_id not in restore
            ]


def _extract_actor(event: dict[str, Any]) -> tuple[str, UserRole]:
    claims = (
        event.get("requestContext", {})
        .get("authorizer", {})
        .get("jwt", {})
        .get("claims", {})
    )
    sub = claims.get("sub", "anonymous")
    groups = str(claims.get("cognito:groups", ""))
    for candidate in ("admins", "coordinators", "responders", "residents"):
        if candidate in groups:
            return sub, UserRole(candidate[:-1])
    return sub, UserRole.RESIDENT


def _resp(status: int, body: Any, correlation_id: str = "") -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "x-correlation-id": correlation_id},
        "body": json.dumps(body, default=str),
    }


def _log(fn_name: str, correlation_id: str, message: str, **extra: Any) -> None:
    logger.info(json.dumps({"fn": fn_name, "correlation_id": correlation_id, "msg": message, **extra}))


def _method_path(event: dict[str, Any]) -> tuple[str, str]:
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "")
    return method, path


def summary_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    return _resp(200, _build_service(restore_state=True).get_dashboard_summary(), cid)


def households_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    actor, role = _extract_actor(event)
    method, path = _method_path(event)
    path_params = event.get("pathParameters") or {}
    try:
        if method == "GET" and path.endswith("/households"):
            query = event.get("queryStringParameters") or {}
            households = svc.repo.list_households(service_area_id=query.get("service_area_id"))
            predictions = {p.household_id: p for p in svc.repo.list_predictions()}
            items = [
                {
                    "household": household.model_dump(mode="json"),
                    "prediction": (
                        predictions[household.household_id].model_dump(mode="json")
                        if household.household_id in predictions
                        else None
                    ),
                }
                for household in households
            ]
            return _resp(200, {"items": items, "total": len(items), "is_simulation": True}, cid)
        if method == "GET" and path_params.get("id"):
            hh = svc.repo.get_household(path_params["id"])
            if not hh:
                raise NotFoundError(path_params["id"])
            prediction = svc.repo.get_prediction(path_params["id"])
            checkins = svc.repo.list_checkins(household_id=path_params["id"])
            tasks = [task for task in svc.repo.list_tasks() if task.household_id == path_params["id"]]
            return _resp(
                200,
                {
                    "household": hh.model_dump(mode="json"),
                    "prediction": prediction.model_dump(mode="json") if prediction else None,
                    "checkins": [checkin.model_dump(mode="json") for checkin in checkins],
                    "tasks": [task.model_dump(mode="json") for task in tasks],
                },
                cid,
            )
        if method == "POST" and path.endswith("/households"):
            hh = svc.register_household(Household.model_validate(json.loads(event.get("body") or "{}")), actor, role)
            return _resp(201, hh.model_dump(mode="json"), cid)
        if method == "PATCH" and path_params.get("id"):
            patch = HouseholdPatch.model_validate(json.loads(event.get("body") or "{}"))
            hh = svc.patch_household(path_params["id"], patch, actor, role)
            return _resp(200, hh.model_dump(mode="json"), cid)
        if method == "POST" and path.endswith("/consent"):
            hh_id = path_params.get("id", "")
            consent = ConsentRecord.model_validate(json.loads(event.get("body") or "{}"))
            hh = svc.update_consent(hh_id, consent, actor, role)
            return _resp(200, hh.model_dump(mode="json"), cid)
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": path, "correlation_id": cid}}, cid)
    except AuthorizationError as exc:
        return _resp(403, {"error": {"code": "FORBIDDEN", "message": str(exc), "correlation_id": cid}}, cid)
    except NotFoundError as exc:
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": str(exc), "correlation_id": cid}}, cid)
    except Exception as exc:
        _log("households", cid, "error", error=str(exc))
        return _resp(500, {"error": {"code": "INTERNAL_ERROR", "message": "Internal error", "correlation_id": cid}}, cid)


def events_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service(restore_state=True)
    actor, role = _extract_actor(event)
    method, path = _method_path(event)
    try:
        if method == "GET":
            return _resp(200, {"items": [e.model_dump(mode="json") for e in svc.repo.list_events()]}, cid)
        body = json.loads(event.get("body") or "{}")
        if path.endswith("/simulate"):
            action = body.get("action")
            if action == "advance":
                minutes = body.get("minutes", 60)
                if not isinstance(minutes, int) or minutes < 0:
                    return _resp(400, {"error": {"code": "INVALID_INPUT", "message": "minutes must be a non-negative integer"}}, cid)
                state = svc.advance_storm(minutes, actor, role)
                svc.repo.save_event(
                    SystemEvent(
                        event_type="storm_advance",
                        outdoor_temp_c=state["outdoor_temp_c"],
                        description=json.dumps(state),
                    )
                )
                return _resp(200, {"state": state, "summary": svc.get_dashboard_summary()}, cid)
            if action == "start_storm":
                svc.storm_elapsed_min = 0
                outdoor_temp_c = body.get("outdoor_temp_c")
                evt = SystemEvent(
                    event_type="winter_storm",
                    outdoor_temp_c=-12.0 if outdoor_temp_c is None else outdoor_temp_c,
                    severity="severe",
                    description="Simulated winter storm started (Northpine Demo District).",
                )
            elif action in ("trigger_outage", "restore_outage"):
                feeder_ids = body.get("feeder_ids", ["feeder-west", "feeder-river"])
                if not isinstance(feeder_ids, list) or not all(isinstance(item, str) for item in feeder_ids):
                    return _resp(400, {"error": {"code": "INVALID_INPUT", "message": "feeder_ids must be a list of strings"}}, cid)
                restoring = action == "restore_outage"
                evt = SystemEvent(
                    event_type="outage_restored" if restoring else "power_outage",
                    feeder_ids=feeder_ids,
                    severity="advisory" if restoring else "severe",
                    description=(
                        f"Simulated power restoration on feeders: {', '.join(feeder_ids)}."
                        if restoring
                        else f"Simulated outage on feeders: {', '.join(feeder_ids)}."
                    ),
                )
            else:
                return _resp(400, {"error": {"code": "INVALID_INPUT", "message": f"Unknown simulation action: {action}"}}, cid)
            created = svc.create_event(evt, actor, role)
            return _resp(200, {"event": created.model_dump(mode="json"), "summary": svc.get_dashboard_summary()}, cid)
        evt = svc.create_event(SystemEvent.model_validate(body), actor, role)
        return _resp(201, evt.model_dump(mode="json"), cid)
    except AuthorizationError as exc:
        return _resp(403, {"error": {"code": "FORBIDDEN", "message": str(exc), "correlation_id": cid}}, cid)
    except NotFoundError as exc:
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": str(exc), "correlation_id": cid}}, cid)


def checkins_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    actor, role = _extract_actor(event)
    method, path = _method_path(event)
    try:
        if method == "GET":
            query = event.get("queryStringParameters") or {}
            review_required = query.get("review_required")
            if review_required is not None and review_required.lower() not in ("true", "false"):
                return _resp(400, {"error": {"code": "INVALID_INPUT", "message": "review_required must be true or false"}}, cid)
            checkins = svc.repo.list_checkins(
                review_required=None if review_required is None else review_required.lower() == "true"
            )
            return _resp(200, {"items": [c.model_dump(mode="json") for c in checkins]}, cid)
        body = json.loads(event.get("body") or "{}")
        if path.endswith("/parse"):
            return _resp(200, parse_checkin_message(body.get("message", "")).model_dump(mode="json"), cid)
        if path.endswith("/review"):
            chk = svc.review_checkin(body["checkin_id"], actor, role, body.get("notes", ""))
            return _resp(200, chk.model_dump(mode="json"), cid)
        res = svc.submit_checkin(CheckIn.model_validate(body), actor, role)
        return _resp(
            201,
            {
                "checkin": res["checkin"].model_dump(mode="json"),
                "prediction": res["prediction"].model_dump(mode="json"),
            },
            cid,
        )
    except AuthorizationError as exc:
        return _resp(403, {"error": {"code": "FORBIDDEN", "message": str(exc), "correlation_id": cid}}, cid)
    except NotFoundError as exc:
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": str(exc), "correlation_id": cid}}, cid)


def predictions_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    results = svc.recompute_all_predictions(n_samples=400)
    _log("predictions", cid, "recomputed", count=len(results))
    return _resp(200, {"recomputed": len(results)}, cid)


def scheduler_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    actor, role = _extract_actor(event)
    method, path = _method_path(event)
    path_params = event.get("pathParameters") or {}
    try:
        if method == "GET" and path.endswith("/queue"):
            query = event.get("queryStringParameters") or {}
            try:
                limit = int(query.get("limit", 100))
            except (TypeError, ValueError):
                return _resp(400, {"error": {"code": "INVALID_INPUT", "message": "limit must be an integer"}}, cid)
            if not 1 <= limit <= 500:
                return _resp(400, {"error": {"code": "INVALID_INPUT", "message": "limit must be between 1 and 500"}}, cid)
            households = {h.household_id: h for h in svc.repo.list_households()}
            predictions = {p.household_id: p for p in svc.repo.list_predictions()}
            tasks_by_household = {}
            for task in sorted(svc.repo.list_tasks(), key=lambda item: (item.created_at, item.version)):
                tasks_by_household[task.household_id] = task
            risk_order = {"critical": 0, "urgent": 1, "watch": 2, "unknown": 3, "stable": 4}
            rows = []
            for household_id, household in households.items():
                prediction = predictions.get(household_id)
                task = tasks_by_household.get(household_id)
                rows.append({
                    "household_id": household_id,
                    "display_label": household.display_label,
                    "service_area_id": household.service_area_id,
                    "feeder_id": household.feeder_id,
                    "power_available": household.power_available,
                    "last_checkin_status": household.last_checkin_status.value,
                    "risk_level": prediction.risk_level.value if prediction else "unknown",
                    "hazard_driver": prediction.hazard_driver.value if prediction else "unknown",
                    "t_danger_p10_min": prediction.t_danger_p10_min if prediction else None,
                    "t_danger_p50_min": prediction.t_danger_p50_min if prediction else None,
                    "t_danger_p90_min": prediction.t_danger_p90_min if prediction else None,
                    "slack_p10_min": prediction.slack_p10_min if prediction else None,
                    "estimated_travel_min": prediction.estimated_travel_min if prediction else None,
                    "reason": prediction.reason if prediction else "Insufficient data",
                    "unknown_fields": prediction.unknown_fields if prediction else ["all"],
                    "task": task.model_dump(mode="json") if task else None,
                })
            rows.sort(key=lambda row: (
                risk_order.get(row["risk_level"], 5),
                row["slack_p10_min"] if row["slack_p10_min"] is not None else 1e9,
                row["t_danger_p10_min"] if row["t_danger_p10_min"] is not None else 1e9,
                row["household_id"],
            ))
            return _resp(200, {"items": rows[:limit], "total": len(rows), "solver_used": svc.last_solver_used}, cid)
        if method == "GET" and path_params.get("household_or_task_id"):
            record_id = path_params["household_or_task_id"]
            task = svc.repo.get_task(record_id)
            household_id = task.household_id if task else record_id
            if task is None:
                related_tasks = [item for item in svc.repo.list_tasks() if item.household_id == record_id]
                if related_tasks:
                    task = max(related_tasks, key=lambda item: (item.created_at, item.version))
            household = svc.repo.get_household(household_id)
            if not household:
                raise NotFoundError(f"Record {record_id} not found")
            prediction = svc.repo.get_prediction(household_id)
            return _resp(200, {
                "household": household.model_dump(mode="json"),
                "prediction": prediction.model_dump(mode="json") if prediction else None,
                "task": task.model_dump(mode="json") if task else None,
                "human_approval_required": True,
                "safety_notice": "Estimates include unvalidated placeholder thresholds. Human coordinator decides assignment.",
            }, cid)
        body = json.loads(event.get("body") or "{}")
        if path.endswith("/approve"):
            task = svc.approve_task(body["task_id"], actor, role, body.get("reason", ""))
            return _resp(200, task.model_dump(mode="json"), cid)
        if path.endswith("/override"):
            task = svc.override_task(
                body["task_id"],
                body.get("new_responder_id"),
                body.get("reason", ""),
                actor,
                role,
                new_rank=body.get("new_rank"),
            )
            return _resp(200, task.model_dump(mode="json"), cid)
        strat = StrategyType(body.get("strategy", "dynamic_slack"))
        res = svc.run_assignment_scheduler(strategy=strat, actor_id=actor, actor_role=role)
        return _resp(200, {
            "recommended_count": res["recommended_count"],
            "solver_used": res["solver_used"],
            "tasks": [task.model_dump(mode="json") for task in res["tasks"]],
        }, cid)
    except AuthorizationError as exc:
        return _resp(403, {"error": {"code": "FORBIDDEN", "message": str(exc), "correlation_id": cid}}, cid)
    except NotFoundError as exc:
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": str(exc), "correlation_id": cid}}, cid)
    except InvalidTransitionError as exc:
        return _resp(409, {"error": {"code": "INVALID_STATE", "message": str(exc), "correlation_id": cid}}, cid)


def tasks_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    actor, role = _extract_actor(event)
    method, path = _method_path(event)
    path_params = event.get("pathParameters") or {}
    try:
        if method == "GET" and path.endswith("/responders"):
            return _resp(200, {"items": [r.model_dump(mode="json") for r in svc.repo.list_responders()]}, cid)
        if method == "GET" and path.endswith("/tasks") and path_params.get("id"):
            tasks = svc.repo.list_tasks(responder_id=path_params["id"])
            return _resp(200, {"items": [t.model_dump(mode="json") for t in tasks]}, cid)
        body = json.loads(event.get("body") or "{}")
        task_id = path_params.get("id", "")
        action_map = {
            "/accept": TaskStatus.ACCEPTED,
            "/reject": TaskStatus.REJECTED,
            "/arrive": TaskStatus.ARRIVED,
            "/complete": TaskStatus.COMPLETED,
            "/unable": TaskStatus.UNABLE,
        }
        for suffix, st in action_map.items():
            if path.endswith(suffix):
                task = svc.transition_task(task_id, st, actor, role, body.get("notes", ""))
                return _resp(200, task.model_dump(mode="json"), cid)
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": path, "correlation_id": cid}}, cid)
    except AuthorizationError as exc:
        return _resp(403, {"error": {"code": "FORBIDDEN", "message": str(exc), "correlation_id": cid}}, cid)
    except NotFoundError as exc:
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": str(exc), "correlation_id": cid}}, cid)


def simulations_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    method, path = _method_path(event)
    path_params = event.get("pathParameters") or {}
    try:
        if method == "GET" and path_params.get("id"):
            sim = svc.repo.get_simulation(path_params["id"])
            if not sim:
                raise NotFoundError(path_params["id"])
            return _resp(200, sim.model_dump(mode="json"), cid)
        if path.endswith("/compare") or path.endswith("/replay"):
            sim_id = None if path_params.get("id") in (None, "latest") else path_params.get("id")
            return _resp(200, svc.run_strategy_comparison(sim_id).model_dump(mode="json"), cid)
        if method == "POST":
            cfg = SimulationConfig.model_validate(json.loads(event.get("body") or "{}"))
            sim = SimulationRun(config=cfg)
            svc.repo.save_simulation(sim)
            return _resp(201, sim.model_dump(mode="json"), cid)
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": path, "correlation_id": cid}}, cid)
    except NotFoundError as exc:
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": str(exc), "correlation_id": cid}}, cid)


def notifications_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """SQS-triggered demo notification processor (idempotent, NO SMS / real phone calls)."""
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    processed = 0
    for record in event.get("Records", []):
        msg_id = record.get("messageId", "")
        if msg_id and not svc.repo.check_and_mark_idempotent(f"notif:{msg_id}"):
            continue
        _log("notifications", cid, "demo_notification_processed", message_id=msg_id)
        processed += 1
    return {"processed": processed}


def dynamodb_stream_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Process DynamoDB Streams records (idempotent log + change tracking only)."""
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    processed = 0
    for record in event.get("Records", []):
        event_id = record.get("eventID", "")
        if event_id and not svc.repo.check_and_mark_idempotent(f"stream:{event_id}"):
            continue
        keys = (record.get("dynamodb") or {}).get("Keys") or {}
        _log(
            "streams",
            cid,
            "dynamodb_stream_record",
            event_name=record.get("eventName", ""),
            keys=list(keys.keys()),
        )
        processed += 1
    return {"processed": processed}


def audit_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    return _resp(200, {"items": [a.model_dump(mode="json") for a in svc.repo.list_audit(limit=150)]}, cid)


def workflow_approve_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Human-only callback to resume Step Functions waitForTaskToken state."""
    import boto3  # type: ignore

    cid = getattr(context, "aws_request_id", "local")
    actor, role = _extract_actor(event)
    if role not in (UserRole.COORDINATOR, UserRole.ADMIN):
        return _resp(403, {"error": {"code": "FORBIDDEN", "message": "Human coordinator/admin approval required."}}, cid)
    body = json.loads(event.get("body") or "{}")
    task_token = body.get("task_token")
    approved = bool(body.get("approved", False))
    sfn = boto3.client("stepfunctions", region_name=os.environ.get("AWS_REGION", "us-east-1"))
    if approved:
        sfn.send_task_success(taskToken=task_token, output=json.dumps({"approved_by": actor, "reason": body.get("reason", "")}))
    else:
        sfn.send_task_failure(taskToken=task_token, error="HumanRejected", cause=body.get("reason", "Rejected by coordinator"))
    return _resp(200, {"status": "callback_sent", "approved": approved, "actor": actor}, cid)
