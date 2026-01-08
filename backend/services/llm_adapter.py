"""
Provider-agnostic LLM adapter for Turning Point Engine
Supports OpenAI, Anthropic, and Gemini with easy provider swapping
"""
import os
import json
import logging
from typing import List, Dict, Any, Optional
from abc import ABC, abstractmethod
from config import settings

logger = logging.getLogger(__name__)


class LLMProvider(ABC):
    """Abstract base class for LLM providers"""
    
    @abstractmethod
    async def complete(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """Send messages and get completion"""
        pass
    
    @abstractmethod
    async def extract_json(self, prompt: str, system_prompt: str = None) -> Dict:
        """Extract structured JSON from prompt"""
        pass


class OpenAIProvider(LLMProvider):
    """OpenAI API provider"""
    
    def __init__(self, api_key: str, model: str = "gpt-4o"):
        self.api_key = api_key
        self.model = model
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(
                base_url="https://api.openai.com/v1",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                timeout=60.0
            )
        return self._client
    
    async def complete(self, messages: List[Dict[str, str]], **kwargs) -> str:
        response = await self.client.post(
            "/chat/completions",
            json={
                "model": self.model,
                "messages": messages,
                **kwargs
            }
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]
    
    async def extract_json(self, prompt: str, system_prompt: str = None) -> Dict:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await self.complete(
            messages,
            response_format={"type": "json_object"}
        )
        return json.loads(response)


class AnthropicProvider(LLMProvider):
    """Anthropic Claude API provider"""
    
    def __init__(self, api_key: str, model: str = "claude-sonnet-4-5-20250929"):
        self.api_key = api_key
        self.model = model
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(
                base_url="https://api.anthropic.com/v1",
                headers={
                    "x-api-key": self.api_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json"
                },
                timeout=60.0
            )
        return self._client
    
    async def complete(self, messages: List[Dict[str, str]], **kwargs) -> str:
        # Extract system message if present
        system = None
        user_messages = []
        for msg in messages:
            if msg["role"] == "system":
                system = msg["content"]
            else:
                user_messages.append(msg)
        
        payload = {
            "model": self.model,
            "messages": user_messages,
            "max_tokens": kwargs.get("max_tokens", 4096)
        }
        if system:
            payload["system"] = system
        
        response = await self.client.post("/messages", json=payload)
        response.raise_for_status()
        data = response.json()
        return data["content"][0]["text"]
    
    async def extract_json(self, prompt: str, system_prompt: str = None) -> Dict:
        system = system_prompt or "You are a helpful assistant that outputs valid JSON."
        system += "\n\nAlways respond with valid JSON only, no other text."
        
        messages = [{"role": "user", "content": prompt}]
        response = await self.complete(
            [{"role": "system", "content": system}] + messages
        )
        
        # Extract JSON from response
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            # Try to extract JSON from markdown code block
            import re
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response)
            if match:
                return json.loads(match.group(1))
            raise


class GeminiProvider(LLMProvider):
    """Google Gemini API provider"""
    
    def __init__(self, api_key: str, model: str = "gemini-2.0-flash"):
        self.api_key = api_key
        self.model = model
        self._client = None
    
    @property
    def client(self):
        if self._client is None:
            import httpx
            self._client = httpx.AsyncClient(
                base_url="https://generativelanguage.googleapis.com/v1beta",
                timeout=60.0
            )
        return self._client
    
    async def complete(self, messages: List[Dict[str, str]], **kwargs) -> str:
        # Convert to Gemini format
        contents = []
        system_instruction = None
        
        for msg in messages:
            if msg["role"] == "system":
                system_instruction = msg["content"]
            else:
                role = "user" if msg["role"] == "user" else "model"
                contents.append({
                    "role": role,
                    "parts": [{"text": msg["content"]}]
                })
        
        payload = {"contents": contents}
        if system_instruction:
            payload["system_instruction"] = {"parts": [{"text": system_instruction}]}
        
        response = await self.client.post(
            f"/models/{self.model}:generateContent?key={self.api_key}",
            json=payload
        )
        response.raise_for_status()
        data = response.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]
    
    async def extract_json(self, prompt: str, system_prompt: str = None) -> Dict:
        system = system_prompt or "You are a helpful assistant."
        system += "\n\nRespond with valid JSON only."
        
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt}
        ]
        response = await self.complete(messages)
        
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            import re
            match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', response)
            if match:
                return json.loads(match.group(1))
            raise


def get_llm_provider() -> LLMProvider:
    """
    Factory function to get configured LLM provider.
    Reads from environment: LLM_PROVIDER, LLM_MODEL, LLM_API_KEY
    """
    provider_name = settings.LLM_PROVIDER.lower()
    model = settings.LLM_MODEL
    api_key = settings.LLM_API_KEY
    
    if not api_key:
        logger.warning("LLM_API_KEY not set. LLM features will fail.")
    
    providers = {
        "openai": lambda: OpenAIProvider(api_key, model or "gpt-4o"),
        "anthropic": lambda: AnthropicProvider(api_key, model or "claude-sonnet-4-5-20250929"),
        "gemini": lambda: GeminiProvider(api_key, model or "gemini-2.0-flash"),
    }
    
    if provider_name not in providers:
        raise ValueError(f"Unknown LLM provider: {provider_name}. Supported: {list(providers.keys())}")
    
    logger.info(f"Using LLM provider: {provider_name}, model: {model}")
    return providers[provider_name]()


# Singleton instance
_llm_instance: Optional[LLMProvider] = None


def get_llm() -> LLMProvider:
    """Get singleton LLM provider instance"""
    global _llm_instance
    if _llm_instance is None:
        _llm_instance = get_llm_provider()
    return _llm_instance
