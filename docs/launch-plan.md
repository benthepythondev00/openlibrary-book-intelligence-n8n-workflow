# Launch week: Open Library Book Watch with n8n, Slack and Google Sheets (github)

Date: 2026-12-19

## Day 1

- Engine job publishes `benthepythondev00/openlibrary-book-intelligence-n8n-workflow`, pushes the verified bundle, creates the `v1.0.0` release for the GitHub Action, reads back the raw README, workflow JSON, `action.yml`, runner, examples and docs, and records the verified route through the job callback.
- Engine job adds repository topics for `n8n`, `n8n-workflow`, `openlibrary`, `open-library`, `books`, `isbn`, `book-metadata`, `apify`, `github-actions`, `slack`, `google-sheets` and `workflow-automation`.

## Day 2-3

- Engine job reads GitHub repository traffic (views, clones), stars, forks and release downloads for `openlibrary-book-intelligence-n8n-workflow`.
- Draft for Ben only: one short factual reply in an n8n community, r/n8n or Open Library developer thread where someone asks how to monitor authors, subjects or new book releases over time, disclosing authorship and linking the repository. No unsolicited posts and no n8n template submission, since n8n template submissions are skipped per Ben 2026-10-06.
- Engine job watches Apify Actor runs for `openlibrary-book-intelligence` and refreshes the real-run example and README run date after later successful runs.

## Day 4-7

- Engine job compares the Apify Actor run count for `openlibrary-book-intelligence` with the day 1 baseline (321 total runs on 2026-12-19) to check for referral runs.
- Engine job refreshes `data/actor.json` if Apify pricing or metadata drifts.
- Engine job answers any GitHub issue with setup problems and fixes the workflow JSON if a real import error is reported.

## Measure

- GitHub repository views: at least 50 by day 7
- GitHub clones and release downloads: at least 10 by day 7
- New Apify runs for `openlibrary-book-intelligence`: at least 1 attributable to the repository by day 7
- Workflow import or CLI failures reported: 0 unresolved by day 7
