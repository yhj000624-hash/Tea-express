# Tea-Express 🍵

**English** | [한국어](./README.ko.md)

## Project Overview

Tea-Express is an AI-powered recommendation system for discovering tea houses, cafés, and tea-related experiences in South Korea, designed for both Korean-speaking users and international visitors.

This project explores different AI agent architectures to investigate their characteristics, limitations, and potential improvements.

## Project Objectives

- Provide personalised recommendations based on user preferences, location, activities, and atmosphere.
- Implement and explore four different AI agent architectures.
- Investigate recommendation reliability, response consistency, and tool usage efficiency.
- Identify architectural trade-offs and potential improvements.

## Architecture Evolution

| Version | Architecture | Main Focus |
|---|---|---|
| V1 | [Hybrid Architecture](./01-hybrid-architecture) | Combining workflow-based and agentic approaches |
| V2 | [Workflow-based Architecture](./02-workflow-based) | Structured and controlled execution |
| V3 | [Single-Agent Architecture](./03-single-agent) | Autonomous decision-making and tool selection |
| V4 | [Multi-Agent Architecture](./04-multi-agent) | Task delegation and agent collaboration |

## Technology Stack

- **Programming Language:** Python
- **Agent Framework:** Google ADK
- **LLM:** Gemini API
- **Web Search:** Tavily API
- **Version Control:** Git & GitHub

## Challenges Identified

During the development process, several challenges were observed:

- Insufficient evidence supporting some recommendations.
- Inconsistency between intermediate evaluations and final responses.
- Redundant tool calls and increased API costs.

## Evaluation and Future Work

The following aspects will be investigated through further experiments:

- Recommendation accuracy and reliability
- Response consistency
- Tool call efficiency
- Execution latency
- API cost
- Architectural complexity

## Project Status

Under development — architecture exploration, evaluation, and iterative improvement.
