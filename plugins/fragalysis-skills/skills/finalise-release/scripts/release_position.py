#!/usr/bin/env python3
"""Find where a finalised Release ticket goes in the Releases swimlane.

The Releases swimlane has two groups of Release tickets, in this order:

1. Pending tickets. The version in the title has a question mark,
   for example "Release 2026.??.? (title)".
2. Released tickets. The version in the title is complete,
   for example "Release 2026.12.1 (title)".

A finalised ticket goes immediately below the last pending ticket, which
puts it at the top of the released tickets. If no ticket is pending,
the ticket goes to the top.

Usage: release_position.py <release-item-id> <swimlane-name> < items.json

The items are the board items as a JSON array, in board order. The script
prints the ID of the item to put the ticket after. It prints nothing when
the ticket goes to the top. It uses the Python standard library only.
"""

import json
import re
import sys

# The version is the first word after "Release" at the start of the title.
_VERSION = re.compile(r"^\s*release\s+(\S+)", re.IGNORECASE)


def is_pending(title):
    """Return True if the title is a Release ticket with an incomplete version."""
    match = _VERSION.match(title or "")
    return bool(match) and "?" in match.group(1)


def _status(item):
    return (item.get("fieldValueByName") or {}).get("name")


def _title(item):
    return (item.get("content") or {}).get("title")


def after_item_id(items, release_item_id, swimlane):
    """Return the ID of the item to put the ticket after, or None for the top.

    The items must be in board order.
    """
    after = None
    for item in items:
        if item.get("id") == release_item_id:
            continue
        if _status(item) == swimlane and is_pending(_title(item)):
            after = item["id"]
    return after


def main(argv):
    if len(argv) != 3:
        print(f"Usage: {argv[0]} <release-item-id> <swimlane-name> < items.json",
              file=sys.stderr)
        return 2
    items = json.load(sys.stdin)
    after = after_item_id(items, argv[1], argv[2])
    if after:
        print(after)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
