"""Provider-independent conversational LLM adapter for NIVARAN.

This module provides advisory LLM inference for grievance understanding.
LLM output is NEVER authoritative - deterministic policy (app.policy) and
explicit citizen confirmation remain the sole authorities for actions.

Supported providers (configurable via NIVARAN_LLM_PROVIDER):
- local: transformers-based local model (default: Qwen/Qwen2.5-1.5B-Instruct)
- openai_compatible: any OpenAI-compatible API (requires NIVARAN_LLM_API_KEY, NIVARAN_LLM_BASE_URL)
- none: deterministic fallback only (no LLM inference)

Environment variables:
- NIVARAN_LLM_PROVIDER: local | openai_compatible | none (default: local)
- NIVARAN_LLM_MODEL: model ID (default: Qwen/Qwen2.5-1.5B-Instruct for local)
- NIVARAN_LLM_API_KEY: API key for openai_compatible provider
- NIVARAN_LLM_BASE_URL: base URL for openai_compatible provider
- NIVARAN_LLM_TIMEOUT: request timeout seconds (default: 30)
- NIVARAN_LLM_MAX_TOKENS: max generation tokens (default: 512)
"""
from .adapter import LLMAdapter, LLMResult, get_llm_adapter

__all__ = ["LLMAdapter", "LLMResult", "get_llm_adapter"]
