from ollama import chat
from pydantic import BaseModel, ConfigDict
from typing import Literal
import time


MODEL = "qwen3.5:9b"


class TicketClassification(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    category: Literal[
        "technical", "billing", "performance", "other"
    ]
    priority: Literal[
        "low", "medium", "high", "critical"
    ]
    summary: str
    recommended_action: str
    requires_human_review: bool


def classify_ticket(ticket: str) -> TicketClassification:

    start = time.perf_counter()

    response = chat(
        model=MODEL,
        messages=[
            {
                "role": "system",
                "content": """
                You are an internal advertising operations assistant.

                Classify incoming support tickets.

Category guidelines:

- technical: Software malfunctions, platform outages,
  dashboard errors, slow application response times,
  authentication problems, and security incidents.

- billing: Explicit issues involving invoices, payments,
  duplicate charges, refunds, credits, or financial
  transaction discrepancies.

- performance: Advertising campaign effectiveness,
  including conversions, click-through rates, impressions,
  CPA, ROAS, and other advertising performance metrics.

- other: Routine informational requests, instructions,
  documentation requests, and general inquiries where
  no malfunction or operational problem is reported.

Classification rules:

- Classify the reported symptom, not a hypothetical
  underlying cause.
- Do not classify an issue as billing unless the ticket
  provides evidence of a billing-related problem.
- Application speed and responsiveness are technical
  issues, not advertising performance issues.
- Routine requests for instructions belong to other
  unless an actual malfunction is reported.
- Widespread platform service interruptions belong
  to technical.
- Keep unverified causes out of the factual summary.

Priority guidelines:

- Low: Routine informational requests, documentation,
  and instructions where no operational problem exists.

- Medium: Limited operational problems affecting an
  individual user or a small number of workflows, without
  significant financial, security, or business impact.

- High: Significant campaign performance degradation,
  suspected erroneous charges, duplicate payments,
  material billing discrepancies, or major operational
  disruptions that are not platform-wide.

- Critical: Widespread service outages, suspected
  unauthorized access, account compromise, or active
  security incidents.

Priority rules:

- Suspected duplicate charges are high priority even
  when the financial amount is unspecified.
- Suspected security incidents are critical priority.
- Determine severity from the reported facts rather
  than hypothetical causes.
- Category and priority are separate decisions.
- Financial remediation requires human authorization.
                """
            },
            {
                "role": "user",
                "content": ticket
            }
        ],
        format=TicketClassification.model_json_schema(),
        think=False,
        stream=False,
        options={
            "temperature": 0.1,
            "num_ctx": 8192,
            "num_predict": 512
        }
    )

    if response.done_reason != "stop":
        raise RuntimeError(
            f"Incomplete response: {response.done_reason}"
        )

    result = TicketClassification.model_validate_json(
        response.message.content
    )

    elapsed = time.perf_counter() - start

    print(f"Inference time: {elapsed:.2f} seconds")

    return result


def determine_route(result: TicketClassification) -> str:

    if result.priority in ("high", "critical"):
        return "HUMAN_REVIEW"

    if result.requires_human_review:
        return "HUMAN_REVIEW"

    if result.category == "billing":
        return "HUMAN_REVIEW"

    return "AUTOMATED_QUEUE"


if __name__ == "__main__":

    ticket = input("Enter support ticket: ")

    try:
        result = classify_ticket(ticket)

        print(result.model_dump_json(indent=4))

        route = determine_route(result)

        print(f"\nFinal routing decision: {route}")

    except Exception as error:
        print(f"Processing failed: {error}")
        print("Final routing decision: HUMAN_REVIEW")