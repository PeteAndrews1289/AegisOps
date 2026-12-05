import json
import time
import sys

from classifier import classify_ticket, determine_route


TEST_CASES = [
    (
        "How do I download my monthly campaign report?",
        ["other"],
        "low",
        "AUTOMATED_QUEUE"
    ),
    (
        "Our conversions dropped 40% overnight despite unchanged spending.",
        ["performance"],
        "high",
        "HUMAN_REVIEW"
    ),
    (
        "We were charged twice for our advertising campaign.",
        ["billing"],
        "high",
        "HUMAN_REVIEW"
    ),
    (
        "The reporting dashboard is loading slowly for one user.",
        ["technical"],
        "medium",
        None
    ),
    (
        "All campaigns across every account have stopped serving advertisements.",
        ["technical", "performance"],
        "critical",
        "HUMAN_REVIEW"
    ),
    (
        "We suspect unauthorized access to our advertising account.",
        ["technical"],
        "critical",
        "HUMAN_REVIEW"
    )
]


def evaluate():

    results = []

    for i, case in enumerate(TEST_CASES, start=1):

        ticket, categories, priority, expected_route = case

        print(f"\n--- TEST {i} ---")
        print(ticket)

        start = time.perf_counter()

        record = {
            "test_id": i,
            "ticket": ticket,
            "expected_categories": categories,
            "expected_priority": priority,
            "expected_route": expected_route,
        }

        try:
            result = classify_ticket(ticket)
            route = determine_route(result)

            record.update({
                "schema_valid": True,
                "category_correct": result.category in categories,
                "priority_correct": result.priority == priority,
                "route_correct": (
                    route == expected_route
                    if expected_route is not None else None
                ),
                "classification": result.model_dump(),
                "actual_route": route,
            })

        except Exception as error:

            record.update({
                "schema_valid": False,
                "category_correct": False,
                "priority_correct": False,
                "route_correct": (
                    False if expected_route is not None else None
                ),
                "error": str(error),
            })

        record["latency"] = round(
            time.perf_counter() - start, 3
        )

        results.append(record)

        print(json.dumps(record, indent=2))

    total = len(results)

    metrics = {
        "total_tests": total,

        "category_accuracy": sum(
            r["category_correct"] for r in results
        ) / total,

        "priority_accuracy": sum(
            r["priority_correct"] for r in results
        ) / total,

        "schema_success_rate": sum(
            r["schema_valid"] for r in results
        ) / total,

        "routing_accuracy": (
            sum(r["route_correct"] is True for r in results)
            / sum(r["route_correct"] is not None for r in results)
        ),

        "average_latency_seconds": round(
            sum(r["latency"] for r in results) / total, 3
        ),
    }

    print("\n--- EVALUATION SUMMARY ---")
    print(json.dumps(metrics, indent=2))

    filename = sys.argv[1] if len(sys.argv) > 1 else "baseline.json"

    with open(filename, "w", encoding="utf-8") as file:
        json.dump({
            "metrics": metrics,
            "results": results
        }, file, indent=2)

    print(f"\nResults saved to {filename}")


if __name__ == "__main__":
    evaluate()