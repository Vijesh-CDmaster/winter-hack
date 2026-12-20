"""API integration tests verifying RBAC, human approval, check-in recompute, and audit logs."""

from __future__ import annotations

from fastapi.testclient import TestClient

from winterready_api.main import app


def test_full_demo_workflow_and_rbac():
    with TestClient(app) as client:
        # Health & baseline summary
        h = client.get("/api/v1/health")
        assert h.status_code == 200
        s = client.get("/api/v1/summary")
        assert s.status_code == 200
        assert s.json()["total_households"] == 300
        assert s.json()["is_simulation"] is True

        # Trigger storm + outage
        st = client.post("/api/v1/events/simulate", json={"action": "start_storm", "outdoor_temp_c": -14.0}, headers={"X-Demo-Role": "coordinator"})
        assert st.status_code == 200
        ou = client.post("/api/v1/events/simulate", json={"action": "trigger_outage", "feeder_ids": ["feeder-west"]}, headers={"X-Demo-Role": "coordinator"})
        assert ou.status_code == 200

        # Run scheduler (must only produce recommended tasks)
        sched = client.post("/api/v1/scheduler/run", json={"strategy": "dynamic_slack"}, headers={"X-Demo-Role": "coordinator"})
        assert sched.status_code == 200
        tasks = sched.json()["tasks"]
        assert len(tasks) > 0
        task_id = tasks[0]["task_id"]
        assert tasks[0]["status"] == "recommended"

        # Resident & responder MUST NOT approve assignments (403 Forbidden)
        for bad_role in ("resident", "responder"):
            denied = client.post("/api/v1/scheduler/approve", json={"task_id": task_id}, headers={"X-Demo-Role": bad_role})
            assert denied.status_code == 403

        # Coordinator approves assignment -> audited
        ok = client.post("/api/v1/scheduler/approve", json={"task_id": task_id, "reason": "Verified uncertainty bounds"}, headers={"X-Demo-Role": "coordinator"})
        assert ok.status_code == 200
        assert ok.json()["status"] == "approved"

        # Responder arrives & completes
        arr = client.post(f"/api/v1/tasks/{task_id}/arrive", json={"notes": "At door"}, headers={"X-Demo-Role": "responder"})
        assert arr.status_code == 200
        assert arr.json()["status"] == "arrived"
        done = client.post(f"/api/v1/tasks/{task_id}/complete", json={"notes": "Provided warming kit"}, headers={"X-Demo-Role": "responder"})
        assert done.status_code == 200
        assert done.json()["status"] == "completed"

        # Resident check-in triggers deterministic parse + risk recompute
        chk = client.post(
            "/api/v1/check-ins",
            json={"household_id": "HH-0001", "status": "need_assistance", "message": "power is gone, room is cold 10 C, oxygen battery low"},
            headers={"X-Demo-Role": "resident"},
        )
        assert chk.status_code == 200
        assert chk.json()["checkin"]["parsed"]["review_required"] is True

        # Strategy comparison runs live
        cmp_res = client.post("/api/v1/simulations/latest/compare")
        assert cmp_res.status_code == 200
        assert len(cmp_res.json()["comparison"]) == 3

        # Audit trail contains actions
        aud = client.get("/api/v1/audit")
        assert aud.status_code == 200
        actions = {item["action"] for item in aud.json()["items"]}
        assert "assignment_approved" in actions
        assert "task_completed" in actions
        assert "checkin_received" in actions


def test_write_endpoints_require_explicit_role():
    with TestClient(app) as client:
        # Unauthenticated (no X-Demo-Role header) write calls must be rejected.
        assert client.post("/api/v1/scheduler/approve", json={"task_id": "any"}).status_code == 403
        assert client.post("/api/v1/scheduler/override", json={"task_id": "any", "reason": "x"}).status_code == 403
        assert client.post("/api/v1/scheduler/run", json={"strategy": "dynamic_slack"}).status_code == 403
        assert client.post("/api/v1/events/simulate", json={"action": "start_storm"}).status_code == 403
        assert client.post("/api/v1/demo/reset").status_code == 403
        household_payload = {"display_label": "X", "latitude": 44.9, "longitude": -93.2}
        assert client.post("/api/v1/households", json=household_payload).status_code == 403
        assert client.post("/api/v1/check-ins", json={"household_id": "HH-0001", "status": "safe"}).status_code == 403
        assert client.post("/api/v1/scheduler/approve", json={"task_id": "any"}, headers={"X-Demo-Role": "resident"}).status_code == 403


def test_cancelled_task_cannot_be_approved_or_overridden():
    with TestClient(app) as client:
        coord = {"X-Demo-Role": "coordinator"}
        first = client.post("/api/v1/scheduler/run", json={"strategy": "dynamic_slack"}, headers=coord).json()["tasks"]
        assert first
        task_id = first[0]["task_id"]
        # A second run cancels stale recommended tasks (including task_id).
        client.post("/api/v1/scheduler/run", json={"strategy": "dynamic_slack"}, headers=coord)
        denied = client.post("/api/v1/scheduler/approve", json={"task_id": task_id}, headers=coord)
        assert denied.status_code == 409
        denied_override = client.post(
            "/api/v1/scheduler/override", json={"task_id": task_id, "reason": "test"}, headers=coord
        )
        assert denied_override.status_code == 409


def test_invalid_battery_input_is_rejected_or_invalid():
    with TestClient(app) as client:
        bad = client.post(
            "/api/v1/predictions/battery",
            json={"capacity_wh": -500, "health_factor": 0.8, "current_soc": 0.6, "power_watts": 100},
        )
        assert bad.status_code == 422
        bad_health = client.post(
            "/api/v1/predictions/battery",
            json={"capacity_wh": 500, "health_factor": -0.8, "current_soc": 0.6, "power_watts": 100},
        )
        assert bad_health.status_code == 422


def test_registered_household_consent_links_to_new_id():
    with TestClient(app) as client:
        payload = {
            "display_label": "Consent Link Test Home",
            "service_area_id": "northpine-west",
            "feeder_id": "feeder-west",
            "latitude": 44.962,
            "longitude": -93.292,
            "building_type": "poor_older_detached",
            "tau_hours": 7.5,
            "consent": {
                "household_id": "pending",
                "share_location": True,
                "share_device_needs": True,
                "share_checkins": True,
            },
        }
        res = client.post("/api/v1/households", json=payload, headers={"X-Demo-Role": "resident"})
        assert res.status_code == 200
        body = res.json()
        assert body["consent"]["household_id"] == body["household_id"]
