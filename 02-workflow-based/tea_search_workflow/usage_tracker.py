# usage_tracker.py

from dataclasses import dataclass, asdict


@dataclass
class ApiUsage:
    # Gemini token usage
    gemini_input_tokens: int = 0
    gemini_output_tokens: int = 0
    gemini_total_tokens: int = 0

    # Tavily API usage
    tavily_search_calls: int = 0
    tavily_extract_calls: int = 0

    def add_gemini(
        self,
        input_tokens: int = 0,
        output_tokens: int = 0,
        total_tokens: int | None = None,
    ) -> None:
        """Accumulate Gemini token usage."""

        self.gemini_input_tokens += input_tokens
        self.gemini_output_tokens += output_tokens

        if total_tokens is None:
            total_tokens = input_tokens + output_tokens

        self.gemini_total_tokens += total_tokens

    def add_tavily_search(
        self,
        calls: int = 1,
    ) -> None:
        """Accumulate Tavily search calls."""

        self.tavily_search_calls += calls

    def add_tavily_extract(
        self,
        calls: int = 1,
    ) -> None:
        """Accumulate Tavily extract calls."""

        self.tavily_extract_calls += calls

    def estimate_cost(
        self,
        *,
        gemini_input_per_million_usd: float,
        gemini_output_per_million_usd: float,
        tavily_per_call_usd: float = 0.0,
        tavily_extract_per_call_usd: float = 0.0,
    ) -> dict:
        """Estimate API costs using caller-provided unit prices."""

        gemini_input_cost = (
            self.gemini_input_tokens
            / 1_000_000
            * gemini_input_per_million_usd
        )

        gemini_output_cost = (
            self.gemini_output_tokens
            / 1_000_000
            * gemini_output_per_million_usd
        )

        tavily_search_cost = (
            self.tavily_search_calls
            * tavily_per_call_usd
        )

        tavily_extract_cost = (
            self.tavily_extract_calls
            * tavily_extract_per_call_usd
        )

        tavily_cost = (
            tavily_search_cost
            + tavily_extract_cost
        )

        total_cost = (
            gemini_input_cost
            + gemini_output_cost
            + tavily_cost
        )

        return {
            "gemini_input_cost_usd":
                round(gemini_input_cost, 6),

            "gemini_output_cost_usd":
                round(gemini_output_cost, 6),

            "gemini_total_cost_usd":
                round(
                    gemini_input_cost
                    + gemini_output_cost,
                    6,
                ),

            "tavily_search_cost_usd":
                round(tavily_search_cost, 6),

            "tavily_extract_cost_usd":
                round(tavily_extract_cost, 6),

            "tavily_cost_usd":
                round(tavily_cost, 6),

            "estimated_total_cost_usd":
                round(total_cost, 6),
        }

    def to_dict(self) -> dict:
        return asdict(self)


api_usage = ApiUsage()
