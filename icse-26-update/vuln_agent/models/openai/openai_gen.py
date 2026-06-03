import json
import os
import time
from datetime import datetime

import openai
from openai import OpenAI


class OpenAIGen:
    def __init__(self, model, logger=None):
        self.model = os.environ.get("OPENAI_MODEL") or model
        self.logger = logger
        kwargs = {"api_key": os.environ["OPENAI_API_KEY"]}
        kwargs["timeout"] = float(os.environ.get("OPENAI_TIMEOUT", "180"))
        kwargs["max_retries"] = int(os.environ.get("OPENAI_MAX_RETRIES", "1"))
        base_url = os.environ.get("OPENAI_BASE_URL")
        if base_url:
            kwargs["base_url"] = base_url
        self.client = OpenAI(**kwargs)

    def __str__(self):
        return self.model

    def gen(self, messages, temperature=0, seed=True, top_k=1, cache=False):
        del cache
        from .. import ModelException

        if top_k != 1 and temperature == 0:
            raise ModelException("Top k sampling requires a non-zero temperature")

        start_time = time.time()
        start_time_str = f"{datetime.now()}"
        count = 0
        max_attempts = int(os.environ.get("OPENAI_RESPONSE_RETRIES", "3"))
        while True:
            try:
                kwargs = {
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "n": top_k,
                }
                if seed:
                    kwargs["seed"] = 42
                chat = self.client.chat.completions.create(**kwargs)
                outputs = self._extract_choices(chat)
                if not any((item or "").strip() for item in outputs):
                    raise ModelException("OpenAI API returned empty text content")
                break
            except openai.BadRequestError as e:
                raise ModelException(f"Encountered an error with OpenAI API {e}")
            except (
                openai.RateLimitError,
                openai.APIConnectionError,
                openai.APITimeoutError,
                openai.ConflictError,
                openai.InternalServerError,
                openai.UnprocessableEntityError,
            ) as exc:
                count += 1
                if count >= max_attempts:
                    raise ModelException(f"OpenAI API: too many retries ({exc})")
                time.sleep(10)
            except ModelException as exc:
                count += 1
                if count >= max_attempts:
                    raise
                if self.logger:
                    self.logger.log_status(f"OpenAI API returned unusable content; retrying ({count}/{max_attempts}): {exc}")
                time.sleep(2)
            except Exception as exc:
                raise ModelException(f"OpenAI API: {exc}")

        elapsed_time = time.time() - start_time
        usage = getattr(chat, "usage", None)
        if self.logger and usage:
            self.logger.log_action({
                "type": "llm_call",
                "input_tokens": int(getattr(usage, "prompt_tokens", 0) or 0),
                "cached_tokens": 0,
                "output_tokens": int(getattr(usage, "completion_tokens", 0) or 0),
                "cost": 0.0,
                "start_time": start_time_str,
                "elapsed_time": elapsed_time,
            })
        elif self.logger:
            self.logger.log_action({
                "type": "llm_call",
                "input_tokens": 0,
                "cached_tokens": 0,
                "output_tokens": 0,
                "cost": 0.0,
                "start_time": start_time_str,
                "elapsed_time": elapsed_time,
                "response_shape": type(chat).__name__,
            })

        return outputs

    def _extract_choices(self, chat):
        from .. import ModelException

        if isinstance(chat, str):
            sse_text = self._extract_sse_text(chat)
            if sse_text is not None:
                if sse_text.strip():
                    return [sse_text]
                raise ModelException("OpenAI API returned an empty SSE stream")
            if chat.strip():
                return [chat]
            raise ModelException("OpenAI API returned an empty string")

        if isinstance(chat, dict):
            choices = chat.get("choices")
            if isinstance(choices, list) and choices:
                outputs = []
                for choice in choices:
                    if not isinstance(choice, dict):
                        outputs.append(str(choice))
                        continue
                    message = choice.get("message", {})
                    if isinstance(message, dict):
                        outputs.append(str(message.get("content", "")))
                    else:
                        outputs.append(str(message))
                outputs = [item for item in outputs if item.strip()]
                if outputs:
                    return outputs
                raise ModelException("OpenAI API returned choices without text content")
            for key in ("content", "text", "message"):
                if key in chat and chat[key]:
                    return [str(chat[key])]

        choices = getattr(chat, "choices", None)
        if choices:
            outputs = []
            for choice in choices:
                message = getattr(choice, "message", None)
                content = getattr(message, "content", None)
                if content is None:
                    content = getattr(choice, "text", None)
                outputs.append(str(content or ""))
            outputs = [item for item in outputs if item.strip()]
            if outputs:
                return outputs
            raise ModelException("OpenAI API returned choices without text content")

        raise ModelException(f"OpenAI API returned an unsupported response shape: {type(chat).__name__}")

    def _extract_sse_text(self, text):
        saw_sse = False
        chunks = []
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line.startswith("data:"):
                continue
            saw_sse = True
            payload = line[len("data:"):].strip()
            if not payload or payload == "[DONE]":
                continue
            try:
                data = json.loads(payload)
            except json.JSONDecodeError:
                continue
            for key in ("content", "text", "message"):
                value = data.get(key)
                if isinstance(value, str):
                    chunks.append(value)
            choices = data.get("choices") or []
            for choice in choices:
                if not isinstance(choice, dict):
                    continue
                for key in ("delta", "message"):
                    block = choice.get(key) or {}
                    if isinstance(block, dict) and isinstance(block.get("content"), str):
                        chunks.append(block["content"])
                if isinstance(choice.get("text"), str):
                    chunks.append(choice["text"])
        if not saw_sse:
            return None
        return "".join(chunks)
