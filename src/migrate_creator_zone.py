"""Runnable creator-commerce zone migration."""

from __future__ import annotations

import os

from creator_zone import CreatorZonePlan, migrate_creator_zone
from creator_zone.infrai_dns import InfraiDns


def main() -> None:
    api_key = os.environ["INFRAI_API_KEY"]
    plan = CreatorZonePlan(
        domain=os.environ.get("CREATOR_DOMAIN", "creator.example"),
        delivery_target=os.environ.get("DELIVERY_TARGET", "assets.delivery.example"),
        updates_include=os.environ.get("UPDATES_INCLUDE", "v=spf1 include:mail.example -all"),
        processing_target=os.environ.get("PROCESSING_TARGET", "jobs.processing.example"),
        mail_exchange=os.environ.get("MAIL_EXCHANGE", "inbound.mail.example"),
    )
    result = migrate_creator_zone(InfraiDns(api_key), plan)
    print(f"Migrated zone {result.zone_id}: {', '.join(result.record_names)}")


if __name__ == "__main__":
    main()
