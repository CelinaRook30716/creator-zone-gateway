"""Turn a creator storefront plan into concrete DNS state."""

from __future__ import annotations

from dataclasses import dataclass

from .infrai_dns import DomainAddRequest, InfraiDns, RecordUpsertRequest


@dataclass(frozen=True)
class CreatorZonePlan:
    domain: str
    delivery_target: str
    updates_include: str
    processing_target: str
    mail_exchange: str


@dataclass(frozen=True)
class MigrationResult:
    zone_id: str
    record_names: tuple[str, ...]


def migrate_creator_zone(client: InfraiDns, plan: CreatorZonePlan) -> MigrationResult:
    domain = client.add_domain(DomainAddRequest(domain=plan.domain))
    zone_id = str(domain["zone_id"])
    records = (
        RecordUpsertRequest(zone_id, "CNAME", "downloads", plan.delivery_target),
        RecordUpsertRequest(zone_id, "TXT", "updates", plan.updates_include),
        RecordUpsertRequest(zone_id, "CNAME", "process", plan.processing_target),
        RecordUpsertRequest(zone_id, "MX", "@", plan.mail_exchange, priority=10),
    )

    for record in records:
        stable_key = f"creator-zone:{plan.domain}:{record.record_type}:{record.name}"
        client.upsert_record(record, idempotency_key=stable_key)

    return MigrationResult(zone_id, tuple(record.name for record in records))
