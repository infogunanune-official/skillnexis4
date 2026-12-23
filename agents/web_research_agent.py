"""
Web Research AI Agent
---------------------
Searches the web (DuckDuckGo / Tavily) and answers research questions with
structured citations using LangChain tool-calling agents.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class SearchSource:
    title: str
    url: str
    snippet: str


@dataclass
class ResearchResult:
    question: str
    answer: str
    sources: List[SearchSource] = field(default_factory=list)
    model_used: str = "offline-synthesizer"
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )

    def to_dict(self) -> dict[str, Any]:
        return {
            "question": self.question,
            "answer": self.answer,
            "sources": [asdict(s) for s in self.sources],
            "model_used": self.model_used,
            "timestamp": self.timestamp,
        }


def search_web_duckduckgo(query: str, max_results: int = 5) -> List[SearchSource]:
    """Perform a live web search via DuckDuckGo without requiring an API key."""
    try:
        from duckduckgo_search import DDGS  # type: ignore

        sources: List[SearchSource] = []
        with DDGS() as ddgs:
            for item in ddgs.text(query, max_results=max_results):
                sources.append(
                    SearchSource(
                        title=item.get("title", "Untitled"),
                        url=item.get("href", ""),
                        snippet=item.get("body", ""),
                    )
                )
        return sources
    except Exception as exc:
        logger.warning("DuckDuckGo search unavailable (%s); returning empty list.", exc)
        return []


class WebResearchAgent:
    """
    AI agent that searches the web and synthesizes cited answers to research questions.

    Uses LangChain's tool-calling agent with OpenAI when `OPENAI_API_KEY` is configured,
    and falls back to direct search + structured synthesis when running offline.
    """

    def __init__(
        self,
        model_name: str = "gpt-4o-mini",
        temperature: float = 0.2,
        max_results: int = 5,
    ) -> None:
        self.model_name = os.getenv("OPENAI_MODEL", model_name)
        self.temperature = temperature
        self.max_results = max_results
        self.api_key = os.getenv("OPENAI_API_KEY", "")

    def _build_langchain_agent(self):
        """Construct a LangChain tool-calling agent equipped with web search."""
        from langchain.agents import AgentExecutor, create_tool_calling_agent
        from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
        from langchain_core.tools import tool
        from langchain_openai import ChatOpenAI

        collected_sources: List[SearchSource] = []

        @tool
        def web_search(query: str) -> str:
            """Search the web for up-to-date facts, articles, and references."""
            results = search_web_duckduckgo(query, max_results=self.max_results)
            collected_sources.extend(results)
            if not results:
                return "No live search results found. Answer using verified knowledge and note the limitation."
            return json.dumps([asdict(r) for r in results], indent=2)

        llm = ChatOpenAI(
            model=self.model_name,
            temperature=self.temperature,
            api_key=self.api_key,
        )

        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    "You are an expert AI Research Analyst. Use the `web_search` tool to gather "
                    "current, factual evidence before answering. Always cite source URLs inline "
                    "and end with a concise 'Key Takeaways' section.",
                ),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad"),
            ]
        )

        agent = create_tool_calling_agent(llm, [web_search], prompt)
        executor = AgentExecutor(agent=agent, tools=[web_search], verbose=False, max_iterations=4)
        return executor, collected_sources

    def research(self, question: str) -> ResearchResult:
        """Run the web research workflow for a given question."""
        if self.api_key and not self.api_key.startswith("sk-your-"):
            try:
                executor, collected_sources = self._build_langchain_agent()
                response = executor.invoke({"input": question})
                return ResearchResult(
                    question=question,
                    answer=response.get("output", ""),
                    sources=collected_sources,
                    model_used=self.model_name,
                )
            except Exception as exc:
                logger.warning("LangChain agent execution failed (%s); using fallback.", exc)

        # Fallback: direct DuckDuckGo search + deterministic summary
        sources = search_web_duckduckgo(question, max_results=self.max_results)
        if sources:
            bullet_points = "\n".join(
                f"- **{s.title}** ([link]({s.url})): {s.snippet}" for s in sources
            )
            answer = (
                f"### Research Findings for: {question}\n\n"
                f"Gathered {len(sources)} web sources:\n\n{bullet_points}\n\n"
                "**Key Takeaways:** Review the cited sources above or configure `OPENAI_API_KEY` "
                "for full LLM-synthesized analysis."
            )
        else:
            answer = (
                f"### Offline Research Summary: {question}\n\n"
                "Live web search and LLM API keys are not configured in this environment. "
                "Set `OPENAI_API_KEY` in `.env` and ensure network access to enable full "
                "LangChain ReAct web synthesis."
            )

        return ResearchResult(
            question=question,
            answer=answer,
            sources=sources,
            model_used="duckduckgo-fallback" if sources else "offline-synthesizer",
        )


def main() -> None:
    question = (
        " ".join(sys.argv[1:]).strip()
        or "What are the best practices for deploying multi-agent AI systems in production?"
    )
    agent = WebResearchAgent()
    result = agent.research(question)
    print(json.dumps(result.to_dict(), indent=2))


if __name__ == "__main__":
    main()
