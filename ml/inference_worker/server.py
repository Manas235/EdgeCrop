from __future__ import annotations

import argparse
import json
import logging
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from ml.inference_worker.service import (
    InferenceWorker,
    ModelLoadError,
    WorkerError,
)


logger = logging.getLogger("edgecrop.inference_worker")


class InferenceHTTPServer(HTTPServer):
    def __init__(
        self,
        server_address: tuple[str, int],
        worker: InferenceWorker | None,
    ) -> None:
        if server_address[0] != "127.0.0.1":
            raise ValueError("The inference worker must bind to 127.0.0.1.")
        self.worker = worker
        super().__init__(server_address, InferenceRequestHandler)


class InferenceRequestHandler(BaseHTTPRequestHandler):
    server: InferenceHTTPServer

    def do_GET(self) -> None:
        if not self._is_local_request():
            return
        if self.path == "/health":
            self._send_json(200, {"status": "ok"})
            return
        if self.path == "/ready":
            if self.server.worker is None:
                self._send_error(
                    503,
                    "MODEL_NOT_READY",
                    "The inference model is unavailable.",
                )
                return
            self._send_json(
                200,
                {
                    "status": "ready",
                    "model_identifier": self.server.worker.model_identifier,
                    "device": str(self.server.worker.device),
                },
            )
            return
        self._send_error(404, "NOT_FOUND", "The requested endpoint was not found.")

    def do_POST(self) -> None:
        if not self._is_local_request():
            return
        if self.path != "/predict":
            self._send_error(404, "NOT_FOUND", "The requested endpoint was not found.")
            return
        if self.server.worker is None:
            self._send_error(
                503,
                "MODEL_NOT_READY",
                "The inference model is unavailable.",
            )
            return

        content_length = self.headers.get("Content-Length")
        if content_length is None:
            self._send_error(
                411,
                "CONTENT_LENGTH_REQUIRED",
                "A content length is required.",
            )
            return
        try:
            body_length = int(content_length)
        except ValueError:
            self._send_error(400, "INVALID_CONTENT_LENGTH", "The content length is invalid.")
            return
        if body_length <= 0:
            self._send_error(400, "EMPTY_IMAGE", "The uploaded image is empty.")
            return
        if body_length > 10 * 1024 * 1024:
            self._send_error(413, "IMAGE_TOO_LARGE", "The image exceeds the 10 MiB size limit.")
            return

        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        image_bytes = self.rfile.read(body_length)
        if len(image_bytes) != body_length:
            self._send_error(400, "INCOMPLETE_BODY", "The image upload was incomplete.")
            return

        try:
            result = self.server.worker.predict(image_bytes, content_type)
        except WorkerError as error:
            self._send_error(error.status_code, error.code, error.message)
            return
        except Exception as error:
            logger.error("Unhandled prediction error (%s).", type(error).__name__)
            self._send_error(
                500,
                "INFERENCE_FAILED",
                "The classifier could not process this image.",
            )
            return
        self._send_json(200, result)

    def _is_local_request(self) -> bool:
        if self.headers.get("Origin"):
            self._send_error(
                403,
                "ORIGIN_NOT_ALLOWED",
                "Browser-originated requests are not allowed.",
            )
            return False
        expected_hosts = {
            f"127.0.0.1:{self.server.server_port}",
            f"localhost:{self.server.server_port}",
        }
        if self.headers.get("Host", "").lower() not in expected_hosts:
            self._send_error(400, "INVALID_HOST", "The request host is not allowed.")
            return False
        return True

    def _send_error(self, status_code: int, code: str, message: str) -> None:
        self._send_json(
            status_code,
            {"error": {"code": code, "message": message}},
        )

    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format_string: str, *args: Any) -> None:
        logger.info("%s - %s", self.client_address[0], format_string % args)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the local EdgeCrop inference worker.")
    parser.add_argument("--port", type=int, default=8001)
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="auto")
    arguments = parser.parse_args()
    if not 1 <= arguments.port <= 65535:
        parser.error("--port must be between 1 and 65535.")

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    try:
        worker = InferenceWorker.load(device_preference=arguments.device)
        logger.info("Model loaded and verified on %s.", worker.device)
    except ModelLoadError as error:
        worker = None
        logger.error("Model unavailable at startup (%s).", error.code)

    server = InferenceHTTPServer(("127.0.0.1", arguments.port), worker)
    logger.info("Listening on http://127.0.0.1:%s.", arguments.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Inference worker stopping.")
    finally:
        server.server_close()
