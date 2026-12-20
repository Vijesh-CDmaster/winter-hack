import json
from types import SimpleNamespace

from winterready_adapters.memory import InMemoryRepository
from winterready_api import lambda_handlers
from winterready_api.service import InvalidTransitionError, WinterReadyService


def _event(method: str, path: str, body: dict | None = None) -> dict:
    event = {
        "requestContext": {
            "http": {"method": method},
            "authorizer": {"jwt": {"claims": {"sub": "coordinator-1", "cognito:groups": "coordinators"}}},
        },
        "rawPath": path,
    }
    if body is not None:
        event["body"] = json.dumps(body)
    return event


def test_households_handler_returns_ui_contract(monkeypatch):
    service = WinterReadyService(repo=InMemoryRepository())
    service.seed_demo(household_count=10, responder_count=1)
    monkeypatch.setattr(lambda_handlers, "_build_service", lambda **kwargs: service)

    response = lambda_handlers.households_handler(
        _event("GET", "/api/v1/households"),
        SimpleNamespace(aws_request_id="test"),
    )
    body = json.loads(response["body"])

    assert response["statusCode"] == 200
    assert body["total"] == 10
    assert set(body["items"][0]) == {"household", "prediction"}


def test_simulation_state_survives_separate_lambda_invocations(monkeypatch):
    repo = InMemoryRepository()
    service = WinterReadyService(repo=repo)
    monkeypatch.setattr(lambda_handlers, "_build_service", lambda **kwargs: service)

    response = lambda_handlers.events_handler(
        _event("POST", "/api/v1/events/simulate", {"action": "advance", "minutes": 45}),
        SimpleNamespace(aws_request_id="test"),
    )
    body = json.loads(response["body"])
    restored_service = WinterReadyService(repo=repo)
    lambda_handlers._restore_simulation_state(restored_service)

    assert response["statusCode"] == 200
    assert body["state"]["storm_elapsed_min"] == 45
    assert restored_service.storm_elapsed_min == 45
    assert restored_service.outdoor_temp_c == body["state"]["outdoor_temp_c"]


def test_scheduler_handler_returns_conflict_for_invalid_task_transition(monkeypatch):
    class Service:
        def approve_task(self, *args, **kwargs):
            raise InvalidTransitionError("Task is already closed.")

    monkeypatch.setattr(lambda_handlers, "_build_service", lambda **kwargs: Service())
    response = lambda_handlers.scheduler_handler(
        _event("POST", "/api/v1/scheduler/approve", {"task_id": "TASK-1"}),
        SimpleNamespace(aws_request_id="test"),
    )
    body = json.loads(response["body"])

    assert response["statusCode"] == 409
    assert body["error"]["code"] == "INVALID_STATE"
