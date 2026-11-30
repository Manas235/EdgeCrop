from decimal import Decimal
from io import BytesIO
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import SecretStr
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.base import Base
from app.db.session import engine as production_engine, get_db
from app.main import app
from app.services import disease_detection as disease_detection_service


@pytest.fixture
def test_database(monkeypatch: pytest.MonkeyPatch):
    test_engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    test_session = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)

    def reject_production_database_connection(*_args, **_kwargs) -> None:
        raise AssertionError("Tests must not connect to the production database.")

    event.listen(production_engine, "before_connect", reject_production_database_connection)

    def override_get_db():
        with test_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(settings, "jwt_secret_key", SecretStr("test-only-signing-key-with-at-least-32-bytes"))
    try:
        yield test_session
    finally:
        app.dependency_overrides.pop(get_db, None)
        event.remove(
            production_engine,
            "before_connect",
            reject_production_database_connection,
        )
        Base.metadata.drop_all(test_engine)
        test_engine.dispose()


@pytest.fixture
def client(test_database):
    with TestClient(app) as test_client:
        yield test_client


def install_fake_worker_transport(
    monkeypatch: pytest.MonkeyPatch,
    handler,
) -> None:
    def create_fake_client() -> httpx.AsyncClient:
        return httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://inference-worker.test",
        )

    monkeypatch.setattr(
        disease_detection_service,
        "_create_worker_client",
        create_fake_client,
    )


def make_worker_prediction() -> dict:
    top_five = [
        {
            "class_index": index,
            "class_label": label,
            "crop_name": "Apple",
            "disease_name": disease,
            "confidence": confidence,
        }
        for index, label, disease, confidence in [
            (0, "Apple___Apple_scab", "Apple_scab", 0.9),
            (1, "Apple___Black_rot", "Black_rot", 0.8),
            (2, "Apple___Cedar_apple_rust", "Cedar_apple_rust", 0.7),
            (3, "Apple___healthy", "healthy", 0.6),
            (4, "Blueberry___healthy", "healthy", 0.5),
        ]
    ]
    return {
        "predicted_class_index": 0,
        "predicted_class_label": top_five[0]["class_label"],
        "crop_name": top_five[0]["crop_name"],
        "disease_name": top_five[0]["disease_name"],
        "confidence": top_five[0]["confidence"],
        "top_five": top_five,
        "model_identifier": "efficientnet_b0-finetune_v1-test",
    }


def make_png() -> bytes:
    image_buffer = BytesIO()
    Image.new("RGB", (16, 16), color="green").save(image_buffer, format="PNG")
    return image_buffer.getvalue()


def database_row_counts(test_database) -> dict[str, int]:
    with test_database() as session:
        return {
            table.name: session.scalar(select(func.count()).select_from(table)) or 0
            for table in Base.metadata.sorted_tables
        }


