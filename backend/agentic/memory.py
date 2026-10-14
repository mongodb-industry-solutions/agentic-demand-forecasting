"""Long-term, cross-thread agent memory in MongoDB (MFG-751 brief).

Distinct from MongoDBSaver, which checkpoints one run's thread: the store is keyed by namespace, not
thread, so what one run writes is readable by any later run or graph. Infrastructure only; no agent
reads or writes it yet. Plain key/value documents, no vector index (no embeddings configured).
"""

from langgraph.store.mongodb import MongoDBStore

from db.mdb import MongoDBConnector

MEMORY_COLLECTION = "agent_memory"


def build_store(connector: MongoDBConnector) -> MongoDBStore:
    """Reuse the connector's client; connection settings come from the environment."""
    return MongoDBStore(connector.get_collection(MEMORY_COLLECTION))
