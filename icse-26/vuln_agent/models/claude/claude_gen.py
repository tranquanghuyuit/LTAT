import os
import time
from datetime import datetime

import requests


class ClaudeGen:
    def __init__(self, model, logger):
        self.api_key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("OPENAI_API_KEY")
        self.base_url = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")
        self.model = os.environ.get("ANTHROPIC_MODEL") or model
        self.max_tokens = int(os.environ.get("ANTHROPIC_MAX_TOKENS", "8192"))
        self.logger = logger

    def __str__(self):
        return self.model

    def _endpoint(self):
        if self.base_url.endswith("/v1/messages"):
            return self.base_url
        if self.base_url.endswith("/v1"):
            return f"{self.base_url}/messages"
        return f"{self.base_url}/v1/messages"

    def _convert_messages(self, messages):
        system_parts = []
        converted = []
        for message in messages:
            role = message.get("role", "user")
            content = message.get("content", "")
            if isinstance(content, list):
                text_parts = []
                for item in content:
                    if isinstance(item, dict):
                        text_parts.append(str(item.get("text", "")))
                    else:
                        text_parts.append(str(item))
                content = "\n".join(text_parts)
            if role == "system":
                system_parts.append(str(content))
            elif role in {"user", "assistant"}:
                converted.append({"role": role, "content": str(content)})
            else:
                converted.append({"role": "user", "content": str(content)})
        return "\n\n".join(system_parts), converted

    def gen(self, messages, temperature=0, top_k=1, cache=False):
        del cache
        from .. import ModelException

        if top_k != 1:
            self.logger.log_failure("ClaudeGen currently supports top_k=1 only")
            raise ModelException("ClaudeGen currently supports top_k=1 only")
        if not self.api_key:
            raise ModelException("Missing ANTHROPIC_API_KEY or OPENAI_API_KEY for Claude API")

        system_prompt, converted_messages = self._convert_messages(messages)
        payload = {
            "model": self.model,
            "messages": converted_messages,
            "max_tokens": self.max_tokens,
            "temperature": temperature,
        }
        if system_prompt:
            payload["system"] = system_prompt

        headers = {
            "content-type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }

        start_time = time.time()
        start_time_str = f"{datetime.now()}"
        last_error = None
        for attempt in range(6):
            try:
                response = requests.post(
                    self._endpoint(),
                    headers=headers,
                    json=payload,
                    timeout=120,
                )
                if response.status_code in {429, 500, 502, 503, 504}:
                    last_error = f"HTTP {response.status_code}: {response.text[:500]}"
                    time.sleep(2 ** attempt)
                    continue
                if response.status_code >= 400:
                    raise ModelException(f"Claude API error HTTP {response.status_code}: {response.text[:1000]}")
                data = response.json()
                break
            except requests.RequestException as exc:
                last_error = str(exc)
                time.sleep(2 ** attempt)
        else:
            self.logger.log_failure(f"Max retries exceeded for Claude API: {last_error}")
            raise ModelException(f"Max retries exceeded for Claude API: {last_error}")

        elapsed_time = time.time() - start_time
        content = data.get("content", [])
        if isinstance(content, str):
            text = content
        else:
            text = "".join(
                item.get("text", "") if isinstance(item, dict) else str(item)
                for item in content
            )
        if not text:
            raise ModelException(f"Claude API returned no text content: {str(data)[:1000]}")

        usage = data.get("usage", {})
        self.logger.log_action({
            "type": "llm_call",
            "input_tokens": int(usage.get("input_tokens", 0) or 0),
            "cached_tokens": int(usage.get("cache_read_input_tokens", 0) or 0),
            "output_tokens": int(usage.get("output_tokens", 0) or 0),
            "cost": 0.0,
            "start_time": start_time_str,
            "elapsed_time": elapsed_time,
        })
        return [text]
