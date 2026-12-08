from datetime import date, timedelta

import pytest

from scripts.load_context import Window, upsert_documents, validate_news, validate_procedures, validate_weather

WINDOW = Window(
    weeks=[date(2013, 1, 7) + timedelta(weeks=n) for n in range(45)], event_week=12, opening=date(2013, 4, 1),
    distance_m=30,
)
WINDOWS = {1: WINDOW}


def news_item(**overrides) -> dict:
    return {
        "store_id": 1, "published_at": "2013-02-27", "category": "local_business",
        "headline": "Shopfitters move into the empty unit", "summary": "The tenant hasn't been announced.",
        "synthetic": True, **overrides,
    }


COMPETITOR = news_item(
    published_at="2013-04-03", category="competitor", headline="New drugstore opens",
    summary="A rival chain opened nearby.", distance_m=30,
)


def test_valid_news_passes():
    assert validate_news([news_item(), COMPETITOR], WINDOWS) == []


@pytest.mark.parametrize(
    "bad, problem",
    [
        (news_item(_id="abc"), "remove _id"),
        (news_item(summary="Sales dropped 10% last week."), "mentions sales or percentages"),
        (news_item(headline="A drugstore is coming"), "gives the competitor away"),
        (news_item(published_at="2014-01-01"), "outside store 1's demo weeks"),
    ],
)
def test_news_problems_are_reported(bad, problem):
    errors = validate_news([bad, COMPETITOR], WINDOWS)
    assert any(problem in error for error in errors), errors


def test_competitor_item_must_be_unique_in_the_opening_week_at_the_real_distance():
    late = {**COMPETITOR, "published_at": "2013-04-10", "distance_m": 650}
    errors = validate_news([late], WINDOWS)
    assert any("demo week 13, not week 14" in error for error in errors), errors
    assert any("distance_m must match" in error for error in errors), errors
    assert validate_news([news_item()], WINDOWS) == ["news: store 1 needs exactly one competitor item, found 0"]


def test_weather_needs_exactly_one_document_per_demo_week():
    weather = [
        {"store_id": 1, "week_start": week.isoformat(), "avg_temp_c": 5.0, "rain_days": 2, "condition": "typical",
         "synthetic": True}
        for week in WINDOW.weeks
    ]
    assert validate_weather(weather, WINDOWS) == []

    errors = validate_weather([*weather[1:], {**weather[1], "week_start": "2013-01-15"}, weather[2]], WINDOWS)
    assert any("not the start of one of store 1's demo weeks" in error for error in errors), errors
    assert any("already has weather" in error for error in errors), errors
    assert any("missing 1 of its 45 demo weeks" in error for error in errors), errors


def test_upsert_documents_replaces_matching_records_without_deleting_collection():
    operations = []

    class Collection:
        def bulk_write(self, updates, *, ordered):
            operations.extend(updates)
            assert ordered is False
            return object()

    docs = [
        {"store_id": 1, "week_start": "2013-01-07", "avg_temp_c": 5},
        {"store_id": 1, "week_start": "2013-01-14", "avg_temp_c": 6},
    ]

    upsert_documents(Collection(), docs, ("store_id", "week_start"))

    assert [operation._filter for operation in operations] == [
        {"store_id": 1, "week_start": "2013-01-07"},
        {"store_id": 1, "week_start": "2013-01-14"},
    ]
    assert all(operation._upsert for operation in operations)
    assert [operation._doc for operation in operations] == docs


def test_validate_procedures_checks_tool_names_uniqueness_and_enabled():
    valid = [
        {
            "procedure_id": "demand_shift_review",
            "name": "Demand Shift Review",
            "description": "Review a store forecast shift.",
            "when_to_use": "Use on weekly reviews and alarms.",
            "tools": ["get_rules_agent_assessment", "get_sales_history"],
            "instructions": "Check assessment then sales.",
            "enabled": True,
        }
    ]
    assert validate_procedures(valid) == []

    bad_tool = [{**valid[0], "tools": ["not_a_real_tool"]}]
    assert any("invalid tools" in err for err in validate_procedures(bad_tool))

    disabled = [{**valid[0], "enabled": False}]
    assert any("at least one enabled procedure" in err for err in validate_procedures(disabled))

    duplicate = [valid[0], valid[0]]
    assert any("duplicate procedure_id" in err for err in validate_procedures(duplicate))
