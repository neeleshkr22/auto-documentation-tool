# OpenAI client construction

from openai import OpenAI
from .settings import get_settings
from typing import Optional

_client = None
_dynamic_key = None

def set_openai_key(api_key: str):
    """Set a dynamic OpenAI API key (for web service usage)"""
    global _client, _dynamic_key
    _dynamic_key = api_key
    _client = None  # Reset client to use new key

def openai_client() -> OpenAI:
    global _client, _dynamic_key
    if _client is None:
        # Use dynamic key if set, otherwise fall back to settings
        if _dynamic_key:
            api_key = _dynamic_key
        else:
            s = get_settings()
            api_key = s.openai_api_key
        
        masked = f"{api_key[:10]}..." if len(api_key) >= 10 else "**********"
        # print(f"Loaded key: {masked}")
        _client = OpenAI(api_key=api_key)
    return _client
