"""One call to an open-source model on your own computer. Free, no account, and nothing leaves the computer."""
import base64
import json
import os
import urllib.request
from io import BytesIO

from PIL import Image

DEFAULT = "qwen3.5:4b"


def ask(prompt: str, schema: dict, image: Image.Image | None = None, model: str | None = None) -> str:
    message = {"role": "user", "content": prompt}
    if image:
        buffer = BytesIO()
        image.save(buffer, "PNG")
        message["images"] = [base64.b64encode(buffer.getvalue()).decode()]
    body = {
        "model": model or os.getenv("LOCAL_MODEL") or DEFAULT, "messages": [message], "stream": False, "think": False,
        "format": schema, "options": {"temperature": 0, "seed": 1, "num_ctx": 8192, "num_predict": 900},  # the last one stops an answer that never ends
    }
    url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434") + "/api/chat"
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=180) as reply:
        return json.load(reply)["message"]["content"]
