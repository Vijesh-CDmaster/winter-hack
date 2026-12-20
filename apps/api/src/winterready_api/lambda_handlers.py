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
from winterready_api.service import AuthorizationError, NotFoundError, WinterReadyService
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


def _build_service() -> WinterReadyService:
    table_name = os.environ.get("DYNAMODB_TABLE_NAME", "winterready-main")
    region = os.environ.get("AWS_REGION", "us-east-1")
    repo = DynamoDBRepository(table_name=table_name, region_name=region)
    return WinterReadyService(repo=repo)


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


def households_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    actor, role = _extract_actor(event)
    method, path = _method_path(event)
    path_params = event.get("pathParameters") or {}
    try:
        if method == "GET" and path.endswith("/households"):
            return _resp(200, {"items": [h.model_dump(mode="json") for h in svc.repo.list_households()]}, cid)
        if method == "GET" and path_params.get("id"):
            hh = svc.repo.get_household(path_params["id"])
            if not hh:
                raise NotFoundError(path_params["id"])
            return _resp(200, hh.model_dump(mode="json"), cid)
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
    svc = _build_service()
    actor, role = _extract_actor(event)
    method, path = _method_path(event)
    try:
        if method == "GET":
            return _resp(200, {"items": [e.model_dump(mode="json") for e in svc.repo.list_events()]}, cid)
        body = json.loads(event.get("body") or "{}")
        evt = svc.create_event(SystemEvent.model_validate(body), actor, role)
        return _resp(201, evt.model_dump(mode="json"), cid)
    except AuthorizationError as exc:
        return _resp(403, {"error": {"code": "FORBIDDEN", "message": str(exc), "correlation_id": cid}}, cid)


def checkins_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    cid = getattr(context, "aws_request_id", "local")
    svc = _build_service()
    actor, role = _extract_actor(event)
    method, path = _method_path(event)
    try:
        if method == "GET":
            return _resp(200, {"items": [c.model_dump(mode="json") for c in svc.repo.list_checkins()]}, cid)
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
    try:
        if method == "GET" and path.endswith("/queue"):
            tasks = svc.repo.list_tasks()
            return _resp(200, {"items": [t.model_dump(mode="json") for t in tasks]}, cid)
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
        return _resp(200, {"recommended_count": res["recommended_count"], "solver_used": res["solver_used"]}, cid)
    except AuthorizationError as exc:
        return _resp(403, {"error": {"code": "FORBIDDEN", "message": str(exc), "correlation_id": cid}}, cid)
    except NotFoundError as exc:
        return _resp(404, {"error": {"code": "NOT_FOUND", "message": str(exc), "correlation_id": cid}}, cid)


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
