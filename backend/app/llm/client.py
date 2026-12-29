"""Client for any OpenAI-compatible chat completions API (Groq, OpenAI, Ollama, ...)."""

import json
import logging
import re
import time
from typing import Protocol

import httpx2

from app.core.config import Settings
from app.core.errors import LLMNotConfiguredError, UpstreamError

logger = logging.getLogger(__name__)


class LLM(Protocol):
    @property
    def configured(self) -> bool: ...

    def complete(self, system: str, user: str, *, json_mode: bool = False) -> str: ...


class OpenAICompatibleLLM:
    def __init__(self, settings: Settings, transport: httpx2.BaseTransport | None = None) -> None:
        self.settings = settings
        self._http = httpx2.Client(
            timeout=httpx2.Timeout(settings.llm_timeout_seconds, connect=10), transport=transport
        )

    @property
    def configured(self) -> bool:
        return self.settings.llm_configured

    def close(self) -> None:
        self._http.close()

    def complete(self, system: str, user: str, *, json_mode: bool = False) -> str:
        if not self.configured:
            raise LLMNotConfiguredError()
        payload: dict = {
            "model": self.settings.llm_model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        headers = {}
        if key := self.settings.llm_api_key:
            headers["Authorization"] = f"Bearer {key.get_secret_value()}"
        url = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"

        for attempt in range(3):
            try:
                response = self._http.post(url, json=payload, headers=headers)
            except httpx2.TimeoutException as error:
                raise UpstreamError("The LLM request timed out") from error
            except httpx2.HTTPError as error:
                raise UpstreamError("Could not reach the LLM API") from error
            if response.status_code in (429, 502, 503) and attempt < 2:
                time.sleep(2**attempt)
                continue
            if response.status_code >= 400:
                logger.warning("LLM API returned %s", response.status_code)
                raise UpstreamError(f"The LLM API returned status {response.status_code}")
            try:
                content = response.json()["choices"][0]["message"]["content"]
            except (ValueError, KeyError, IndexError, TypeError) as error:
                raise UpstreamError("The LLM API returned an unexpected response") from error
            if not content:
                raise UpstreamError("The LLM returned an empty answer")
            return content
        raise UpstreamError("The LLM API is unavailable")


def parse_json_object(text: str) -> dict:
    """Models often wrap JSON in prose or code fences."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        value = json.loads(match.group() if match else text)
    except (ValueError, RecursionError) as error:
        raise UpstreamError("The LLM did not return valid JSON") from error
    if not isinstance(value, dict):
        raise UpstreamError("The LLM did not return a JSON object")
    return value
