"""Run classification, read-only investigation and report review as one audited flow."""
import argparse
import json
import time
from pathlib import Path


HUMAN = "HUMAN_REVIEW"
AUTO = "AUTOMATED_QUEUE"


def campaign_exists(campaign_id):
    from database import query_database
    return bool(query_database(
        "SELECT 1 FROM campaign_metrics WHERE campaign_id = ? LIMIT 1",
        (campaign_id,),
    ))


def run_pipeline(campaign_id, ticket, *, exists=None, classify=None,
                 route_for=None, investigate_fn=None, review_fn=None):
    start = time.perf_counter()
    audit = {"campaign_id": campaign_id.strip().upper(), "ticket": ticket.strip(),
             "status": "failed", "stage": "input_validation", "route": HUMAN,
             "validation_passed": False, "reflection_used": False,
             "stage_seconds": {}}
    stage_started = start

    def next_stage(name):
        nonlocal stage_started
        now = time.perf_counter()
        audit["stage_seconds"][audit["stage"]] = round(now - stage_started, 3)
        audit["stage"] = name
        stage_started = now

    try:
        if not audit["ticket"]:
            raise ValueError("Support ticket cannot be empty")
        if not audit["campaign_id"] or not (exists or campaign_exists)(audit["campaign_id"]):
            raise ValueError("Unknown campaign ID")
        next_stage("classification")
        if classify is None or route_for is None:
            from classifier import classify_ticket, determine_route
            classify = classify or classify_ticket
            route_for = route_for or determine_route
        classification = classify(audit["ticket"])
        audit["classification"] = classification.model_dump()
        initial_route = route_for(classification)
        if initial_route not in (AUTO, HUMAN):
            raise ValueError("Unknown routing decision")
        audit["original_route"] = initial_route
        next_stage("investigation")
        if investigate_fn is None:
            from investigator import investigate as investigate_fn
        investigation = investigate_fn(audit["ticket"], audit["campaign_id"])
        audit["investigation"] = investigation
        if investigation["campaign_id"] != audit["campaign_id"]:
            raise ValueError("Investigation campaign scope mismatch")
        next_stage("review")
        if review_fn is None:
            from report_guard import review as review_fn
        review = review_fn({"ticket": audit["ticket"],
                            "classification": audit["classification"],
                            "route": initial_route, "investigation": investigation})
        audit["review"] = review
        audit["reflection_used"] = review.get("reflection_used") is True
        if review.get("validation_passed") is not True:
            raise ValueError("Report validation failed; see review audit")
        if not isinstance(review.get("report"), dict) or review["report"].get("campaign_id") != audit["campaign_id"]:
            raise ValueError("Validated report missing or campaign scope mismatch")
        if review.get("route") not in (AUTO, HUMAN):
            raise ValueError("Unknown review routing decision")
        audit["validation_passed"] = True
        audit["route"] = AUTO if initial_route == AUTO and review["route"] == AUTO else HUMAN
        audit["status"] = "completed"
    except Exception as exc:
        audit["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        now = time.perf_counter()
        audit["stage_seconds"][audit["stage"]] = round(now - stage_started, 3)
        audit["latency_seconds"] = round(now - start, 3)
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--campaign")
    parser.add_argument("--ticket")
    args = parser.parse_args()
    campaign = args.campaign if args.campaign is not None else input("Campaign ID: ")
    ticket = args.ticket if args.ticket is not None else input("Support ticket: ")
    audit = run_pipeline(campaign, ticket)
    output = Path(__file__).resolve().parent / f"pipeline_{time.time_ns()}.json"
    output.write_text(json.dumps(audit, indent=2, allow_nan=False), encoding="utf-8")
    print("\n--- PIPELINE SUMMARY ---")
    print(json.dumps({k: v for k, v in audit.items() if k in (
        "campaign_id", "status", "stage", "original_route", "route",
        "validation_passed", "reflection_used", "stage_seconds", "latency_seconds", "error"
    )}, indent=2))
    if audit["status"] == "completed":
        print("\n--- VALIDATED STRUCTURED REPORT ---")
        print(json.dumps(audit["review"]["report"], indent=2))
    print(f"\nEvidence saved to {output}")
    return 0 if audit["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
