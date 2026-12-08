
from pathlib import Path

from google.adk.agents import LlmAgent

BASE_DIR = Path(__file__).parent

REVIEWER_AGENT_INSTRUCTION = (
    (BASE_DIR / "principles" / "reviewer.txt").read_text(
        encoding="utf-8"
    )
    + "\n\n"
    + (BASE_DIR / "principles" / "evaluation_criteria.txt").read_text(
        encoding="utf-8"
    )
)

reviewer_agent = LlmAgent(
    name="reviewer_agent",
    model="gemini-3.6-flash",
    description=(
        "Independently reviews evaluation decisions "
        "for consistency with evidence and criteria."
    ),
    instruction=REVIEWER_AGENT_INSTRUCTION,
    tools=[],
)
