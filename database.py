import sqlite3
from pathlib import Path
from contextlib import closing
from metrics import compare_kpis

DB_PATH = Path(__file__).resolve().parent / "campaigns.db"


def initialize_database():

    with closing(sqlite3.connect(DB_PATH)) as conn:

        conn.executescript("""
            CREATE TABLE IF NOT EXISTS campaign_metrics (
                campaign_id TEXT NOT NULL,
                period TEXT NOT NULL,
                impressions INTEGER NOT NULL,
                clicks INTEGER NOT NULL,
                conversions INTEGER NOT NULL,
                spend_usd REAL NOT NULL,
                PRIMARY KEY (campaign_id, period)
            );

            CREATE TABLE IF NOT EXISTS campaign_changes (
                event_id TEXT PRIMARY KEY,
                campaign_id TEXT NOT NULL,
                event_time TEXT NOT NULL,
                change_type TEXT NOT NULL,
                description TEXT NOT NULL
            );
        """)

        metrics = [
            ("C101", "baseline", 50000, 1000, 100, 1000),
            ("C101", "current", 50000, 1000, 60, 1000),
            ("C102", "baseline", 40000, 800, 80, 800),
            ("C102", "current", 40500, 810, 81, 800),
            ("C103", "baseline", 20000, 400, 40, 400),
            ("C103", "current", 10000, 200, 20, 200)
        ]

        conn.executemany("""
            INSERT OR IGNORE INTO campaign_metrics
            VALUES (?, ?, ?, ?, ?, ?)
        """, metrics)

        changes = [
            (
                "EVT001",
                "C101",
                "2026-12-02T09:15:00Z",
                "tracking",
                "Conversion tracking configuration updated."
            ),
            (
                "EVT002",
                "C101",
                "2026-12-01T14:30:00Z",
                "creative",
                "New advertisement creative uploaded."
            ),
            (
                "EVT003",
                "C103",
                "2026-12-02T10:00:00Z",
                "budget",
                "Daily campaign budget reduced by 50%."
            )
        ]

        conn.executemany("""
            INSERT OR IGNORE INTO campaign_changes
            VALUES (?, ?, ?, ?, ?)
        """, changes)

        conn.commit()

    print(f"Database initialized: {DB_PATH}")


def query_database(sql, parameters):

    uri = DB_PATH.as_uri() + "?mode=ro"

    with closing(sqlite3.connect(uri, uri=True)) as conn:

        conn.row_factory = sqlite3.Row

        rows = conn.execute(sql, parameters).fetchall()

        return [dict(row) for row in rows]


def get_campaign_metrics(campaign_id: str) -> dict:
    """Retrieve campaign metrics and calculate percentage changes."""

    rows = query_database("""
        SELECT *
        FROM campaign_metrics
        WHERE campaign_id = ?
    """, (campaign_id,))

    periods = {row["period"]: row for row in rows}

    if "baseline" not in periods or "current" not in periods:
        return {"error": "Insufficient campaign data"}

    baseline = periods["baseline"]
    current = periods["current"]

    changes = {}

    for field in (
        "impressions",
        "clicks",
        "conversions",
        "spend_usd"
    ):
        previous = baseline[field]

        changes[field] = (
            round((current[field] - previous) / previous * 100, 2)
            if previous else None
        )

    return {
        "campaign_id": campaign_id,
        "baseline": baseline,
        "current": current,
        "percentage_changes": changes,
        "derived_kpis": compare_kpis(baseline, current)
    }

def get_recent_changes(campaign_id: str) -> list:
    """Retrieve recorded configuration changes for a campaign."""

    return query_database("""
        SELECT *
        FROM campaign_changes
        WHERE campaign_id = ?
        ORDER BY event_time DESC
    """, (campaign_id,))


if __name__ == "__main__":
    initialize_database()