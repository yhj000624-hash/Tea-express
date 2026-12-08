import json
import unittest
from copy import deepcopy
from types import SimpleNamespace

from .agent import apply_quality_checks


class QualityQuotesTests(unittest.TestCase):
    def make_context(self):
        identity = "Test Tea is in Insadong."
        experience = "At Test Tea, staff explain tea brewing to visitors."
        content = identity + "\n" + experience

        candidate = {
            "candidate_id": "place_001",
            "name": "Test Tea",
            "address": None,
            "evidence": [],
            "collection_status": "pending",
        }

        audit = {
            "checks": [{
                "candidate_id": "place_001",
                "source_id": "source_001",
                "place_match": "matched",
                "region_match": "matched",
                "quote": identity,
                "location_quote": identity,
                "published_on": None,
                "date_quote": None,
                "reason": "The source identifies the place and region.",
                "opening_hours": None,
                "evidence_quotes": [experience, experience],
            }],
        }

        state = {
            "input_candidates": json.dumps({
                "candidates": [candidate],
            }),
            "quality_input": json.dumps({
                "candidates": [{
                    "candidate_id": "place_001",
                    "sources": [{
                        "source_id": "source_001",
                        "source_url": "https://example.com/tea",
                        "content": content,
                    }],
                }],
            }),
            "audit": json.dumps(audit),
        }

        return SimpleNamespace(state=state), audit, content

    def apply(self, ctx):
        apply_quality_checks(
            ctx,
            input_key="input_candidates",
            output_key="checked_candidates",
            audit_key="audit",
        )
        return json.loads(
            ctx.state["checked_candidates"]
        )["candidates"][0]

    def test_multiple_quotes_preserved(self):
        ctx, _, content = self.make_context()
        original = deepcopy(ctx.state["input_candidates"])

        candidate = self.apply(ctx)
        quotes = [item["quote"] for item in candidate["evidence"]]

        self.assertEqual(quotes, content.splitlines())
        self.assertEqual(
            candidate["raw_sources"][0]["content"], content
        )
        self.assertEqual(ctx.state["input_candidates"], original)

    
    def test_invented_quote_blocked(self):
        ctx, audit, _ = self.make_context()
        audit["checks"][0]["evidence_quotes"] = ["Invented claim"]
        ctx.state["audit"] = json.dumps(audit)

        candidate = self.apply(ctx)

        quotes = [
            item["quote"]
            for item in candidate["evidence"]
        ]

        self.assertNotIn("Invented claim", quotes)
        self.assertEqual(
            quotes,
            ["Test Tea is in Insadong."]
        )


   
    def test_exclude_policy_preserves_rejected_source(self):
        ctx, audit, content = self.make_context()

        audit["checks"][0]["quote"] = "Invented identity"
        ctx.state["audit"] = json.dumps(audit)
        ctx.state["invalid_quote_policy"] = "exclude"

        candidate = self.apply(ctx)

        self.assertEqual(candidate["evidence"], [])

        self.assertEqual(
            candidate["quality_checks"][0]["validation_status"],
            "rejected",
        )

        self.assertEqual(
            candidate["raw_sources"][0]["content"],
            content
        )


    def test_unconfirmed_region_blocks_all_quotes(self):
        ctx, audit, _ = self.make_context()
        audit["checks"][0]["region_match"] = "unknown"
        audit["checks"][0]["location_quote"] = None
        ctx.state["audit"] = json.dumps(audit)

        self.assertEqual(self.apply(ctx)["evidence"], [])

    def test_old_output_still_loads(self):
        ctx, audit, _ = self.make_context()
        del audit["checks"][0]["evidence_quotes"]
        ctx.state["audit"] = json.dumps(audit)

        self.assertEqual(len(self.apply(ctx)["evidence"]), 1)


if __name__ == "__main__":
    unittest.main()