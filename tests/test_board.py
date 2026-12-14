import json
import unittest

from src.board import agree, build
from src.contract import require
from src.grafana import check as check_grafana
from src.hyperdx import check as check_hyperdx
from src.questions import QUESTIONS, select_sql


class ContractTest(unittest.TestCase):
    def test_accepts_an_ordinary_service_name(self):
        self.assertEqual(require("checkout"), "checkout")
        self.assertEqual(require("checkout-api.v2"), "checkout-api.v2")

    def test_rejects_names_that_would_change_the_filter(self):
        for name in ("", "check out", "a' OR '1", "checkout*", ".checkout", "checkout."):
            with self.assertRaises(ValueError):
                require(name)


class QuestionTest(unittest.TestCase):
    def test_four_questions_in_order(self):
        self.assertEqual(
            [q["id"] for q in QUESTIONS],
            ["health", "errors", "latency", "changed"],
        )

    def test_sql_keeps_the_filter_and_the_table(self):
        sql = select_sql(QUESTIONS[1], "checkout")
        self.assertIn("FROM otel_logs", sql)
        self.assertIn("SeverityText IN ('ERROR', 'FATAL')", sql)
        self.assertIn("ResourceAttributes['service.name'] = 'checkout'", sql)
        self.assertIn("$__timeFilter(Timestamp)", sql)

    def test_latency_is_a_p99_of_spans(self):
        sql = select_sql(QUESTIONS[2], "checkout")
        self.assertIn("quantile(0.99)(Duration)", sql)
        self.assertIn("FROM otel_traces", sql)
        self.assertIn("SpanName AS series", sql)


class BoardTest(unittest.TestCase):
    def test_both_documents_ask_the_same_questions(self):
        built = build("checkout")
        hyperdx, grafana = built["hyperdx"], built["grafana"]
        self.assertEqual(
            [c["name"] for c in hyperdx["charts"]],
            [p["title"] for p in grafana["panels"]],
        )
        self.assertEqual(hyperdx["query"], "service.name:checkout")
        self.assertTrue(agree(hyperdx, grafana, "checkout"))

    def test_each_document_passes_its_own_schema_check(self):
        built = build("checkout")
        check_hyperdx(built["hyperdx"])
        check_grafana(built["grafana"])

    def test_hyperdx_filters_are_search_not_sql(self):
        built = build("checkout")
        by_id = {c["id"]: c for c in built["hyperdx"]["charts"]}
        self.assertEqual(by_id["errors"]["series"][0]["where"], "level:ERROR OR level:FATAL")
        self.assertEqual(by_id["changed"]["series"][0]["where"], "level:error")
        for chart in built["hyperdx"]["charts"]:
            self.assertNotIn("SELECT", chart["series"][0]["where"])
            self.assertNotIn("IN (", chart["series"][0]["where"])

    def test_a_renamed_chart_is_rejected(self):
        built = build("checkout")
        built["hyperdx"]["charts"][0]["name"] = "Something else"
        with self.assertRaises(ValueError):
            agree(built["hyperdx"], built["grafana"], "checkout")

    def test_a_panel_that_drops_the_service_is_rejected(self):
        built = build("checkout")
        sql = built["grafana"]["panels"][0]["targets"][0]
        sql["rawSql"] = sql["rawSql"].replace("'checkout'", "'other'")
        with self.assertRaises(ValueError):
            agree(built["hyperdx"], built["grafana"], "checkout")

    def test_documents_round_trip_through_json(self):
        built = build("payments-api")
        for kind in ("hyperdx", "grafana"):
            again = json.loads(json.dumps(built[kind]))
            self.assertEqual(again, built[kind])


if __name__ == "__main__":
    unittest.main()
