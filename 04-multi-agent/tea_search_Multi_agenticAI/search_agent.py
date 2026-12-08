from pathlib import Path

from google.adk.agents import LlmAgent
from tools import search_places, read_page


SEARCH_AGENT_INSTRUCTION = (
    Path(__file__).parent / "principles" / "search.txt"
).read_text(encoding="utf-8")


search_agent = LlmAgent(
    name="search_agent",
    model="gemini-3.6-flash",
    description=(
        "Searches for tea venues and collects "
        "source-grounded evidence."
    ),
    instruction=SEARCH_AGENT_INSTRUCTION,
    tools=[search_places, read_page],
)
