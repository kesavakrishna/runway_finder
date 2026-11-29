"""
Tiny LLM helper: every AI call in this project goes through chat() below.

HOW AN LLM API CALL WORKS
  You send a list of messages and get back the model's reply as text. Each message has a role:
    "system"     standing instructions ("You are a GIS analyst... use only numbers from the data")
    "user"       the actual request, including the data
    "assistant"  the model's earlier replies (agent_tuner.py sends these back so the model
                 remembers the conversation; the model itself has no memory between calls)
  The model never sees your files or the map data. It only sees the text in these messages.

WHICH SERVICE
  NVIDIA NIM (build.nvidia.com) hosts the model. NIM uses the same request format as OpenAI's API,
  so we use the `openai` Python library but point it at NVIDIA's address (NIM_BASE_URL).
  Nothing is sent to OpenAI.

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
import threading

from dotenv import load_dotenv

# Read .env (one line: NVIDIA_API_KEY=...) into the environment as soon as this file is imported.
# The path is built from this file's own location, so it works no matter which folder you run from.
# A key already set in the terminal is NOT overwritten.
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

NIM_BASE_URL = "https://integrate.api.nvidia.com/v1"
# The model to use, unless NIM_MODEL is set. The old default (meta/llama-3.3-70b-instruct) was
# retired by NVIDIA on 2026-08-26, which is why the scripts first failed with HTTP 410 "Gone".
DEFAULT_MODEL = os.environ.get("NIM_MODEL", "nvidia/nemotron-3.5-lightning-30b-a3b")


# Whether the last reply chat() returned was written with thinking turned off, because thinking ran
# out of room. Kept per thread: site_report.py writes its sections in parallel threads, and one
# section's fallback mustn't mark another. Read it with wrote_without_thinking().
_last = threading.local()


def wrote_without_thinking():
    """True if the last chat() reply in this thread was written with thinking off (the fallback)."""
    return getattr(_last, "no_thinking", False)


# Reasoning models spend tokens thinking before they answer, so leave plenty of room.
def chat(messages, model=DEFAULT_MODEL, temperature=0.2, max_tokens=16000, thinking=True, fallback=True):
    """
    Send a list of {"role": ..., "content": ...} messages and return the reply text.

    temperature  how random the reply is. 0 = most predictable, higher = more varied.
                 Reports use 0.2 (mostly consistent); agent_tuner.py uses 0.4 when it wants the model
                 to explore new settings and 0.1 for its final pick.
    max_tokens   the most the model may produce. A token is a piece of a word (roughly 3/4 of a word).
                 This model THINKS before it answers, and that hidden thinking counts toward the limit.
                 With the old limit of 2,000 it spent everything thinking and returned no text at all,
                 which crashed site_report.py. 16,000 leaves room for both.
    thinking     False turns the hidden thinking off: about 4x faster and it can't run out of room,
                 but it makes more mistakes. Measured on the site report: 4 wrong comparisons without
                 thinking, 0-1 with it. Fine for simple steps, like sorting feedback into a category.
    fallback     how much thinking a request needs varies a lot: the same site report took 9,300
                 thinking tokens once and ran past 16,000 the next time. So when thinking runs out of
                 room, try once more, then once with thinking off, before giving up.
    """
    from openai import OpenAI       # imported here, not at the top, so it's only needed when a call is made

    key = os.environ.get("NVIDIA_API_KEY")
    if not key:
        # SystemExit stops the program with this message instead of a long error traceback.
        raise SystemExit("Set NVIDIA_API_KEY in a .env file next to llm.py, or in your terminal "
                         "(free key at build.nvidia.com).")
    client = OpenAI(base_url=NIM_BASE_URL, api_key=key)
    attempts = [True, True, False] if thinking and fallback else [thinking]
    for i, think in enumerate(attempts):
        text, finish = one_call(client, model, messages, temperature, max_tokens, think)
        # finish_reason says why the model stopped: "stop" = it finished normally, "length" = it hit
        # max_tokens. That's running out of room whether or not it had started its answer: with
        # text, the answer was cut off partway (seen in a real run: 14,300 thinking + 1,700 answer).
        ran_out = finish == "length"
        if text and not ran_out:
            _last.no_thinking = thinking and not think
            return text
        if not ran_out:
            raise SystemExit(f"{model} returned an empty reply (finish_reason={finish!r}).")
        if i < len(attempts) - 1:
            mode = "with thinking" if attempts[i + 1] else "with thinking OFF"
            where = "partway through its answer" if text else "while thinking"
            print(f"{model} ran out of room {where}; trying again {mode}.")
    raise SystemExit(f"{model} used all max_tokens={max_tokens} thinking and never wrote an answer. "
                     "Raise max_tokens in llm.py, or pick a different model with NIM_MODEL.")


def one_call(client, model, messages, temperature, max_tokens, think):
    """One request. Returns (reply text or None, finish_reason)."""
    # NIM's switch for this model's thinking. (A "/no_think" line in the prompt was tested and ignored.)
    extra = {} if think else {"extra_body": {"chat_template_kwargs": {"enable_thinking": False}}}
    resp = client.chat.completions.create(model=model, messages=messages, temperature=temperature,
                                          max_tokens=max_tokens, **extra)
    choice = resp.choices[0]        # the API can return several alternative replies; we ask for one
    return choice.message.content, choice.finish_reason
