import httpx
import json
from app.core.config import settings


class LLMError(Exception):
    def __init__(self, status: int, retry_after: str | None, body: str):
        super().__init__(f"LLM error {status}: {body[:200]}")
        self.status = status
        self.retry_after = retry_after
        self.body = body


class GroqClient:
    def __init__(self):
        self.api_key = settings.GROQ_API_KEY
        self.model = settings.GROQ_MODEL
        self.url = "https://api.groq.com/openai/v1/chat/completions"

    def _headers(self):
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    # Non-streaming call (used by log analyzer)
    async def chat(self, messages: list[dict]) -> str:
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1500,
            "reasoning_effort": "low",
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(self.url, headers=self._headers(), json=payload)
            if response.status_code >= 400:
                raise LLMError(response.status_code, response.headers.get("retry-after"), response.text)
            choices = response.json().get("choices", [])
            content = choices[0]["message"].get("content") if choices else None
            return content or "No response generated."

    # Streaming call (used by chat)
    async def stream_chat(self, messages: list[dict], web_search: bool = False):
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1500,
            "stream": True,
        }
        payload["reasoning_effort"] = "medium" if web_search else "low"
        if web_search:
            payload["tools"] = [{"type": "browser_search"}]
            payload["tool_choice"] = "auto"
        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream("POST", self.url, headers=self._headers(), json=payload) as response:
                if response.status_code >= 400:
                    body = (await response.aread()).decode(errors="ignore")
                    raise LLMError(response.status_code, response.headers.get("retry-after"), body)
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            delta = json.loads(data_str)["choices"][0]["delta"]
                            if delta.get("content") is not None:
                                yield delta["content"]
                        except Exception:
                            pass


llm_client = GroqClient()
