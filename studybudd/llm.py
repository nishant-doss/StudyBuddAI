"""Minimal Gemini REST client. The key comes from the environment or a local .env file."""
import os
import requests

MODEL = os.environ.get("STUDYBUDD_MODEL", "gemini-3.5-flash-lite")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"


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
        try:
            r = requests.post(URL.format(self.model), json=body, headers={"x-goog-api-key": self.key}, timeout=60)
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]
        except (requests.RequestException, KeyError, IndexError, ValueError) as e:
            # never echo the request (it carries the key header)
            raise LLMError(f"Gemini request failed: {type(e).__name__}") from e

    def text(self, prompt, **kw):
        content = self.generate([{"role": "user", "parts": [{"text": prompt}]}], **kw)
        return "".join(p.get("text", "") for p in content.get("parts", []))
