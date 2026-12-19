#!/usr/bin/env python3
"""Run the Open Library Book Intelligence Apify Actor and save new or changed books.

Standard library only. Used by the GitHub Action and usable as a CLI.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pathlib
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_ENDPOINT = (
    "https://api.apify.com/v2/acts/"
    "benthepythondev~openlibrary-book-intelligence/run-sync-get-dataset-items"
)
ACTOR_URL = "https://apify.com/benthepythondev/openlibrary-book-intelligence"
DEFAULT_SEARCHES = (
    "author:Ursula K. Le Guin; "
    "subject:science fiction|language=eng|from=2000|hasFulltext=true"
)
SEARCH_TYPES = ("query", "title", "author", "subject", "isbn")
MAX_SEARCHES = 20
MAX_RESULTS = 200
STATE_MAX_AGE_DAYS = 90
INT_FIELDS = (
    "first_publish_year",
    "edition_count",
    "ebook_count",
    "cover_id",
    "ratings_count",
    "want_to_read_count",
    "currently_reading_count",
    "already_read_count",
    "number_of_pages_median",
)
LIST_FIELDS = ("subjects", "languages", "publishers")
BOOL_FIELDS = ("has_fulltext", "public_scan")
TRACKED_FIELDS = (
    "title",
    "subtitle",
    "author",
    "first_publish_year",
    "edition_count",
    "ebook_count",
    "has_fulltext",
    "public_scan",
    "cover_id",
    "isbn_10",
    "ratings_average",
    "ratings_count",
    "want_to_read_count",
    "currently_reading_count",
    "already_read_count",
    "number_of_pages_median",
    "subjects",
    "languages",
    "publishers",
)


def env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError as exc:
        raise SystemExit(f"{name} must be an integer, got {raw!r}") from exc


def clean(value: object) -> str:
    if value is None:
        return ""
    return str(value).strip()


def to_int_or_none(value: object) -> int | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return int(number)


def to_num_or_none(value: object) -> float | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return number


def to_bool(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value == 1
    return clean(value).lower() in ("true", "1", "yes")


def as_list(value: object) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [item for item in (clean(entry) for entry in value) if item]


def _parse_year(value: str, label: str) -> int:
    try:
        year = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label} must be a four digit year") from exc
    if not 1000 <= year <= 3000:
        raise ValueError(f"{label} must be a four digit year")
    return year


def parse_searches(value: object, max_results: object = 10) -> list[dict]:
    """Parse search specs such as ``author:George Orwell|language=eng|from=1940``."""
    if isinstance(max_results, bool):
        raise ValueError("max_results must be an integer between 1 and 200")
    try:
        limit = int(max_results)
    except (TypeError, ValueError) as exc:
        raise ValueError("max_results must be an integer between 1 and 200") from exc
    if not 1 <= limit <= 200:
        raise ValueError("max_results must be between 1 and 200")

    if isinstance(value, str):
        lines = [part.strip() for part in re.split(r"[\n;]", value) if part.strip()]
    elif isinstance(value, (list, tuple)):
        lines = [clean(part) for part in value if clean(part)]
    else:
        raise ValueError("searches must be a string or a list")

    searches: list[dict] = []
    seen: set[str] = set()
    for line in lines:
        parts = [part.strip() for part in line.split("|")]
        spec = parts.pop(0)
        search_type = "query"
        search_query = spec
        match = re.match(r"^([a-zA-Z]+)\s*:\s*(.*)$", spec)
        if match and match.group(1).lower() in SEARCH_TYPES:
            search_type = match.group(1).lower()
            search_query = match.group(2).strip()
        if not search_query:
            raise ValueError("Each search line needs a query, for example author:George Orwell")
        if len(search_query) > 200:
            raise ValueError("Each search query must be 200 characters or fewer")

        language = ""
        publish_year_start: int | None = None
        publish_year_end: int | None = None
        has_fulltext = False
        for part in parts:
            if not part:
                continue
            if "=" not in part:
                raise ValueError(f"Search option must be key=value, got: {part}")
            key, option_value = (piece.strip() for piece in part.split("=", 1))
            key = key.lower()
            if key in ("language", "lang"):
                language = option_value.lower()
            elif key in ("from", "publishyearstart", "yearstart"):
                publish_year_start = _parse_year(option_value, "from")
            elif key in ("to", "publishyearend", "yearend"):
                publish_year_end = _parse_year(option_value, "to")
            elif key in ("hasfulltext", "fulltext"):
                lowered = option_value.lower()
                if lowered not in ("true", "false", "1", "0", "yes", "no"):
                    raise ValueError("hasFulltext must be true or false")
                has_fulltext = lowered in ("true", "1", "yes")
            else:
                raise ValueError(f"Unknown search option: {key}")
        if publish_year_start is not None and publish_year_end is not None and publish_year_start > publish_year_end:
            raise ValueError("from year must be less than or equal to to year")

        watch_key = "|".join(
            [
                search_type,
                search_query.strip().lower(),
                f"language={language}",
                f"from={'' if publish_year_start is None else publish_year_start}",
                f"to={'' if publish_year_end is None else publish_year_end}",
                f"hasFulltext={'true' if has_fulltext else 'false'}",
            ]
        )
        if watch_key in seen:
            continue
        seen.add(watch_key)

        actor_input: dict = {
            "searchType": search_type,
            "searchQuery": search_query.strip(),
            "maxResults": limit,
        }
        if language:
            actor_input["language"] = language
        if publish_year_start is not None:
            actor_input["publishYearStart"] = publish_year_start
        if publish_year_end is not None:
            actor_input["publishYearEnd"] = publish_year_end
        if has_fulltext:
            actor_input["hasFulltext"] = True
        searches.append(
            {
                "search_type": search_type,
                "search_query": search_query.strip(),
                "language": language,
                "publish_year_start": publish_year_start,
                "publish_year_end": publish_year_end,
                "has_fulltext": has_fulltext,
                "max_results": limit,
                "watch_key": watch_key,
                "actor_input": actor_input,
            }
        )
    if not searches:
        raise ValueError("at least one search is required")
    if len(searches) > MAX_SEARCHES:
        raise ValueError(f"at most {MAX_SEARCHES} searches per run")
    return searches


def build_input(*, searches: object = DEFAULT_SEARCHES, max_results: object = 10) -> dict:
    parsed = parse_searches(searches, max_results)
    return {"searches": parsed, "requests": [item["actor_input"] for item in parsed]}


def work_key_from_row(row: dict) -> str:
    direct = clean(row.get("key"))
    if direct.startswith("/works/"):
        return direct
    url = clean(row.get("open_library_url"))
    match = re.search(r"/works/[A-Za-z0-9]+", url)
    return match.group(0) if match else ""


def normalize_book(row: dict, search: dict | None = None) -> dict:
    search = search or {}
    work_key = work_key_from_row(row)
    return {
        "work_key": work_key,
        "title": clean(row.get("title")),
        "subtitle": clean(row.get("subtitle")),
        "author": clean(row.get("author")),
        "authors": as_list(row.get("authors")),
        "author_keys": as_list(row.get("author_keys")),
        "first_publish_year": to_int_or_none(row.get("first_publish_year")),
        "edition_count": to_int_or_none(row.get("edition_count")),
        "ebook_count": to_int_or_none(row.get("ebook_count")),
        "has_fulltext": to_bool(row.get("has_fulltext")),
        "public_scan": to_bool(row.get("public_scan")),
        "cover_id": to_int_or_none(row.get("cover_id")),
        "cover_url_small": clean(row.get("cover_url_small")),
        "cover_url_medium": clean(row.get("cover_url_medium")),
        "cover_url_large": clean(row.get("cover_url_large")),
        "isbn_10": clean(row.get("isbn_10")),
        "isbns": as_list(row.get("isbns")),
        "publishers": as_list(row.get("publishers")),
        "languages": as_list(row.get("languages")),
        "subjects": as_list(row.get("subjects")),
        "subject_places": as_list(row.get("subject_places")),
        "subject_people": as_list(row.get("subject_people")),
        "subject_times": as_list(row.get("subject_times")),
        "first_sentence": clean(row.get("first_sentence")),
        "number_of_pages_median": to_int_or_none(row.get("number_of_pages_median")),
        "ratings_average": to_num_or_none(row.get("ratings_average")),
        "ratings_count": to_int_or_none(row.get("ratings_count")),
        "want_to_read_count": to_int_or_none(row.get("want_to_read_count")),
        "currently_reading_count": to_int_or_none(row.get("currently_reading_count")),
        "already_read_count": to_int_or_none(row.get("already_read_count")),
        "open_library_url": clean(row.get("open_library_url"))
        or (f"https://openlibrary.org{work_key}" if work_key else ""),
        "source": clean(row.get("source")) or "Open Library Book Intelligence",
        "search": clean(row.get("search")) or clean(search.get("search_query")),
        "search_type": clean(row.get("search_type")) or clean(search.get("search_type")) or "query",
        "watch_key": clean(row.get("watch_key")) or clean(search.get("watch_key")),
    }


def parse_books(response: object, search: dict | None = None) -> list[dict]:
    """Accept the dataset JSON array, a single item, or a wrapped items or data object."""
    rows: object = response
    if isinstance(response, dict) and isinstance(response.get("data"), list):
        rows = response["data"]
    if isinstance(response, dict) and isinstance(response.get("items"), list):
        rows = response["items"]
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list):
        return []
    out: list[dict] = []
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict) or row.get("status") == "no_results":
            continue
        book = normalize_book(row, search)
        if not book["work_key"]:
            continue
        key = f"{book['watch_key']}||{book['work_key']}"
        if key in seen:
            continue
        seen.add(key)
        out.append(book)
    out.sort(
        key=lambda row: (
            -(row["ratings_count"] if row["ratings_count"] else -1),
            -(row["edition_count"] if row["edition_count"] else -1),
            row["title"].lower(),
            row["search"].lower(),
        )
    )
    return out


def _snapshot_of(entry: dict) -> dict:
    return normalize_book(entry)


def detect_changes(
    rows: list[dict],
    state: object,
    *,
    observed_at: str = "",
) -> tuple[list[dict], dict]:
    """Compare normalized books with the previous snapshot keyed by watch scope and work key."""
    previous_state = state if isinstance(state, dict) else {}
    next_state = {
        key: dict(value) if isinstance(value, dict) else value
        for key, value in previous_state.items()
    }
    now = observed_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    changes: list[dict] = []
    seen_keys: set[str] = set()
    for raw in rows:
        if not isinstance(raw, dict) or raw.get("status") == "no_results":
            continue
        book = normalize_book(raw)
        if not book["work_key"]:
            continue
        key = f"{book['watch_key']}||{book['work_key']}"
        if key in seen_keys:
            continue
        seen_keys.add(key)
        prev = previous_state.get(key)
        if not isinstance(prev, dict):
            next_state[key] = {**book, "first_seen": now, "last_seen": now}
            changes.append(
                {
                    **book,
                    "change_type": "new",
                    "changed_fields": [],
                    "previous": {},
                    "edition_delta": 0,
                    "ratings_count_delta": 0,
                    "want_to_read_delta": 0,
                    "first_seen": now,
                    "last_seen": now,
                }
            )
            continue
        before = _snapshot_of(prev)
        changed_fields: list[str] = []
        for field in TRACKED_FIELDS:
            if field in LIST_FIELDS:
                if book[field] != as_list(before[field]):
                    changed_fields.append(field)
            elif field in INT_FIELDS:
                if book[field] != to_int_or_none(before[field]):
                    changed_fields.append(field)
            elif field == "ratings_average":
                if book[field] != to_num_or_none(before[field]):
                    changed_fields.append(field)
            elif field in BOOL_FIELDS:
                if book[field] != to_bool(before[field]):
                    changed_fields.append(field)
            elif book[field] != clean(before[field]):
                changed_fields.append(field)
        first_seen = clean(prev.get("first_seen")) or now
        if not changed_fields:
            next_state[key] = {**book, "first_seen": first_seen, "last_seen": now}
            continue
        previous: dict = {}
        for field in changed_fields:
            if field in LIST_FIELDS:
                previous[field] = as_list(before[field])
            elif field in INT_FIELDS:
                previous[field] = to_int_or_none(before[field])
            elif field == "ratings_average":
                previous[field] = to_num_or_none(before[field])
            elif field in BOOL_FIELDS:
                previous[field] = to_bool(before[field])
            else:
                previous[field] = clean(before[field])
        edition_delta = (book["edition_count"] or 0) - (to_int_or_none(prev.get("edition_count")) or 0)
        ratings_count_delta = (book["ratings_count"] or 0) - (to_int_or_none(prev.get("ratings_count")) or 0)
        want_delta = (book["want_to_read_count"] or 0) - (to_int_or_none(prev.get("want_to_read_count")) or 0)
        next_state[key] = {**book, "first_seen": first_seen, "last_seen": now}
        changes.append(
            {
                **book,
                "change_type": "updated",
                "changed_fields": changed_fields,
                "previous": previous,
                "edition_delta": edition_delta,
                "ratings_count_delta": ratings_count_delta,
                "want_to_read_delta": want_delta,
                "first_seen": first_seen,
                "last_seen": now,
            }
        )

    try:
        now_stamp = datetime.fromisoformat(now.replace("Z", "+00:00")).timestamp()
    except ValueError:
        now_stamp = datetime.now(timezone.utc).timestamp()
    cutoff = now_stamp - STATE_MAX_AGE_DAYS * 24 * 60 * 60
    for key in list(next_state):
        entry = next_state[key]
        if not isinstance(entry, dict):
            continue
        seen = clean(entry.get("last_seen"))
        if not seen:
            continue
        try:
            stamp = datetime.fromisoformat(seen.replace("Z", "+00:00")).timestamp()
        except ValueError:
            continue
        if stamp < cutoff:
            next_state.pop(key, None)

    changes.sort(
        key=lambda row: (
            0 if row["change_type"] == "new" else 1,
            -((row["ratings_count"] or -1)),
            row["title"].lower(),
            row["search"].lower(),
        )
    )
    return changes, next_state


def _fmt_rating(value: object) -> str:
    if value is None:
        return "?"
    return f"{float(value):.2f}"


def format_digest(changes: list[dict]) -> str:
    if not changes:
        return "Open Library book monitor: no changes"
    counts = {"new": 0, "updated": 0}
    for change in changes:
        counts[change.get("change_type")] = counts.get(change.get("change_type"), 0) + 1
    parts = []
    if counts["new"]:
        parts.append(f"{counts['new']} new")
    if counts["updated"]:
        parts.append(f"{counts['updated']} updated")
    subject = "Open Library book monitor: " + ", ".join(parts)
    lines = []
    for index, change in enumerate(changes, start=1):
        status = change.get("change_type") or "changed"
        previous = change.get("previous") or {}
        changed_fields = change.get("changed_fields") or []
        if status == "updated":
            bits = []
            if "edition_count" in changed_fields:
                before = previous.get("edition_count")
                after = change.get("edition_count")
                bits.append(
                    f"edition_count {'?' if before is None else before} -> {'?' if after is None else after}"
                )
            if "ratings_average" in changed_fields or "ratings_count" in changed_fields:
                before_count = previous.get("ratings_count")
                after_count = change.get("ratings_count")
                bits.append(
                    f"rating {_fmt_rating(previous.get('ratings_average'))} from {'?' if before_count is None else before_count}"
                    f" -> {_fmt_rating(change.get('ratings_average'))} from {'?' if after_count is None else after_count}"
                )
            if "want_to_read_count" in changed_fields:
                before = previous.get("want_to_read_count")
                after = change.get("want_to_read_count")
                bits.append(
                    f"want_to_read {'?' if before is None else before} -> {'?' if after is None else after}"
                )
            if "has_fulltext" in changed_fields:
                bits.append(f"has_fulltext {str(previous.get('has_fulltext')).lower()} -> {str(change.get('has_fulltext')).lower()}")
            others = [
                field
                for field in changed_fields
                if field not in ("edition_count", "ratings_average", "ratings_count", "want_to_read_count", "has_fulltext")
            ]
            if others:
                bits.append(", ".join(others))
            status = "updated: " + "; ".join(bits)
        meta = []
        if change.get("search"):
            meta.append(f"{change.get('search_type') or 'query'} {change['search']}")
        meta.append(str(change["first_publish_year"]) if change.get("first_publish_year") else "year unknown")
        meta.append(f"{change.get('edition_count') or 0} editions")
        if change.get("ratings_count"):
            meta.append(f"{_fmt_rating(change.get('ratings_average'))} avg from {change['ratings_count']} ratings")
        if change.get("already_read_count"):
            meta.append(f"{change['already_read_count']} read")
        title = change.get("title") or "?"
        author = change.get("author")
        block = [
            f"{index}. {title}{f' by {author}' if author else ''} ({status})",
            " | ".join(meta),
        ]
        subjects = change.get("subjects") or []
        if subjects:
            block.append("subjects: " + ", ".join(subjects[:5]))
        if change.get("cover_url_medium"):
            block.append(f"cover: {change['cover_url_medium']}")
        block.append(str(change.get("open_library_url") or ""))
        lines.append("\n".join(block))
    return subject + "\n\n" + "\n\n".join(lines) + f"\n\nPowered by {ACTOR_URL}"


def request_books(endpoint: str, payload: dict, token: str, *, probe: bool = False, timeout: int = 300) -> object:
    url = f"{endpoint}?timeout={timeout}&format=json&clean=true"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": "openlibrary-book-intelligence-n8n-workflow/1.0",
    }
    if probe:
        headers["X-IE-Probe"] = "1"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            body = response.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Apify Actor request failed with HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Apify Actor request failed: {exc.reason}") from exc
    try:
        return json.loads(body) if body.strip() else []
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Apify Actor returned non-JSON output: {body[:200]}") from exc


def write_github_output(path: str, outputs: dict[str, str]) -> None:
    with open(path, "a", encoding="utf-8") as handle:
        for key, value in outputs.items():
            if "\n" in value:
                handle.write(f"{key}<<OPENLIBRARY_EOF\n{value}\nOPENLIBRARY_EOF\n")
            else:
                handle.write(f"{key}={value}\n")


def load_state(path: str) -> dict:
    if not path:
        return {}
    state_path = pathlib.Path(path)
    if not state_path.is_file():
        return {}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"state file {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"state file {path} must contain a JSON object keyed by search scope and work")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run the Open Library Book Intelligence Actor and save new or changed books."
    )
    parser.add_argument("--token", default=os.environ.get("APIFY_TOKEN") or os.environ.get("OPENLIBRARY_APIFY_TOKEN"))
    parser.add_argument("--searches", default=os.environ.get("OPENLIBRARY_SEARCHES", DEFAULT_SEARCHES))
    parser.add_argument("--max-results", type=int, default=env_int("OPENLIBRARY_MAX_RESULTS", 10))
    parser.add_argument("--state-file", default=os.environ.get("OPENLIBRARY_STATE_FILE", ""))
    parser.add_argument("--output", default=os.environ.get("OPENLIBRARY_OUTPUT_PATH", "openlibrary-books.json"))
    parser.add_argument("--digest-output", default=os.environ.get("OPENLIBRARY_DIGEST_PATH", ""))
    parser.add_argument("--github-output", default="")
    parser.add_argument("--endpoint", default=os.environ.get("OPENLIBRARY_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument("--probe", action="store_true", help="Add the X-IE-Probe header for live QA checks")
    parser.add_argument("--dry-run", action="store_true", help="Print the Actor inputs and exit without a request")
    args = parser.parse_args(argv)

    try:
        payload = build_input(searches=args.searches, max_results=args.max_results)
    except ValueError as exc:
        print(f"Invalid input: {exc}", file=sys.stderr)
        return 2

    if args.dry_run:
        print(
            json.dumps(
                {
                    "endpoint": args.endpoint,
                    "requests": payload["requests"],
                    "watch_keys": [item["watch_key"] for item in payload["searches"]],
                },
                indent=2,
            )
        )
        return 0

    if not args.token:
        print("Set APIFY_TOKEN or pass --token", file=sys.stderr)
        return 2

    rows: list[dict] = []
    try:
        for item in payload["searches"]:
            response = request_books(args.endpoint, item["actor_input"], args.token, probe=args.probe)
            rows.extend(parse_books(response, item))
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    state = load_state(args.state_file)
    changes, next_state = detect_changes(rows, state)
    digest = format_digest(changes)
    new_count = sum(1 for change in changes if change.get("change_type") == "new")
    updated_count = sum(1 for change in changes if change.get("change_type") == "updated")

    output_path = pathlib.Path(args.output)
    if output_path.parent and not output_path.parent.exists():
        output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(changes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.digest_output:
        digest_path = pathlib.Path(args.digest_output)
        if digest_path.parent and not digest_path.parent.exists():
            digest_path.parent.mkdir(parents=True, exist_ok=True)
        digest_path.write_text(digest + "\n", encoding="utf-8")

    if args.state_file:
        state_path = pathlib.Path(args.state_file)
        if state_path.parent and not state_path.parent.exists():
            state_path.parent.mkdir(parents=True, exist_ok=True)
        state_path.write_text(json.dumps(next_state, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

    print(digest)
    print(f"\nSaved {len(changes)} new or changed book rows to {output_path}")
    if args.github_output:
        outputs = {
            "count": str(len(changes)),
            "new_count": str(new_count),
            "updated_count": str(updated_count),
            "digest": digest,
            "output_path": str(output_path),
        }
        if args.digest_output:
            outputs["digest_path"] = str(args.digest_output)
        write_github_output(args.github_output, outputs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
