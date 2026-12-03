"""ADR 0002: the true model stays hidden from the warehouse, Metric layer and dashboard.

The warehouse file is what the Analytics agent connects to. From Chapter 5 on it holds the base tables and the
Metric layer (views, catalogue, development factors, hurricane loading), ADR 0005: the agent reads the governed
metrics, but still nothing that traces the true model.
"""

import duckdb
import pytest

from compass import metrics, warehouse

TRACES = ("hurricane", "truth", "true_model", "drift", "region_frequency", "destination_effect")
# The hurricane loading is an Expert-judgment assumption of the Metric layer (ADR 0005), not the true event: the
# agent may read it there, and in the metric catalogue that describes it, but nowhere else.
LOADING = {"metric_hurricane_loading", "metric_experience_loaded", "metric_definitions"}


@pytest.fixture
def plain_con(full_warehouse):
    """The warehouse file opened plainly, the way the agent's DuckDB connection sees it."""
    con = duckdb.connect(str(full_warehouse), read_only=True)
    yield con
    con.close()


def test_the_warehouse_file_holds_the_base_tables_and_the_metric_layer(plain_con, full_warehouse):
    relations = dict(plain_con.sql("SELECT table_name, table_type FROM information_schema.tables").fetchall())
    assert {t: "BASE TABLE" for t in warehouse.TABLES}.items() <= relations.items()
    assert {"metric_policies", "metric_experience", "metric_development_factors",
            "metric_hurricane_loading"} <= relations.keys()

    query = ("SELECT underwriting_year, round(sum(commercial_premium * earned_share), 2) FROM metric_policies "
             "GROUP BY 1 ORDER BY 1")
    with metrics.connect(full_warehouse) as layered:
        assert plain_con.sql(query).fetchall() == layered.sql(query).fetchall()


def test_no_name_or_value_in_the_warehouse_file_traces_the_true_model_or_the_hurricane_outside_its_loading(plain_con):
    def traces(table):
        return [w for w in TRACES if not (w == "hurricane" and table in LOADING)]

    columns = plain_con.sql(
        "SELECT table_name, column_name, data_type FROM information_schema.columns").fetchall()
    assert not [(table, column) for table, column, _ in columns
                if any(word in n.lower() for n in (table, column) for word in traces(table))]

    for table, column, data_type in columns:
        if data_type == "VARCHAR":
            hits = plain_con.sql(
                f"SELECT count(*) FROM {table} WHERE " + " OR ".join(
                    f"lower({column}) LIKE '%{word}%'" for word in traces(table))).fetchone()[0]
            assert hits == 0, (table, column)


def test_the_only_model_stored_is_the_pricing_basis_without_the_destination_effect(plain_con):
    from compass.generator.pricing import PRICING_GLM_2025, coefficients_frame

    def ordered(frame):
        return frame.sort_values(["component", "term"]).reset_index(drop=True)

    stored = plain_con.sql("SELECT model, component, term, coefficient FROM pricing_coefficients").df()
    assert ordered(stored).equals(ordered(coefficients_frame(PRICING_GLM_2025)))
    assert not stored.term.str.contains("caribbean|gulf|region|destination").any()
