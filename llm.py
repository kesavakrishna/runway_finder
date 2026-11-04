"""
Tiny LLM helper for NVIDIA NIM (build.nvidia.com), which speaks the OpenAI API format.

Setup:
  pip install openai python-dotenv
  Get a free API key at https://build.nvidia.com , then put it in a .env file next to this script:
    NVIDIA_API_KEY=nvapi-...
  (or set it in your terminal; a variable already set in the terminal wins over .env)
    Windows (PowerShell):  $env:NVIDIA_API_KEY = "nvapi-..."
    macOS/Linux:           export NVIDIA_API_KEY="nvapi-..."
Optional: set NIM_MODEL to try a different model from the NIM catalog.
"""

import os

from dotenv import load_dotenv

# Load .env from this script's folder, so it works no matter which directory you run from.
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

NIM_BASE_URL = "https://integrate.api.nvidia.com/v1"
DEFAULT_MODEL = os.environ.get("NIM_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")


# Reasoning models spend tokens thinking before they answer, so leave plenty of room.
def chat(messages, model=DEFAULT_MODEL, temperature=0.2, max_tokens=16000):
    """Send a list of {"role": ..., "content": ...} messages and return the reply text."""
    from openai import OpenAI

    key = os.environ.get("NVIDIA_API_KEY")
    if not key:
        raise SystemExit("Set NVIDIA_API_KEY in a .env file next to llm.py, or in your terminal "
                         "(free key at build.nvidia.com).")
    client = OpenAI(base_url=NIM_BASE_URL, api_key=key)
    resp = client.chat.completions.create(model=model, messages=messages,
                                          temperature=temperature, max_tokens=max_tokens)
    choice = resp.choices[0]
    text = choice.message.content
    if not text:
        if choice.finish_reason == "length":
            raise SystemExit(f"{model} used all max_tokens={max_tokens} thinking and never wrote an answer. "
                             "Raise max_tokens in llm.py, or pick a different model with NIM_MODEL.")
        raise SystemExit(f"{model} returned an empty reply (finish_reason={choice.finish_reason!r}).")
    return text
