from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

import requests
from requests import HTTPError


@dataclass
class OpenAIProvider:
    api_key: str
    model: str
    base_url: str
    timeout_seconds: int = 90

    def review(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url.rstrip('/')}/responses"
        payload = {
            "model": self.model,
            "instructions": system_prompt,
            "input": user_prompt,
        }
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=self.timeout_seconds,
        )
        try:
            response.raise_for_status()
        except HTTPError as exc:
            body_preview = response.text[:1200]
            raise RuntimeError(
                f"OpenAI request failed with status {response.status_code}: {body_preview}"
            ) from exc
        return parse_json_response(extract_openai_text(response.json()))


def extract_openai_text(data: dict[str, Any]) -> str:
    output_text = data.get("output_text")
    if isinstance(output_text, str) and output_text.strip():
        return output_text

    output = data.get("output")
    if isinstance(output, list):
        chunks: list[str] = []
        for item in output:
            if not isinstance(item, dict):
                continue
            content = item.get("content")
            if not isinstance(content, list):
                continue
            for block in content:
                if not isinstance(block, dict):
                    continue
                text = block.get("text")
                if isinstance(text, str) and text.strip():
                    chunks.append(text)
        if chunks:
            return "\n".join(chunks)

    raise ValueError("Could not extract text from OpenAI response")


def parse_json_response(text: str) -> dict[str, Any]:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        for index, char in enumerate(text):
            if char != "{":
                continue
            try:
                parsed, _ = decoder.raw_decode(text[index:])
            except json.JSONDecodeError:
                continue
            if isinstance(parsed, dict):
                return parsed

    raise ValueError("LLM response did not include a valid JSON object")
