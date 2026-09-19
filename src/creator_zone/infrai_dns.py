"""Small, typed client for the Infrai DNS calls used by this example."""

from __future__ import annotations

import time
import json
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from urllib.error import HTTPError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    headers: Mapping[str, str]
    body: bytes


Transport = Callable[[str, str, bytes, Mapping[str, str]], HttpResponse]


class InfraiError(RuntimeError):
    def __init__(self, code: str, details: Mapping[str, Any], status_code: int) -> None:
        self.code = code
        self.details = details
        self.status_code = status_code
        super().__init__(f"{code} (HTTP {status_code})")


@dataclass(frozen=True)
class DomainAddRequest:
    domain: str
    vendor: str | None = None
    account_id: str | None = None


@dataclass(frozen=True)
class RecordUpsertRequest:
    zone_id: str
    record_type: str
    name: str
    content: str
    ttl: int = 300
    priority: int | None = None


class InfraiDns:
    def __init__(
        self,
        api_key: str,
        *,
        transport: Transport | None = None,
        max_attempts: int = 3,
    ) -> None:
        self._base_url = "https://api.infrai.cc"
        self._transport = transport or self._send
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._max_attempts = max_attempts

    def add_domain(self, request: DomainAddRequest) -> Mapping[str, Any]:
        payload: dict[str, Any] = {"domain": request.domain}
        if request.vendor is not None:
            payload["vendor"] = request.vendor
        if request.account_id is not None:
            payload["account_id"] = request.account_id
        return self._request("POST", "/v1/dns/domain/add", json=payload)

    def upsert_record(
        self, request: RecordUpsertRequest, *, idempotency_key: str
    ) -> Mapping[str, Any]:
        payload: dict[str, Any] = {
            "zone_id": request.zone_id,
            "record_type": request.record_type,
            "name": request.name,
            "content": request.content,
            "ttl": request.ttl,
        }
        if request.priority is not None:
            payload["priority"] = request.priority
        return self._request(
            "PUT",
            "/v1/dns/record/upsert",
            json=payload,
            headers={"Idempotency-Key": idempotency_key},
        )

    def _request(
        self,
        method: str,
        path: str,
        *,
        json: Mapping[str, Any],
        headers: Mapping[str, str] | None = None,
    ) -> Mapping[str, Any]:
        request_headers = {**self._headers, **(headers or {})}
        for attempt in range(self._max_attempts):
            body = json_module_dumps(json)
            response = self._transport(method, self._base_url + path, body, request_headers)
            envelope = json_module_loads(response.body)

            if response.status_code == 429 and attempt + 1 < self._max_attempts:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else float(2**attempt)
                time.sleep(delay)
                continue

            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(
                    str(error["code"]),
                    error,
                    response.status_code,
                )
            if response.status_code >= 500:
                raise RuntimeError(f"HTTP {response.status_code}")
            data = envelope.get("data")
            if not isinstance(data, Mapping):
                raise ValueError("Infrai response data must be an object")
            return data
        raise RuntimeError("request attempts exhausted")

    @staticmethod
    def _send(
        method: str, url: str, body: bytes, headers: Mapping[str, str]
    ) -> HttpResponse:
        request = Request(
            url,
            data=body,
            headers={**headers, "Content-Type": "application/json"},
            method=method,
        )
        try:
            with urlopen(request) as response:
                return HttpResponse(response.status, dict(response.headers), response.read())
        except HTTPError as error:
            return HttpResponse(error.code, dict(error.headers), error.read())


def json_module_dumps(value: Mapping[str, Any]) -> bytes:
    return json.dumps(dict(value), separators=(",", ":")).encode("utf-8")


def json_module_loads(value: bytes) -> Mapping[str, Any]:
    decoded = json.loads(value)
    if not isinstance(decoded, Mapping):
        raise ValueError("Infrai response envelope must be an object")
    return decoded
