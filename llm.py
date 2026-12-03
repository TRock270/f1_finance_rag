"""One small helper to talk to an AI model.

Both OpenRouter (which gives us Claude) and Google's Gemini API offer an
"OpenAI-compatible" endpoint. So one client works for both: only the web
address, the key and the model name change.

  provider "claude"  -> Claude Sonnet 5.5 via OpenRouter (dev, tests, demo briefs)
  provider "gemini"  -> Gemini free tier via Google AI Studio (live button in the app)

Keys come from a .env file on your Mac, or from Streamlit secrets in the cloud.
Never write a key into the code.
"""
import json
import os
import re

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

PROVIDERS = {
    "claude": {
        "base_url": "https://openrouter.ai/api/v1",
        "key_name": "OPENROUTER_API_KEY",
        "model": "anthropic/claude-sonnet-5.5",
        "label": "Claude Sonnet 5.5 (via OpenRouter)",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_name": "GEMINI_API_KEY",
        "model": "gemini-3.5-flash-lite",
        "label": "Gemini 3.5 Flash-Lite (Google free tier)",
    },
}


def get_key(name):
    """Look for a key in the environment (.env), then in Streamlit secrets."""
    if os.getenv(name):
        return os.getenv(name)
    try:
        import streamlit as st
        return st.secrets.get(name)
    except Exception:
        return None


def ask_json(provider, system_prompt, user_prompt):
    """Send one request and return (parsed JSON dict, raw text, cut_off).

    cut_off is True when the model hit the length limit before finishing.
    """
    cfg = PROVIDERS[provider]
    key = get_key(cfg["key_name"])
    if not key:
        raise RuntimeError(f"No {cfg['key_name']} found. Put it in .env (local) or Streamlit secrets (cloud).")
    client = OpenAI(base_url=cfg["base_url"], api_key=key)
    response = client.chat.completions.create(
        model=cfg["model"],
        temperature=0,  # as repeatable as possible
        max_tokens=6000,  # long articles with many edits need room
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    raw = response.choices[0].message.content or ""
    cut_off = response.choices[0].finish_reason == "length"
    return parse_json(raw), raw, cut_off


def parse_json(text):
    """Models sometimes wrap JSON in ```json fences or add a sentence. Pull out the {...} part."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
