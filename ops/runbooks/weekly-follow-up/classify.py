"""Group a small weekly export for review without changing the source."""

import argparse
from collections import Counter
import csv
from pathlib import Path
import re
import sys


def read_requests(path):
    requests = {}
    with path.open(encoding="utf-8", newline="") as source:
        rows = csv.reader(source, strict=True)
        if next(rows, None) != ["id", "status"]:
            raise ValueError("expected the header id,status")
        for row in rows:
            if len(row) != 2 or not all(re.fullmatch(r"[A-Za-z0-9_-]+", field) for field in row):
                raise ValueError(f"line {rows.line_num} needs an ID and a status token")
            request_id, status = row
            if request_id in requests:
                raise ValueError(f"duplicate ID {request_id} on line {rows.line_num}")
            requests[request_id] = status
    if not requests:
        raise ValueError("no requests to classify")
    return requests


def verify_ids(source_ids, grouped_ids):
    expected, actual = Counter(source_ids), Counter(grouped_ids)
    if actual != expected:
        raise ValueError(f"missing IDs {list(expected - actual)}, extra IDs {list(actual - expected)}")


def report(requests):
    include, exclude, review = [], [], []
    groups = {"open": include, "closed": exclude}
    for request_id, status in requests.items():
        groups.get(status, review).append(request_id)
    verify_ids(requests.keys(), include + exclude + review)

    print(f"Include ({len(include)}):", *include)
    print(f"Exclude ({len(exclude)}):", *exclude)
    print(f"Review ({len(review)}):", *(f"{key}={requests[key]}" for key in review))
    print(f"VERIFIED: all {len(requests)} source IDs appear exactly once")
    if review:
        print("HOLD: operator decision needed for each ID under Review")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    try:
        report(read_requests(args.source))
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"STOP: {args.source}: {error}")
