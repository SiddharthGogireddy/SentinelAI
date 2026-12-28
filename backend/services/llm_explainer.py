import os

import requests

# Not "localhost": on Windows that adds about 2 seconds to every request.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/generate")
MODEL = os.getenv("OLLAMA_MODEL", "llama3:8b")


def build_prompt(clause: str, labels: list) -> str:
    return f"""
You are a privacy and security expert.

Analyze this privacy policy clause:

Clause:
{clause}

Detected Permissions:
{', '.join(labels)}

Return the response in exactly this format:

Why Flagged:
<response>

Commonness:
<response>

User Impact:
<response>

Recommendation:
<response>

Keep each section concise and user-friendly.
"""


def explain_clause(clause: str, labels: list) -> str:
    """
    Ask the local LLM (Ollama) to explain a flagged clause.
    """

    response = requests.post(
        OLLAMA_URL,
        json={
            "model": MODEL,
            "prompt": build_prompt(clause, labels),
            "stream": False,
        },
        timeout=120,
    )

    response.raise_for_status()

    return response.json()["response"].strip()
