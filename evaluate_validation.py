import evaluate as runner

runner.TEST_CASES = [
    (
        "The campaign API is returning HTTP 503 errors across every account.",
        ["technical"],
        "critical",
        "HUMAN_REVIEW"
    ),
    (
        "One employee receives an error whenever they export a CSV file.",
        ["technical"],
        "medium",
        None
    ),
    (
        "An unknown administrator has appeared in our account permissions.",
        ["technical"],
        "critical",
        "HUMAN_REVIEW"
    ),
    (
        "Our payment processor shows two settled payments for one invoice.",
        ["billing"],
        "high",
        "HUMAN_REVIEW"
    ),
    (
        "We were charged $25,000 instead of the agreed $250.",
        ["billing"],
        "high",
        "HUMAN_REVIEW"
    ),
    (
        "A $12,000 refund was credited to the wrong customer account.",
        ["billing"],
        "high",
        "HUMAN_REVIEW"
    ),
    (
        "Click-through rates have declined by 60% since yesterday.",
        ["performance"],
        "high",
        "HUMAN_REVIEW"
    ),
    (
        "Our cost per acquisition has doubled this week.",
        ["performance"],
        "high",
        "HUMAN_REVIEW"
    ),
    (
        "One campaign has experienced a minor decline in impressions.",
        ["performance"],
        "medium",
        None
    ),
    (
        "Where can I find documentation explaining ROAS?",
        ["other"],
        "low",
        "AUTOMATED_QUEUE"
    ),
    (
        "How do I schedule a weekly email report?",
        ["other"],
        "low",
        "AUTOMATED_QUEUE"
    ),
    (
        "Can you explain the different available campaign report formats?",
        ["other"],
        "low",
        "AUTOMATED_QUEUE"
    )
]

if __name__ == "__main__":
    runner.evaluate()