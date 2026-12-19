# Listing research: Open Library Book Watch with n8n, Slack and Google Sheets (github)

Date: 2026-12-19
Store: github

## Search terms

- `openlibrary` on Apify Store: our Actor `benthepythondev/openlibrary-book-intelligence` rank before: #36 of 45 (Apify Store API search 2026-12-19)
- `book` on Apify Store: our Actor rank before: not found of 100 (Apify Store API search 2026-12-19)
- `isbn` on Apify Store: our Actor rank before: not found of 100 (Apify Store API search 2026-12-19)
- `library` on Apify Store: our Actor rank before: not found of 100 (Apify Store API search 2026-12-19)
- `openlibrary n8n`: rank before: not found (new repository; GitHub repository search returned 1 existing repository on 2026-12-19, `furkanorbeyi/mcp-n8n-openlibrary-trending-books` with 0 stars for a different Actor)
- `openlibrary` on n8n templates: rank before: not found of 1 (n8n template search returned template 5615, an Ollama email recommendation workflow with 591 views and 0 recent views on 2026-12-19)

## Rivals

- [thescrapelab/apify-goodreads-scraper](https://apify.com/thescrapelab/apify-goodreads-scraper): "Scrape Goodreads books, ISBN lookups, reviews, ratings, authors, series, genres, and book metadata from URLs or searches into clean JSON datasets."; from $1.20 per 1,000 results; 186 total users, 19 monthly users, no ratings, 100.0% runs succeeded; leads with Goodreads book, author, series and review records from URLs, ISBNs and titles.
- [easyapi/goodreads-book-scraper](https://apify.com/easyapi/goodreads-book-scraper): "Extract comprehensive book data from Goodreads search results."; from $2.99 per 1,000 results plus $0.09 per run start and a $19.99 per month flat option; 158 total users, 2 monthly users, 4.77 stars from 4 ratings, 12.9% runs succeeded; leads with Goodreads keyword search and browser automation with proxy support.
- [scrapepilot/amazon-book-scraper----books-data-metadata-extractor](https://apify.com/scrapepilot/amazon-book-scraper----books-data-metadata-extractor): "Scrape Amazon books data from any keyword, URL, or ASIN list."; from $4.00 per 1,000 scraped Amazon books plus $0.10 per run start or $8.99 per month with a 2-hour trial; 45 total users, 4 monthly users, no ratings, 100.0% runs succeeded; leads with 7 Amazon marketplaces, prices, bestseller ranks and 38 fields.
- [seemuapps/google-books-search-scraper](https://apify.com/seemuapps/google-books-search-scraper): "Search the Google Books catalog and export book metadata."; from $1.50 per 1,000 book results; 18 total users, 2 monthly users, no ratings, 100.0% runs succeeded; leads with Google Books query operators, up to 200 results per query, language restrict and print type.
- [chrisp1211/openlibrary-scraper-max](https://apify.com/chrisp1211/openlibrary-scraper-max): "OpenLibrary Book Search Scraper. No key. $0 on failed or empty runs."; $0.50 per 1,000 records; 3 total users, 2 monthly users, no ratings, 100.0% runs succeeded; leads with a `searchQueries` array, `maxResults` up to 1000 and an optional `fetchWorkDetails` toggle.
- [hipersoft/openlibrary-scraper](https://apify.com/hipersoft/openlibrary-scraper): "Search millions of books on OpenLibrary by keyword, author, subject or ISBN and get title, authors, publisher, year, subjects, ISBNs, edition count, ratings, page count and cover."; from $0.001 per book scraped; 5 total users, 0 monthly users, no ratings, 100.0% runs succeeded; leads with mixed keyword, author, subject and ISBN searches, sort control and deduplication.

## Applied

- Title: `Open Library Book Watch with n8n, Slack and Google Sheets`
- Repository: `benthepythondev00/openlibrary-book-intelligence-n8n-workflow` with tag `v1.0.0` so the GitHub Action is usable as `uses: benthepythondev00/openlibrary-book-intelligence-n8n-workflow@v1.0.0`
- Headline: Importable n8n workflow and GitHub Action that run the Open Library Book Intelligence Apify Actor for one or more saved searches, compare each book work with the previous run, and send new books plus edition count, rating, reader count, cover and full-text changes to Slack with optional Google Sheets rows.
- Description: Leads with typed saved searches (`query`, `title`, `author`, `subject`, `isbn`), per-search filters (`language`, `from`, `to`, `hasFulltext`), the concrete output fields (work key, title, authors, first publish year, edition count, ebooks, covers in three sizes, ISBNs, subjects, rating average and count, want-to-read, currently-reading and already-read counts, change type, changed fields, previous values, edition, rating count and want-to-read deltas), both delivery paths (n8n and GitHub Action), static-data or state-file change detection, and an FAQ answering cost, Open Library login, filters, covers, removed books and empty results.
- Why: No n8n workflow or GitHub Action exists for `benthepythondev/openlibrary-book-intelligence`. The n8n template search for `openlibrary` returned one unrelated Ollama recommendation workflow (5615), and GitHub repository search for `openlibrary n8n` returned one 0-star repository for a different Open Library Actor. The six closest book Actors are one-shot search or scrape Actors: none ship cross-run change detection, a Slack digest, Google Sheets rows or a composite Action. Our workflow wraps the existing Actor at Store price from $4.00 per 1,000 results (Free plan $0.00005 run start plus $0.005 per saved book) and adds deterministic change detection keyed by search scope and work key.

## Feature baseline

- Core book metadata fields (title, authors, first publish year, publishers, subjects, languages, edition count, ISBNs, ratings, cover URL): baseline (6 of 6 rivals); ours: yes, tested by `test_runner_parse_and_normalize` and the committed live run
- Multi-type search across keyword, title, author, subject and ISBN: baseline (5 of 6 rivals: thescrapelab, seemuapps, scrapepilot, chrisp1211 and hipersoft accept several query modes; easyapi takes keywords only); ours: yes, tested by `test_runner_parse_searches` and `workflow_code_harness.mjs`
- Per-search result cap: baseline (6 of 6 rivals); ours: yes, `maxResults` 1 to 200 passed to the Actor, tested by `test_runner_parse_searches` and `test_cli_against_mock_apify_endpoint`
- Cover images: baseline (6 of 6 rivals); ours: yes, tested by `test_runner_parse_and_normalize` and live run
- Cover images in small, medium and large sizes on every result: differentiator (rivals list one cover URL or thumbnail); ours: yes, three URLs returned by the Actor, live run
- Language and publish-year filters as Actor inputs: baseline (1 of 6 rivals: seemuapps has language restrict and order by; hipersoft has sort control); ours: yes for `language`, `from` and `to`, tested by `test_runner_parse_searches` and `test_cli_dry_run`
- Full-text availability filter: differentiator (0 of 6 rivals expose a full-text filter); ours: yes, `hasFulltext=true` passed to the Actor, tested by `test_runner_parse_searches` and the workflow harness
- No Open Library account, API key or login: baseline (6 of 6 rivals work without a source login); ours: yes, only an Apify API token, checked by `test_notes_and_no_embedded_credentials` and `test_cli_against_mock_apify_endpoint`
- Importable n8n workflow JSON: differentiator (0 of 6 rivals; the one OpenLibrary n8n template uses Ollama and the raw API, not this Actor); ours: yes, tested by `test_workflow_shape` and `test_code_node_harness`
- Cross-run change detection with edition, rating, reader count, cover and full-text deltas: differentiator (0 of 6 rivals); ours: yes, tested by `test_runner_detect_changes_and_digest` and `workflow_code_harness.mjs`
- GitHub Action with JSON state file and release: differentiator (0 of 6 rivals); ours: yes, tested by `test_cli_against_mock_apify_endpoint` and published as tag `v1.0.0`
- Slack digest and Google Sheets append: differentiator (0 of 6 rivals); ours: yes, configured in the workflow JSON and digest format tested by `test_runner_detect_changes_and_digest` and `test_code_node_harness`
- Goodreads reviews and Amazon prices: differentiator for rivals (thescrapelab returns public reviews; scrapepilot returns Amazon prices and bestseller ranks); ours: missing, because the Actor returns Open Library catalog metadata; README comparison table states this plainly

## AI search (GEO/AEO)

- "Is there an n8n workflow for Open Library books?": answered by the README intro, README "What is in this repository" and `workflows/openlibrary-book-watch.json`.
- "How do I get alerts for new books by an author or subject on Open Library?": answered by README "Quick start in n8n", "Watch settings" and "How change detection works".
- "How much does the Open Library Book Intelligence Actor cost per run?": answered by README "Cost" with dated Free plan event prices and the Store page from $4.00 per 1,000 results line.
- "Can I filter Open Library searches by language, publish year or full text?": answered by README "Search syntax" and FAQ "Can I filter by language, publish year or full text?".
- "Can I run the Open Library Actor from GitHub Actions?": answered by README "GitHub Action" and `action.yml`.
- "Does the Open Library workflow need an Open Library API key?": answered by README intro and FAQ "Does it need an Open Library API key, login or cookie?".

## Rank after live

(day 7 and day 30 reads are appended here by the engine)