def register(client: TestClient, email: str) -> str:
    response = client.post(
        "/auth/register",
        json={"email": email, "password": "safe-test-password-2026"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def test_registration_login_and_account_endpoint(client: TestClient) -> None:
    token = register(client, "Grower@example.com")
    current_user = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert current_user.status_code == 200
    assert current_user.json()["email"] == "grower@example.com"

    login_response = client.post(
        "/auth/login",
        json={"email": "GROWER@example.com", "password": "safe-test-password-2026"},
    )
    assert login_response.status_code == 200
    assert login_response.json()["token_type"] == "bearer"


def test_farms_require_authentication_and_are_owner_scoped(client: TestClient) -> None:
    assert client.get("/farms").status_code == 401

    first_token = register(client, "first@example.com")
    first_headers = {"Authorization": f"Bearer {first_token}"}
    created = client.post(
        "/farms",
        headers=first_headers,
        json={"name": "North Field", "location": "Valley"},
    )

    assert created.status_code == 201
    assert created.json()["name"] == "North Field"
    assert created.json()["location"] == "Valley"
    assert client.get("/farms", headers=first_headers).json() == [created.json()]

    second_token = register(client, "second@example.com")
    second_headers = {"Authorization": f"Bearer {second_token}"}
    assert client.get("/farms", headers=second_headers).json() == []


def test_farm_name_conflict_and_invalid_registration(client: TestClient) -> None:
    token = register(client, "grower@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"name": "Orchard"}

    assert client.post("/farms", headers=headers, json=payload).status_code == 201
    assert client.post("/farms", headers=headers, json=payload).status_code == 409
    assert client.post("/farms", headers=headers, json={"name": " "}).status_code == 422
    assert client.post("/farms", headers=headers, json={"name": 123}).status_code == 422
    assert client.post(
        "/auth/register",
        json={"email": "not-an-email", "password": "safe-test-password-2026"},
    ).status_code == 422
    assert client.post(
        "/auth/register",
        json={"email": "new@example.com", "password": "short"},
    ).status_code == 422


def test_crop_and_zone_endpoints_require_authentication(client: TestClient) -> None:
    farm_id = uuid4()
    crop_id = uuid4()
    zone_id = uuid4()
    zone_path = f"/farms/{farm_id}/zones"
    crops_path = f"/farms/{farm_id}/crops"

    assert client.get(zone_path).status_code == 401
    assert client.post(zone_path, json={"name": "North zone"}).status_code == 401
    assert client.get(crops_path).status_code == 401
    assert client.post(
        crops_path,
        json={"zone_id": str(zone_id), "name": "Wheat"},
    ).status_code == 401
    assert client.get(f"/crops/{crop_id}").status_code == 401


def test_farm_zones_and_crops_are_owner_scoped(client: TestClient) -> None:
    owner_headers = {"Authorization": f"Bearer {register(client, 'crop-owner@example.com')}"}
    farm_response = client.post(
        "/farms",
        headers=owner_headers,
        json={"name": "Crop Test Farm"},
    )
    assert farm_response.status_code == 201
    farm_id = farm_response.json()["id"]

    zone_response = client.post(
        f"/farms/{farm_id}/zones",
        headers=owner_headers,
        json={"name": "North Zone", "area_hectares": "2.3750"},
    )
    assert zone_response.status_code == 201
    zone = zone_response.json()
    assert zone["farm_id"] == farm_id
    assert zone["name"] == "North Zone"
    assert Decimal(str(zone["area_hectares"])) == Decimal("2.375")

    crop_response = client.post(
        f"/farms/{farm_id}/crops",
        headers=owner_headers,
        json={
            "zone_id": zone["id"],
            "name": "Wheat",
            "variety": "Durum",
            "growth_stage": "Tillering",
            "planted_on": "2026-03-01",
            "expected_harvest_on": "2026-07-01",
        },
    )
    assert crop_response.status_code == 201
    crop = crop_response.json()
    assert crop["zone_id"] == zone["id"]
    assert crop["variety"] == "Durum"
    assert client.get(
        f"/farms/{farm_id}/zones",
        headers=owner_headers,
    ).json() == [zone]
    assert client.get(
        f"/farms/{farm_id}/crops",
        headers=owner_headers,
    ).json() == [crop]
    assert client.get(f"/crops/{crop['id']}", headers=owner_headers).json() == crop

    other_headers = {
        "Authorization": f"Bearer {register(client, 'crop-other@example.com')}",
    }
    other_farm = client.post(
        "/farms",
        headers=other_headers,
        json={"name": "Other Farm"},
    ).json()

    assert client.get(f"/farms/{farm_id}/zones", headers=other_headers).status_code == 404
    assert client.get(f"/farms/{farm_id}/crops", headers=other_headers).status_code == 404
    assert client.post(
        f"/farms/{farm_id}/zones",
        headers=other_headers,
        json={"name": "Unauthorized Zone"},
    ).status_code == 404
    assert client.post(
        f"/farms/{other_farm['id']}/crops",
        headers=other_headers,
        json={"zone_id": zone["id"], "name": "Foreign Zone Crop"},
    ).status_code == 404
    assert client.get(f"/crops/{crop['id']}", headers=other_headers).status_code == 404


def test_crop_and_zone_validation_and_conflicts(client: TestClient) -> None:
    headers = {"Authorization": f"Bearer {register(client, 'crop-validation@example.com')}"}
    farm_id = client.post(
        "/farms",
        headers=headers,
        json={"name": "Validation Farm"},
    ).json()["id"]
    zones_path = f"/farms/{farm_id}/zones"
    crops_path = f"/farms/{farm_id}/crops"
    zone = client.post(
        zones_path,
        headers=headers,
        json={"name": "Validation Zone"},
    ).json()

    assert client.post(
        zones_path,
        headers=headers,
        json={"name": "   "},
    ).status_code == 422
    assert client.post(
        zones_path,
        headers=headers,
        json={"name": "Zero Area", "area_hectares": "0"},
    ).status_code == 422
    assert client.post(
        zones_path,
        headers=headers,
        json={"name": "Overprecision", "area_hectares": "1.12345"},
    ).status_code == 422
    assert client.post(
        zones_path,
        headers=headers,
        json={"name": "Validation Zone"},
    ).status_code == 409

    assert client.post(
        crops_path,
        headers=headers,
        json={
            "zone_id": zone["id"],
            "name": "Invalid Dates",
            "planted_on": "2026-07-02",
            "expected_harvest_on": "2026-07-01",
        },
    ).status_code == 422
    assert client.post(
        crops_path,
        headers=headers,
        json={"zone_id": zone["id"], "name": " "},
    ).status_code == 422
    assert client.post(
        crops_path,
        headers=headers,
        json={"zone_id": zone["id"], "name": "Wheat", "variety": "v" * 121},
    ).status_code == 422


def test_invalid_credentials_do_not_authenticate(client: TestClient) -> None:
    register(client, "grower@example.com")
    response = client.post(
        "/auth/login",
        json={"email": "grower@example.com", "password": "incorrect-password"},
    )

    assert response.status_code == 401


def test_disease_detection_reports_model_not_configured(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def worker_not_ready(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            503,
            json={
                "error": {
                    "code": "MODEL_NOT_READY",
                    "message": "The inference model is unavailable.",
                },
            },
        )

    install_fake_worker_transport(monkeypatch, worker_not_ready)
    status_response = client.get("/disease-detections/status")

    assert status_response.status_code == 200
    assert status_response.json() == {
        "status": "model_not_configured",
        "model_configured": False,
        "message": "The inference worker is running, but its model is not ready.",
    }


def test_disease_detection_authenticated_prediction_forwards_image_without_writes(
    client: TestClient,
    test_database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    expected_prediction = make_worker_prediction()
    forwarded_requests: list[tuple[bytes, str]] = []

    def predict(request: httpx.Request) -> httpx.Response:
        forwarded_requests.append((request.read(), request.headers["content-type"]))
        return httpx.Response(200, json=expected_prediction)

    install_fake_worker_transport(monkeypatch, predict)
    token = register(client, "detection@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    image_bytes = make_png()
    counts_before = database_row_counts(test_database)

    response = client.post(
        "/disease-detections",
        headers=headers,
        files={"file": ("leaf.png", image_bytes, "image/jpeg")},
    )
    counts_after = database_row_counts(test_database)

    assert response.status_code == 200
    assert response.json() == expected_prediction
    assert forwarded_requests == [(image_bytes, "image/png")]
    assert counts_after == counts_before


def test_disease_detection_rejects_unauthenticated_request_without_worker_call(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    worker_calls = 0

    def worker(request: httpx.Request) -> httpx.Response:
        nonlocal worker_calls
        worker_calls += 1
        return httpx.Response(200, json=make_worker_prediction())

    install_fake_worker_transport(monkeypatch, worker)
    response = client.post(
        "/disease-detections",
        files={"file": ("leaf.png", make_png(), "image/png")},
    )

    assert response.status_code == 401
    assert worker_calls == 0


def test_disease_detection_rejects_invalid_image_before_worker_call(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    worker_calls = 0

    def worker(request: httpx.Request) -> httpx.Response:
        nonlocal worker_calls
        worker_calls += 1
        return httpx.Response(200, json=make_worker_prediction())

    install_fake_worker_transport(monkeypatch, worker)
    token = register(client, "invalid-image@example.com")
    response = client.post(
        "/disease-detections",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("leaf.png", b"not an image", "image/png")},
    )

    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "INVALID_IMAGE"
    assert worker_calls == 0


def test_disease_detection_maps_worker_unavailable(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unavailable(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    install_fake_worker_transport(monkeypatch, unavailable)
    token = register(client, "worker-unavailable@example.com")
    response = client.post(
        "/disease-detections",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("leaf.png", make_png(), "image/png")},
    )

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "WORKER_UNAVAILABLE"


@pytest.mark.parametrize(
    ("exception_type", "expected_code"),
    [
        (httpx.ConnectTimeout, "WORKER_CONNECT_TIMEOUT"),
        (httpx.ReadTimeout, "WORKER_PREDICTION_TIMEOUT"),
    ],
)
def test_disease_detection_maps_worker_timeouts(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    exception_type: type[httpx.TimeoutException],
    expected_code: str,
) -> None:
    def timeout(request: httpx.Request) -> httpx.Response:
        raise exception_type("worker timeout", request=request)

    install_fake_worker_transport(monkeypatch, timeout)
    token = register(client, f"{expected_code.lower()}@example.com")
    response = client.post(
        "/disease-detections",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("leaf.png", make_png(), "image/png")},
    )

    assert response.status_code == 504
    assert response.json()["detail"]["code"] == expected_code


def test_disease_detection_maps_worker_busy_and_not_ready(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    responses = [
        (429, "WORKER_BUSY"),
        (503, "MODEL_NOT_READY"),
    ]
    for index, (worker_status, code) in enumerate(responses):
        install_fake_worker_transport(
            monkeypatch,
            lambda _request, worker_status=worker_status, code=code: httpx.Response(
                worker_status,
                json={"error": {"code": code, "message": "internal worker detail"}},
            ),
        )
        token = register(client, f"worker-state-{index}@example.com")
        response = client.post(
            "/disease-detections",
            headers={"Authorization": f"Bearer {token}"},
            files={"file": ("leaf.png", make_png(), "image/png")},
        )
        assert response.status_code == worker_status
        assert response.json()["detail"]["code"] == code
        assert "internal worker detail" not in response.text


def test_disease_detection_rejects_malformed_worker_response(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    install_fake_worker_transport(
        monkeypatch,
        lambda _request: httpx.Response(
            200,
            json={"predicted_class_index": 0, "confidence": "secret internal data"},
        ),
    )
    token = register(client, "malformed-response@example.com")
    response = client.post(
        "/disease-detections",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("leaf.png", make_png(), "image/png")},
    )

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "INVALID_WORKER_RESPONSE"
    assert "secret internal data" not in response.text


def test_disease_detection_sanitizes_unexpected_worker_error(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def unexpected_failure(_request: httpx.Request) -> httpx.Response:
        raise RuntimeError("internal path and secret data")

    install_fake_worker_transport(monkeypatch, unexpected_failure)
    token = register(client, "unexpected-worker-error@example.com")
    response = client.post(
        "/disease-detections",
        headers={"Authorization": f"Bearer {token}"},
        files={"file": ("leaf.png", make_png(), "image/png")},
    )

    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "DISEASE_DETECTION_FAILED"
    assert "internal path and secret data" not in response.text


def test_disease_detection_requires_auth_and_rejects_invalid_images(
    client: TestClient,
) -> None:
    files = {"file": ("leaf.png", b"not-an-image", "image/png")}
    assert client.post("/disease-detections", files=files).status_code == 401

    token = register(client, "image-validation@example.com")
    response = client.post(
        "/disease-detections",
        headers={"Authorization": f"Bearer {token}"},
        files=files,
    )

    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "INVALID_IMAGE"
