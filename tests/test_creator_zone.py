import json

from creator_zone import CreatorZonePlan, migrate_creator_zone
from creator_zone.infrai_dns import HttpResponse, InfraiDns


def test_migration_uses_returned_zone_and_limits_priority_to_mx() -> None:
    requests: list[tuple[str, str, bytes, dict[str, str]]] = []

    def respond(method: str, url: str, body: bytes, headers: dict[str, str]) -> HttpResponse:
        requests.append((method, url, body, headers))
        data = {"zone_id": "zone_42"} if url.endswith("/v1/dns/domain/add") else {"record_id": "record_1"}
        return HttpResponse(200, {}, json.dumps({"ok": True, "data": data}).encode())

    client = InfraiDns("test-key", transport=respond)
    plan = CreatorZonePlan(
        domain="studio.example",
        delivery_target="assets.edge.example",
        updates_include="v=spf1 include:mailer.example -all",
        processing_target="jobs.worker.example",
        mail_exchange="inbound.mailer.example",
    )

    result = migrate_creator_zone(client, plan)

    writes = [request for request in requests if request[0] == "PUT"]
    payloads = [request[2].decode() for request in writes]
    assert result.zone_id == "zone_42"
    assert len(writes) == 4
    assert all('"zone_id":"zone_42"' in payload for payload in payloads)
    assert sum('"priority":10' in payload for payload in payloads) == 1
    assert all(request[3].get("Idempotency-Key") for request in writes)
