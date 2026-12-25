"""OpenAI-compatible Chat Completions adapter."""

from agent import config


class LLM:
    def __init__(self, client=None):
        if client is None:
            if not config.API_KEY.strip():
                raise ValueError("Set LLM_API_KEY in .env or your environment")
            from openai import OpenAI

            client = OpenAI(
                base_url=config.BASE_URL,
                api_key=config.API_KEY,
                timeout=config.TIMEOUT,
                max_retries=0,
            )
        self.client = client

    def send_message(
        self, messages: list[dict], tools: list[dict] | None = None
    ) -> dict:
        body = {"model": config.MODEL, "messages": messages}
        if tools:
            body["tools"] = tools
        response = self.client.chat.completions.create(**body)
        message = response.choices[0].message
        reply = {"role": "assistant", "content": message.content}
        if message.tool_calls:
            reply["tool_calls"] = [
                call.model_dump(exclude_none=True) for call in message.tool_calls
            ]
        return reply
