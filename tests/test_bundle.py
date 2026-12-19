#!/usr/bin/env python3
"""Offline tests for the n8n workflow, GitHub Action runner and published bundle."""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / "workflows" / "openlibrary-book-watch.json"
ACTOR_URL = "https://apify.com/benthepythondev/openlibrary-book-intelligence"
RUNNER_PATH = ROOT / "scripts" / "run_openlibrary_watch.py"


def load_runner():
    spec = importlib.util.spec_from_file_location("run_openlibrary_watch", RUNNER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class WorkflowBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = json.loads(WORKFLOW_PATH.read_text(encoding="utf-8"))
        cls.nodes = {node["name"]: node for node in cls.workflow["nodes"]}
        cls.runner = load_runner()
        cls.search = cls.runner.parse_searches("author:George Orwell", 5)[0]

    def test_workflow_shape(self):
        self.assertEqual(
            self.workflow["name"],
            "Monitor Open Library books and ratings with Slack and Sheets",
        )
        self.assertFalse(self.workflow["active"])
        self.assertEqual(self.workflow["settings"]["executionOrder"], "v1")
        expected = {
            "Weekly schedule",
            "Set watch settings",
            "Split watch searches",
            "Run Open Library Book Intelligence",
            "Detect work changes",
            "Send Slack digest",
            "Split book rows",
            "Append to Google Sheets",
        }
        self.assertTrue(expected.issubset(self.nodes))
        self.assertEqual(
            self.workflow["connections"]["Weekly schedule"]["main"][0][0]["node"],
            "Set watch settings",
        )
        self.assertEqual(
            self.workflow["connections"]["Set watch settings"]["main"][0][0]["node"],
            "Split watch searches",
        )
        self.assertEqual(
            self.workflow["connections"]["Split watch searches"]["main"][0][0]["node"],
            "Run Open Library Book Intelligence",
        )
        self.assertEqual(
            self.workflow["connections"]["Run Open Library Book Intelligence"]["main"][0][0]["node"],
            "Detect work changes",
        )
        targets = [
            row["node"]
            for row in self.workflow["connections"]["Detect work changes"]["main"][0]
        ]
        self.assertEqual(targets, ["Send Slack digest", "Split book rows"])
        self.assertEqual(
            self.workflow["connections"]["Split book rows"]["main"][0][0]["node"],
            "Append to Google Sheets",
        )

    def test_notes_and_no_embedded_credentials(self):
        notes = [node for node in self.workflow["nodes"] if node["type"] == "n8n-nodes-base.stickyNote"]
        self.assertGreaterEqual(len(notes), 5)
        all_text = json.dumps(self.workflow)
        self.assertIn(ACTOR_URL, all_text)
        self.assertNotIn('"credentials"', all_text)
        self.assertNotIn("apify_api_", all_text)
        self.assertIn("Authorization: Bearer YOUR_APIFY_TOKEN", all_text)
        for node in self.workflow["nodes"]:
            self.assertIn("position", node)
            self.assertIn("typeVersion", node)

    def test_set_node_matches_actor_inputs(self):
        assignments = {
            row["name"]: row
            for row in self.nodes["Set watch settings"]["parameters"]["assignments"]["assignments"]
        }
        expected = {
            "searches": "string",
            "maxResults": "number",
            "slackWebhookUrl": "string",
        }
        for name, value_type in expected.items():
            self.assertIn(name, assignments)
            self.assertEqual(assignments[name]["type"], value_type)
        self.assertIn("author:Ursula K. Le Guin", assignments["searches"]["value"])
        self.assertIn("subject:science fiction", assignments["searches"]["value"])

    def test_split_node_reads_settings(self):
        code = self.nodes["Split watch searches"]["parameters"]["jsCode"]
        for needle in (
            "Set watch settings",
            "searches",
            "maxResults",
            "slackWebhookUrl",
            "At most 20 searches",
            "searchType",
            "searchQuery",
            "publishYearStart",
            "publishYearEnd",
            "hasFulltext",
        ):
            self.assertIn(needle, code)

    def test_http_node_maps_inputs_to_actor(self):
        params = self.nodes["Run Open Library Book Intelligence"]["parameters"]
        self.assertEqual(
            params["url"],
            "https://api.apify.com/v2/actors/benthepythondev~openlibrary-book-intelligence/run-sync-get-dataset-items?timeout=300&format=json&clean=true",
        )
        self.assertEqual(params["method"], "POST")
        self.assertEqual(params["authentication"], "genericCredentialType")
        self.assertEqual(params["genericAuthType"], "httpHeaderAuth")
        self.assertEqual(params["body"], "={{ JSON.stringify($json.actorInput) }}")

    def test_code_node_harness(self):
        proc = subprocess.run(
            ["node", str(ROOT / "tests" / "workflow_code_harness.mjs")],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        self.assertIn("all checks passed", proc.stdout)

    def test_runner_parse_searches(self):
        payload = self.runner.build_input(
            searches=(
                "author:Ursula K. Le Guin; "
                "subject:science fiction|language=eng|from=2000|to=2026|hasFulltext=true\n"
                "author:Ursula K. Le Guin"
            ),
            max_results=7,
        )
        self.assertEqual(
            payload["requests"],
            [
                {"searchType": "author", "searchQuery": "Ursula K. Le Guin", "maxResults": 7},
                {
                    "searchType": "subject",
                    "searchQuery": "science fiction",
                    "maxResults": 7,
                    "language": "eng",
                    "publishYearStart": 2000,
                    "publishYearEnd": 2026,
                    "hasFulltext": True,
                },
            ],
        )
        self.assertEqual(
            payload["searches"][1]["watch_key"],
            "subject|science fiction|language=eng|from=2000|to=2026|hasFulltext=true",
        )
        for bad in (
            {"searches": "", "max_results": 10},
            {"searches": " ; \n ", "max_results": 10},
            {"searches": "author:", "max_results": 10},
            {"searches": "query:" + "a" * 201, "max_results": 10},
            {"searches": "author:a|from=999", "max_results": 10},
            {"searches": "author:a|from=2026|to=2000", "max_results": 10},
            {"searches": "author:a|sort=rating", "max_results": 10},
            {"searches": "author:a|hasFulltext=maybe", "max_results": 10},
            {"searches": "author:a|language", "max_results": 10},
            {"searches": "; ".join(f"query:book {i}" for i in range(21)), "max_results": 10},
            {"searches": "smith", "max_results": 0},
            {"searches": "smith", "max_results": 201},
            {"searches": "smith", "max_results": "many"},
        ):
            with self.assertRaises(ValueError):
                self.runner.build_input(**bad)

    def test_runner_parse_and_normalize(self):
        raw = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        rows = self.runner.parse_books(raw, self.search)
        self.assertEqual(len(rows), 5)
        self.assertEqual(rows[0]["title"], "Animal Farm")
        self.assertEqual(rows[0]["work_key"], "/works/OL1168007W")
        self.assertEqual(rows[0]["ratings_count"], 639)
        self.assertEqual(rows[0]["search"], "George Orwell")
        self.assertEqual(rows[0]["search_type"], "author")
        self.assertEqual(rows[0]["watch_key"], self.search["watch_key"])
        self.assertEqual(rows[0]["source"], "Open Library Book Intelligence")

        deduped = self.runner.parse_books(
            [
                {"key": "/works/OL1W", "title": "Low", "ratings_count": 1, "edition_count": 2},
                {"status": "no_results"},
                {"key": "/works/OL2W", "title": "High", "ratings_count": 500, "edition_count": 10},
                {"key": "/works/OL2W", "title": "Duplicate", "ratings_count": 1},
                {"title": "Missing key"},
            ],
            self.search,
        )
        self.assertEqual([row["title"] for row in deduped], ["High", "Low"])
        self.assertEqual(self.runner.parse_books({"data": deduped}), deduped)
        self.assertEqual(len(self.runner.parse_books(deduped[0])), 1)
        url_only = self.runner.parse_books(
            [{"open_library_url": "https://openlibrary.org/works/OL9W", "title": "URL only"}]
        )
        self.assertEqual(url_only[0]["work_key"], "/works/OL9W")
        self.assertEqual(url_only[0]["open_library_url"], "https://openlibrary.org/works/OL9W")

    def test_runner_detect_changes_and_digest(self):
        raw = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        rows = self.runner.parse_books(raw, self.search)
        at = "2026-12-19T10:00:00+00:00"
        changes, state = self.runner.detect_changes(rows, {}, observed_at=at)
        self.assertEqual(len(changes), 5)
        self.assertEqual(changes[0]["title"], "Animal Farm")
        self.assertEqual(changes[0]["change_type"], "new")
        self.assertEqual(changes[0]["first_seen"], at)
        key = "author|george orwell|language=|from=|to=|hasFulltext=false||/works/OL1168007W"
        self.assertEqual(state[key]["first_seen"], at)
        digest = self.runner.format_digest(changes)
        self.assertIn("Open Library book monitor: 5 new", digest)
        self.assertIn("1. Animal Farm by George Orwell (new)", digest)
        self.assertIn("author George Orwell | 1945 | 663 editions | 4.18 avg from 639 ratings | 1214 read", digest)
        self.assertIn("cover: https://covers.openlibrary.org/b/id/11261770-M.jpg", digest)
        self.assertIn(ACTOR_URL, digest)
        self.assertEqual(self.runner.format_digest([]), "Open Library book monitor: no changes")

        later = "2026-12-20T10:00:00+00:00"
        no_changes, state = self.runner.detect_changes(rows, state, observed_at=later)
        self.assertEqual(no_changes, [])
        self.assertEqual(state[key]["last_seen"], later)
        self.assertEqual(state[key]["first_seen"], at)

        rome1984 = next(row for row in rows if row["work_key"] == "/works/OL1168083W")
        grown = [
            {
                **row,
                "edition_count": 740,
                "ratings_average": 4.32,
                "ratings_count": 495,
                "want_to_read_count": 8000,
            }
            if row["work_key"] == "/works/OL1168083W"
            else row
            for row in rows
        ]
        changes, state = self.runner.detect_changes(grown, state, observed_at="2026-12-21T10:00:00+00:00")
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["change_type"], "updated")
        self.assertEqual(
            changes[0]["changed_fields"],
            ["edition_count", "ratings_average", "ratings_count", "want_to_read_count"],
        )
        self.assertEqual(changes[0]["edition_delta"], 3)
        self.assertEqual(changes[0]["ratings_count_delta"], 14)
        self.assertEqual(changes[0]["want_to_read_delta"], 76)
        self.assertEqual(changes[0]["previous"]["edition_count"], 737)
        self.assertEqual(changes[0]["previous"]["ratings_count"], 481)
        self.assertEqual(changes[0]["previous"]["want_to_read_count"], 7924)
        self.assertEqual(rome1984["edition_count"], 737)
        digest = self.runner.format_digest(changes)
        self.assertIn("Open Library book monitor: 1 updated", digest)
        self.assertIn(
            "1984 by George Orwell (updated: edition_count 737 -> 740; rating 4.31 from 481 -> 4.32 from 495; want_to_read 7924 -> 8000)",
            digest,
        )

        flagged = [
            {
                **row,
                "has_fulltext": False,
                "public_scan": True,
                "subjects": ["futurology", "censorship", "surveillance"],
            }
            if row["work_key"] == "/works/OL1168083W"
            else row
            for row in grown
        ]
        changes, state = self.runner.detect_changes(flagged, state, observed_at="2026-12-22T10:00:00+00:00")
        self.assertEqual(changes[0]["changed_fields"], ["has_fulltext", "public_scan", "subjects"])
        self.assertEqual(changes[0]["previous"]["has_fulltext"], True)
        self.assertIn("has_fulltext true -> false", self.runner.format_digest(changes))

        duplicate_changes, _ = self.runner.detect_changes([rows[0], rows[0]], {}, observed_at=at)
        self.assertEqual(len(duplicate_changes), 1)
        self.assertEqual(self.runner.detect_changes([{"status": "no_results"}], {})[0], [])
        self.assertEqual(self.runner.detect_changes([{"title": "No key"}], {})[0], [])

        stale_state = {
            **state,
            "old||/works/OL1W": {
                "work_key": "/works/OL1W",
                "title": "Old",
                "last_seen": "2026-01-01T00:00:00+00:00",
            },
        }
        _, pruned = self.runner.detect_changes(rows, stale_state, observed_at="2026-06-01T10:00:00+00:00")
        self.assertNotIn("old||/works/OL1W", pruned)

    def test_cli_dry_run(self):
        proc = subprocess.run(
            [
                sys.executable, str(RUNNER_PATH), "--dry-run",
                "--searches", "author:George Orwell; subject:dystopia|language=eng|from=1940",
                "--max-results", "15",
            ],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(
            data["requests"],
            [
                {"searchType": "author", "searchQuery": "George Orwell", "maxResults": 15},
                {
                    "searchType": "subject",
                    "searchQuery": "dystopia",
                    "maxResults": 15,
                    "language": "eng",
                    "publishYearStart": 1940,
                },
            ],
        )
        self.assertEqual(
            data["watch_keys"],
            [
                "author|george orwell|language=|from=|to=|hasFulltext=false",
                "subject|dystopia|language=eng|from=1940|to=|hasFulltext=false",
            ],
        )

    def _serve(self, handler_cls):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_cls)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server

    def test_cli_against_mock_apify_endpoint(self):
        captured = []
        source_rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                captured.append({
                    "path": self.path,
                    "auth": self.headers.get("Authorization"),
                    "probe": self.headers.get("X-IE-Probe"),
                    "body": body,
                })
                rows = source_rows[: body.get("maxResults", 2)]
                payload = json.dumps(rows).encode("utf-8")
                self.send_response(201)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out_path = pathlib.Path(tmp) / "books.json"
                digest_path = pathlib.Path(tmp) / "digest.txt"
                gh_path = pathlib.Path(tmp) / "github-output.txt"
                state_path = pathlib.Path(tmp) / "state.json"
                env = {k: v for k, v in os.environ.items() if k != "APIFY_TOKEN"}
                base_args = [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                    "--searches", "author:George Orwell; subject:dystopia",
                    "--max-results", "2",
                    "--state-file", str(state_path),
                    "--digest-output", str(digest_path),
                    "--probe",
                ]
                proc = subprocess.run(
                    base_args + ["--output", str(out_path), "--github-output", str(gh_path)],
                    cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual(len(captured), 2)
                self.assertEqual(captured[0]["auth"], "Bearer test-token")
                self.assertEqual(captured[0]["probe"], "1")
                self.assertIn("timeout=300", captured[0]["path"])
                self.assertEqual(
                    captured[0]["body"],
                    {"searchType": "author", "searchQuery": "George Orwell", "maxResults": 2},
                )
                self.assertEqual(
                    captured[1]["body"],
                    {"searchType": "subject", "searchQuery": "dystopia", "maxResults": 2},
                )
                written = json.loads(out_path.read_text(encoding="utf-8"))
                self.assertEqual(len(written), 4)
                self.assertEqual({row["search"] for row in written}, {"George Orwell", "dystopia"})
                self.assertEqual(written[0]["title"], "Animal Farm")
                self.assertEqual(written[0]["work_key"], "/works/OL1168007W")
                self.assertTrue(digest_path.read_text(encoding="utf-8").startswith("Open Library book monitor: 4 new"))
                gh_text = gh_path.read_text(encoding="utf-8")
                self.assertIn("count=4", gh_text)
                self.assertIn("new_count=4", gh_text)
                self.assertIn("updated_count=0", gh_text)
                self.assertIn("OPENLIBRARY_EOF", gh_text)
                self.assertIn("digest_path=", gh_text)
                state = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(len(state), 4)

                gh_path2 = pathlib.Path(tmp) / "github-output-2.txt"
                out_path2 = pathlib.Path(tmp) / "books-2.json"
                proc = subprocess.run(
                    base_args + ["--output", str(out_path2), "--github-output", str(gh_path2)],
                    cwd=ROOT, text=True, capture_output=True, timeout=60, env=env,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("Open Library book monitor: no changes", proc.stdout)
                gh_text2 = gh_path2.read_text(encoding="utf-8")
                self.assertIn("count=0", gh_text2)
                self.assertEqual(len(json.loads(state_path.read_text(encoding="utf-8"))), 4)
        finally:
            server.shutdown()
            server.server_close()

    def test_cli_reports_http_failure(self):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = b'{"error":{"message":"actor failed"}}'
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def log_message(self, *args):
                pass

        server = self._serve(Handler)
        try:
            proc = subprocess.run(
                [
                    sys.executable, str(RUNNER_PATH),
                    "--token", "test-token",
                    "--endpoint", f"http://127.0.0.1:{server.server_port}/run-sync-get-dataset-items",
                ],
                cwd=ROOT, text=True, capture_output=True, timeout=60,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("HTTP 500", proc.stderr)
        finally:
            server.shutdown()
            server.server_close()

    def test_committed_real_run_and_snapshot(self):
        rows = json.loads((ROOT / "examples" / "real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(len(rows), 5)
        required = {
            "key", "title", "author", "authors", "first_publish_year", "edition_count",
            "has_fulltext", "cover_url_medium", "ratings_average", "ratings_count",
            "open_library_url", "extracted_at",
        }
        for row in rows:
            self.assertTrue(required.issubset(row), required - set(row))
            self.assertNotEqual(row.get("status"), "no_results")
        self.assertEqual(rows[0]["key"], "/works/OL1168083W")
        self.assertEqual(rows[0]["title"], "1984")
        self.assertEqual(rows[0]["author"], "George Orwell")
        self.assertGreater(rows[0]["edition_count"], 0)
        input_example = json.loads((ROOT / "examples" / "input-real-run.json").read_text(encoding="utf-8"))
        self.assertEqual(
            input_example,
            {"searchType": "author", "searchQuery": "George Orwell", "maxResults": 5},
        )
        snapshot = json.loads((ROOT / "data" / "actor.json").read_text(encoding="utf-8"))
        self.assertEqual(snapshot["actor"], "benthepythondev/openlibrary-book-intelligence")
        self.assertEqual(snapshot["actor_id"], "zdp1brg3BH23fWyqM")
        self.assertEqual(snapshot["store_url"], ACTOR_URL)
        prices = {event["event"]: event["price_usd"] for event in snapshot["pricing_events"]}
        self.assertIn("apify-default-dataset-item", prices)
        self.assertGreater(prices["apify-default-dataset-item"], 0)

    def test_docs_and_metadata(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("n8n", readme)
        self.assertIn(ACTOR_URL, readme)
        self.assertIn("Import from File", readme)
        self.assertIn("Authorization: Bearer", readme)
        self.assertIn("GitHub Action", readme)
        self.assertIn("FAQ", readme)
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("n8n", llms)
        self.assertIn(ACTOR_URL, llms)
        action = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertIn("using: composite", action)
        self.assertIn("apify_token", action)
        self.assertIn("github.action_path", action)
        self.assertIn("state_file", action)
        self.assertIn("output_path", action)
        self.assertIn("digest_path", action)
        listing = (ROOT / "docs" / "listing-research.md").read_text(encoding="utf-8")
        for heading in ("# Listing research:", "## Search terms", "## Rivals", "## Applied", "## Feature baseline", "## AI search"):
            self.assertIn(heading, listing)
        launch = (ROOT / "docs" / "launch-plan.md").read_text(encoding="utf-8")
        for heading in ("# Launch week:", "## Day 1", "## Day 2-3", "## Day 4-7", "## Measure"):
            self.assertIn(heading, launch)
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "tests" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for bad in ("github.io", "stripe.com", "gumroad.com", "rapidapi.com", "paypal.com", "lemonsqueezy", "apify_api_"):
                self.assertNotIn(bad, text.lower(), f"{bad} in {path.relative_to(ROOT)}")
            if path.suffix != ".json":
                self.assertNotIn("\u2014", text, f"em dash in {path.relative_to(ROOT)}")
                self.assertNotIn("\u2013", text, f"en dash in {path.relative_to(ROOT)}")


if __name__ == "__main__":
    unittest.main()
