import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.agent import resolve
from backend.answers import money, render
from backend.config import MODELS, Settings
from backend.evaluate import f, q
from backend.limits import Ledger
from backend.main import create_app
from backend.provider import Google, Mock
from backend.query import Presentation, Query, parse_plan


class Reliability(unittest.TestCase):
    def sdk(self):
        provider = Google(Settings(live=True))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        t = [0.0]

        def advance(s):
            t[0] += s

        provider.ledger = Ledger(root / "state.json", lambda: t[0], advance)
        self.enterContext(patch("backend.provider.read_key", return_value="fixture"))
        client = self.enterContext(patch("google.genai.Client"))
        method = client.return_value.__enter__.return_value.models.generate_content
        method.return_value.usage_metadata = None
        method.return_value.candidates = []
        return method, self.enterContext(
            TestClient(create_app(provider.settings, provider))
        )

    def test_configs_and_versions(self):
        method, c = self.sdk()
        for model in MODELS:
            method.return_value.text = json.dumps(
                {
                    "outcome": "query",
                    "query": q("orders", "all", f("creation_year_month", "2014-06")),
                }
            )
            method.return_value.model_version = model + "-v1"
            r = c.post(
                "/api/chat", json={"model": model, "question": "June 2014 orders?"}
            ).json()
            self.assertEqual(r["metadata"]["response_model"], model + "-v1")
            self.assertEqual(r["metadata"]["attempts"], 1)
            self.assertEqual(
                r["answer"],
                "California recorded 10,222 distinct purchase orders in June 2014.",
            )
            self.assertIn("Damaged", r["notes"][0])
            cfg = method.call_args.kwargs["config"]
            self.assertEqual(cfg.max_output_tokens, 768 if model == MODELS[0] else 2048)
            self.assertEqual(cfg.thinking_config is None, model != MODELS[0])
            self.assertEqual(cfg.response_mime_type, "application/json")

    def test_truncated_no_retry(self):
        for model in MODELS[1:]:
            method, c = self.sdk()
            method.return_value.text = ""
            method.return_value.candidates = [
                SimpleNamespace(finish_reason=SimpleNamespace(value="MAX_TOKENS"))
            ]
            r = c.post("/api/chat", json={"model": model, "question": "Orders?"})
            self.assertEqual(r.status_code, 422)
            self.assertEqual(r.json()["status"], "output_truncated")
            self.assertEqual(
                r.headers["x-request-id"], r.json()["diagnostic"]["request_id"]
            )
            method.assert_called_once()

    def test_invalid_and_recovery(self):
        method, c = self.sdk()
        method.return_value.text = json.dumps(
            {
                "outcome": "query",
                "query": q("orders", "all", f("creation_year_month", "2014-06")),
            }
        )
        cid = c.post("/api/chat", json={"question": "June 2014 orders?"}).json()[
            "conversation_id"
        ]
        for text, category in [
            ("private", "invalid_json"),
            ('{"outcome":"query","query":{"metric":"private"}}', "metric"),
        ]:
            method.return_value.text = text
            r = c.post(
                "/api/chat", json={"conversation_id": cid, "question": "spending?"}
            )
            self.assertNotIn("private", r.text)
            self.assertEqual(r.json()["diagnostic"]["validation"], category)
            self.assertEqual(r.json()["diagnostic"]["attempts"], 2)
        r = c.post(
            "/api/chat",
            json={
                "question": "What about 2015?",
                "conversation_id": cid,
                "model": MODELS[2],
            },
        ).json()
        self.assertEqual(r["metadata"]["provider_calls"], 0)
        self.assertIn("9,064 distinct purchase orders in June 2015", r["answer"])

    def test_clarify(self):
        with TestClient(create_app(Settings(), Mock())) as c:
            for choice, count in [
                ("Calender year.", "66,541"),
                ("Fiscal year.", "68,749"),
            ]:
                a = c.post(
                    "/api/chat",
                    json={"question": "How many purchase orders were created in 2013?"},
                ).json()
                self.assertEqual(a["status"], "clarify")
                cid = a["conversation_id"]
                b = c.post(
                    "/api/chat", json={"question": choice, "conversation_id": cid}
                ).json()
                self.assertIn(count, b["answer"])
                self.assertFalse(
                    c.app.state.store.snapshot(cid)["has_pending_clarification"]
                )

    def test_formats(self):
        self.assertEqual(money("-123456789012345.67"), "-$123,456,789,012,345.67")
        for filters in [
            [f("creation_year", "2014"), f("creation_month", "6")],
            [
                f("creation_date", "2014-06-01", "gte"),
                f("creation_date", "2014-07-01", "lt"),
            ],
            [f("creation_year_month", "2014-06")],
        ]:
            query, _ = resolve(
                "Wat about 2015?",
                {"last_query": q("orders", "all", *filters, f("calcard", "true"))},
            )
            self.assertEqual(query.filters[-1].field, "calcard")
            answer = render(query, [{"orders": 1}], Presentation(style="statement"))
            self.assertIn("1 distinct purchase order in June 2015", answer)
        self.assertEqual(
            parse_plan(
                json.dumps(
                    {
                        "outcome": "query",
                        "query": q("orders", "all", f("creation_year", 2014)),
                    }
                )
            )
            .query.filters[0]
            .values,
            ["2014"],
        )
        for item in [
            f("creation_year", True),
            f("creation_month", "13"),
            f("fiscal_year", "2014-2016"),
        ]:
            with self.assertRaises(ValueError):
                Query(**q("orders", "all", item))

    def test_two_group_comparison(self):
        query = Query(
            metric="summary",
            by="acquisition_type",
            filters=[
                f("fiscal_year", "2013-2014"),
                f("acquisition_type", ["Services", "Goods"], "in"),
            ],
        )
        answer = render(
            query,
            [
                {"acquisition_type": "Services", "orders": 1, "net": "500.01"},
                {"acquisition_type": "Goods", "orders": 2, "net": "-2.35"},
            ],
            Presentation(style="comparison"),
        )
        self.assertEqual(
            answer,
            "Services recorded $500.01 across 1 distinct order in FY 2013-2014. Goods recorded -$2.35 across 2 distinct orders.",
        )
