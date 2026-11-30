from __future__ import annotations

import json
import http.client
import threading
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from typing import Iterator
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
import torch
from PIL import Image

from ml.inference_worker.service import (
    DEFAULT_CHECKPOINT_PATH,
    DEFAULT_CLASS_MAPPING_PATH,
    MAX_IMAGE_BYTES,
    MAX_IMAGE_SIDE,
    InferenceWorker,
    ModelLoadError,
)
from ml.inference_worker.server import InferenceHTTPServer


def make_png(width: int = 64, height: int = 64) -> bytes:
    output = BytesIO()
    Image.new("RGB", (width, height), color=(61, 126, 48)).save(output, format="PNG")
    return output.getvalue()


def make_image(image_format: str, width: int = 64, height: int = 64) -> bytes:
    output = BytesIO()
    Image.new("RGB", (width, height), color=(61, 126, 48)).save(
        output,
        format=image_format,
    )
    return output.getvalue()


@contextmanager
def serve(worker: InferenceWorker | None) -> Iterator[str]:
    server = InferenceHTTPServer(("127.0.0.1", 0), worker)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


def get_json(url: str) -> tuple[int, dict]:
    try:
        with urlopen(url, timeout=30) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        return error.code, json.loads(error.read())


def post_image(url: str, image: bytes, content_type: str = "image/png") -> tuple[int, dict]:
    request = Request(
        url,
        data=image,
        headers={"Content-Type": content_type},
        method="POST",
    )
    return _open_json(request)


def _open_json(request: Request) -> tuple[int, dict]:
    try:
        with urlopen(request, timeout=60) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        return error.code, json.loads(error.read())


@pytest.fixture(scope="session")
def cpu_worker() -> InferenceWorker:
    return InferenceWorker.load(
        checkpoint_path=DEFAULT_CHECKPOINT_PATH,
        class_mapping_path=DEFAULT_CLASS_MAPPING_PATH,
        device_preference="cpu",
    )


def test_health_and_readiness(cpu_worker: InferenceWorker) -> None:
    with serve(cpu_worker) as base_url:
        status, health = get_json(f"{base_url}/health")
        assert status == 200
        assert health == {"status": "ok"}

        status, ready = get_json(f"{base_url}/ready")
        assert status == 200
        assert ready["status"] == "ready"
        assert ready["device"] == "cpu"
        assert ready["model_identifier"] == cpu_worker.model_identifier


def test_successful_real_inference_and_top_five(cpu_worker: InferenceWorker) -> None:
    with serve(cpu_worker) as base_url:
        status, result = post_image(f"{base_url}/predict", make_png())

    assert status == 200
    assert 0 <= result["predicted_class_index"] < 38
    assert isinstance(result["predicted_class_label"], str)
    assert isinstance(result["crop_name"], str)
    assert isinstance(result["disease_name"], str)
    assert 0 <= result["confidence"] <= 1
    assert result["model_identifier"] == cpu_worker.model_identifier
    assert len(result["top_five"]) == 5
    assert result["top_five"][0]["class_index"] == result["predicted_class_index"]
    assert result["top_five"][0]["confidence"] == result["confidence"]
    assert len({item["class_index"] for item in result["top_five"]}) == 5
    assert all(0 <= item["confidence"] <= 1 for item in result["top_five"])
    assert [
        item["confidence"] for item in result["top_five"]
    ] == sorted(
        (item["confidence"] for item in result["top_five"]),
        reverse=True,
    )


@pytest.mark.parametrize(
    ("image_format", "content_type"),
    [("JPEG", "image/jpeg"), ("WEBP", "image/webp")],
)
def test_jpeg_and_webp_real_inference(
    cpu_worker: InferenceWorker,
    image_format: str,
    content_type: str,
) -> None:
    with serve(cpu_worker) as base_url:
        status, result = post_image(
            f"{base_url}/predict",
            make_image(image_format),
            content_type,
        )

    assert status == 200
    assert 0 <= result["predicted_class_index"] < 38
    assert 0 <= result["confidence"] <= 1
    assert len(result["top_five"]) == 5
    assert result["model_identifier"] == cpu_worker.model_identifier


def test_mime_type_must_match_image_format(cpu_worker: InferenceWorker) -> None:
    with serve(cpu_worker) as base_url:
        status, result = post_image(
            f"{base_url}/predict",
            make_image("JPEG"),
            "image/png",
        )

    assert status == 415
    assert result["error"]["code"] == "CONTENT_TYPE_MISMATCH"


@pytest.mark.parametrize(
    ("pixel_limit", "width", "height"),
    [(100, 11, 10), (100, 15, 15)],
    ids=("warning", "error"),
)
def test_decompression_bomb_warning_and_error_are_rejected(
    cpu_worker: InferenceWorker,
    monkeypatch: pytest.MonkeyPatch,
    pixel_limit: int,
    width: int,
    height: int,
) -> None:
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", pixel_limit)

    with serve(cpu_worker) as base_url:
        status, result = post_image(
            f"{base_url}/predict",
            make_png(width, height),
        )

    assert status == 415
    assert result["error"]["code"] == "INVALID_IMAGE"


