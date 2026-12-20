"""Unit tests for DynamoDBRepository verifying single-table keys, zero scans, conditional writes, and TTL."""

from __future__ import annotations

from typing import Any, Optional

from winterready_adapters.dynamodb import DynamoDBRepository
from winterready_domain.models import (
    AuditEvent,
    BuildingType,
    CheckIn,
    CheckInStatus,
    Household,
    TaskAssignment,
    TaskStatus,
    UserRole,
)


class FakeDynamoTable:
    """In-memory mock of boto3 DynamoDB Table asserting zero scans and conditional write checks."""

    def __init__(self) -> None:
        self.items: dict[tuple[str, str], dict[str, Any]] = {}
        self.put_calls: list[dict[str, Any]] = []
        self.query_calls: list[dict[str, Any]] = []

    def put_item(self, Item: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        self.put_calls.append({"Item": Item, **kwargs})
        key = (Item["PK"], Item["SK"])
        cond = kwargs.get("ConditionExpression", "")
        if cond == "attribute_not_exists(PK)" and key in self.items:
            raise RuntimeError("ConditionalCheckFailedException")
        if ("#v" in cond or "version" in cond) and key in self.items:
            expected = kwargs["ExpressionAttributeValues"][":expected"]
            if self.items[key].get("version") != expected:
                raise RuntimeError("ConditionalCheckFailedException")
        self.items[key] = Item
        return {}

    def get_item(self, Key: dict[str, str]) -> dict[str, Any]:
        item = self.items.get((Key["PK"], Key["SK"]))
        return {"Item": item} if item else {}

    def query(self, **kwargs: Any) -> dict[str, Any]:
        self.query_calls.append(kwargs)
        idx = kwargs.get("IndexName")
        # Extract equality value safely for unit check (works without boto3 installed)
        return {"Items": [v for v in self.items.values() if idx == "GSI1" and "GSI1PK" in v]}

    def scan(self, **_: Any) -> dict[str, Any]:
        raise AssertionError("Table scan MUST NEVER be called by DynamoDBRepository!")


def test_dynamodb_household_task_concurrency_and_idempotency():
    table = FakeDynamoTable()
    repo = DynamoDBRepository(table_name="winterready-test", boto_table=table)

    hh = Household(
        household_id="HH-0099",
        display_label="Test Home 99",
        latitude=44.97,
        longitude=-93.26,
        building_type=BuildingType.OLDER_TOWNHOUSE,
        tau_hours=11.0,
    )
    repo.save_household(hh)
    fetched = repo.get_household("HH-0099")
    assert fetched is not None
    assert fetched.display_label == "Test Home 99"
    assert ("HH#HH-0099", "PROFILE") in table.items

    # Conditional write version guard on TaskAssignment
    t = TaskAssignment(
        task_id="TSK-1",
        household_id="HH-0099",
        household_label="Test Home 99",
        responder_id="RESP-01",
        responder_name="Unit 01",
        status=TaskStatus.RECOMMENDED,
        version=1,
    )
    repo.save_task(t, expected_version=1)
    t_v2 = t.model_copy(update={"status": TaskStatus.APPROVED, "approved_by": "coord-1", "version": 2})
    repo.save_task(t_v2, expected_version=1)
    assert repo.get_task("TSK-1").status == TaskStatus.APPROVED  # type: ignore[union-attr]

    # Stale write MUST fail conditional expression
    try:
        repo.save_task(t.model_copy(update={"version": 2}), expected_version=1)
        assert False, "Expected conditional check failure for stale version"
    except RuntimeError as exc:
        assert "ConditionalCheckFailedException" in str(exc)

    # Idempotency lock (TTL-backed)
    assert repo.check_and_mark_idempotent("evt-123") is True
    assert repo.check_and_mark_idempotent("evt-123") is False
    lock_item = table.items[("IDEM#evt-123", "LOCK")]
    assert "ttl" in lock_item

    # Audit & check-in persistence
    repo.save_checkin(CheckIn(checkin_id="CHK-1", household_id="HH-0099", status=CheckInStatus.COLD))
    assert repo.get_checkin("CHK-1") is not None
    repo.append_audit(AuditEvent(entity_id="TSK-1", actor_id="coord-1", actor_role=UserRole.COORDINATOR, action="approve"))
    assert ("AUDIT#TSK-1", next(k[1] for k in table.items if k[0] == "AUDIT#TSK-1")) in table.items
