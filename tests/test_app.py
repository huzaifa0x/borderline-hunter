import json
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app
from data import PLACES, PLACES_BY_SLUG


class DatasetTests(unittest.TestCase):
    def test_at_least_24_places(self):
        self.assertGreaterEqual(len(PLACES), 24)

    def test_place_integrity(self):
        slugs = [p["slug"] for p in PLACES]
        self.assertEqual(len(slugs), len(set(slugs)), "slugs must be unique")
        for place in PLACES:
            for field in ("slug", "name", "region", "anomaly",
                          "anomaly_short", "hook", "facts", "tags"):
                self.assertTrue(place.get(field), f"{place['slug']} missing {field}")
            self.assertEqual(len(place["facts"]), 3, place["slug"])
            self.assertIn("?", place["hook"], place["slug"])


class ScriptTests(unittest.TestCase):
    def test_script_complete_for_every_place(self):
        for place in PLACES:
            pack = app.generate_script(place)
            self.assertIn(place["name"], pack["script"])
            self.assertIn(place["hook"], pack["script"])
            for fact in place["facts"]:
                self.assertIn(fact, pack["script"])
            self.assertTrue(pack["title"].startswith("Kyun "))
            self.assertIn("🤯", pack["title"])
            self.assertGreaterEqual(len(pack["hashtags"]), 5)
            self.assertTrue(90 <= pack["word_count"] <= 220, pack["word_count"])
            self.assertTrue(40 <= pack["estimated_seconds"] <= 100)

    def test_caption_chunks_2_to_5_words(self):
        for place in PLACES:
            pack = app.generate_script(place)
            for chunk in pack["captions"] + pack["captions_en"]:
                self.assertTrue(1 <= len(chunk.split()) <= 5, chunk)
            self.assertTrue(pack["captions_en"], place["slug"])
            self.assertEqual(pack["title"].lower().count("kyun"), 1, pack["title"])

    def test_svg_palette_and_determinism(self):
        place = PLACES_BY_SLUG["lesotho"]
        svg = app.svg_map_card(place)
        self.assertEqual(svg, app.svg_map_card(place))
        for colour in ("#000000", "#ffffff", "#062a5e", "#22c55e", "#ef4444"):
            self.assertIn(colour, svg)
        self.assertIn("LESOTHO", svg)


class BoundaryScorerTests(unittest.TestCase):
    def test_boundary_change_scores_high(self):
        scored = app.score_change({
            "title": "Allow admin to withdraw above limit via proxy upgrade",
            "body": "Changes access control, oracle validation and mint permission.",
        })
        self.assertGreater(scored["score"], 25)
        for kw in ("admin", "withdraw", "proxy", "oracle"):
            self.assertIn(kw, scored["keywords"])
        self.assertGreater(len(scored["categories"]), 2)

    def test_docs_change_scores_zero(self):
        scored = app.score_change({"title": "Fix typo in README", "body": "docs"})
        self.assertEqual(scored["score"], 0)

    def test_checklist_mentions_dedupe_and_poc(self):
        top = app.score_change({"title": "onlyOwner can mint", "body": "auth"})
        text = " ".join(app.boundary_checklist(top)).lower()
        self.assertIn("dedupe", text)
        self.assertIn("poc", text)
        self.assertIn("unprivileged", text)


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "memory.json"
        self.memory = app.Memory(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def fake_fetcher(self, repo):
        return app.sample_changes(repo), "SAMPLE DATA — test"

    def test_no_repeat_until_exhausted_then_cycle_resets(self):
        seen = []
        day = date(2027, 1, 1)
        for i in range(len(PLACES)):
            report = app.build_report(
                "owner/repo", advance=True, today=day + timedelta(days=i),
                memory=self.memory, fetcher=self.fake_fetcher,
            )
            seen.append(report["place"]["slug"])
        self.assertEqual(len(seen), len(set(seen)))
        report = app.build_report(
            "owner/repo", advance=True, today=day + timedelta(days=99),
            memory=self.memory, fetcher=self.fake_fetcher,
        )
        self.assertEqual(report["cycle"], 2)
        self.assertEqual(report["place"]["slug"], PLACES[0]["slug"])

    def test_same_day_report_is_idempotent_and_streak_counts(self):
        day = date(2027, 2, 1)
        first = app.build_report("owner/repo", today=day, memory=self.memory,
                                 fetcher=self.fake_fetcher)
        again = app.build_report("owner/repo", today=day, memory=self.memory,
                                 fetcher=self.fake_fetcher)
        self.assertEqual(first["place"]["slug"], again["place"]["slug"])
        self.assertEqual(again["streak"]["count"], 1)
        nxt = app.build_report("owner/repo", advance=True,
                               today=day + timedelta(days=1),
                               memory=self.memory, fetcher=self.fake_fetcher)
        self.assertEqual(nxt["streak"]["count"], 2)
        self.assertNotEqual(nxt["place"]["slug"], first["place"]["slug"])

    def test_memory_persists_to_disk(self):
        app.build_report("owner/repo", today=date(2027, 3, 1),
                         memory=self.memory, fetcher=self.fake_fetcher)
        saved = json.loads(self.path.read_text())
        self.assertEqual(len(saved["used_places"]), 1)
        self.assertIn("owner/repo", saved["watched_repos"])
        reloaded = app.Memory(self.path)
        self.assertEqual(reloaded.data["used_places"], saved["used_places"])


class FallbackTests(unittest.TestCase):
    def test_sample_fallback_is_labelled_and_scored(self):
        changes = app.sample_changes("owner/repo")
        self.assertTrue(all("[SAMPLE]" in c["title"] for c in changes))
        flagged = sorted((app.score_change(c) for c in changes),
                         key=lambda c: c["score"], reverse=True)
        self.assertGreater(flagged[0]["score"], 0)
        self.assertEqual(flagged[-1]["score"], 0)

    def test_invalid_repo_falls_back_to_default(self):
        report = app.build_report(
            "not a repo!!", today=date(2027, 4, 1),
            memory=app.Memory(Path(tempfile.mkdtemp()) / "m.json"),
            fetcher=lambda repo: (app.sample_changes(repo), "SAMPLE DATA — test"),
        )
        self.assertEqual(report["repo"], app.DEFAULT_REPO)

    def test_model_polish_never_required(self):
        script, label = app.maybe_polish_script("x " * 100)
        self.assertIn("template", label)


if __name__ == "__main__":
    unittest.main()
