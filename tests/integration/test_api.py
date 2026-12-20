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
