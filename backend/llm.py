"""Asks Gemini for a JSON answer."""

import json
import os
from pathlib import Path

import httpx2
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]  # the second is a backup


class AIError(Exception):
    """No model gave a usable answer."""


def has_key():
    return bool(os.getenv("GEMINI_API_KEY"))


def ask_ai(prompt):
    """Return (answer, model_name). Try the backup model if the first one fails."""
    problems = []
    for model in MODELS:
        try:
            response = httpx2.post(
                URL,
                headers={"Authorization": f"Bearer {os.getenv('GEMINI_API_KEY')}"},
                json={"model": model, "messages": [{"role": "user", "content": prompt}]},
                timeout=30,
            )
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
            # Some models wrap JSON in ```json ... ```, so keep only the list itself.
            return json.loads(text[text.index("[") : text.rindex("]") + 1]), model
        except httpx2.HTTPStatusError as error:
            problems.append(f"{model}: error {error.response.status_code}")
        except httpx2.TransportError:
            problems.append(f"{model} could not be reached, so check the internet connection")
        except (httpx2.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
            problems.append(f"{model}: {type(error).__name__}")
    raise AIError("; ".join(problems))
