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
            ):
                count += 1
                if count >= 5:
                    raise ModelException("OpenAI API: too many retries")
                time.sleep(10)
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

        return [choice.message.content for choice in chat.choices]
