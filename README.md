# Open Library Book Watch with n8n, Slack and Google Sheets

This repository contains an importable **n8n workflow** and a matching **GitHub Action** that run the [Open Library Book Intelligence](https://apify.com/benthepythondev/openlibrary-book-intelligence) Apify Actor on a schedule for one or more saved searches, compare each book work with the previous run, and send new books plus edition count, rating, reader count, cover and full-text changes to Slack with optional Google Sheets rows. It is built for librarians, publishers, booksellers, reading list curators, researchers and book app developers who watch an author, subject or ISBN list on Open Library.

The workflow needs one Apify API token and n8n workflow static data. It needs no Open Library account, API key, database, LLM key or separate scraping code. The Actor reads the public Open Library search API, a project of the Internet Archive, without a login or cookie.

## What is in this repository

- `workflows/openlibrary-book-watch.json`: importable n8n workflow with sticky notes, a Set node for every watch setting, one Actor request per search, snapshot diffing, a Slack digest and Google Sheets append.
- `action.yml` and `scripts/run_openlibrary_watch.py`: composite GitHub Action and standard-library Python CLI that run the same Actor, keep changes in a JSON state file, and write a JSON array of changed book rows plus a plain-text digest.
- `examples/real-run.json`: five real book rows returned by the live Actor run on 19 December 2026 for the input `{"searchType": "author", "searchQuery": "George Orwell", "maxResults": 5}`.
- `examples/input-real-run.json`: the input used for that live run.
- `data/actor.json`: snapshot of the public Apify Store metadata and current pricing events.
- `tests/`: offline tests for the workflow JSON, the Code node logic, the runner CLI, the committed real run and the published bundle.
- `docs/listing-research.md` and `docs/launch-plan.md`: listing research and launch notes.

## Quick start in n8n

1. Create an n8n **HTTP Request** credential of type **Header Auth**. Set the header name to `Authorization` and the value to `Bearer YOUR_APIFY_TOKEN` (the full header looks like `Authorization: Bearer YOUR_APIFY_TOKEN`). Never put a token in the workflow JSON.
2. In n8n, create a new workflow, choose **Import from File** and select `workflows/openlibrary-book-watch.json`.
3. Open **Set watch settings** and edit `searches`, `maxResults` and `slackWebhookUrl`. The defaults watch `author:Ursula K. Le Guin` and `subject:science fiction|language=eng|from=2000|hasFulltext=true`, request up to 10 books per search and leave a placeholder Slack webhook.
4. Select your Header Auth credential on **Run Open Library Book Intelligence**.
5. Replace the Google Sheet ID on **Append to Google Sheets** or disable that node if you only need the Slack digest.
6. Click **Execute workflow** once to seed the snapshot, then activate **Weekly schedule**.

If no books are returned, or every returned book matches the snapshot, the Code node returns no items and the Slack and Google Sheets nodes are skipped.

## Watch settings

| Setting | Default | What it does |
|---|---|---|
| `searches` | `author:Ursula K. Le Guin; subject:science fiction\|language=eng\|from=2000\|hasFulltext=true` | One search per line or semicolon. Each entry is `type:query` followed by optional filters separated by `\|`. Duplicates are removed; at most 20 searches per run. Each search starts its own Actor run. |
| `maxResults` | `10` | Maximum books requested per search, from 1 to 200. |
| `slackWebhookUrl` | placeholder | Slack incoming webhook used by **Send Slack digest**. |

### Search syntax

A search line has the form `type:query|option=value|option=value`. Types are `query` (general keyword search), `title`, `author`, `subject` and `isbn`. When the text before the first colon is not one of those five types, the whole line is sent as a general `query`.

Supported options:

- `language=eng` or `lang=eng`: restrict results to a language code, for example `eng`, `spa`, `fra` or `deu`.
- `from=2000` or `publishYearStart=2000`: first publish year lower bound.
- `to=2026` or `publishYearEnd=2026`: first publish year upper bound.
- `hasFulltext=true` or `fulltext=true`: keep only works with full text available. `false` is the default.

Examples:

```
author:Ursula K. Le Guin
subject:science fiction|language=eng|from=2000|hasFulltext=true
title:The Hobbit
isbn:9780451524935
query:python programming|from=2020|to=2026
```

The Set node sends one Actor input per search. A search with a language filter, a start year and the full-text flag becomes `{"searchType": "subject", "searchQuery": "science fiction", "maxResults": 10, "language": "eng", "publishYearStart": 2000, "hasFulltext": true}`. Filters that are not set are left out of the request.

## Output fields

Each new or changed book becomes one row. The Slack digest shows the title, author, change type, search, first publish year, edition count, rating, reader count, subjects, medium cover URL and Open Library URL.

| Field | Example from the live run |
|---|---|
| `work_key` | `/works/OL1168083W` |
| `title` | `1984` |
| `subtitle` | empty when the work has no subtitle |
| `author` | `George Orwell` |
| `authors` | `["George Orwell"]` |
| `author_keys` | `["OL118077A"]` |
| `first_publish_year` | `1949` |
| `edition_count` | `737` |
| `ebook_count` | `154` |
| `has_fulltext` | `true` |
| `public_scan` | `false` |
| `cover_id` | `9267242` |
| `cover_url_small` | `https://covers.openlibrary.org/b/id/9267242-S.jpg` |
| `cover_url_medium` | `https://covers.openlibrary.org/b/id/9267242-M.jpg` |
| `cover_url_large` | `https://covers.openlibrary.org/b/id/9267242-L.jpg` |
| `isbn_10` | first ISBN returned by Open Library, for example `9781530043927` |
| `isbns` | Up to 5 ISBNs |
| `publishers` | Up to 5 publisher names |
| `languages` | Language codes across editions |
| `subjects` | Up to 10 subject names |
| `subject_places`, `subject_people`, `subject_times` | Up to 5 names each |
| `first_sentence` | Opening sentence when Open Library has one |
| `number_of_pages_median` | `314` |
| `ratings_average` | `4.3097715` |
| `ratings_count` | `481` |
| `want_to_read_count` | `7924` |
| `currently_reading_count` | `564` |
| `already_read_count` | `990` |
| `open_library_url` | `https://openlibrary.org/works/OL1168083W` |
| `source` | `Open Library Book Intelligence` |
| `search`, `search_type` | The query that returned the work, for example `George Orwell` and `author` |
| `watch_key` | Normalized search scope used to group the snapshot |
| `change_type` | `new` or `updated` |
| `changed_fields` | `["edition_count", "ratings_average", "ratings_count"]` for an updated book, `[]` for a new book |
| `previous` | Previous values for the changed fields |
| `edition_delta` | Difference in edition count since the previous run |
| `ratings_count_delta` | Difference in rating count since the previous run |
| `want_to_read_delta` | Difference in want-to-read count since the previous run |
| `first_seen` | Timestamp when the snapshot first saw this work for the search |
| `last_seen` | Timestamp of the latest run that returned this work |

## How change detection works

The snapshot is keyed by the normalized search scope and the Open Library work key, so the same work found by two searches is tracked separately for each search. The first run marks every returned work as `new`. Later runs mark a work `updated` when any of these fields differ from the stored values: `title`, `subtitle`, `author`, `first_publish_year`, `edition_count`, `ebook_count`, `has_fulltext`, `public_scan`, `cover_id`, `isbn_10`, `ratings_average`, `ratings_count`, `want_to_read_count`, `currently_reading_count`, `already_read_count`, `number_of_pages_median`, `subjects`, `languages` or `publishers`. Each updated row records the previous values plus `edition_delta`, `ratings_count_delta` and `want_to_read_delta`. The digest lists new books before updated books, sorted by rating count.

Removed books are not reported, because search ranking and result caps can move a work out of the returned rows without any change to the book. In n8n the snapshot lives in workflow static data under `openLibraryBooksSeen`. In the GitHub Action it lives in a JSON state file. State entries not seen for 90 days are pruned. Deduplication and comparison run after the Actor returns rows, so a scheduled run still pays Actor per-result charges for every row the Actor saves, including rows the workflow already saw.

The Actor returns no rows when a search finds nothing. The workflow treats an empty response, an array, a wrapped `items` or `data` object, a single row and a `{"status": "no_results"}` marker safely, and ignores rows without a work key.

## GitHub Action

The same repository ships a composite GitHub Action for scheduled or CI runs without n8n:

```yaml
name: Open Library book watch

on:
  schedule:
    - cron: "0 8 * * 1"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  books:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: benthepythondev00/openlibrary-book-intelligence-n8n-workflow@v1.0.0
        with:
          apify_token: ${{ secrets.APIFY_TOKEN }}
          searches: "author:Ursula K. Le Guin; subject:science fiction|language=eng|from=2000|hasFulltext=true"
          max_results: "10"
          state_file: openlibrary-books-state.json
          output_path: openlibrary-books.json
          digest_path: openlibrary-books-digest.txt
      - run: |
          git config user.name github-actions
          git config user.email github-actions@users.noreply.github.com
          git add openlibrary-books-state.json openlibrary-books.json openlibrary-books-digest.txt
          git commit -m "chore: update Open Library book snapshot" || true
          git push
```

The Action writes the JSON array to `output_path`, the digest to `digest_path` and exposes six outputs: `count`, `new_count`, `updated_count`, `digest`, `output_path` and `digest_path`. Commit the state file or cache it between workflow runs so later runs compare against the previous snapshot. Without a persisted state file every run behaves like the first run and reports every book as new.

Run the same runner locally with Python 3.9 or newer:

```bash
export APIFY_TOKEN=your_token
python3 scripts/run_openlibrary_watch.py \
  --searches "author:Ursula K. Le Guin; subject:science fiction|language=eng|from=2000|hasFulltext=true" \
  --max-results 10 \
  --state-file openlibrary-books-state.json \
  --output openlibrary-books.json \
  --digest-output openlibrary-books-digest.txt
```

Add `--dry-run` to print the Actor inputs and watch keys without making a request. Add `--probe` to send the `X-IE-Probe: 1` header on live QA calls.

## Cost

The workflow and runner code are MIT licensed and free. Apify bills the Actor separately under pay-per-event pricing. On 19 December 2026 the Apify Store page listed the Actor from $4.00 per 1,000 results. The active pricing events on that date were $0.00005 per run start and $0.005 per saved book on the Free plan, which is $5.00 per 1,000 results on Free. Each search in `searches` starts its own Actor run, so the two default searches with `maxResults` set to 10 cost up to 20 result events plus two start events, about $0.1001 on the Free plan. A single search with `maxResults` set to 10 costs about $0.05005. Narrow searches and a small `maxResults` keep each run cheap. Check the [Actor page](https://apify.com/benthepythondev/openlibrary-book-intelligence) for current rates and plan discounts before your first paid run.

## Data source and terms

Open Library is an initiative of the Internet Archive. The [Open Library licensing statement](https://openlibrary.org/developers/licensing) says: "The Internet Archive does not assert any new copyright or other proprietary rights over any of the material in the Open Library database. There may be existing rights issues on some contributions and in some jurisdictions."

The [Open Library API documentation](https://openlibrary.org/developers/api) asks API clients to identify their application with a User-Agent header and contact email, cache responses, make useful time-sensitive requests, and not use the API as a backend for high-traffic commercial services. Unidentified requests are limited to 1 request per second and identified requests to 3 requests per second. For bulk catalogs Open Library provides free monthly data dumps. Open Library also asks users to register their application through the link on its API page.

This bundle wraps the already-published Actor instead of calling Open Library directly. Keep `searches` focused and `maxResults` small, and run the workflow on a weekly schedule or less often so each run makes a small number of requests. For large catalog exports use the Actor directly or the Open Library data dumps. Attribute data as `Data from Open Library (openlibrary.org), a project of the Internet Archive` and keep the licensing note above with redistributed metadata.

## Compared with other n8n and GitHub options

| Option | What it offers | How this repository differs |
|---|---|---|
| [OpenLibrary book recommendations n8n template 5615](https://n8n.io/workflows/5615/) | Free n8n template that emails book recommendations with Ollama and the OpenLibrary API; 591 views and 0 recent views on 19 December 2026. | Runs the maintained Apify Actor through one synchronous HTTP node, monitors saved searches over time, tracks rating, edition and reader-count changes, and ships a Slack digest plus Google Sheets append without an LLM key. |
| [thescrapelab/apify-goodreads-scraper](https://apify.com/thescrapelab/apify-goodreads-scraper) | Apify Actor for Goodreads books, ISBN lookups, reviews, authors and series; from $1.20 per 1,000 results; 186 total users and 19 monthly users on 19 December 2026. | Uses the Open Library catalog instead of Goodreads, and ships an importable n8n workflow, composite GitHub Action, state file and tests with cross-run diffs. |
| [easyapi/goodreads-book-scraper](https://apify.com/easyapi/goodreads-book-scraper) | Apify Actor for Goodreads search results; from $2.99 per 1,000 results plus $0.09 per run start, 4.77 stars from 4 ratings and 158 total users on 19 December 2026; its Store page shows 12.9% runs succeeded. | Uses the public Open Library API through the maintained Actor with no browser automation, adds deterministic snapshot diffing, and avoids the community Apify n8n node polling path. |
| [scrapepilot/amazon-book-scraper----books-data-metadata-extractor](https://apify.com/scrapepilot/amazon-book-scraper----books-data-metadata-extractor) | Apify Actor for Amazon book metadata across 7 marketplaces; from $4.00 per 1,000 scraped books plus $0.10 per run start or $8.99 per month; 45 total users on 19 December 2026. | Focuses on the free Open Library catalog of 20+ million works with covers, subjects, ratings and full-text flags, and adds scheduled watch delivery. |
| [chrisp1211/openlibrary-scraper-max](https://apify.com/chrisp1211/openlibrary-scraper-max) | Apify Actor for Open Library search; $0.50 per 1,000 records; 3 total users and 2 monthly users on 19 December 2026. | Wraps a different Open Library Actor with multi-search monitoring, change detection, Slack digest, Google Sheets rows and a GitHub Action. |
| [hipersoft/openlibrary-scraper](https://apify.com/hipersoft/openlibrary-scraper) | Apify Actor for Open Library searches by keyword, author, subject or ISBN; from $0.001 per book; 5 total users on 19 December 2026. | Adds typed saved searches with language, publish-year and full-text filters in one workflow plus cross-run alerts. |

## FAQ

### What does the workflow return?

One row per new or changed Open Library work with the work key, title, subtitle, author and authors, author keys, first publish year, edition count, ebook count, full text and public scan flags, cover id and three cover URLs, ISBNs, publishers, languages, subjects, subject places, people and times, first sentence, median pages, rating average and count, want-to-read, currently-reading and already-read counts, Open Library URL, search scope, change type, changed fields, previous values, edition delta, rating count delta, want-to-read delta, first seen and last seen timestamps.

### Who is it for?

Librarians, publishers, booksellers, reading list curators, researchers and book app developers who watch an author, subject or ISBN list on Open Library and want a scheduled digest instead of checking search pages by hand.

### How much does a run cost?

Apify pay-per-event pricing applies: a $0.00005 start event per Actor run plus one $0.005 result event for every book saved to the dataset on the Free plan. On 19 December 2026 the Store page listed the Actor from $4.00 per 1,000 results. Two default searches with `maxResults` 10 cost about $0.1001 on the Free plan. Check the Actor page for current prices and plan discounts.

### Does it need an Open Library API key, login or cookie?

No. The Actor calls the public Open Library search API. The only external credential is an Apify API token. Slack and Google Sheets are optional destinations. There is no database or AI provider key.

### Can I search by author, subject, title, ISBN or keyword?

Yes. Prefix a search line with `query:`, `title:`, `author:`, `subject:` or `isbn:`. Add filters after `|`, for example `subject:science fiction|language=eng|from=2000|hasFulltext=true`.

### Can I filter by language, publish year or full text?

Yes. `language=eng` restricts the language code, `from=2000` and `to=2026` restrict the first publish year range, and `hasFulltext=true` keeps only works with full text available. The workflow passes these to the Actor as `language`, `publishYearStart`, `publishYearEnd` and `hasFulltext`.

### Are cover images included?

Yes. Every result with a cover returns `cover_id`, `cover_url_small`, `cover_url_medium` and `cover_url_large` pointing to `covers.openlibrary.org`. The digest includes the medium cover URL.

### Can I monitor several searches at once?

Yes. Put up to 20 searches in `searches`, separated by newlines or semicolons. Each search becomes a separate Actor input and the snapshot keeps results per search scope and work key, so the same book found by two searches is tracked separately for each search.

### What counts as a change?

A work is `updated` when `title`, `subtitle`, `author`, `first_publish_year`, `edition_count`, `ebook_count`, `has_fulltext`, `public_scan`, `cover_id`, `isbn_10`, `ratings_average`, `ratings_count`, `want_to_read_count`, `currently_reading_count`, `already_read_count`, `number_of_pages_median`, `subjects`, `languages` or `publishers` differs from the stored snapshot. Edition and reader count changes include deltas and previous values.

### Why does it not report removed books?

Open Library search ranking and result caps can move a work out of the returned rows without any change to the book. Reporting removals would create false alerts, so the workflow reports new and changed works only.

### What happens when Open Library returns no books?

The Actor returns an empty dataset. The workflow ignores empty responses, wrapped lists, the `no_results` marker and rows without a work key, and returns no items, so no Slack message or Sheets row is sent.

### Can I use only Slack or only Google Sheets?

Yes. Disable the node you do not need. When a run finds no changes, the Code node returns no items and both delivery nodes are skipped. The digest text alone is also available in the GitHub Action `digest` output.

### Can I run it from GitHub Actions?

Yes. Use `benthepythondev00/openlibrary-book-intelligence-n8n-workflow@v1.0.0` with an Apify token, searches, a state file, an output path and a digest path. The Action writes a JSON array, a plain-text digest and step outputs with counts.

## Development

```bash
python3 -m unittest discover -s tests -v
node tests/workflow_code_harness.mjs
python3 scripts/generate_snapshot.py --check
```

The test suite validates the workflow structure, search parsing and filtering, input mapping, empty-result handling, snapshot diffing, edition, rating, reader and full-text changes, list field changes, state pruning, digest format, mock HTTP requests, the committed real run and the live Actor snapshot.

## Attribution

Built on the **Open Library Book Intelligence** Actor by benthepythondev on Apify: [https://apify.com/benthepythondev/openlibrary-book-intelligence](https://apify.com/benthepythondev/openlibrary-book-intelligence). Use the Actor page for the live input schema, output schema and pricing. Data from Open Library (openlibrary.org), a project of the Internet Archive.
