"""Audit third-party job digests without treating unverified claims as official evidence.

The digest is a set of discovery leads, not a training set. In particular,
a notice without an official URL cannot be used to calculate crawler recall.
"""
import argparse
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, urlencode

from territory import CAMPANIA, LAZIO


def scope(row):
    """Return a descriptive scope status, avoiding broad all-Italy assumptions."""
    region = (row.get("region") or "").strip().casefold()
    locality = (row.get("locality") or "").strip().casefold()
    campania = {"campania", *(place.casefold() for place in CAMPANIA)}
    lazio = {"lazio", *(place.casefold() for place in LAZIO)}
    if region in campania or locality in campania:
        return "in_scope"
    if region in lazio or locality in lazio:
        return "in_scope" if row.get("sector") == "school" else "lazio_non_school"
    return "outside_regions"


def url_key(value):
    """Exact source identity, ignoring only common click-tracking parameters."""
    try:
        p = urlsplit(value or "")
        if p.scheme not in ("http", "https") or not p.hostname:
            return ""
        host = p.netloc.lower().removeprefix("www.")
        query = urlencode(sorted(
            (key, val) for key, val in parse_qsl(p.query, keep_blank_values=True)
            if not key.lower().startswith("utm_") and key.lower() not in ("gclid", "fbclid")
        ))
        return host + (p.path.rstrip("/") or "/") + ("?" + query if query else "")
    except ValueError:
        return ""


def report(reference, archive):
    known = set()
    for notice in archive.get("notices", []):
        urls = [
            notice.get("url"),
            notice.get("primary_document_url"),
            *(notice.get("documents") or []),
            *(notice.get("alternate_urls") or []),
        ]
        known.update(key for url in urls if (key := url_key(url)))
    results = []
    for row in reference.get("cases", []):
        rule = scope(row)
        official = url_key(row.get("official_url"))
        if rule != "in_scope":
            state = rule
        elif not official:
            state = "identity_unverifiable"
        elif official in known:
            state = "found_in_archive_not_revalidated"
        else:
            state = "not_found_in_archive"
        results.append({
            "id": row.get("id"), "locality": row.get("locality"),
            "scope": rule, "state": state,
        })
    counts = dict(Counter(row["state"] for row in results))
    benchmarkable = counts.get("found_in_archive_not_revalidated", 0) + counts.get("not_found_in_archive", 0)
    return {
        "reference_date": reference.get("observed_on"),
        "archive_version": archive.get("version"),
        "archive_last_scan": archive.get("last_scan"),
        "leads_total": len(results),
        "states": counts,
        "scoped_identifiable_cases": benchmarkable,
        "identified_archive_matches": counts.get("found_in_archive_not_revalidated", 0),
        "scope_adjusted_recall": (
            round(counts.get("found_in_archive_not_revalidated", 0) / benchmarkable, 3)
            if benchmarkable else None
        ),
        "warning": "Newsletter claims are not official documents. Do not use for supervised training or certified deadline fields.",
        "cases": results,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reference", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(report(
        json.loads(args.reference.read_text(encoding="utf-8")),
        json.loads(args.archive.read_text(encoding="utf-8")),
    ), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