def test_cpu_inference_runs_on_cpu(cpu_worker: InferenceWorker) -> None:
    assert cpu_worker.device.type == "cpu"
    result = cpu_worker.predict(make_png(), "image/png")
    assert len(result["top_five"]) == 5


def test_unsupported_content_type_and_corrupt_image(cpu_worker: InferenceWorker) -> None:
    with serve(cpu_worker) as base_url:
        status, unsupported = post_image(
            f"{base_url}/predict",
            b"not an image",
            "application/json",
        )
        assert status == 415
        assert unsupported["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"

        status, corrupt = post_image(
            f"{base_url}/predict",
            b"not a png",
            "image/png",
        )
        assert status == 415
        assert corrupt["error"]["code"] == "INVALID_IMAGE"


def test_oversized_upload_is_rejected(cpu_worker: InferenceWorker) -> None:
    with serve(cpu_worker) as base_url:
        address = base_url.removeprefix("http://")
        connection = http.client.HTTPConnection(address, timeout=30)
        try:
            connection.putrequest("POST", "/predict")
            connection.putheader("Content-Type", "image/png")
            connection.putheader("Content-Length", str(MAX_IMAGE_BYTES + 1))
            connection.endheaders()
            response = connection.getresponse()
            status = response.status
            result = json.loads(response.read())
        finally:
            connection.close()
    assert status == 413
    assert result["error"]["code"] == "IMAGE_TOO_LARGE"


def test_image_dimension_limit_is_enforced(cpu_worker: InferenceWorker) -> None:
    with serve(cpu_worker) as base_url:
        status, result = post_image(
            f"{base_url}/predict",
            make_png(MAX_IMAGE_SIDE + 1, 1),
        )
    assert status == 413
    assert result["error"]["code"] == "IMAGE_DIMENSIONS_TOO_LARGE"


def test_concurrent_inference_returns_busy_response(
    cpu_worker: InferenceWorker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    decoding_started = threading.Event()
    allow_inference = threading.Event()
    original_decode = cpu_worker._decode_and_transform
    first_result: list[dict] = []
    first_errors: list[Exception] = []

    def wait_after_decode(image_bytes: bytes, content_type: str) -> torch.Tensor:
        tensor = original_decode(image_bytes, content_type)
        decoding_started.set()
        if not allow_inference.wait(timeout=30):
            raise RuntimeError("Timed out waiting to resume test inference.")
        return tensor

    def run_first_prediction() -> None:
        try:
            first_result.append(cpu_worker.predict(make_png(), "image/png"))
        except Exception as error:
            first_errors.append(error)

    monkeypatch.setattr(cpu_worker, "_decode_and_transform", wait_after_decode)
    thread = threading.Thread(target=run_first_prediction)
    thread.start()
    try:
        assert decoding_started.wait(timeout=30)
        with serve(cpu_worker) as base_url:
            status, result = post_image(
                f"{base_url}/predict",
                make_png(),
            )
        assert status == 429
        assert result["error"]["code"] == "INFERENCE_BUSY"
    finally:
        allow_inference.set()
        thread.join(timeout=60)

    assert not thread.is_alive()
    assert not first_errors
    assert len(first_result) == 1
    assert len(first_result[0]["top_five"]) == 5


def test_model_loading_failure_keeps_worker_not_ready(tmp_path: Path) -> None:
    with pytest.raises(ModelLoadError) as error:
        InferenceWorker.load(
            checkpoint_path=tmp_path / "missing-checkpoint.pt",
            class_mapping_path=DEFAULT_CLASS_MAPPING_PATH,
            device_preference="cpu",
        )
    assert error.value.code == "CHECKPOINT_UNAVAILABLE"
    assert str(tmp_path) not in error.value.message

    with serve(None) as base_url:
        status, ready = get_json(f"{base_url}/ready")
        assert status == 503
        assert ready["error"]["code"] == "MODEL_NOT_READY"

        status, prediction = post_image(f"{base_url}/predict", make_png())
        assert status == 503
        assert prediction["error"]["code"] == "MODEL_NOT_READY"


@pytest.mark.skipif(not torch.cuda.is_available(), reason="CUDA is unavailable")
def test_cuda_inference_when_available() -> None:
    worker = InferenceWorker.load(
        checkpoint_path=DEFAULT_CHECKPOINT_PATH,
        class_mapping_path=DEFAULT_CLASS_MAPPING_PATH,
        device_preference="cuda",
    )
    try:
        assert worker.device.type == "cuda"
        result = worker.predict(make_png(), "image/png")
        assert 0 <= result["predicted_class_index"] < 38
        assert len(result["top_five"]) == 5
    finally:
        del worker
        torch.cuda.empty_cache()
