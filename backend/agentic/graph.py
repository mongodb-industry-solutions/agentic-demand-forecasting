"""Agentic forecasting graph: sense -> (event? forecast : end), checkpointed to MongoDB.

MFG-744: nodes call their tools directly and deterministically; no LLM decides routing or tool use.
"""

from langchain_core.tools import BaseTool
from langgraph.checkpoint.mongodb import MongoDBSaver
from langgraph.graph import END, START, StateGraph
from langgraph.store.mongodb import MongoDBStore

from agentic.state import ForecastState
from db.mdb import MongoDBConnector

CHECKPOINT_COLLECTION = "agentic_checkpoints"
CHECKPOINT_WRITES_COLLECTION = "agentic_checkpoint_writes"


def make_sense_node(event_tool: BaseTool):
    """Sensing node: calls the event tool directly (no LLM) and writes event_flag/event_date into state."""

    def sense(state: ForecastState) -> dict:
        return event_tool.invoke({"store_id": state["store_id"]})

    return sense


def make_forecast_node(forecast_tool: BaseTool):
    """Forecasting node: calls the forecast tool directly (no LLM) and writes forecast into state."""

    def forecast(state: ForecastState) -> dict:
        result = forecast_tool.invoke(
            {"store_id": state["store_id"], "event_date": state["event_date"], "sales_data": state["sales_data"]}
        )
        return {"forecast": result}

    return forecast


def route_after_sense(state: ForecastState) -> str:
    """Forecast only if sensing flagged an event; otherwise end the graph."""
    return "forecast" if state.get("event_flag") else END


def build_graph(
    checkpointer: MongoDBSaver, event_tool: BaseTool, forecast_tool: BaseTool, store: MongoDBStore | None = None
):
    builder = StateGraph(ForecastState)
    builder.add_node("sense", make_sense_node(event_tool))
    builder.add_node("forecast", make_forecast_node(forecast_tool))
    builder.add_edge(START, "sense")
    builder.add_conditional_edges("sense", route_after_sense, ["forecast", END])
    builder.add_edge("forecast", END)
    return builder.compile(checkpointer=checkpointer, store=store)


def build_checkpointer(connector: MongoDBConnector) -> MongoDBSaver:
    """Reuse the connector's client; connection settings come from the environment."""
    return MongoDBSaver(
        connector.client,
        db_name=connector.database_name,
        checkpoint_collection_name=CHECKPOINT_COLLECTION,
        writes_collection_name=CHECKPOINT_WRITES_COLLECTION,
    )
