import os
import sys
from typing import Dict, Any, Optional
import streamlit as st

from agents.prompts import AgentPrompts
from agents.adk_agent import ADKAgent

class GeminiClient:
    """Gemini & Groq Client wrapping Google ADK Agent import and tool function calls."""

    def __init__(self, api_key: Optional[str] = None, model_name: str = "openai/gpt-oss-120b"):
        resolved_key = (
            api_key
            or os.environ.get("GEMINI_API_KEY")
            or os.environ.get("GOOGLE_API_KEY")
            or os.environ.get("GROQ_API_KEY")
        )

        if not resolved_key:
            try:
                resolved_key = st.secrets.get("GROQ_API_KEY")
            except Exception:
                resolved_key = None

        self.api_key = resolved_key
        self.model_name = model_name

        self.agent = ADKAgent(
            name="MasterOrchestrator",
            model=self.model_name,
            instructions=AgentPrompts.MASTER_ORCHESTRATOR,
            api_key=self.api_key
        )

    def parse_gemini_response(self, prompt: str, profile_summary: str) -> Dict[str, Any]:
        """Execute ADK Agent invocation passing prompt and profile summary context."""
        agent_result = self.agent.run(prompt, context={"summary": profile_summary}) or {}

        if agent_result.get("has_tool_call"):
            return {
                "tool_name": agent_result.get("tool_name"),
                "args": agent_result.get("tool_args", {}),
                "model_name": self.model_name,
                "agent_name": agent_result.get("agent_name", "MasterOrchestrator")
            }
        else:
            return {
                "text": agent_result.get("text", ""),
                "model_name": self.model_name,
                "agent_name": agent_result.get("agent_name", "MasterOrchestrator")
            }