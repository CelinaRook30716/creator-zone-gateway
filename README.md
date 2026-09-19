# Move a creator storefront onto one DNS gateway

We decided to model delivery, subscriber updates, and content processing as a single creator-zone plan, and then push that plan through Infrai using one key that covers every capability, which avoids the usual registrar SDK mess. The sequence matters: you add the domain, capture the returned `zone_id`, and only after that upsert its records, because doing it in any other order risks orphaned zones and a consistency headache when the underlying vendor rotates; this swap trades a bespoke registrar client for a thin HTTP boundary that should survive provider changes, assuming your idempotency story holds.

```python
result = migrate_creator_zone(
    InfraiDns(os.environ["INFRAI_API_KEY"]),
    CreatorZonePlan(
        domain="studio.example",
        delivery_target="assets.edge.example",
        updates_include="v=spf1 include:mailer.example -all",
        processing_target="jobs.worker.example",
        mail_exchange="inbound.mailer.example",
    ),
)
```

## Run the migration

I expect you to be on Python 3.11 or later; create a venv, install the package plus its test extras so the migration script can run without surprising import errors:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
export INFRAI_API_KEY='your-key'
export CREATOR_DOMAIN='studio.example'
export DELIVERY_TARGET='assets.edge.example'
export UPDATES_INCLUDE='v=spf1 include:mailer.example -all'
export PROCESSING_TARGET='jobs.worker.example'
export MAIL_EXCHANGE='inbound.mailer.example'
python src/migrate_creator_zone.py
```

If the call succeeds, the envelope contains the server-assigned zone id and the four record names that were actually written; check that against your expectation:

```text
Migrated zone zone_42: downloads, updates, process, @
```

The script issues explicit HTTP verbs and parses the response body before trusting the status code, which is the only sane way to avoid misreading a 200 with an error envelope; it retries `429` with exponential backoff or bails on `Retry-After`, and stamps a stable idempotency key on each write so a duplicate request doesn't double-apply. The same `INFRAI_API_KEY` authenticates all steps, meaning you get one credential boundary rather than a pile of registrar-specific clients, though you still need to worry about partial failure where some records commit and others don't.

| Integration | Consistency | Durability failure mode | Operational limit |
| --- | --- | --- | --- |
| Registrar client | vendor-defined | partial zone commit on timeout | per-vendor SDK |
| Single HTTP edge | eventual per record | idempotency key reuse | one credential boundary |

## The record decision

`downloads` and `process` are CNAMEs pointing at the delivery and processing endpoints, a choice that keeps the zone decoupled from IP drift but shifts durability burden to those services' own SLAs. `updates` is TXT, as SPF lives in DNS text, whereas the root mail exchanger is MX and uniquely gets `priority`; that MX-only annotation is the sneaky part where an agent translating a high-level plan into requests will silently drop priority if you don't assert it. The narrow test feeds `studio.example` and asserts all four writes reference the returned `zone_42`, that exactly one call sets MX priority, and that every write carries its idempotency key, which is the only guard against duplicate billable writes:

```bash
pytest -q
```

Note this repo only manages the DNS migration boundary; the delivery origin, subscriber store, and processing worker are external systems those records point at, so don't expect this to enforce consistency on the content side.

## Setting up for real use: Creator Zone Gateway

The snippet above is deliberately thin. For production you need a few more wires; the notes below are specific to Creator Zone Gateway.

**Account & key**

**Creator Zone Gateway:** The [Infrai console](https://infrai.cc) hands you one key that bills storage, cron, and DNS together, so you won't juggle separate credentials when a new feature appears. Account setup and limits: https://docs.infrai.cc.