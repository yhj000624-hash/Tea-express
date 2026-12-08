
from pathlib import Path

from google.adk.agents import LlmAgent


BASE_DIR = Path(__file__).parent

EVALUATION_AGENT_INSTRUCTION = (
    (BASE_DIR / "principles" / "evaluation.txt").read_text(
        encoding="utf-8"
    )
    + "\n\n"
    + (BASE_DIR / "principles" / "evaluation_criteria.txt").read_text(
        encoding="utf-8"
    )
)


evaluation_agent = LlmAgent(
    name="evaluation_agent",
    model="gemini-3.6-flash",
    description=(
        "Evaluates tea venues against eight criteria "
        "using collected evidence."
    ),
    instruction=EVALUATION_AGENT_INSTRUCTION,
    tools=[],
)
