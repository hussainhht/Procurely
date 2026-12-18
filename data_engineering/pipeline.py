"""Run the offline import and fail closed if any reconciliation fails."""

from .db import LINES, NAME, connect
from .indexes import create
from .load import load
from .verify import verify


def main():
    with connect("loader") as client:
        db = client[NAME]
        lines = load(db)
        counts = verify(lines)
        create(lines)
        db.imports.update_one(
            {"_id": LINES}, {"$set": {"state": "verified", "records": counts["rows"]}}
        )
        print("Verified import and indexes")


if __name__ == "__main__":
    main()
