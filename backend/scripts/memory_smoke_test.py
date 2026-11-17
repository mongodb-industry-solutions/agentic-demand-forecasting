"""Prove the MongoDB long-term memory store is reachable and persists across clients.

Writes a record through one client, reads it back through a brand-new client (what a different
thread or later run would see), then deletes it. Prints keys and counts only, never stored values.

Usage (from backend/):
    uv run --group agentic python -m scripts.memory_smoke_test
"""

from datetime import datetime, timezone

from agentic.memory import MEMORY_COLLECTION, build_store
from db.mdb import MongoDBConnector
from scripts.agentic_forecast import require_env


def main() -> None:
    require_env("MONGODB_URI", "DATABASE_NAME")
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
    namespace, key = ("smoke_test", run_id), "note"
    value = {"text": "written by writer client", "store": 882}

    writer = build_store(MongoDBConnector())
    writer.put(namespace, key, value)
    print(f"Wrote {namespace}/{key} to collection '{MEMORY_COLLECTION}'")

    try:
        reader = build_store(MongoDBConnector())  # separate client, no shared state with the writer
        item = reader.get(namespace, key)
        found = reader.search(namespace)
        ok = item is not None and item.value == value and len(found) == 1
        print(f"Read back via new client: get {'hit' if item else 'MISS'}, search returned {len(found)} item(s), "
              f"value {'matches' if ok else 'DIFFERS'}")
    finally:
        writer.delete(namespace, key)
    print(f"Cleaned up; remaining in namespace: {len(build_store(MongoDBConnector()).search(namespace))}")
    if not ok:
        raise SystemExit("Memory store round-trip failed")


if __name__ == "__main__":
    main()
