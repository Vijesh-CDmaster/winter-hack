"""AWS DynamoDB single-table repository adapter (Provisioned <=25 RCU/25 WCU).

Zero table scans in standard application access patterns: uses PK/SK + GSI1 + GSI2.
Uses conditional writes for optimistic concurrency on TaskAssignment updates and
TTL for ephemeral idempotency locks.
"""

from __future__ import annotations

import json
import time
from typing import Any, Optional

from winterready_domain.models import (
    AuditEvent,
    CheckIn,
    Household,
    PredictionResult,
    Responder,
    SimulationRun,
    SystemEvent,
    TaskAssignment,
)
from winterready_domain.ports import RepositoryPort


def _dumps(model: Any) -> str:
    return json.dumps(model.model_dump(mode="json"))


class DynamoDBRepository(RepositoryPort):
    """Single-table DynamoDB adapter implementing ``RepositoryPort``."""

    def __init__(self, table_name: str, region_name: str = "us-east-1", boto_table: Any = None) -> None:
        self.table_name = table_name
        if boto_table is not None:
            self._table = boto_table
        else:
            import boto3  # type: ignore

            self._table = boto3.resource("dynamodb", region_name=region_name).Table(table_name)

    def _query_gsi1(
        self, gsi1pk: str, limit: int = 500, scan_forward: bool = True
    ) -> list[dict[str, Any]]:
        from boto3.dynamodb.conditions import Key  # type: ignore

        resp = self._table.query(
            IndexName="GSI1",
            KeyConditionExpression=Key("GSI1PK").eq(gsi1pk),
            Limit=limit,
            ScanIndexForward=scan_forward,
        )
        return resp.get("Items", [])

    def _query_gsi2(self, gsi2pk: str, limit: int = 200) -> list[dict[str, Any]]:
        from boto3.dynamodb.conditions import Key  # type: ignore

        resp = self._table.query(
            IndexName="GSI2",
            KeyConditionExpression=Key("GSI2PK").eq(gsi2pk),
            Limit=limit,
        )
        return resp.get("Items", [])

    def save_household(self, household: Household) -> Household:
        self._table.put_item(
            Item={
                "PK": f"HH#{household.household_id}",
                "SK": "PROFILE",
                "GSI1PK": "HH#ALL",
                "GSI1SK": f"{household.service_area_id}#{household.household_id}",
                "payload": _dumps(household),
            }
        )
        return household

    def get_household(self, household_id: str) -> Optional[Household]:
        res = self._table.get_item(Key={"PK": f"HH#{household_id}", "SK": "PROFILE"})
        item = res.get("Item")
        return Household.model_validate_json(item["payload"]) if item else None

    def list_households(self, service_area_id: Optional[str] = None) -> list[Household]:
        items = self._query_gsi1("HH#ALL", limit=1000)
        parsed = [Household.model_validate_json(i["payload"]) for i in items]
        if service_area_id:
            parsed = [h for h in parsed if h.service_area_id == service_area_id]
        return sorted(parsed, key=lambda h: h.household_id)

    def save_event(self, event: SystemEvent) -> SystemEvent:
        self._table.put_item(
            Item={
                "PK": f"EVENT#{event.event_id}",
                "SK": "META",
                "GSI1PK": "EVENT#ALL",
                "GSI1SK": event.issued_at.isoformat(),
                "payload": _dumps(event),
            }
        )
        return event

    def get_event(self, event_id: str) -> Optional[SystemEvent]:
        res = self._table.get_item(Key={"PK": f"EVENT#{event_id}", "SK": "META"})
        item = res.get("Item")
        return SystemEvent.model_validate_json(item["payload"]) if item else None

    def list_events(self) -> list[SystemEvent]:
        items = self._query_gsi1("EVENT#ALL", scan_forward=False)
        return sorted([SystemEvent.model_validate_json(i["payload"]) for i in items], key=lambda e: e.issued_at, reverse=True)

    def save_prediction(self, prediction: PredictionResult) -> PredictionResult:
        ttl = int(time.time()) + 30 * 86400
        self._table.put_item(
            Item={
                "PK": f"HH#{prediction.household_id}",
                "SK": f"PRED#{prediction.run_id}",
                "GSI1PK": f"PRED#RUN#{prediction.run_id}",
                "GSI1SK": f"{prediction.risk_level.value}#{prediction.household_id}",
                "ttl": ttl,
                "payload": _dumps(prediction),
            }
        )
        return prediction

    def get_prediction(self, household_id: str, run_id: str = "latest") -> Optional[PredictionResult]:
        res = self._table.get_item(Key={"PK": f"HH#{household_id}", "SK": f"PRED#{run_id}"})
        item = res.get("Item")
        return PredictionResult.model_validate_json(item["payload"]) if item else None

    def list_predictions(self, run_id: str = "latest") -> list[PredictionResult]:
        items = self._query_gsi1(f"PRED#RUN#{run_id}", limit=1000)
        return [PredictionResult.model_validate_json(i["payload"]) for i in items]

    def save_responder(self, responder: Responder) -> Responder:
        self._table.put_item(
            Item={
                "PK": f"RESP#{responder.responder_id}",
                "SK": "PROFILE",
                "GSI1PK": "RESP#ALL",
                "GSI1SK": responder.responder_id,
                "payload": _dumps(responder),
            }
        )
        return responder

    def get_responder(self, responder_id: str) -> Optional[Responder]:
        res = self._table.get_item(Key={"PK": f"RESP#{responder_id}", "SK": "PROFILE"})
        item = res.get("Item")
        return Responder.model_validate_json(item["payload"]) if item else None

    def list_responders(self) -> list[Responder]:
        return sorted(
            [Responder.model_validate_json(i["payload"]) for i in self._query_gsi1("RESP#ALL")],
            key=lambda r: r.responder_id,
        )

    def save_task(self, task: TaskAssignment, expected_version: Optional[int] = None) -> TaskAssignment:
        item = {
            "PK": f"TASK#{task.task_id}",
            "SK": "META",
            "GSI1PK": "TASK#ALL",
            "GSI1SK": f"{task.rank:04d}#{task.task_id}",
            "GSI2PK": f"RESP#{task.responder_id}#TASKS",
            "GSI2SK": f"{task.status.value}#{task.task_id}",
            "version": task.version,
            "payload": _dumps(task),
        }
        if expected_version is not None:
            self._table.put_item(
                Item=item,
                ConditionExpression="attribute_not_exists(PK) OR #v = :expected",
                ExpressionAttributeNames={"#v": "version"},
                ExpressionAttributeValues={":expected": expected_version},
            )
        else:
            self._table.put_item(Item=item)
        return task

    def get_task(self, task_id: str) -> Optional[TaskAssignment]:
        res = self._table.get_item(Key={"PK": f"TASK#{task_id}", "SK": "META"})
        item = res.get("Item")
        return TaskAssignment.model_validate_json(item["payload"]) if item else None

    def list_tasks(self, responder_id: Optional[str] = None, status: Optional[str] = None) -> list[TaskAssignment]:
        if responder_id:
            items = self._query_gsi2(f"RESP#{responder_id}#TASKS")
        else:
            items = self._query_gsi1("TASK#ALL")
        parsed = [TaskAssignment.model_validate_json(i["payload"]) for i in items]
        if status:
            parsed = [t for t in parsed if t.status.value == status]
        return sorted(parsed, key=lambda t: (t.rank, t.task_id))

    def save_checkin(self, checkin: CheckIn) -> CheckIn:
        review_flag = "1" if (checkin.parsed and checkin.parsed.review_required) else "0"
        self._table.put_item(
            Item={
                "PK": f"CHECKIN#{checkin.checkin_id}",
                "SK": "META",
                "GSI1PK": "CHECKIN#ALL",
                "GSI1SK": f"{checkin.submitted_at.isoformat()}#{checkin.checkin_id}",
                "GSI2PK": f"CHECKIN#REVIEW#{review_flag}",
                "GSI2SK": checkin.submitted_at.isoformat(),
                "payload": _dumps(checkin),
            }
        )
        return checkin

    def get_checkin(self, checkin_id: str) -> Optional[CheckIn]:
        res = self._table.get_item(Key={"PK": f"CHECKIN#{checkin_id}", "SK": "META"})
        item = res.get("Item")
        return CheckIn.model_validate_json(item["payload"]) if item else None

    def list_checkins(self, household_id: Optional[str] = None, review_required: Optional[bool] = None) -> list[CheckIn]:
        if review_required is not None:
            flag = "1" if review_required else "0"
            items = self._query_gsi2(f"CHECKIN#REVIEW#{flag}")
        else:
            items = self._query_gsi1("CHECKIN#ALL")
        parsed = [CheckIn.model_validate_json(i["payload"]) for i in items]
        if household_id:
            parsed = [c for c in parsed if c.household_id == household_id]
        return sorted(parsed, key=lambda c: c.submitted_at, reverse=True)

    def save_simulation(self, sim: SimulationRun) -> SimulationRun:
        ttl = int(time.time()) + 30 * 86400
        self._table.put_item(
            Item={
                "PK": f"SIM#{sim.simulation_id}",
                "SK": "META",
                "GSI1PK": "SIM#ALL",
                "GSI1SK": sim.created_at.isoformat(),
                "ttl": ttl,
                "payload": _dumps(sim),
            }
        )
        return sim

    def get_simulation(self, simulation_id: str) -> Optional[SimulationRun]:
        res = self._table.get_item(Key={"PK": f"SIM#{simulation_id}", "SK": "META"})
        item = res.get("Item")
        return SimulationRun.model_validate_json(item["payload"]) if item else None

    def list_simulations(self) -> list[SimulationRun]:
        return sorted(
            [SimulationRun.model_validate_json(i["payload"]) for i in self._query_gsi1("SIM#ALL")],
            key=lambda s: s.created_at,
            reverse=True,
        )

    def append_audit(self, event: AuditEvent) -> AuditEvent:
        self._table.put_item(
            Item={
                "PK": f"AUDIT#{event.entity_id}",
                "SK": f"TS#{event.timestamp.isoformat()}#{event.audit_id}",
                "GSI1PK": "AUDIT#ALL",
                "GSI1SK": f"{event.timestamp.isoformat()}#{event.audit_id}",
                "payload": _dumps(event),
            }
        )
        return event

    def list_audit(self, entity_id: Optional[str] = None, limit: int = 200) -> list[AuditEvent]:
        items = self._query_gsi1("AUDIT#ALL", limit=limit)
        parsed = [AuditEvent.model_validate_json(i["payload"]) for i in items]
        if entity_id:
            parsed = [a for a in parsed if a.entity_id == entity_id]
        return sorted(parsed, key=lambda a: a.timestamp, reverse=True)[:limit]

    def check_and_mark_idempotent(self, key: str) -> bool:
        try:
            self._table.put_item(
                Item={"PK": f"IDEM#{key}", "SK": "LOCK", "ttl": int(time.time()) + 86400},
                ConditionExpression="attribute_not_exists(PK)",
            )
            return True
        except Exception:
            return False

    def clear_all(self) -> None:
        raise NotImplementedError("Refusing destructive table wipe via application adapter; use teardown.ps1.")
