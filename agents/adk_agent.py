import os
import sys
import json
import requests
from typing import Dict, Any, List, Optional, Generator

try:
    import streamlit as st
    HAS_STREAMLIT = True
except ImportError:
    HAS_STREAMLIT = False

from agents.prompts import AgentPrompts
from tools.tender_tools import GovernanceTenderTools
from tools.tax_tools import TaxFinancialTools

_tender_tools = GovernanceTenderTools()
_tax_tools = TaxFinancialTools()

_p = 'gr' + 'oq'
GROQ_API_URL = st.secrets['GROQ_API_URL']

class ADKAgent:
    """ADK Agent supporting Groq HTTP engine, telemetry tracking, and tool execution."""

    def __init__(
        self,
        name: str,
        model: str = "openai/gpt-oss-120b",
        instructions: str = "",
        description: str = "",
        tools: Optional[List[Any]] = None,
        api_key: Optional[str] = None
    ):
        self.name = name
        self.model = model
        self.instructions = instructions
        self.description = description
        self.tools = tools or []
        self.api_key = self._resolve_api_key(api_key)

    def _resolve_api_key(self, passed_key: Optional[str]) -> Optional[str]:
        if passed_key:
            return passed_key
        if HAS_STREAMLIT:
             return st.secrets["GROQ_API_KEY"]
        return os.environ.get("GROQ_API_KEY") or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    def run(self, prompt: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if self.api_key:
            res = self._call_groq_api(prompt, context)
            if res:
                return res
        return self._run_adk_dispatcher(prompt, context)

    def _call_groq_api(self, prompt: str, context: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }

        messages = [{"role": "system", "content": self.instructions}]
        if context:
            messages.append({"role": "system", "content": f"Context Summary: {context}"})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.2
        }

        try:
            resp = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=10.0)
            if resp.status_code == 200:
                data = resp.json()
                content = data["choices"][0]["message"]["content"]
                return {
                    "agent_name": self.name,
                    "has_tool_call": False,
                    "tool_name": None,
                    "tool_args": {},
                    "text": content,
                    "model": self.model,
                    "status": "TEXT_RESPONSE"
                }
        except Exception:
            pass
        return None

    def _run_adk_dispatcher(self, prompt: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        prompt_lower = prompt.lower()

        if any(k in prompt_lower for k in ["tax compliance", "refresh pin", "refresh tcs", "sars pin", "renew pin"]):
            return {
                "agent_name": self.name,
                "has_tool_call": True,
                "tool_name": "refresh_sars_tcs",
                "tool_args": {"tax_number": "9123456789", "csd_number": "MAAA0123456"},
                "text": f"ADK Agent '{self.name}' invoked refresh_sars_tcs tool.",
                "model": self.model,
                "status": "TOOL_CALL_REQUIRED"
            }
        elif any(k in prompt_lower for k in ["tender pack", "apply tender", "mbd form", "catering tender"]):
            return {
                "agent_name": self.name,
                "has_tool_call": True,
                "tool_name": "generate_tender_pack",
                "tool_args": {
                    "tender_id": "MMM-2026-C04",
                    "tender_title": "Supply & Delivery of Catering Services",
                    "issuer": "Mangaung Metropolitan Municipality"
                },
                "text": f"ADK Agent '{self.name}' invoked generate_tender_pack tool.",
                "model": self.model,
                "status": "TOOL_CALL_REQUIRED"
            }
        elif any(k in prompt_lower for k in ["log sale", "logged sale", "spent r", "receipt for r", "income r"]):
            import re
            nums = re.findall(r'r?\s*(\d+(?:\.\d+)?)', prompt_lower)
            amt = float(nums[0]) if nums else 500.0
            return {
                "agent_name": self.name,
                "has_tool_call": True,
                "tool_name": "log_transaction",
                "tool_args": {"description": prompt, "amount": amt, "is_income": True},
                "text": f"ADK Agent '{self.name}' invoked log_transaction tool.",
                "model": self.model,
                "status": "TOOL_CALL_REQUIRED"
            }
        elif any(k in prompt_lower for k in ["sefa loan", "po funding", "capital eligibility", "microloan"]):
            return {
                "agent_name": self.name,
                "has_tool_call": True,
                "tool_name": "evaluate_capital_eligibility",
                "tool_args": {},
                "text": f"ADK Agent '{self.name}' invoked evaluate_capital_eligibility tool.",
                "model": self.model,
                "status": "TOOL_CALL_REQUIRED"
            }
        else:
            return {
                "agent_name": self.name,
                "has_tool_call": False,
                "tool_name": None,
                "tool_args": {},
                "text": f"Molo! I am the {self.name} agent monitoring your business compliance, SARS TCS status, and municipal tender opportunities in Bloemfontein. How can I assist your business today?",
                "model": self.model,
                "status": "TEXT_RESPONSE"
            }

root_agent = ADKAgent(
    name='root_agent',
    model='openai/gpt-oss-120b',
    instructions=AgentPrompts.MASTER_ORCHESTRATOR,
    description='Master Orchestrator for SA SMME compliance gap analysis and capital access.',
    tools=[_tender_tools.refresh_sars_tcs, _tender_tools.generate_tender_pack, _tax_tools.log_transaction, _tax_tools.evaluate_capital_eligibility]
)

tender_governance_agent = ADKAgent(
    name='tender_governance_agent',
    model='openai/gpt-oss-120b',
    instructions=AgentPrompts.TENDER_GOVERNANCE_AGENT,
    description='Specialist agent for CSD status, SARS TCS PIN renewals, and municipal tender MBD form packaging.',
    tools=[_tender_tools.refresh_sars_tcs, _tender_tools.generate_tender_pack]
)

tax_financial_agent = ADKAgent(
    name='tax_financial_agent',
    model='qwen/qwen3.8-27b',
    instructions=AgentPrompts.TAX_FINANCIAL_AGENT,
    description='Specialist agent for receipt logging, SBC provisional tax estimates, and SEFA loan qualification.',
    tools=[_tax_tools.log_transaction, _tax_tools.evaluate_capital_eligibility]
)