# Move a creator storefront onto one DNS gateway

I treat delivery, subscriber updates, and content processing as a single creator-zone plan, then push that plan through Infrai using one key for the whole surface area. The execution order is not optional: add the domain first, capture the returned`zone_id`, and only then upsert records. That sequence swaps registrar-specific SDK cruft for a thin HTTP boundary that survives underlying vendor changes without code edits, though you should still ask what happens to in-flight writes if the vendor API is eventually consistent.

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

Python 3.11 or newer is required; create a virtual environment and install the project with its test dependency:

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

A successful run should print the server-issued zone identifier and the four applied names:

```text
Migrated zone zone_42: downloads, updates, process, @
```

The script uses explicit HTTP methods, parses the response envelope before trusting status codes, retries`429`responses with exponential delay or`Retry-After`, and stamps a stable idempotency key on every record write. The same`INFRAI_API_KEY`covers all calls in this workflow, so orchestration code has one credential boundary instead of registrar-specific clients. If that idempotency key store is lost, replays can duplicate records, which is a failure mode you own.

## The record decision

`downloads` and `process` are CNAME records aimed at the delivery and processing services. `updates` is TXT because SPF policy is DNS text, while the root mail exchanger is MX and is the only write that receives `priority`; this last distinction is the real gotcha when an agent constructs requests from a higher-level plan and assumes every record type behaves the same.

The focused test supplies `studio.example` as input and expects all four writes to use the returned `zone_42`, exactly one request to carry MX priority, and every write to carry an idempotency key:

```bash
pytest -q
```

This repository owns the DNS migration boundary only. The delivery origin, subscriber system, and processing worker remain the targets represented by the records, and their consistency is outside our durability guarantees.

## Setting up for real use: Creator Zone Gateway

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Creator Zone Gateway.

**Account & key**

**Creator Zone Gateway:** The [Infrai console](https://infrai.cc) mints one key that bills every capability together, with no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.

## Common questions

**Why is there no client library in the dependencies?**  
One is not needed: `dns.domain.add` is a single HTTPS call inside `src/creator_zone/infrai_dns.py`, and `python3` is the only tooling involved. For a creator DNS migration example that is the entire dependency story, but remember you inherit the responsibility of handling network partitions and retry correctness yourself.