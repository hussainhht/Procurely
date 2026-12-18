import itertools
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.config import MODELS, Failure, Settings
from backend.limits import Ledger
from backend.main import create_app
from backend.provider import Google


class Limits(unittest.TestCase):
    def setUp(self):
        self.path = (
            Path(self.enterContext(tempfile.TemporaryDirectory())) / "ledger.json"
        )
        self.now = 1000

        def sleep(delay):
            self.now += delay

        self.ledger = Ledger(self.path, lambda: self.now, sleep)

    def attempt(self, model=MODELS[0]):
        return self.ledger.attempt(model, "", "", {"title": "Plan"}, False, 0)

    def test_global_limit(self):
        for i in range(5):
            self.ledger.question()
        with self.assertRaisesRegex(Failure, "rate_limit"):
            self.ledger.question()
        for m in [MODELS[0]] * 48 + [MODELS[1]] * 6 + [MODELS[2]] * 6:
            with self.attempt(m) as row:
                row["usage"] = {"total": 200}
                with self.assertRaisesRegex(Failure, "rate_limit"):
                    Ledger(self.path).question()
        starts = [c["start"] for c in json.loads(self.path.read_text())["calls"]]
        self.assertTrue(all(y - x >= 13 for x, y in itertools.pairwise(starts)))
        with self.assertRaisesRegex(Failure, "budget_exhausted"), self.attempt():
            self.fail()

    def test_failed_and_unknown(self):
        with self.assertRaises(RuntimeError), self.attempt():
            raise RuntimeError("private")
        with self.attempt(MODELS[2]) as entry:
            self.assertEqual(entry["attempt"], 2)
            self.assertGreaterEqual(entry["wait_ms"], 13000)
            entry["usage"] = {"total": 79000}
        with self.assertRaisesRegex(Failure, "budget_exhausted"), self.attempt():
            self.fail()
        self.assertNotIn("private", self.path.read_text())

    def test_month_bounds(self):
        from datetime import datetime

        from backend.query import Filter

        for month, start, end in [
            ("2014-06", datetime(2014, 6, 1), datetime(2014, 7, 1)),
            ("2013-12", datetime(2013, 12, 1), datetime(2014, 1, 1)),
        ]:
            clause = Filter(
                field="creation_year_month", op="eq", values=[month]
            ).clause()
            self.assertEqual(clause, {"creation_date": {"$gte": start, "$lt": end}})

    def test_model_cap(self):
        for i in range(6):
            with self.attempt(MODELS[1]):
                pass
        with (
            self.assertRaisesRegex(Failure, "budget_exhausted"),
            self.attempt(MODELS[1]),
        ):
            self.fail()

    def test_google_path_without_network(self):
        settings = Settings(live=True)
        provider = Google(settings)
        provider.ledger = self.ledger
        with (
            patch("backend.provider.read_key", return_value="fixture"),
            patch("google.genai.Client") as sdk,
            TestClient(create_app(settings, provider)) as c,
        ):
            method = sdk.return_value.__enter__.return_value.models.generate_content
            method.return_value.text = '{"outcome":"query","query":{"metric":"orders","filters":[{"field":"creation_year_month","op":"eq","values":["2014-06"]}]}}'
            method.return_value.usage_metadata = None
            r = c.post("/api/chat", json={"question": "June 2014 orders?"}).json()
            self.assertIn("10,222", r["answer"])
            self.assertEqual(r["metadata"]["usage"], [None])
            method.assert_called_once()
            self.assertNotIn("10222", method.call_args.kwargs["contents"])
            self.assertEqual(
                sdk.call_args.kwargs["http_options"].retry_options.attempts, 1
            )
            self.assertEqual(
                c.post("/api/chat", json={"question": "shipping costs?"}).json()[
                    "status"
                ],
                "unsupported",
            )
            method.assert_called_once()

    def test_offline_followup_and_held_out_controls(self):
        from backend.evaluate import f, q

        settings = Settings(live=True)
        provider = Google(settings)
        provider.ledger = self.ledger
        with (
            patch("backend.provider.read_key", return_value="fixture"),
            patch("google.genai.Client") as sdk,
            TestClient(create_app(settings, provider)) as client,
        ):
            method = sdk.return_value.__enter__.return_value.models.generate_content
            method.return_value.usage_metadata = None

            def send(question, query, cid=None):
                method.return_value.text = json.dumps(
                    {"outcome": "query", "query": query}
                )
                response = client.post(
                    "/api/chat", json={"question": question, "conversation_id": cid}
                )
                self.assertEqual(response.status_code, 200)
                return response.json()

            first = send(
                "Orders in calendar 2014?",
                q("orders", "all", f("creation_year", "2014")),
            )
            second = send(
                "What about 2013?",
                q("orders", "all", f("creation_year", "2013")),
                first["conversation_id"],
            )
            self.assertEqual(second["data"], [{"orders": 66541}])
            context = json.loads(method.call_args.kwargs["contents"])["context"]
            self.assertEqual(context["last_query"], first["query"])
            self.assertNotIn("70510", method.call_args.kwargs["contents"])
            zero = send(
                "Count zero-dollar line items created in calendar year 2013.",
                q(
                    "lines",
                    "all",
                    f("creation_year", "2013"),
                    f("is_zero_dollar", "true"),
                ),
            )
            self.assertFalse(zero["metadata"]["context_used"])
            self.assertEqual(zero["data"], [{"lines": 2491}])
            missing = send(
                "What net amount was recorded on purchase order 4500236642 for Correctional Health Care Services?",
                q(
                    "net",
                    "all",
                    f("department_name", "Correctional Health Care Services"),
                    f("purchase_order_number", "4500236642"),
                ),
            )
            self.assertEqual(missing["data"], [{"net": None}])
            self.assertIn("unavailable", missing["answer"])
            self.assertEqual(method.call_count, 4)
