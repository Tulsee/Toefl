"""Structured inference through the loopback Ollama service."""

from __future__ import annotations

import json
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

MAX_MODEL_RESPONSE = 2 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def ask(model: str, instructions: str, prompt: dict, schema: dict, timeout: float = 180) -> dict:
    body = json.dumps({
        "model": model,
        "stream": False,
        "think": False,
        "format": schema,
        "messages": [{"role": "system", "content": instructions},
                     {"role": "user", "content": json.dumps(prompt, ensure_ascii=False)}],
    }).encode("utf-8")
    request = Request("http://127.0.0.1:11434/api/chat", data=body, headers={"Content-Type": "application/json"})
    # An environment proxy must never receive prompts or learner responses.
    with build_opener(ProxyHandler({}), NoRedirect()).open(request, timeout=timeout) as response:
        raw = response.read(MAX_MODEL_RESPONSE + 1)
    if len(raw) > MAX_MODEL_RESPONSE:
        raise ValueError("The local model response exceeded the size limit.")
    result = json.loads(json.loads(raw)["message"]["content"])
    if not isinstance(result, dict):
        raise ValueError("The local model returned an invalid object.")
    return result
