"""Provider abstraction for tool-calling LLMs with Google Gemini (`google-genai`) implementation."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.core.config import get_settings


@dataclass
class ToolCallRequest:
    name: str
    arguments: dict[str, Any]
    call_id: str | None = None


@dataclass
class LLMResponse:
    text: str = ""
    tool_calls: list[ToolCallRequest] = field(default_factory=list)
    raw_content: Any = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


class BaseLLMProvider(ABC):
    """Abstract provider interface so another tool-calling LLM can be plugged in easily."""

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        ...


class GeminiProvider(BaseLLMProvider):
    """Google Gemini API provider using the official `google-genai` SDK and native function calling."""

    def __init__(self, api_key: str | None = None, model: str | None = None):
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.gemini_api_key
        self.model = model or settings.gemini_model
        self._client = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    def _get_client(self):
        if self._client is None:
            from google import genai

            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def _build_tools(self, tools: list[dict[str, Any]]):
        from google.genai import types

        declarations = []
        for spec in tools:
            declarations.append(
                types.FunctionDeclaration(
                    name=spec["name"],
                    description=spec["description"],
                    parameters_json_schema=spec["parameters"],
                )
            )
        return [types.Tool(function_declarations=declarations)]

    def _build_contents(self, messages: list[dict[str, Any]]):
        from google.genai import types

        contents: list[types.Content] = []
        for msg in messages:
            role = msg["role"]
            if role == "user":
                contents.append(types.Content(role="user", parts=[types.Part.from_text(text=msg["content"])]))
            elif role == "assistant":
                if msg.get("raw_content") is not None:
                    contents.append(msg["raw_content"])
                else:
                    contents.append(
                        types.Content(role="model", parts=[types.Part.from_text(text=msg.get("content", ""))])
                    )
            elif role == "tool_results":
                parts = [
                    types.Part.from_function_response(name=tr["name"], response=tr["response"])
                    for tr in msg["results"]
                ]
                contents.append(types.Content(role="user", parts=parts))
        return contents

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
    ) -> LLMResponse:
        from google.genai import types

        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            tools=self._build_tools(tools),
            temperature=0.2,
        )
        response = client.models.generate_content(
            model=self.model,
            contents=self._build_contents(messages),
            config=config,
        )

        text_parts: list[str] = []
        tool_calls: list[ToolCallRequest] = []
        raw_content = None

        if response.candidates and response.candidates[0].content:
            raw_content = response.candidates[0].content
            for part in raw_content.parts or []:
                if getattr(part, "text", None):
                    text_parts.append(part.text)
                if getattr(part, "function_call", None):
                    fc = part.function_call
                    tool_calls.append(
                        ToolCallRequest(
                            name=fc.name,
                            arguments=dict(fc.args or {}),
                            call_id=getattr(fc, "id", None),
                        )
                    )

        usage = getattr(response, "usage_metadata", None)
        prompt_tokens = int(getattr(usage, "prompt_token_count", 0) or 0)
        completion_tokens = int(getattr(usage, "candidates_token_count", 0) or 0)
        total_tokens = int(getattr(usage, "total_token_count", 0) or (prompt_tokens + completion_tokens))

        return LLMResponse(
            text="\n".join(text_parts).strip(),
            tool_calls=tool_calls,
            raw_content=raw_content,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )


def get_llm_provider() -> BaseLLMProvider:
    settings = get_settings()
    provider_name = (settings.llm_provider or "gemini").strip().lower()
    if provider_name == "gemini":
        return GeminiProvider()
    raise ValueError(f"Unsupported LLM_PROVIDER '{settings.llm_provider}'. Supported: gemini.")
