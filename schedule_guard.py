"""Recognize today's regional archive using the project's civil time."""
import argparse
from datetime import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

ROME = ZoneInfo('Europe/Rome')


def scanned_today(path, today=None, reference=None):
    today = today or datetime.now(ROME).date()
    try:
        archived = json.loads(path.read_text())
        scan = datetime.fromisoformat(archived['last_scan'])
        if scan.tzinfo is None or scan.astimezone(ROME).date() != today:
            return False
        return reference is None or scan == datetime.fromisoformat(json.loads(reference.read_text())['last_scan'])
    except (OSError, ValueError, TypeError, KeyError):
        return False


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--reference', type=Path)
    args = parser.parse_args()
    raise SystemExit(0 if scanned_today(args.archive, reference=args.reference) else 1)
