"""Minimal Gemini REST client. The key comes from the environment or a local .env file."""
import os
import time
import requests

MODEL = os.environ.get("STUDYBUDD_MODEL", "gemini-3.5-flash-lite")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


MAX_TRIES = 3  # retry rate limits and server errors; the app falls back to the fixed pipeline if all fail
BACKOFF = 1.0
RETRY_STATUS = (429, 500, 502, 503, 504)


class LLMError(RuntimeError):
    pass


def load_env(path=".env"):
    if os.path.exists(path):
        for line in open(path):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


class Gemini:
    def __init__(self, api_key=None, model=None):
        load_env()
        self.key = api_key or os.environ.get("GEMINI_API_KEY")
        if not self.key:
            raise LLMError("GEMINI_API_KEY is not set")
        self.model = model or os.environ.get("STUDYBUDD_MODEL", MODEL)

    def generate(self, contents, system=None, tools=None, force_tool=False, json_mode=False):
        body = {"contents": contents, "generationConfig": {"temperature": 0}}
        if system:
            body["systemInstruction"] = {"parts": [{"text": system}]}
        if tools:
            body["tools"] = [{"functionDeclarations": tools}]
            if force_tool:
                body["toolConfig"] = {"functionCallingConfig": {"mode": "ANY"}}
        if json_mode:
            body["generationConfig"]["responseMimeType"] = "application/json"
        last = None
        for attempt in range(MAX_TRIES):
            try:
                r = requests.post(URL.format(self.model), json=body, headers={"x-goog-api-key": self.key}, timeout=60)
                if r.status_code in RETRY_STATUS and attempt < MAX_TRIES - 1:
                    last = f"HTTP {r.status_code}"
                    time.sleep(min(5.0, float(r.headers.get("Retry-After", 0) or 0) or BACKOFF * 2 ** attempt))
                    continue
                r.raise_for_status()
                return r.json()["candidates"][0]["content"]
            except (requests.ConnectionError, requests.Timeout) as e:
                last = type(e).__name__
                if attempt < MAX_TRIES - 1:
                    time.sleep(BACKOFF * 2 ** attempt)
                    continue
                raise LLMError(f"Gemini request failed: {last}") from e
            except (requests.RequestException, KeyError, IndexError, ValueError) as e:
                # never echo the request (it carries the key header)
                raise LLMError(f"Gemini request failed: {type(e).__name__}") from e
        raise LLMError(f"Gemini request failed: {last}")

    def text(self, prompt, **kw):
        content = self.generate([{"role": "user", "parts": [{"text": prompt}]}], **kw)
        return "".join(p.get("text", "") for p in content.get("parts", []))
